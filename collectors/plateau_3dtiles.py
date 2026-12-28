"""Japan MLIT Project PLATEAU 3D Tiles (B3DM -> GLB) Multi-City Collector (CC BY 4.0).

Expands OpenWorld Asset Library beyond the initial 5 OBJ cities (Tokyo, Osaka, Yokohama,
Nagoya, Sapporo) into 10+ iconic Japanese cities published as OGC 3D Tiles (`b3dm`) on
Japan MLIT's G-Spatial / Re:Earth CMS (`assets.cms.plateau.reearth.io`):
  - Naha (Okinawa), Kanazawa, Sendai, Kyoto, Fukuoka, Hiroshima, Kobe, Nara,
    Kumamoto, Nagasaki, Kawasaki, Saitama

Extracts embedded glTF/GLB binaries directly from LoD2 photo-textured `.b3dm` tiles,
computes exact ECEF -> Local ENU upright tangent-plane orientation (standing every
building cleanly vertical on Y = 0), optimizes Web/VR/Collision GLBs, and registers
into `city_tiles` under CC BY 4.0 (MLIT PLATEAU Site Policy).
"""
from __future__ import annotations

import json
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db, now_iso
from owal_config import LOCAL_ROOT

DECODE_B3DM_SCRIPT = LOCAL_ROOT / "converters" / "decode_b3dm_glb.mjs"

PROVIDER = "Japan MLIT Project PLATEAU (国土交通省)"
SOURCE_ID = "jp_plateau"

# Ordered compact-first so fast 200-400 MB cities land quickly, followed by major hubs
PLATEAU_3DTILES_CITIES = [
    ("naha", "Naha (Okinawa)", "오키나와 나하", "plateau-47201-naha-shi-2020"),
    ("kanazawa", "Kanazawa", "가나자와", "plateau-17201-kanazawa-shi-2020"),
    ("nara", "Nara", "나라", "plateau-29201-nara-shi-2022"),
    ("nagasaki", "Nagasaki", "나가사키", "plateau-42201-nagasaki-shi-2020"),
    ("kumamoto", "Kumamoto", "구마모토", "plateau-43100-kumamoto-shi-2020"),
    ("hiroshima", "Hiroshima", "히로시마", "plateau-34100-hiroshima-shi-2022"),
    ("fukuoka", "Fukuoka", "후쿠오카", "plateau-40130-fukuoka-shi-2022"),
    ("sendai", "Sendai", "센다이", "plateau-04100-sendai-shi-2022"),
    ("kobe", "Kobe", "고베", "plateau-28100-kobe-shi-2022"),
    ("kyoto", "Kyoto", "교토", "plateau-26100-kyoto-shi-2022"),
]


def _resolve_3dtiles_zip(ckan_id: str) -> tuple[str, str]:
    """Query geospatial.jp CKAN package_show and return (3dtiles_zip_url, package_page_url)."""
    pkg_url = f"https://www.geospatial.jp/ckan/dataset/{ckan_id}"
    try:
        r = SESSION.get(
            "https://www.geospatial.jp/ckan/api/3/action/package_show",
            params={"id": ckan_id},
            timeout=20,
            headers={"User-Agent": "OpenWorldAssetLibrary/1.0"},
        )
        if not r.ok:
            return "", pkg_url
        res_list = (r.json().get("result") or {}).get("resources") or []
        cands = []
        for res in res_list:
            u = str(res.get("url") or "")
            nm = str(res.get("name") or "")
            if not u.startswith("http") or not u.lower().endswith(".zip"):
                continue
            ul = (u + " " + nm).lower()
            if "3dtiles" in ul or "3d tiles" in ul:
                # Prefer newer plateau.reearth.io v3/v4 zips
                prio = 2 if "reearth.io" in u.lower() else 1
                cands.append((prio, u))
        if cands:
            cands.sort(key=lambda x: x[0], reverse=True)
            return cands[0][1], pkg_url
    except Exception:
        pass
    return "", pkg_url


def _extract_glb_from_b3dm(b3dm_path: Path, out_raw_glb: Path) -> tuple[bool, list[float] | None]:
    """Parse OGC 3D Tiles 1.0 B3DM header -> (ok, rtc_center_ecef_or_None) and write embedded GLB."""
    data = b3dm_path.read_bytes()
    if len(data) < 32 or data[:4] != b"b3dm":
        return False, None
    _, _ver, _byte_len, ft_json_len, ft_bin_len, bt_json_len, bt_bin_len = struct.unpack_from("<4s6I", data, 0)
    ft_json_raw = data[28 : 28 + ft_json_len].decode("utf-8", errors="ignore").strip("\x00 \t\r\n")
    rtc_center = None
    if ft_json_raw:
        try:
            ft_obj = json.loads(ft_json_raw)
            rc = ft_obj.get("RTC_CENTER")
            if isinstance(rc, list) and len(rc) == 3:
                rtc_center = [float(rc[0]), float(rc[1]), float(rc[2])]
        except Exception:
            pass
    glb_offset = 28 + ft_json_len + ft_bin_len + bt_json_len + bt_bin_len
    if glb_offset >= len(data) or data[glb_offset : glb_offset + 4] != b"glTF":
        idx = data.find(b"glTF", 28)
        if idx < 0:
            return False, rtc_center
        glb_offset = idx
    glb_bytes = data[glb_offset:]
    if len(glb_bytes) < 128:
        return False, rtc_center
    out_raw_glb.write_bytes(glb_bytes)
    return True, rtc_center


def _ecef_to_local_yup_matrix(ecef_pt: np.ndarray) -> np.ndarray:
    """Build 3x3 rotation matrix mapping ECEF vectors to upright glTF Y-up (+X East, +Y Up, -Z North)."""
    up = ecef_pt / np.linalg.norm(ecef_pt)
    east = np.array([-ecef_pt[1], ecef_pt[0], 0.0], dtype=np.float64)
    enorm = np.linalg.norm(east)
    if enorm < 1e-9:
        east = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        east /= enorm
    north = np.cross(up, east)
    north /= np.linalg.norm(north)
    # Rows are new basis axes [East, Up, South(-North)] in ECEF
    return np.vstack([east, up, -north])


def _decode_b3dm_draco_webp(raw_glb: Path, decoded_glb: Path) -> tuple[bool, list[float] | None]:
    """Use Node glTF-Transform + draco3d + sharp to decode Draco/WebP and extract CESIUM_RTC center."""
    try:
        proc = subprocess.run(
            ["node", str(DECODE_B3DM_SCRIPT), str(raw_glb), str(decoded_glb)],
            cwd=str(LOCAL_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if proc.returncode != 0 or not decoded_glb.exists():
            return False, None
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip().startswith("{")]
        info = json.loads(lines[-1]) if lines else {}
        return True, info.get("rtc_center")
    except Exception:
        return False, None


def _normalize_b3dm_glb(raw_glb: Path, out_glb: Path, rtc_center: list[float] | None) -> tuple[bool, int]:
    """Decode Draco/WebP B3DM GLB, orient buildings upright on Y=0 in meters, preserve LoD2 textures."""
    decoded_glb = raw_glb.with_name(raw_glb.stem + "_dec.glb")
    ok_dec, json_rtc = _decode_b3dm_draco_webp(raw_glb, decoded_glb)
    use_glb = decoded_glb if ok_dec else raw_glb
    if rtc_center is None and json_rtc is not None:
        rtc_center = json_rtc

    loaded = trimesh.load(str(use_glb), force="scene")
    if isinstance(loaded, trimesh.Trimesh):
        scene = trimesh.Scene(loaded)
    elif isinstance(loaded, trimesh.Scene):
        scene = loaded
    else:
        return False, 0

    meshes = [g for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0 and len(g.vertices) > 0]
    total_faces = sum(len(g.faces) for g in meshes)
    if total_faces < 800:
        return False, 0

    # Bake scene graph transforms into geometry vertices so multi-node glTF tiles normalize uniformly
    baked = trimesh.Scene()
    has_tex = False
    all_verts = []
    for node_name in scene.graph.nodes_geometry:
        tf, geom_name = scene.graph[node_name]
        g = scene.geometry.get(geom_name)
        if not isinstance(g, trimesh.Trimesh) or len(g.vertices) == 0 or len(g.faces) == 0:
            continue
        gc = g.copy()
        gc.apply_transform(tf)
        all_verts.append(np.asarray(gc.vertices, dtype=np.float64))
        baked.add_geometry(gc, node_name=node_name, geom_name=f"{node_name}_{geom_name}")

    if not all_verts:
        return False, 0

    pts = np.vstack(all_verts)
    centroid = pts.mean(axis=0)

    # Determine ECEF vs local orientation:
    # In 3D Tiles (Cesium / PLATEAU), glTF embeds Y-up coordinates converted from Z-up ECEF via R_y2z
    # OR stores raw ECEF relative to RTC_CENTER (in glTF Y-up frame: x_ecef=x, y_ecef=-z, z_ecef=y).
    rot_m = None
    if rtc_center is not None and np.linalg.norm(rtc_center) > 1e6:
        # PLATEAU B3DM glTF vertices are in glTF Y-up convention mapped to ECEF via standard Cesium matrix:
        # p_ecef = (x_gltf, -z_gltf, y_gltf) + RTC_CENTER
        ecef_pos = np.array(rtc_center, dtype=np.float64)
        R_ecef_to_yup = _ecef_to_local_yup_matrix(ecef_pos)
        # Convert glTF axis -> ECEF axis -> local upright Y-up
        G_to_E = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
        rot_m = R_ecef_to_yup @ G_to_E
    elif np.linalg.norm(centroid) > 1e6:
        # Direct ECEF vertices without RTC_CENTER
        R_ecef_to_yup = _ecef_to_local_yup_matrix(centroid)
        rot_m = R_ecef_to_yup

    # Apply rotation & ground-center on Y = 0
    transformed_bounds = []
    for g in baked.geometry.values():
        v = np.asarray(g.vertices, dtype=np.float64) - centroid
        if rot_m is not None:
            v = v @ rot_m.T
        g.vertices = v
        transformed_bounds.append(g.bounds)

    tb = np.array(transformed_bounds)
    bmin = tb[:, 0, :].min(axis=0)
    bmax = tb[:, 1, :].max(axis=0)
    span = bmax - bmin
    # Sanity check: reject flat/degenerate or wildly huge > 15km tiles
    if span.max() < 5.0 or span.max() > 20000.0 or span[1] < 1.5:
        return False, 0

    shift = np.array([(bmin[0] + bmax[0]) * 0.5, bmin[1], (bmin[2] + bmax[2]) * 0.5], dtype=np.float64)
    for g in baked.geometry.values():
        g.vertices = np.asarray(g.vertices, dtype=np.float64) - shift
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
                    baseColorFactor=[206, 214, 224, 255],
                    metallicFactor=0.06,
                    roughnessFactor=0.74,
                )
            )

    baked.export(str(out_glb))
    return has_tex, total_faces


def collect_plateau_3dtiles_cities(tiles_per_city: int = 12, max_zip_mb: int = 1900, max_cities: int = 10) -> dict[str, Any]:
    init_db()
    total_dl = 0
    cities_done = 0

    for slug, city_en, city_ko, ckan_id in PLATEAU_3DTILES_CITIES[:max_cities]:
        zip_url, pkg_url = _resolve_3dtiles_zip(ckan_id)
        if not zip_url:
            print(f"[PLATEAU 3DTiles] SKIP (no 3dtiles zip): {city_en} ({ckan_id})", flush=True)
            continue
        try:
            hd = SESSION.head(zip_url, timeout=20, allow_redirects=True)
            clen = int(hd.headers.get("Content-Length") or 0)
            mb = clen / (1024 * 1024)
            print(f"[PLATEAU 3DTiles] {city_en} ({city_ko}): {mb:.1f} MB -> {zip_url[:80]}", flush=True)
            if mb > max_zip_mb:
                print(f"[PLATEAU 3DTiles] SKIP TOO BIG ({mb:.1f} MB > {max_zip_mb} MB): {city_en}", flush=True)
                continue

            with tempfile.TemporaryDirectory(prefix=f"plt3d_{slug}_") as td:
                td_p = Path(td)
                zp = download_file(zip_url, td_p / f"{slug}_3dtiles.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                all_files = [Path(p) for p in ex["files"]]
                # Unpack nested bldg lod2 zips if present
                for iz in [f for f in all_files if f.suffix.lower() == ".zip" and "bldg" in f.name.lower() and "no_texture" not in f.name.lower()]:
                    try:
                        iex = safe_extract_zip(iz, td_p / f"in_{iz.stem[:20]}")
                        all_files.extend(Path(p) for p in iex["files"])
                    except Exception:
                        pass

                # Find building b3dm tiles (prefer lod2 textured building tiles over lod1 or flood/tran)
                b3dms = [
                    f for f in all_files
                    if f.suffix.lower() == ".b3dm"
                    and ("bldg" in str(f).lower() or "lod2" in str(f).lower() or "lod1" in str(f).lower())
                    and "no_texture" not in str(f).lower()
                    and "fld" not in str(f).lower()
                    and "tnm" not in str(f).lower()
                    and 180_000 <= f.stat().st_size <= 22_000_000
                ]
                b3dms.sort(
                    key=lambda f: ("lod2" in str(f).lower(), f.stat().st_size),
                    reverse=True,
                )
                print(f"[PLATEAU 3DTiles] {city_en}: found {len(b3dms)} candidate building B3DM tiles", flush=True)

                city_ok = 0
                seen_keys: set[str] = set()
                for b3 in b3dms:
                    if city_ok >= tiles_per_city:
                        break
                    key = "".join(ch for ch in b3.stem if ch.isalnum() or ch == "_").lower()[:22]
                    if key in seen_keys:
                        continue
                    aid = f"jp_plateau_{slug}_{key}"[:52]
                    with get_conn() as conn:
                        cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                        if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                            seen_keys.add(key)
                            city_ok += 1
                            continue

                    lod_tier = "LoD2" if "lod2" in str(b3).lower() else "LoD1"
                    raw_glb = td_p / f"{aid}_raw.glb"
                    norm_glb = td_p / f"{aid}.glb"
                    ok_ex, rtc = _extract_glb_from_b3dm(b3, raw_glb)
                    if not ok_ex:
                        continue
                    has_tex, faces = _normalize_b3dm_glb(raw_glb, norm_glb, rtc)
                    if faces < 800 or not norm_glb.exists():
                        continue

                    rec = register_indexed_asset(
                        asset_id=aid,
                        name=f"{city_en} PLATEAU 3D City Tile — {b3.stem} ({lod_tier})",
                        name_ko=f"일본 국토교통성 PLATEAU 3D 도시 타일 — {city_ko} {b3.stem} ({lod_tier})",
                        description=f"Official Japan MLIT Project PLATEAU 3D Tiles (B3DM) real-world city block ({city_en}, {lod_tier}, tile {b3.stem}, CC BY 4.0).",
                        description_ko=f"일본 국토교통성 Project PLATEAU 공식 3D Tiles(B3DM) 실측 도시 모델 ({city_ko}, {lod_tier}, {b3.stem}, CC BY 4.0).",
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
                        fmt="B3DM/GLB",
                        has_texture=has_tex,
                        has_pbr=True,
                        real_world_scale=True,
                        quality_score=94.0 if (lod_tier == "LoD2" and has_tex) else 89.0,
                        game_ready_score=89.0,
                        tags=["japan", slug, "plateau", "mlit", "3d-tiles", "b3dm", "city", "digital-twin", "lod2", "cc-by", "일본", city_ko, "도시", "건축"],
                    )
                    # Archive clean extracted GLB as source (not the 1.7GB whole-city ZIP!)
                    res = finalize_downloaded_asset(rec, norm_glb, "japan_plateau", archive_source_path=norm_glb)
                    if res.get("status") == "verified":
                        seen_keys.add(key)
                        city_ok += 1
                        total_dl += 1
                        with get_conn() as conn:
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO city_tiles
                                (tile_id, asset_id, city, country, provider, lod, format, tile_url, nas_path, file_size, license, verified_at)
                                VALUES (?, ?, ?, 'JP', 'Japan MLIT PLATEAU', ?, 'B3DM/GLB', ?, ?, ?, 'CC BY 4.0', ?)
                                """,
                                (aid, aid, city_en, lod_tier, zip_url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                            )
                        print(f"[PLATEAU 3DTiles CC-BY] OK {city_en} ({city_ok}/{tiles_per_city}) {aid}: tex={has_tex} tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)

                cities_done += 1
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[PLATEAU 3DTiles] HALTED BY NAS GUARD: {exc}", flush=True)
                break
            print(f"[PLATEAU 3DTiles] ERR {city_en}: {str(exc)[:110]}", flush=True)
        except Exception as exc:
            print(f"[PLATEAU 3DTiles] ERR {city_en}: {str(exc)[:110]}", flush=True)

    return {"cities_processed": cities_done, "new_tiles_downloaded": total_dl}


if __name__ == "__main__":
    print(json.dumps(collect_plateau_3dtiles_cities(tiles_per_city=8, max_cities=6), ensure_ascii=False, indent=2))
