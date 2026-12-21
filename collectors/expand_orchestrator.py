"""Batch 2 Expansion Orchestrator — Scales library cleanly from 118 to 300+ verified, rendered, license-separated 3D assets!

Runs:
  1. CC0 Expansion: Poly Haven (+45 models, +8 PBR) + ambientCG (+10 PBR) + Smithsonian 3D (+20 museum scans)
  2. Public Domain Expansion: NASA 3D (+20 spacecraft/rovers/terrain) + Three D Scans (+12 European sculptures with fast_simplification)
  3. CC BY Expansion: Google Scanned Objects (+20 photogrammetry) + Netherlands 3DBAG (+8 cities) + Khronos (+14) + Babylon/Three.js (+28)
  4. KOGL Type 1 Expansion: Gyeongbokgung Geunjeongmun & Heungnyemun East Corridors (FBX -> GLB)
  5. CC BY-SA Expansion: OpenGameArt 3 pages (with FBX/DAE support) + Wikimedia Commons CC BY-SA 3D heritage STLs
  6. Isolated WebGL Batch Studio Rendering + Automated Pixel Visibility Quality Filter (drops any blank renders!)
  7. Exports catalog.json + CREDITS.txt + NAS backup
"""
from __future__ import annotations

import json
import tempfile
import traceback
from pathlib import Path
from typing import Any

import fast_simplification
import numpy as np
from PIL import Image
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db, now_iso, rebuild_fts
from owal_config import LOCAL_ROOT
from run_pipeline import export_catalogs_and_credits, render_all_missing_previews

EXTRA_DUTCH_CITIES = [
    ("den_haag_binnenhof", "The Hague Binnenhof 3DBAG LoD2.2 Tile", "네덜란드 헤이그 비넨호프 3DBAG 실측 타일", "The Hague, Netherlands", "81100,455000,81450,455350"),
    ("eindhoven_center", "Eindhoven City Center 3DBAG LoD2.2 Tile", "네덜란드 에인트호번 도심 3DBAG 실측 타일", "Eindhoven, Netherlands", "161100,383100,161450,383450"),
    ("groningen_grote_markt", "Groningen Grote Markt 3DBAG LoD2.2 Tile", "네덜란드 흐로닝언 구도심 3DBAG 실측 타일", "Groningen, Netherlands", "233700,581800,234050,582150"),
    ("maastricht_vrijthof", "Maastricht Vrijthof 3DBAG LoD2.2 Tile", "네덜란드 마스트리흐트 3DBAG 실측 타일", "Maastricht, Netherlands", "176100,317500,176450,317850"),
    ("leiden_centrum", "Leiden Historic Center 3DBAG LoD2.2 Tile", "네덜란드 레이던 구도심 3DBAG 실측 타일", "Leiden, Netherlands", "93400,463600,93750,463950"),
    ("haarlem_grote_kerk", "Haarlem Old Town 3DBAG LoD2.2 Tile", "네덜란드 하를럼 구도심 3DBAG 실측 타일", "Haarlem, Netherlands", "103600,488200,103950,488550"),
    ("arnhem_centrum", "Arnhem Center 3DBAG LoD2.2 Tile", "네덜란드 아른험 도심 3DBAG 실측 타일", "Arnhem, Netherlands", "190500,443400,190850,443750"),
    ("nijmegen_waalkade", "Nijmegen Waalkade 3DBAG LoD2.2 Tile", "네덜란드 네이메헌 3DBAG 실측 타일", "Nijmegen, Netherlands", "187600,428700,187950,429050"),
]

EXTRA_KHRONOS = [
    ("FlightHelmet", "prop", "A", "항공 비행 헬멧 (고정밀)"),
    ("SciFiHelmet", "prop", "A", "SF 메카니컬 헬멧"),
    ("CesiumMilkTruck", "vehicle", "A", "우유 배달 트럭"),
    ("MaterialsVariantsShoe", "prop", "A", "PBR 운동화 (재질 변형)"),
    ("Avocado", "nature", "A", "아보카도 스캔 모델"),
    ("BrainStem", "industrial", "A", "애니메이션 메카니컬 로봇"),
    ("Fox", "nature", "A", "여우 3D 애니메이션 모델"),
    ("CesiumMan", "prop", "A", "리깅 캐릭터 모델"),
    ("RiggedFigure", "prop", "A", "휴머노이드 리깅 모델"),
    ("DiffuseTransmissionPlant", "nature", "A", "실내 화분 식물 (반투과 PBR)"),
    ("IridescenceSuzanne", "prop", "B", "무지개빛 금속 원숭이 흉상"),
    ("CarbonFibre", "prop", "B", "카본 파이버 재질 샘플"),
    ("StainedGlassLamp", "furniture", "A", "스테인드글라스 램프"),
    ("GlassHurricaneCandleHolder", "furniture", "A", "유리 촛대 랜턴"),
    ("ToyCar", "vehicle", "A", "클래식 모형 자동차"),
    ("Sponza", "architecture", "S", "스폰자 궁전 아트리움"),
]


def expand_3dbag_extra() -> dict[str, Any]:
    downloaded = 0
    for slug, name, name_ko, loc, bbox in EXTRA_DUTCH_CITIES:
        aid = f"nl_3dbag_{slug}"
        url = f"https://api.3dbag.nl/collections/pand/items?bbox={bbox}&limit=45"
        rec = register_indexed_asset(
            asset_id=aid, name=name, name_ko=name_ko,
            description=f"Real-world LoD 2.2 3D city building tile from Netherlands 3DBAG OGC Features API ({loc}, CC BY 4.0).",
            description_ko=f"네덜란드 3DBAG 공식 API 실측 LoD2.2 3D 도시 건축 타일 ({loc}, CC BY 4.0).",
            category="city_tile", subcategory="european_city", asset_tier="S",
            country="NL", region="Europe", location=loc,
            provider="3DBAG (TU Delft / 3D Geoinformation)", source_id="nl_3dbag",
            author="3D Geoinformation Research Group, TU Delft (3DBAG)",
            source_url="https://3dbag.nl/en/download", download_url=url,
            raw_license="CC BY 4.0", fmt="CityJSON/GLB", has_texture=False, has_pbr=True,
            real_world_scale=True, quality_score=88.0, game_ready_score=85.0,
            tags=["3dbag", "netherlands", "city", "digital-twin", "cityjson", "lod2", "europe", "cc-by", "도시", "건축"],
        )
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                continue
        try:
            r = SESSION.get(url, timeout=40, headers={"Accept": "application/city+json, application/json"})
            r.raise_for_status()
            payload = r.json()
            cj_doc = {
                "type": "CityJSON", "version": "1.1",
                "transform": payload.get("metadata", {}).get("transform") or payload.get("transform") or {"scale": [1, 1, 1], "translate": [0, 0, 0]},
                "vertices": [], "CityObjects": {},
            }
            vert_offset = 0
            for feat in (payload.get("features") or []):
                fverts = feat.get("vertices") or []
                fobjs = feat.get("CityObjects") or {}
                if not fverts or not fobjs:
                    continue
                cj_doc["vertices"].extend(fverts)

                def shift_idx(b):
                    if isinstance(b, int): return b + vert_offset
                    if isinstance(b, list): return [shift_idx(x) for x in b]
                    return b

                for oid, obj in fobjs.items():
                    oc = json.loads(json.dumps(obj))
                    for g in oc.get("geometry", []):
                        g["boundaries"] = shift_idx(g.get("boundaries", []))
                    cj_doc["CityObjects"][oid] = oc
                vert_offset += len(fverts)
            if not cj_doc["vertices"]:
                continue
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                cj_path = Path(td) / f"{slug}.city.json"
                cj_path.write_text(json.dumps(cj_doc), encoding="utf-8")
                res = finalize_downloaded_asset(rec, cj_path, "nl_3dbag", archive_source_path=cj_path)
                if res.get("status") == "verified":
                    downloaded += 1
                    bparts = [float(x) for x in bbox.split(",")]
                    with get_conn() as conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO city_tiles (tile_id, asset_id, city, country, provider, lod, format, bbox_west, bbox_south, bbox_east, bbox_north, tile_url, nas_path, file_size, license, verified_at) VALUES (?, ?, ?, 'NL', '3DBAG', 'LoD2.2', 'CityJSON/GLB', ?, ?, ?, ?, ?, ?, ?, 'CC BY 4.0', ?)",
                            (aid, aid, loc.split(",")[0], bparts[0], bparts[1], bparts[2], bparts[3], url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                        )
                    print(f"[3DBAG+ CC-BY] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[3DBAG+] SKIP {slug}: {str(exc)[:80]}", flush=True)
    return {"3dbag_new": downloaded}


def expand_threedscans_fast(target_new: int = 12) -> dict[str, Any]:
    """Download additional Public Domain European sculptures from threedscans.com with fast_simplification."""
    from collectors.threedscans import discover_threedscans, find_zip_download
    pages = discover_threedscans(max_items=60)
    downloaded = 0
    for p in pages:
        if downloaded >= target_new:
            break
        aid = f"tds_{slugify(p['slug'], 40)}"
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                continue
        rec = register_indexed_asset(
            asset_id=aid, name=p["title"], name_ko=f"{p['title']} (유럽 박물관 3D 조각 스캔)",
            description=f"High-resolution museum 3D sculpture scan from {p['museum']} via Three D Scans (Public Domain).",
            description_ko=f"Three D Scans 공개 퍼블릭 도메인 박물관 조각상 3D 스캔 ({p['museum']}).",
            category="heritage", subcategory="sculpture", asset_tier="A",
            country="EU", region="Europe", location=p["museum"],
            provider="Three D Scans (Oliver Laric / Public Museums)", source_id="intl_three_d_scans",
            author=p["museum"], source_url=p["url"], download_url=p["url"],
            raw_license="Public Domain", fmt="STL/GLB", has_texture=False, has_pbr=True,
            real_world_scale=True, quality_score=86.0, game_ready_score=84.0,
            tags=["threedscans", "sculpture", "statue", "museum", "europe", "public-domain", "조각상", "유물"],
        )
        try:
            zurl = find_zip_download(p["url"])
            if not zurl:
                continue
            head = SESSION.head(zurl, timeout=15, allow_redirects=True)
            clen = int(head.headers.get("Content-Length", "0") or 0)
            if clen > 85_000_000:
                continue
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                zp = download_file(zurl, td_p / f"{aid}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                stls = [Path(f) for f in ex["files"] if Path(f).suffix.lower() in (".stl", ".obj", ".ply")]
                if not stls:
                    continue
                mesh = trimesh.load(str(max(stls, key=lambda x: x.stat().st_size)), force="mesh")
                mesh.merge_vertices()
                if len(mesh.faces) > 100_000:
                    red = min(0.92, 1.0 - (80_000.0 / len(mesh.faces)))
                    v_out, f_out = fast_simplification.simplify(
                        np.asarray(mesh.vertices, dtype=np.float32),
                        np.asarray(mesh.faces, dtype=np.int32),
                        target_reduction=red,
                    )
                    mesh = trimesh.Trimesh(vertices=v_out, faces=f_out, process=True)
                ext = mesh.extents
                if max(ext) > 0:
                    mesh.apply_scale(1.65 / float(max(ext)))
                mesh.apply_translation([-mesh.centroid[0], -mesh.bounds[0][1], -mesh.centroid[2]])
                mesh.visual = trimesh.visual.TextureVisuals(
                    material=trimesh.visual.material.PBRMaterial(
                        baseColorFactor=[226, 221, 212, 255], metallicFactor=0.04, roughnessFactor=0.58,
                    )
                )
                glb_out = td_p / f"{aid}.glb"
                mesh.export(str(glb_out))
                rec["download_url"] = zurl
                res = finalize_downloaded_asset(rec, glb_out, "threedscans", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[ThreeDScans+ PD] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[ThreeDScans+] SKIP {aid}: {str(exc)[:80]}", flush=True)
    return {"tds_new": downloaded}


def expand_khronos_extra() -> dict[str, Any]:
    import urllib.parse
    from collectors.khronos import INDEX_URL, RAW_MODELS, BLOB_MODELS, PROVIDER, SOURCE_ID, parse_readme_license
    idx_data = {e["name"]: e for e in SESSION.get(INDEX_URL, timeout=25).json()}
    downloaded = 0
    for mname, cat, tier, name_ko in EXTRA_KHRONOS:
        entry = idx_data.get(mname)
        if not entry:
            continue
        aid = f"khronos_{slugify(mname)}"
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                continue
        variants = entry.get("variants") or {}
        glb_rel = variants.get("glTF-Binary")
        if not glb_rel:
            continue
        lic, author = parse_readme_license(mname)
        dl_url = f"{RAW_MODELS}{urllib.parse.quote(mname)}/glTF-Binary/{urllib.parse.quote(glb_rel)}"
        rec = register_indexed_asset(
            asset_id=aid, name=entry.get("label") or mname, name_ko=name_ko,
            description=f"Official Khronos Group glTF 2.0 PBR reference model ({mname}).",
            description_ko=f"Khronos Group 공식 glTF 2.0 PBR 표준 모델 ({name_ko}).",
            category=cat, subcategory="pbr_reference", asset_tier=tier,
            country="INTL", region="Global", provider=PROVIDER, source_id=SOURCE_ID,
            author=author, source_url=f"{BLOB_MODELS}{urllib.parse.quote(mname)}", download_url=dl_url,
            raw_license=lic, fmt="GLB", has_texture=True, has_pbr=True,
            quality_score=91.0, game_ready_score=90.0,
            tags=list(set((entry.get("tags") or []) + ["khronos", "gltf", "pbr", cat, slugify(mname)])),
        )
        try:
            with tempfile.TemporaryDirectory(prefix=f"khr_{mname}_") as td:
                dst = download_file(dl_url, Path(td) / f"{mname}.glb")
                res = finalize_downloaded_asset(rec, dst, "khronos")
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[Khronos+ {rec['license_bucket']}] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[Khronos+] SKIP {aid}: {str(exc)[:80]}", flush=True)
    return {"khronos_new": downloaded}


def quality_filter_blank_previews() -> dict[str, Any]:
    """Automatically exclude any newly rendered asset whose preview is blank/invisible (<0.6% above bg)."""
    excluded = []
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT asset_id, thumbnail_path, render_verified FROM assets WHERE download_status='verified'"
        ).fetchall()
        for r in rows:
            aid = r["asset_id"]
            tp = r["thumbnail_path"] or ""
            if not tp or not Path(tp).exists() or r["render_verified"] != 1:
                conn.execute("UPDATE assets SET download_status='excluded_render_quality', github_status='excluded' WHERE asset_id=?", (aid,))
                excluded.append((aid, "render_failed"))
                continue
            arr = np.asarray(Image.open(tp).convert("RGB"), dtype=np.float32)
            diff = np.abs(arr - np.array([20.0, 23.0, 28.0])).sum(axis=2)
            pct = float((diff > 40).mean() * 100.0)
            if pct < 0.6:
                conn.execute("UPDATE assets SET download_status='excluded_render_quality', render_verified=0, github_status='excluded' WHERE asset_id=?", (aid,))
                excluded.append((aid, f"blank:{pct:.2f}%"))
    return {"excluded_count": len(excluded), "excluded": excluded}


def main() -> None:
    init_db()
    summary: dict[str, Any] = {}

    stages = [
        ("polyhaven_models_75", lambda: {"ok": len([r for r in __import__("collectors.polyhaven", fromlist=["download_polyhaven_models"]).download_polyhaven_models(limit=75) if r.get("status") in ("verified", "already_verified")])}),
        ("polyhaven_pbr_14", lambda: {"ok": len([r for r in __import__("collectors.polyhaven", fromlist=["download_polyhaven_pbr_materials"]).download_polyhaven_pbr_materials(limit=14) if r.get("status") in ("verified", "already_verified")])}),
        ("ambientcg_20", lambda: __import__("collectors.ambientcg", fromlist=["index_and_collect_ambientcg"]).index_and_collect_ambientcg(index_limit=280, download_limit=20)),
        ("smithsonian_20", lambda: __import__("collectors.smithsonian_expand", fromlist=["collect_smithsonian_expanded"]).collect_smithsonian_expanded(target_new=20)),
        ("nasa3d_36", lambda: __import__("collectors.nasa3d", fromlist=["index_and_collect_nasa"]).index_and_collect_nasa(download_limit=36)),
        ("threedscans_12", lambda: expand_threedscans_fast(target_new=12)),
        ("google_scanned_30", lambda: __import__("collectors.google_scanned", fromlist=["index_and_collect_gso"]).index_and_collect_gso(pages=6, download_limit=30)),
        ("3dbag_extra_8", lambda: expand_3dbag_extra()),
        ("khronos_extra", lambda: expand_khronos_extra()),
        ("babylon_three_extra", lambda: __import__("collectors.babylon_three_expand", fromlist=["collect_threejs_and_babylon_expanded"]).collect_threejs_and_babylon_expanded(babylon_limit=24)),
        ("khs_fbx_kogl1", lambda: __import__("collectors.khs_fbx_expand", fromlist=["collect_extra_kogl1_fbx"]).collect_extra_kogl1_fbx()),
        ("opengameart_ccbysa_14", lambda: __import__("collectors.opengameart_ccbysa", fromlist=["index_and_collect_oga_ccbysa"]).index_and_collect_oga_ccbysa(download_limit=14)),
        ("wikimedia_ccbysa_12", lambda: __import__("collectors.wikimedia_ccbysa", fromlist=["collect_wikimedia_ccbysa"]).collect_wikimedia_ccbysa(target_new=12)),
    ]

    for name, fn in stages:
        print(f"\n=== EXPANSION STAGE: {name} ===", flush=True)
        try:
            res = fn()
            summary[name] = res
            print(f"DONE {name}: {res}", flush=True)
        except Exception as exc:
            summary[name] = {"error": str(exc)}
            print(f"FAIL {name}: {exc}", flush=True)
            traceback.print_exc()

    with get_conn() as conn:
        summary["fts_rebuilt"] = rebuild_fts(conn)

    print("\n=== RENDERING ALL NEW STUDIO PREVIEWS & TURNTABLES ===", flush=True)
    summary["render"] = render_all_missing_previews()

    print("\n=== RUNNING AUTOMATED PIXEL QUALITY AUDIT ===", flush=True)
    summary["quality_filter"] = quality_filter_blank_previews()

    summary["export"] = export_catalogs_and_credits()
    (LOCAL_ROOT / "logs" / "batch2_expansion.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== BATCH 2 EXPANSION COMPLETE ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
