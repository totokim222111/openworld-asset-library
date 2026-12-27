"""Japan MLIT Project PLATEAU Official 3D City Model Collector (Tokyo 23 Wards OBJ — CC BY 4.0).

Fetches official Tokyo 23 Wards 4th-mesh OBJ archives from Japan MLIT G-Space Information Center
(CKAN / gsic-opendata S3), extracts clean neighborhood building blocks, normalizes origin & Y-up,
optimizes to multi-tier GLBs, indexes into `city_tiles`, and routes into `cc_by`.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db, now_iso

PROVIDER = "Japan MLIT Project PLATEAU (国土交通省)"
SOURCE_ID = "jp_plateau"

# Tokyo 23 Wards mesh codes -> neighborhood labels
TOKYO_MESH_LABELS = {
    "533925": ("Ota / Kamata / Haneda Area", "도쿄 오타구·가마타 지구"),
    "533926": ("Haneda Airport / Tokyo Bay", "도쿄 하네다·도쿄만 지구"),
    "533934": ("Setagaya / Futako-Tamagawa", "도쿄 세타가야구 지구"),
    "533935": ("Shinagawa / Meguro / Shibuya South", "도쿄 시나가와·메구로 지구"),
    "533936": ("Minato / Odaiba / Tokyo Bayfront", "도쿄 미나토·오다이바 지구"),
    "533937": ("Koto / Edogawa Bayfront", "도쿄 고토·에도가와 지구"),
    "533944": ("Suginami / Nerima West", "도쿄 스기나미·네리마 지구"),
    "533945": ("Shinjuku / Shibuya / Chiyoda Center", "도쿄 신주쿠·시부야·지요다 도심"),
    "533946": ("Ginza / Nihonbashi / Asakusa / Sumida", "도쿄 긴자·아사쿠사·스미다 도심"),
    "533947": ("Katsushika / Edogawa East", "도쿄 가쓰시카·에도가와 지구"),
    "533954": ("Itabashi / Nerima North", "도쿄 이타바시·네리마 북부"),
    "533955": ("Ikebukuro / Toshima / Kita", "도쿄 이케부쿠로·도시마 지구"),
    "533956": ("Adachi / Arakawa / Kita-Senju", "도쿄 아다치·아라카와 지구"),
    "533957": ("Katsushika / Mizumoto North", "도쿄 가쓰시카 북부 지구"),
}


def collect_japan_plateau_tokyo(max_tiles: int = 12, max_zip_mb: int = 220) -> dict[str, Any]:
    init_db()
    ckan = SESSION.get(
        "https://www.geospatial.jp/ckan/api/3/action/package_search",
        params={"q": "Project PLATEAU 東京都23区 OBJ 4次メッシュ", "rows": 5},
        headers={"User-Agent": "OpenWorldAssetLibrary/1.0"},
        timeout=25,
    ).json()
    pkgs = (ckan.get("result") or {}).get("results") or []
    resources = []
    for pkg in pkgs:
        for r in pkg.get("resources") or []:
            u = r.get("url") or ""
            if u.lower().endswith(".zip") and "gsic-opendata" in u:
                resources.append({"name": (r.get("name") or "").strip(), "url": u, "pkg_url": f"https://www.geospatial.jp/ckan/dataset/{pkg.get('name', '')}"})
        if resources:
            break

    print(f"[Japan PLATEAU] Found {len(resources)} official Tokyo 23 Wards S3 OBJ ZIPs", flush=True)
    downloaded = 0
    for res_item in resources:
        if downloaded >= max_tiles:
            break
        mesh_code = res_item["name"][:6]
        en_lbl, ko_lbl = TOKYO_MESH_LABELS.get(mesh_code, (f"Tokyo Ward Mesh {mesh_code}", f"도쿄 23구 메쉬 {mesh_code}"))
        aid = f"jp_plateau_tokyo_{mesh_code}"

        rec = register_indexed_asset(
            asset_id=aid,
            name=f"Tokyo PLATEAU 3D City Tile — {en_lbl} ({mesh_code})",
            name_ko=f"일본 국토교통성 PLATEAU 3D 도시 타일 — {ko_lbl} ({mesh_code})",
            description=f"Official Japan MLIT Project PLATEAU real-world 3D city model OBJ tile for {en_lbl} (Tokyo 23 Wards, mesh {mesh_code}). Licensed under CC BY 4.0 (PLATEAU Site Policy).",
            description_ko=f"일본 국토교통성 Project PLATEAU 공식 실측 3D 도시 모델 타일 ({ko_lbl}, 메쉬 {mesh_code}, CC BY 4.0).",
            category="city_tile",
            subcategory="japanese_city",
            asset_tier="S",
            country="JP",
            region="Asia",
            location=f"{en_lbl}, Tokyo, Japan",
            provider=PROVIDER,
            source_id=SOURCE_ID,
            author="Ministry of Land, Infrastructure, Transport and Tourism (MLIT Japan — Project PLATEAU)",
            source_url=res_item["pkg_url"],
            download_url=res_item["url"],
            raw_license="CC BY 4.0",
            license_url="https://www.mlit.go.jp/plateau/site-policy/",
            fmt="OBJ/GLB",
            has_texture=False,
            has_pbr=True,
            real_world_scale=True,
            quality_score=92.0,
            game_ready_score=88.0,
            tags=["japan", "tokyo", "plateau", "mlit", "city", "digital-twin", "urban", "cc-by", "일본", "도쿄", "도시", "건축"],
        )

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                downloaded += 1
                continue

        try:
            hd = SESSION.head(res_item["url"], timeout=15, allow_redirects=True)
            clen = int(hd.headers.get("Content-Length") or 0)
            if clen > max_zip_mb * 1024 * 1024:
                print(f"[PLATEAU] SKIP BIG ({clen/1e6:.1f} MB): {mesh_code}", flush=True)
                continue
            print(f"[PLATEAU] DL {clen/1e6:.1f} MB: {mesh_code} ({ko_lbl})", flush=True)
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                zp = download_file(res_item["url"], td_p / f"{mesh_code}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                # Unpack nested LOD2.zip (preferred) / LOD1.zip inside PLATEAU archives
                inner_zips = [Path(p) for p in ex["files"] if Path(p).suffix.lower() == ".zip"]
                lod_tier = "LoD1"
                search_files = [Path(p) for p in ex["files"]]
                lod2_zips = [z for z in inner_zips if "lod2" in z.name.lower() and "no_texture" not in z.name.lower()]
                lod1_zips = [z for z in inner_zips if "lod1" in z.name.lower()]
                chosen_zips = lod2_zips if lod2_zips else lod1_zips
                if lod2_zips:
                    lod_tier = "LoD2"
                for iz in chosen_zips[:1]:
                    iex = safe_extract_zip(iz, td_p / f"inner_{iz.stem}")
                    search_files.extend(Path(p) for p in iex["files"])

                objs = sorted(
                    [p for p in search_files if p.suffix.lower() == ".obj" and 30_000 <= p.stat().st_size <= 45_000_000],
                    key=lambda p: p.stat().st_size,
                    reverse=True,
                )
                if not objs:
                    print(f"[PLATEAU] SKIP NO OBJ: {mesh_code}", flush=True)
                    continue
                # Pick a rich urban block OBJ in this mesh tile (avoid tiny edge tiles or ultra-huge ones)
                best_obj = objs[0]
                loaded = trimesh.load(str(best_obj), force="scene")
                if isinstance(loaded, trimesh.Trimesh):
                    scene = trimesh.Scene(loaded)
                elif isinstance(loaded, trimesh.Scene):
                    scene = loaded
                else:
                    continue
                total_faces = sum(len(g.faces) for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh))
                if total_faces < 200:
                    continue
                # Compute global centroid across geometries, translate to origin, and rotate Z-up (EPSG:6677) -> glTF Y-up
                all_bounds = np.array([g.bounds for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.vertices) > 0])
                gmin = all_bounds[:, 0, :].min(axis=0)
                gmax = all_bounds[:, 1, :].max(axis=0)
                center_xy = np.array([(gmin[0] + gmax[0]) * 0.5, (gmin[1] + gmax[1]) * 0.5, gmin[2]], dtype=np.float64)
                rot_z_to_y = trimesh.transformations.rotation_matrix(-np.pi / 2.0, [1.0, 0.0, 0.0])
                has_tex = False
                for g in scene.geometry.values():
                    if not isinstance(g, trimesh.Trimesh) or len(g.vertices) == 0:
                        continue
                    g.vertices = np.asarray(g.vertices, dtype=np.float64) - center_xy
                    g.apply_transform(rot_z_to_y)
                    # Preserve existing textured material (LoD2), else apply clean architectural PBR shading
                    mat = getattr(getattr(g, "visual", None), "material", None)
                    has_img = mat is not None and (
                        getattr(mat, "image", None) is not None
                        or getattr(mat, "baseColorTexture", None) is not None
                    )
                    if has_img:
                        has_tex = True
                    else:
                        g.visual = trimesh.visual.TextureVisuals(
                            material=trimesh.visual.material.PBRMaterial(
                                baseColorFactor=[204, 212, 222, 255],
                                metallicFactor=0.06,
                                roughnessFactor=0.74,
                            )
                        )
                rec["has_texture"] = has_tex
                glb_out = td_p / f"{aid}.glb"
                scene.export(str(glb_out))
                res = finalize_downloaded_asset(rec, glb_out, "japan_plateau", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                    with get_conn() as conn:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO city_tiles
                            (tile_id, asset_id, city, country, provider, lod, format, tile_url, nas_path, file_size, license, verified_at)
                            VALUES (?, ?, 'Tokyo', 'JP', 'Japan MLIT PLATEAU', ?, 'OBJ/GLB', ?, ?, ?, 'CC BY 4.0', ?)
                            """,
                            (aid, aid, lod_tier, res_item["url"], res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                        )
                    print(f"[Japan PLATEAU CC-BY] OK ({downloaded}/{max_tiles}) {aid} ({ko_lbl}, {lod_tier}, tex={has_tex}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[PLATEAU] ERR {mesh_code}: {str(exc)[:110]}", flush=True)

    return {"plateau_downloaded": downloaded}


MAJOR_JAPAN_CITIES = [
    (
        "osaka", "Osaka", "오사카",
        "https://gsic-opendata.s3.ap-northeast-1.amazonaws.com/national-gov/mlit/city-bureau/3d-city-model/2020/plateau-27100-osaka-shi-2020/27100_osaka-shi_2020_obj_3_op.zip",
        "https://www.geospatial.jp/ckan/dataset/plateau-27100-osaka-shi-2020",
    ),
    (
        "yokohama", "Yokohama", "요코하마",
        "https://gsic-opendata.s3.ap-northeast-1.amazonaws.com/national-gov/mlit/city-bureau/3d-city-model/2020/plateau-14100-yokohama-city-2020/14100_yokohama-shi_2020_obj_3_op.zip",
        "https://www.geospatial.jp/ckan/dataset/plateau-14100-yokohama-city-2020",
    ),
    (
        "nagoya", "Nagoya", "나고야",
        "https://gsic-opendata.s3.ap-northeast-1.amazonaws.com/national-gov/mlit/city-bureau/3d-city-model/2020/plateau-23100-nagoya-shi-2020/23100_nagoya-shi_2020_obj_2_op.zip",
        "https://www.geospatial.jp/ckan/dataset/plateau-23100-nagoya-shi-2020",
    ),
    (
        "sapporo", "Sapporo", "삿포로",
        "https://gsic-opendata.s3.ap-northeast-1.amazonaws.com/national-gov/mlit/city-bureau/3d-city-model/2020/plateau-01100-sapporo-shi-2020/01100_sapporo-shi_2020_obj_3_op.zip",
        "https://www.geospatial.jp/ckan/dataset/plateau-01100-sapporo-shi-2020",
    ),
]


def _normalize_plateau_obj_to_glb(obj_path: Path, glb_out: Path) -> tuple[bool, int]:
    loaded = trimesh.load(str(obj_path), force="scene")
    if isinstance(loaded, trimesh.Trimesh):
        scene = trimesh.Scene(loaded)
    elif isinstance(loaded, trimesh.Scene):
        scene = loaded
    else:
        return False, 0
    total_faces = sum(len(g.faces) for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh))
    if total_faces < 400:
        return False, 0
    all_bounds = np.array([g.bounds for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.vertices) > 0])
    if len(all_bounds) == 0:
        return False, 0
    gmin = all_bounds[:, 0, :].min(axis=0)
    gmax = all_bounds[:, 1, :].max(axis=0)
    center_xy = np.array([(gmin[0] + gmax[0]) * 0.5, (gmin[1] + gmax[1]) * 0.5, gmin[2]], dtype=np.float64)
    rot_z_to_y = trimesh.transformations.rotation_matrix(-np.pi / 2.0, [1.0, 0.0, 0.0])
    has_tex = False
    for g in scene.geometry.values():
        if not isinstance(g, trimesh.Trimesh) or len(g.vertices) == 0:
            continue
        g.vertices = np.asarray(g.vertices, dtype=np.float64) - center_xy
        g.apply_transform(rot_z_to_y)
        mat = getattr(getattr(g, "visual", None), "material", None)
        has_img = mat is not None and (
            getattr(mat, "image", None) is not None
            or getattr(mat, "baseColorTexture", None) is not None
        )
        if has_img:
            has_tex = True
        else:
            g.visual = trimesh.visual.TextureVisuals(
                material=trimesh.visual.material.PBRMaterial(
                    baseColorFactor=[204, 212, 222, 255],
                    metallicFactor=0.06,
                    roughnessFactor=0.74,
                )
            )
    scene.export(str(glb_out))
    return has_tex, total_faces


def collect_japan_plateau_major_cities(tiles_per_city: int = 3, max_zip_mb: int = 650) -> dict[str, Any]:
    """Download official MLIT PLATEAU 3D city tiles for Osaka, Yokohama, and Nagoya (CC BY 4.0)."""
    init_db()
    downloaded = 0
    details = []
    for slug, city_en, city_ko, zip_url, pkg_url in MAJOR_JAPAN_CITIES:
        try:
            hd = SESSION.head(zip_url, timeout=20, allow_redirects=True)
            clen = int(hd.headers.get("Content-Length") or 0)
            print(f"[PLATEAU {city_en}] HEAD {clen/1e6:.1f} MB ({zip_url})", flush=True)
            if clen > max_zip_mb * 1024 * 1024:
                print(f"[PLATEAU {city_en}] SKIP TOO BIG ({clen/1e6:.1f} MB)", flush=True)
                continue
            with tempfile.TemporaryDirectory(prefix=f"plateau_{slug}_") as td:
                td_p = Path(td)
                zp = download_file(zip_url, td_p / f"{slug}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                search_files = [Path(p) for p in ex["files"]]
                inner_zips = [p for p in search_files if p.suffix.lower() == ".zip"]
                # Prefer LoD2 textured zips if nested, else LoD1
                lod2_zips = [z for z in inner_zips if "lod2" in z.name.lower() and "no_texture" not in z.name.lower()]
                lod1_zips = [z for z in inner_zips if "lod1" in z.name.lower()]
                for iz in (lod2_zips[:tiles_per_city] if lod2_zips else lod1_zips[:tiles_per_city]):
                    iex = safe_extract_zip(iz, td_p / f"in_{iz.stem}")
                    search_files.extend(Path(p) for p in iex["files"])

                # Rank OBJs: prefer lod2 folders/names and rich medium-large building clusters (150 KB .. 30 MB)
                objs = [p for p in search_files if p.suffix.lower() == ".obj" and 150_000 <= p.stat().st_size <= 35_000_000]
                objs.sort(key=lambda p: ("lod2" in str(p).lower() and "no_texture" not in str(p).lower(), p.stat().st_size), reverse=True)
                print(f"[PLATEAU {city_en}] Found {len(objs)} candidate OBJs", flush=True)

                city_ok = 0
                seen_stems: set[str] = set()
                for obj_p in objs:
                    if city_ok >= tiles_per_city:
                        break
                    stem = obj_p.stem[:20]
                    mesh_key = "".join(ch for ch in stem if ch.isalnum() or ch == "_").lower()
                    if mesh_key in seen_stems:
                        continue
                    aid = f"jp_plateau_{slug}_{mesh_key}"[:52]
                    with get_conn() as conn:
                        cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                        if cur and cur["download_status"] == "verified":
                            seen_stems.add(mesh_key)
                            city_ok += 1
                            continue
                    lod_tier = "LoD2" if "lod2" in str(obj_p).lower() else "LoD1"
                    rec = register_indexed_asset(
                        asset_id=aid,
                        name=f"{city_en} PLATEAU 3D City Tile — {stem} ({lod_tier})",
                        name_ko=f"일본 국토교통성 PLATEAU 3D 도시 타일 — {city_ko} {stem} ({lod_tier})",
                        description=f"Official Japan MLIT Project PLATEAU real-world 3D city model ({city_en}, {lod_tier}, mesh {stem}). Licensed under CC BY 4.0.",
                        description_ko=f"일본 국토교통성 Project PLATEAU 공식 실측 3D 도시 모델 타일 ({city_ko}, {lod_tier}, 메쉬 {stem}, CC BY 4.0).",
                        category="city_tile",
                        subcategory="japanese_city",
                        asset_tier="S",
                        country="JP",
                        region="Asia",
                        location=f"{city_en}, Japan",
                        provider=PROVIDER,
                        source_id=SOURCE_ID,
                        author="Ministry of Land, Infrastructure, Transport and Tourism (MLIT Japan — Project PLATEAU)",
                        source_url=pkg_url,
                        download_url=zip_url,
                        raw_license="CC BY 4.0",
                        license_url="https://www.mlit.go.jp/plateau/site-policy/",
                        fmt="OBJ/GLB",
                        has_texture=(lod_tier == "LoD2"),
                        has_pbr=True,
                        real_world_scale=True,
                        quality_score=93.0 if lod_tier == "LoD2" else 88.0,
                        game_ready_score=88.0,
                        tags=["japan", slug, "plateau", "mlit", "city", "digital-twin", "urban", "cc-by", "일본", city_ko, "도시", "건축"],
                    )
                    glb_out = td_p / f"{aid}.glb"
                    has_tex, faces = _normalize_plateau_obj_to_glb(obj_p, glb_out)
                    if faces < 400 or not glb_out.exists():
                        continue
                    rec["has_texture"] = has_tex
                    res = finalize_downloaded_asset(rec, glb_out, "japan_plateau", archive_source_path=obj_p)
                    if res.get("status") == "verified":
                        seen_stems.add(mesh_key)
                        city_ok += 1
                        downloaded += 1
                        with get_conn() as conn:
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO city_tiles
                                (tile_id, asset_id, city, country, provider, lod, format, tile_url, nas_path, file_size, license, verified_at)
                                VALUES (?, ?, ?, 'JP', 'Japan MLIT PLATEAU', ?, 'OBJ/GLB', ?, ?, ?, 'CC BY 4.0', ?)
                                """,
                                (aid, aid, city_en, lod_tier, zip_url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                            )
                        details.append({"asset_id": aid, "city": city_en, "lod": lod_tier, "tex": has_tex, "tris": res.get("tris")})
                        print(f"[PLATEAU {city_en} CC-BY] OK ({city_ok}/{tiles_per_city}) {aid} ({lod_tier}, tex={has_tex}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[PLATEAU {city_en}] ERR: {str(exc)[:140]}", flush=True)
    return {"major_cities_downloaded": downloaded, "items": details}


def collect_sapporo_expansion(target_new: int = 65) -> dict[str, Any]:
    """Extract up to `target_new` rich LoD2 textured urban blocks from Sapporo's official 1,330-OBJ PLATEAU archive."""
    init_db()
    slug, city_en, city_ko, zip_url, pkg_url = MAJOR_JAPAN_CITIES[3]  # Sapporo (751 MB ZIP, 1,330 OBJs!)
    downloaded = 0
    with tempfile.TemporaryDirectory(prefix="plateau_sapporo_exp_") as td:
        td_p = Path(td)
        print(f"[PLATEAU Sapporo+] Downloading 751 MB official archive to temp...", flush=True)
        zp = download_file(zip_url, td_p / "sapporo.zip")
        ex = safe_extract_zip(zp, td_p / "ex")
        search_files = [Path(p) for p in ex["files"]]
        for iz in [p for p in search_files if p.suffix.lower() == ".zip" and "lod2" in p.name.lower() and "no_texture" not in p.name.lower()]:
            iex = safe_extract_zip(iz, td_p / f"in_{iz.stem}")
            search_files.extend(Path(p) for p in iex["files"])

        objs = [
            p for p in search_files
            if p.suffix.lower() == ".obj"
            and "lod2" in str(p).lower()
            and "no_texture" not in str(p).lower()
            and 250_000 <= p.stat().st_size <= 28_000_000
        ]
        objs.sort(key=lambda p: p.stat().st_size, reverse=True)
        print(f"[PLATEAU Sapporo+] Found {len(objs)} textured LoD2 OBJs", flush=True)

        seen_stems: set[str] = set()
        for obj_p in objs:
            if downloaded >= target_new:
                break
            stem = obj_p.stem[:20]
            mesh_key = "".join(ch for ch in stem if ch.isalnum() or ch == "_").lower()
            if mesh_key in seen_stems:
                continue
            aid = f"jp_plateau_sapporo_{mesh_key}"[:52]
            with get_conn() as conn:
                cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    seen_stems.add(mesh_key)
                    continue
            rec = register_indexed_asset(
                asset_id=aid,
                name=f"Sapporo PLATEAU 3D City Tile — {stem} (LoD2)",
                name_ko=f"일본 국토교통성 PLATEAU 3D 도시 타일 — 삿포로 {stem} (LoD2)",
                description=f"Official Japan MLIT Project PLATEAU textured LoD2 3D city block (Sapporo, mesh {stem}, CC BY 4.0).",
                description_ko=f"일본 국토교통성 Project PLATEAU 공식 실측 LoD2 텍스처 3D 도시 타일 (삿포로 {stem}, CC BY 4.0).",
                category="city_tile",
                subcategory="japanese_city",
                asset_tier="S",
                country="JP",
                region="Asia",
                location="Sapporo, Hokkaido, Japan",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="Ministry of Land, Infrastructure, Transport and Tourism (MLIT Japan — Project PLATEAU)",
                source_url=pkg_url,
                download_url=zip_url,
                raw_license="CC BY 4.0",
                license_url="https://www.mlit.go.jp/plateau/site-policy/",
                fmt="OBJ/GLB",
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=93.0,
                game_ready_score=88.0,
                tags=["japan", "sapporo", "hokkaido", "plateau", "mlit", "city", "digital-twin", "lod2", "cc-by", "일본", "삿포로", "도시", "건축"],
            )
            try:
                glb_out = td_p / f"{aid}.glb"
                has_tex, faces = _normalize_plateau_obj_to_glb(obj_p, glb_out)
                if faces < 1500 or not glb_out.exists():
                    continue
                rec["has_texture"] = has_tex
                res = finalize_downloaded_asset(rec, glb_out, "japan_plateau", archive_source_path=obj_p)
                if res.get("status") == "verified":
                    seen_stems.add(mesh_key)
                    downloaded += 1
                    with get_conn() as conn:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO city_tiles
                            (tile_id, asset_id, city, country, provider, lod, format, tile_url, nas_path, file_size, license, verified_at)
                            VALUES (?, ?, 'Sapporo', 'JP', 'Japan MLIT PLATEAU', 'LoD2', 'OBJ/GLB', ?, ?, ?, 'CC BY 4.0', ?)
                            """,
                            (aid, aid, zip_url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                        )
                    print(f"[PLATEAU Sapporo+ CC-BY] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            except RuntimeError as e:
                if "NAS_QUOTA_GUARD" in str(e):
                    print(f"[PLATEAU Sapporo+] HALTED BY NAS GUARD: {e}", flush=True)
                    break
                print(f"[PLATEAU Sapporo+] ERR {aid}: {str(e)[:90]}", flush=True)
            except Exception as exc:
                print(f"[PLATEAU Sapporo+] SKIP {aid}: {str(exc)[:90]}", flush=True)
    return {"sapporo_expansion_downloaded": downloaded}


if __name__ == "__main__":
    print(json.dumps(collect_japan_plateau_tokyo(max_tiles=12), ensure_ascii=False, indent=2))
