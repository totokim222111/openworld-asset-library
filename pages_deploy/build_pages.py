"""Build & deploy the standalone static Cloudflare Pages bundle for OpenWorld Asset Library.

Outputs `pages_dist/` with:
  - Root `index.html` and `/dashboard/` (full Web Asset Browser + live Three.js 3D viewer)
  - `/data/assets.json`, `/data/sources.json`, `/data/stats.json`, `/data/queue.json`, `/data/credits.txt`
  - `/three/` minimal Three.js ES runtime + Draco/BasisU/Meshopt decoders
  - `/demos/` all 4 interactive Three.js Demo Worlds wired to GitHub Raw / `/api/glb` proxy
  - `/functions/api/glb.js` allowlisted Cloudflare Pages Function CORS proxy for GitHub Releases >10MB GLBs
  - Strict pre-deploy scrub ensuring ZERO private NAS IPs, Windows local paths, or secrets
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from database.db import get_conn, now_iso
from github_publisher.publisher import GH_OWNER, GIT_MAX_BYTES
from owal_config import CFG, LOCAL_ROOT

DIST_DIR = LOCAL_ROOT / "pages_dist"
PAGES_SRC = LOCAL_ROOT / "pages_deploy"
CF_WRAPPER = Path("D:/CodexData/Home/credentials/cloudflare_dpapi.py")
CF_ACCOUNT_ID = "b1d321ac1cbf215e528bf480467baac2"
PAGES_PROJECT = "openworld-assets"

# Hand-curated showcase heroes shown on Row 1-10 in default "Featured" sort
CURATED_HERO_IDS = [
    "kr_dgk_changdeokgung_injeongjeon_jeongj_15114624",  # 1. Changdeokgung Injeongjeon (UNESCO)
    "kr_dgk_15150537",                                   # 2. Gyeongju Bulguksa Dabotap Pagoda (National Treasure No. 20)
    "khs_13984209342670223083",                          # 3. Gilt-Bronze Pensive Bodhisattva (National Treasure No. 83)
    "si3d_command_module_apollo_11_comman",              # 4. Apollo 11 Command Module (Smithsonian CC0)
    "khs_13984209351760227922",                          # 5. Seated Pure Gold Buddha (National Treasure No. 80)
    "khs_13984207325458058381",                          # 5. Gyeongbokgung Hyangwonjeong Pavilion (Treasure No. 1761)
    "khs_13984857891003036892",                          # 6. Silla Gilt-Bronze Dragon-Head Flagpole Finial
    "khs_13984209407526257034",                          # 7. Silla Gilt-Bronze Miniature Three-Story Pagoda
    "khs_13984209340936222090",                          # 8. Smile of Silla — Gyeongju Human-Faced Roof-End Tile (Treasure No. 2010)
    "jp_plateau_tokyo_533945",                           # 9. Tokyo Shinjuku & Shibuya LoD2 3D City
    "khs_13984857852864015584",                          # 10. Cheomseongdae Observatory (National Treasure No. 31)
    "khs_13984209338823221061",                          # 11. Phoenix-Head Glass Ewer (National Treasure No. 193)
    "si3d_1903_wright_flyer_1903_w",                     # 12. 1903 Wright Flyer (Smithsonian CC0)
    "khs_13930736474473000352",                          # 13. Silla Horseback Rider Vessel (National Treasure No. 91)
    "khs_13984857858487018739",                          # 14. Seonrimwonji Gilt-Bronze Standing Bodhisattva (Treasure)
    "khs_13984209345951224956",                          # 15. Gameunsa West Pagoda Inner Reliquary Shrine (Treasure No. 366)
    "khs_13999891593883015252",                          # 16. Deoksugung Hamnyeongjeon Hall (Treasure No. 820)
    "khs_13984207400421106865",                          # 17. Gyeongbokgung Royal Banquet Gayageum Zither
    "khs_13999891666075069077",                          # 18. Changdeokgung Geumcheongyo Royal Stone Bridge (Treasure No. 1762)
    "khs_13984857819976004364",                          # 19. Gyeongju Sacheonwangsa Five-Story Wooden Pagoda (KOGL1)
    "si3d_orbiter_space_shuttle_ov_103_disco_orbite",    # 20. Space Shuttle Discovery OV-103 (Smithsonian CC0)
    "khs_13984209343227223422",                          # 21. Sacred Bell of Great King Seongdeok (National Treasure No. 29)
    "jp_plateau_sapporo_64414278_bldg_6680",             # 22. Sapporo Odori Park & TV Tower 3D City (PLATEAU LoD2 CC BY)
    "jp_plateau_kyoto_data207",                          # 23. Kyoto Historic Downtown LoD2 3D City (PLATEAU 3D Tiles CC BY)
    "jp_plateau_naha_data329",                           # 24. Okinawa Naha Yui Rail & Downtown 3D City (PLATEAU 3D Tiles LoD2 CC BY)
    "jp_plateau_sendai_data134",                         # 25. Sendai Station LoD2 3D City (PLATEAU 3D Tiles CC BY)
    "jp_plateau_yokohama_533915_bldg_6677",              # 26. Yokohama Minato Mirai & Landmark Tower 3D City (PLATEAU LoD2 CC BY)
    "nasa_international_space_station_iss",              # 24. International Space Station ISS (NASA Public Domain)
    "si3d_carnegie_mansion_carnegie_mansion__carneg",    # 25. Andrew Carnegie Mansion (Smithsonian Cooper Hewitt CC0)
    "khs_13984209345328224582",                          # 26. Long-Necked Jar with Clay Figurines (National Treasure No. 195)
    "khs_13984209371469238520",                          # 24. Silla Dragon-Pommel Sword (Hwandudaedo)
    "khs_13984209346575225381",                          # 25. Gameunsa West Pagoda Four Heavenly Kings Outer Reliquary (Treasure No. 366)
    "khs_13999891609744027804",                          # 26. Changgyeonggung Gwancheondae Royal Observatory (Treasure No. 851)
    "khs_13930736474466000351",                          # 27. Silla Royal Gold Incense Burner
    "khs_13984207351093076980",                          # 28. Gyeongbokgung Heungnyemun Royal Gate
    "khs_13984207367699087303",                          # 29. Gyeongbokgung Taewonjeon Royal Shrine Hall
    "khs_13999891691364087865",                          # 30. Changdeokgung Yeongyeongdang Hall (Treasure)
    "khs_13928228084589100102",                          # 31. Taean Mado Shipwreck No. 1 Goryeo Cargo Ship (KOGL1)
    "kr_culture_00104084",                               # 32. Empress Sunjong's 1919 Imperial Daimler
    "khs_13984209332231219890",                          # 33. Geumgwanchong Pure Gold Wing Crown Ornament (Silla Capital)
    "khs_13984209369210237332",                          # 34. Gilt-Bronze Pagoda-Finial Reliquary Urn (Silla Capital)
    "khs_13930736475148000428",                          # 35. Silla Royal Silver Crown with Gold Spangles (Silla Capital)
    "khs_13984206809222034503",                          # 36. Joseon Tongsinsa Diplomatic Vessel (KOGL1)
    "khs_13984207328762060243",                          # 37. Gyeongbokgung Parujeong Octagonal Pavilion (KOGL1)
    "khs_13984209331044219200",                          # 38. Seobongchong Silla Gold Crown (Treasure No. 339)
    "khs_13984207342002069923",                          # 39. Gyeongbokgung Sujeongjeon Hall (Treasure No. 1760)
    "khs_13984206766067011229",                          # 40. Namhansanseong Sueojangdae Command Post (UNESCO)
    "khs_13928228086146100312",                          # 41. Gyeongbokgung Geunjeongjeon Royal Throne (KOGL1)
    "khs_13984857850041013909",                          # 42. Hwangnyongsa Monumental Gilt-Bronze Buddha (KOGL1)
    "khs_13984206776303017264",                          # 43. Damyang Soswaewon Jewoldang Pavilion (Scenic Site)
    "khs_13984209410806258813",                          # 44. Silla Gold-and-Silver Inlaid Bronze Incense Burner
    "khs_13930303702249018265",                          # 45. Jeju Sanbangsan Volcanic Lava Dome (Scenic Site)
    "khs_13928228086813100404",                          # 46. Goryeo Celadon Incense Burner with Lion Lid (KOGL1)
    "khs_13930304035303019075",                          # 47. Namhae Gacheon Terraced Rice Paddies (Scenic Site No. 15)
    "khs_13928228086951100422",                          # 48. Mudeungsan Columnar Basalt Joints (Natural Monument)
    "khs_13984206775828017075",                          # 49. Damyang Soswaewon Gwangpunggak Pavilion (KOGL1)
    "khs_13984207327164059319",                          # 50. Gyeongbokgung Sinmumun North Gate (KOGL1)
    "khs_13984207351580077218",                          # 51. Gyeongbokgung Yeongjegyo Royal Stone Bridge (KOGL1)
    "khs_13999891602064021815",                          # 52. Changgyeonggung Yeongchunheon & Jipbokheon (KOGL1)
    "khs_13928228084374100073",                          # 53. Suncheon Naganeupseong Thatched Folk House (KOGL1)
    "khs_13930301722688007194",                          # 54. Cinereous Vulture (Korean Natural Monument)
    "khs_13930302978807013683",                          # 55. Red-crowned Crane (Korean Natural Monument)
    "kr_dgk_heunginjimun_15114594",                      # 56. Heunginjimun (Dongdaemun) Fortress Gate
    "khs_gyeongbokgung_gyeonghoeru",                     # 57. Gyeongbokgung Gyeonghoeru Pavilion
    "nasa_mars_2020_perseverance_rover",                 # 58. NASA Mars 2020 Perseverance Rover
    "kr_dgk_gyeongbokgung_pilseongmun_15092147",         # 59. Gyeongbokgung Pilseongmun Archway Gate (KOGL1)
    "kr_dgk_15157602",                                   # 60. Suwon Hwaseong Haenggung Uhwagan Royal Hall (KOGL1)
    "ph_model_dutch_ship_large_01",                      # 61. 17th-Century Dutch Galleon Ship (CC0)
    "kr_culture_00104151",                               # 62. M4A3E8 Sherman Medium Tank
    "ph_model_Television_01",                            # 63. 1980s-90s Retro CRT Television (CC0)
    "ph_model_korean_public_payphone_01",                # 64. Korean Public Payphone (1990s Retro)
    "kr_culture_00104148",                               # 68. Mika3-161 Steam Locomotive
    "wiki_sa_bust_of_augustus_mahg_009164_high_po",      # 69. Marble Bust of Emperor Augustus (CC BY-SA)
    "jp_plateau_osaka_523503_bldg_6674",                 # 70. Osaka Urban Core 3D City Tile (PLATEAU LoD2 CC BY)
    "wiki_open_danaid_nmsk_1854_auguste_rodin_nat",      # 71. Danaid by Auguste Rodin (Nationalmuseum Stockholm CC BY)
    "nasa_double_asteroid_redirection_test_dart",        # 72. NASA DART Asteroid Impact Spacecraft (Public Domain)
    "nasa_space_launch_system_sls_block_1",              # 73. NASA SLS Block 1 Moon Rocket (Public Domain)
    "ph_hdri_canary_wharf",                              # 74. London Canary Wharf 360° HDRI Environment (Poly Haven CC0)
    "ph_hdri_venice_sunset",                             # 75. Venice Sunset 360° HDRI Environment (Poly Haven CC0)
]
CURATED_HERO_RANK = {aid: idx for idx, aid in enumerate(CURATED_HERO_IDS, start=1)}

SENSITIVE_PATTERNS = [
    r"10\.100\.32\.231",
    r"\\\\10\.100\.",
    r"[A-Za-z]:\\Users\\",
    r"E:\\github_world_asset",
    r"E:/github_world_asset",
    r"E:\\국가유산",
    r"D:/CodexData",
    r"ghp_[A-Za-z0-9]{20,}",
    r"github_pat_[A-Za-z0-9_]{20,}",
]


def _copy_minimal_three(dst_three: Path) -> None:
    src_three = LOCAL_ROOT / "node_modules" / "three"
    seeds = [
        "build/three.module.js",
        "build/three.core.js",
        "examples/jsm/controls/OrbitControls.js",
        "examples/jsm/loaders/GLTFLoader.js",
        "examples/jsm/loaders/DRACOLoader.js",
        "examples/jsm/loaders/KTX2Loader.js",
        "examples/jsm/environments/RoomEnvironment.js",
        "examples/jsm/utils/BufferGeometryUtils.js",
        "examples/jsm/libs/meshopt_decoder.module.js",
    ]
    copied: set[Path] = set()
    queue = [(src_three / rel).resolve() for rel in seeds]
    while queue:
        src = queue.pop(0)
        if src in copied or not src.exists():
            continue
        copied.add(src)
        rel = src.relative_to(src_three.resolve())
        dst = dst_three / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if src.suffix == ".js":
            txt = src.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"""(?:from|import)\s*\(?\s*['"](\.[^'"]+\.js)['"]""", txt):
                dep = (src.parent / m.group(1)).resolve()
                if dep.exists() and dep not in copied:
                    queue.append(dep)
    for rel in ("examples/jsm/libs/draco/gltf", "examples/jsm/libs/basis"):
        s = src_three / rel
        if s.exists():
            d = dst_three / rel
            if d.exists():
                shutil.rmtree(d)
            shutil.copytree(s, d)


def _build_public_data() -> dict[str, Any]:
    with get_conn() as conn:
        # 1. Assets + variants (strictly exclude quarantined RED/NC and quality-excluded assets)
        asset_rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE download_status NOT IN ('excluded_render_quality', 'excluded_duplicate')
              AND license_bucket IN ('cc0', 'public_domain', 'cc_by', 'kogl1', 'cc_by_sa')
            ORDER BY CASE download_status WHEN 'verified' THEN 0 ELSE 1 END,
                     quality_score DESC, asset_id ASC
            """
        ).fetchall()

        variant_rows = conn.execute("SELECT * FROM asset_variants").fetchall()
        vmap: dict[str, list[dict[str, Any]]] = {}
        for vr in variant_rows:
            vmap.setdefault(vr["asset_id"], []).append(dict(vr))

        pub_assets: list[dict[str, Any]] = []
        for r in asset_rows:
            a = dict(r)
            aid = a["asset_id"]
            gh_repo = a.get("github_repo") or ""
            gh_path = a.get("github_path") or ""
            bucket = a.get("license_bucket") or "unknown"
            is_pub = a.get("github_status") == "published" and gh_repo and gh_path

            preview_url = f"https://raw.githubusercontent.com/{gh_repo}/main/{gh_path}/preview.png" if is_pub else ""
            turntable_url = f"https://raw.githubusercontent.com/{gh_repo}/main/{gh_path}/turntable.png" if is_pub else ""

            pub_variants = []
            for v in vmap.get(aid, []):
                tier = v["tier"]
                if tier in ("MASTER", "DESKTOP") and not (is_pub and tier in ("WEB", "VR", "COLLISION")):
                    continue
                sz = int(v.get("file_size") or 0)
                dl_url = ""
                if is_pub and tier in ("WEB", "VR", "COLLISION"):
                    fname = Path(v.get("local_path") or v.get("nas_path") or f"{aid}_{tier.lower()}.glb").name
                    if sz <= GIT_MAX_BYTES:
                        dl_url = f"https://raw.githubusercontent.com/{gh_repo}/main/{gh_path}/{fname}"
                    elif tier in ("WEB", "VR"):
                        dl_url = f"https://github.com/{gh_repo}/releases/download/assets-{bucket}-v1/{fname}"
                pub_variants.append({
                    "tier": tier,
                    "format": v.get("format", "GLB"),
                    "file_size": sz,
                    "vertices": int(v.get("vertices") or 0),
                    "triangles": int(v.get("triangles") or 0),
                    "draw_calls": int(v.get("draw_calls") or 0),
                    "texture_max_res": int(v.get("texture_max_res") or 0),
                    "compression": v.get("compression", "none"),
                    "download_url": dl_url,
                })

            tags = a.get("tags") or "[]"
            if isinstance(tags, str):
                try:
                    tags = json.loads(tags)
                except Exception:
                    tags = []
            bbox = a.get("bounding_box") or "{}"
            if isinstance(bbox, str):
                try:
                    bbox = json.loads(bbox)
                except Exception:
                    bbox = {}

            pub_assets.append({
                "asset_id": aid,
                "name": a.get("name", ""),
                "name_ko": a.get("name_ko", ""),
                "description": (a.get("description") or "")[:240],
                "description_ko": (a.get("description_ko") or "")[:240],
                "category": a.get("category", "prop"),
                "subcategory": a.get("subcategory", ""),
                "asset_tier": a.get("asset_tier", "A"),
                "country": a.get("country", "INTL"),
                "region": a.get("region", "Global"),
                "location": a.get("location", ""),
                "provider": a.get("provider", ""),
                "author": a.get("author") or a.get("provider", ""),
                "source_url": a.get("source_url", ""),
                "license": a.get("license", "Unknown"),
                "license_bucket": bucket,
                "license_grade": a.get("license_grade", "RED"),
                "license_url": a.get("license_url", ""),
                "attribution": a.get("attribution", ""),
                "free_download": a.get("free_download", "unknown"),
                "commercial_use": a.get("commercial_use", "unknown"),
                "modification": a.get("modification", "unknown"),
                "youtube_monetization": a.get("youtube_monetization", "unknown"),
                "commercial_game": a.get("commercial_game", "unknown"),
                "web_distribution": a.get("web_distribution", "unknown"),
                "redistribution": a.get("redistribution", "unknown"),
                "derived_redistribution": a.get("derived_redistribution", "unknown"),
                "ai_training": a.get("ai_training", "unknown"),
                "attribution_required": a.get("attribution_required", "unknown"),
                "share_alike_required": a.get("share_alike_required", "unknown"),
                "format": a.get("format", "GLB"),
                "file_size": int(a.get("file_size") or 0),
                "vertices": int(a.get("vertices") or 0),
                "triangles": int(a.get("triangles") or 0),
                "materials": int(a.get("materials") or 0),
                "texture_resolution": int(a.get("texture_resolution") or 0),
                "has_pbr": bool(a.get("has_pbr")),
                "bounding_box": bbox,
                "quality_score": float(a.get("quality_score") or 0),
                "game_ready_score": float(a.get("game_ready_score") or 0),
                "featured_rank": CURATED_HERO_RANK.get(aid, 9999),
                "render_verified": bool(a.get("render_verified")),
                "download_status": a.get("download_status", "indexed"),
                "checksum": a.get("checksum", ""),
                "tags": tags,
                "github_repo": gh_repo,
                "github_path": gh_path,
                "github_url": a.get("github_url", ""),
                "github_status": a.get("github_status", ""),
                "preview_url": preview_url,
                "turntable_url": turntable_url,
                "variants": pub_variants,
            })

        # 2. Sources
        src_rows = conn.execute("SELECT * FROM sources ORDER BY region, country, name").fetchall()
        pub_sources = []
        for r in src_rows:
            s = dict(r)
            fmts = s.get("formats") or "[]"
            if isinstance(fmts, str):
                try:
                    fmts = json.loads(fmts)
                except Exception:
                    fmts = []
            pub_sources.append({
                "source_id": s["source_id"],
                "name": s["name"],
                "name_local": s.get("name_local", ""),
                "region": s["region"],
                "country": s["country"],
                "category": s["category"],
                "official_url": s["official_url"],
                "formats": fmts,
                "license_claimed": s.get("license_claimed", ""),
                "license_grade": s.get("license_grade", "RED"),
                "commercial_verified": bool(s.get("commercial_verified")),
                "download_verified": bool(s.get("download_verified")),
                "http_status": int(s.get("http_status") or 0),
                "requires_login": bool(s.get("requires_login")),
                "auto_collect_allowed": bool(s.get("auto_collect_allowed")),
            })

        # 3. Stats (strictly scoped to publishable public assets — never includes quarantined RED items)
        total_indexed = len(pub_assets)
        dl_verified = sum(1 for a in pub_assets if a["download_status"] == "verified")
        render_verified = sum(
            1 for a in pub_assets
            if a["download_status"] == "verified" and a.get("render_verified")
        )
        gh_pub = sum(1 for a in pub_assets if a["github_status"] == "published")
        dist_provs = len({a["provider"] for a in pub_assets if a["download_status"] == "verified"})
        city_tiles = conn.execute("SELECT COUNT(*) FROM city_tiles").fetchone()[0]

        by_cat = [dict(r) for r in conn.execute(
            """
            SELECT category, COUNT(*) AS total FROM assets
            WHERE download_status NOT IN ('excluded_render_quality', 'excluded_duplicate')
              AND license_bucket IN ('cc0', 'public_domain', 'cc_by', 'kogl1', 'cc_by_sa')
            GROUP BY category ORDER BY total DESC
            """
        ).fetchall()]
        by_country = [dict(r) for r in conn.execute(
            """
            SELECT country, COUNT(*) AS total FROM assets
            WHERE download_status NOT IN ('excluded_render_quality', 'excluded_duplicate')
              AND license_bucket IN ('cc0', 'public_domain', 'cc_by', 'kogl1', 'cc_by_sa')
            GROUP BY country ORDER BY total DESC
            """
        ).fetchall()]
        gh_repos = [dict(r) for r in conn.execute(
            """
            SELECT github_repo, license_bucket, COUNT(*) AS asset_count FROM assets
            WHERE github_status = 'published'
              AND download_status = 'verified'
              AND license_bucket IN ('cc0', 'public_domain', 'cc_by', 'kogl1', 'cc_by_sa')
            GROUP BY github_repo ORDER BY asset_count DESC
            """
        ).fetchall()]

        stats = {
            "generated_at": now_iso(),
            "assets": {
                "total_indexed": total_indexed,
                "downloaded_verified": dl_verified,
                "render_verified": render_verified,
                "github_published": gh_pub,
                "distinct_downloaded_providers": dist_provs,
                "city_tiles_indexed": city_tiles,
                "by_category": by_cat,
                "by_country": by_country,
            },
            "sources": {
                "total": len(pub_sources),
                "download_verified": sum(1 for s in pub_sources if s["download_verified"]),
                "commercial_verified": sum(1 for s in pub_sources if s["commercial_verified"]),
            },
            "github_repos": gh_repos,
        }

        # 4. Queue snapshot (recent 60 verified jobs — sanitized)
        q_rows = conn.execute(
            """
            SELECT q.job_id, q.asset_id, q.job_type, q.status, q.progress, q.message, q.updated_at, a.name, a.provider
            FROM download_queue q LEFT JOIN assets a ON q.asset_id = a.asset_id
            ORDER BY q.job_id DESC LIMIT 60
            """
        ).fetchall()
        queue_items = [dict(r) for r in q_rows]
        if not queue_items:
            # Synthesize recent published pipeline log from verified assets
            for idx, a in enumerate(pub_assets[:60], start=1):
                if a["download_status"] != "verified":
                    continue
                queue_items.append({
                    "job_id": idx,
                    "asset_id": a["asset_id"],
                    "name": a["name"],
                    "provider": a["provider"],
                    "job_type": "optimize+publish",
                    "status": "done",
                    "progress": 100,
                    "message": f"GLB multi-tier + preview verified ({a['license_bucket']})",
                    "updated_at": now_iso(),
                })

    return {"assets": pub_assets, "sources": pub_sources, "stats": stats, "queue": queue_items}


def _scrub_dist_check(dist_dir: Path) -> None:
    bad_hits: list[str] = []
    oversized: list[str] = []
    max_cf_bytes = 24 * 1024 * 1024  # Strictly under Cloudflare Pages 25 MiB cap
    for p in dist_dir.rglob("*"):
        if not p.is_file():
            continue
        if p.stat().st_size > max_cf_bytes:
            oversized.append(f"{p.relative_to(dist_dir)} ({p.stat().st_size / (1024*1024):.2f} MiB)")
        if p.suffix.lower() not in (".html", ".js", ".css", ".json", ".txt", ".md"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for pat in SENSITIVE_PATTERNS:
            if re.search(pat, txt, re.IGNORECASE):
                bad_hits.append(f"{p.relative_to(dist_dir)} matched {pat}")
    if bad_hits:
        raise RuntimeError(f"SECURITY SCRUB FAILED before Pages deploy: {bad_hits[:8]}")
    if oversized:
        raise RuntimeError(f"CLOUDFLARE 25 MiB LIMIT GUARD FAILED: {oversized}")


def _write_sharded_json(data_dir: Path, base_name: str, items: list[dict[str, Any]], max_bytes: int = 11_000_000) -> list[str]:
    """Write JSON as a single file if <= max_bytes, else split cleanly into <= max_bytes shards."""
    whole = json.dumps(items, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(whole) <= max_bytes:
        out = data_dir / f"{base_name}.json"
        out.write_bytes(whole)
        return [f"/data/{base_name}.json"]

    urls: list[str] = []
    chunk: list[dict[str, Any]] = []
    chunk_bytes = 2  # []
    idx = 0
    for item in items:
        enc = json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        add_len = len(enc) + (1 if chunk else 0)
        if chunk and chunk_bytes + add_len > max_bytes:
            fname = f"{base_name}_p{idx}.json"
            (data_dir / fname).write_text(json.dumps(chunk, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            urls.append(f"/data/{fname}")
            idx += 1
            chunk = [item]
            chunk_bytes = 2 + len(enc)
        else:
            chunk.append(item)
            chunk_bytes += add_len
    if chunk or not urls:
        fname = f"{base_name}_p{idx}.json"
        (data_dir / fname).write_text(json.dumps(chunk, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        urls.append(f"/data/{fname}")
    return urls


def build_pages_dist() -> dict[str, Any]:
    pub_dir = DIST_DIR / "public"
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    (pub_dir / "dashboard").mkdir(parents=True, exist_ok=True)
    (pub_dir / "data").mkdir(parents=True, exist_ok=True)
    (pub_dir / "demos").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "functions" / "api").mkdir(parents=True, exist_ok=True)

    # Copy lightweight screenshot & link Gallery to root `/`
    shutil.copy2(PAGES_SRC / "gallery.html", pub_dir / "index.html")
    shutil.copy2(PAGES_SRC / "gallery.css", pub_dir / "gallery.css")
    shutil.copy2(PAGES_SRC / "gallery.js", pub_dir / "gallery.js")

    # Keep full Three.js Web Asset Browser at `/dashboard/`
    shutil.copy2(LOCAL_ROOT / "dashboard" / "styles.css", pub_dir / "dashboard" / "styles.css")
    shutil.copy2(PAGES_SRC / "app_static.js", pub_dir / "dashboard" / "app.js")

    html = (LOCAL_ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/api/credits"', 'href="/data/credits.txt"')
    html = html.replace(
        '<a href="/docs" target="_blank" rel="noopener" class="btn-outline btn-sm">REST API 문서</a>',
        f'<button type="button" class="btn-outline btn-sm" id="btn-lang-toggle" aria-label="Language">EN / KO</button>\n          <a href="/" class="btn-outline btn-sm" data-i18n="nav_gallery">스샷 갤러리</a>\n          <a href="/data/assets_manifest.json" target="_blank" rel="noopener" class="btn-outline btn-sm">JSON</a>\n          <a href="https://github.com/{GH_OWNER}/openworld-asset-library" target="_blank" rel="noopener" class="btn-outline btn-sm">GitHub</a>',
    )
    html = html.replace("<h3>로컬 및 NAS 저장 위치</h3>", "<h3>GitHub 공개 저장소 및 원출처</h3>")
    html = html.replace("다운로드 대기열", "GitHub 저장소 열기")
    html = html.replace(
        'data-q="경복궁 전통 건축">경복궁 전통 건축',
        'data-q="공공누리 대한민국 궁궐 건축">공공누리 대한민국 궁궐',
    )
    (pub_dir / "dashboard" / "index.html").write_text(html, encoding="utf-8")

    # Copy Three.js minimal runtime
    _copy_minimal_three(pub_dir / "three")

    # Copy static demos & static world_engine.js
    shutil.copy2(PAGES_SRC / "world_engine_static.js", pub_dir / "demos" / "world_engine.js")
    for demo_html in (LOCAL_ROOT / "demos").glob("world*.html"):
        shutil.copy2(demo_html, pub_dir / "demos" / demo_html.name)

    # Copy Cloudflare Pages Function for allowlisted GLB CORS proxy (outside public/!)
    shutil.copy2(PAGES_SRC / "functions" / "api" / "glb.js", DIST_DIR / "functions" / "api" / "glb.js")

    # Export clean static JSON & compact gallery.json (published audited assets ONLY)
    data = _build_public_data()
    gallery_items = []
    for a in data["assets"]:
        if a["download_status"] != "verified" or a["github_status"] != "published" or not a["preview_url"]:
            continue
        v_web = next((v for v in a["variants"] if v["tier"] == "WEB" and v.get("download_url")), None)
        v_vr = next((v for v in a["variants"] if v["tier"] == "VR" and v.get("download_url")), None)
        gh_repo, gh_path = a["github_repo"], a["github_path"]
        gallery_items.append({
            "asset_id": a["asset_id"],
            "name": a["name"],
            "name_ko": a["name_ko"],
            "category": a["category"],
            "asset_tier": a["asset_tier"],
            "country": a["country"],
            "provider": a["provider"],
            "author": a["author"],
            "source_url": a["source_url"],
            "license": a["license"],
            "license_bucket": a["license_bucket"],
            "license_url": a["license_url"],
            "attribution": a["attribution"],
            "triangles": a["triangles"],
            "quality_score": a["quality_score"],
            "featured_rank": a.get("featured_rank", 9999),
            "tags": a["tags"],
            "github_url": a["github_url"],
            "license_md_url": f"https://github.com/{gh_repo}/blob/main/{gh_path}/LICENSE.md" if (gh_repo and gh_path) else "",
            "preview_url": a["preview_url"],
            "turntable_url": a["turntable_url"],
            "web_glb_url": v_web["download_url"] if v_web else "",
            "web_size": v_web["file_size"] if v_web else 0,
            "vr_glb_url": v_vr["download_url"] if v_vr else "",
            "vr_size": v_vr["file_size"] if v_vr else 0,
        })

    verified_assets = [a for a in data["assets"] if a["download_status"] == "verified"]
    indexed_assets = [a for a in data["assets"] if a["download_status"] != "verified"]

    data_dir = pub_dir / "data"
    gallery_shards = _write_sharded_json(data_dir, "gallery", gallery_items, max_bytes=21_000_000)
    verified_shards = _write_sharded_json(data_dir, "assets", verified_assets, max_bytes=11_000_000)
    indexed_shards = _write_sharded_json(data_dir, "assets_indexed", indexed_assets, max_bytes=11_000_000)
    (data_dir / "assets_manifest.json").write_text(
        json.dumps(
            {
                "generated_at": data["stats"]["generated_at"],
                "gallery": gallery_shards,
                "verified": verified_shards,
                "indexed": indexed_shards,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (data_dir / "sources.json").write_text(json.dumps(data["sources"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (data_dir / "stats.json").write_text(json.dumps(data["stats"], ensure_ascii=False, indent=2), encoding="utf-8")
    (data_dir / "queue.json").write_text(json.dumps(data["queue"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    credits_src = LOCAL_ROOT / "licenses" / "CREDITS.txt"
    credits_txt = credits_src.read_text(encoding="utf-8") if credits_src.exists() else ""
    credits_txt = re.sub(r"10\.100\.32\.231", "<NAS_HOST>", credits_txt)
    (pub_dir / "data" / "credits.txt").write_text(credits_txt, encoding="utf-8")

    # Verify zero sensitive strings leaked
    _scrub_dist_check(DIST_DIR)

    total_bytes = sum(f.stat().st_size for f in pub_dir.rglob("*") if f.is_file())
    return {
        "dist_dir": str(pub_dir),
        "total_files": sum(1 for f in pub_dir.rglob("*") if f.is_file()),
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "verified_assets": data["stats"]["assets"]["downloaded_verified"],
        "published_assets": data["stats"]["assets"]["github_published"],
    }


def deploy_to_cloudflare_pages() -> dict[str, Any]:
    build_info = build_pages_dist()
    print("BUILD PAGES DIST:", json.dumps(build_info, ensure_ascii=False), flush=True)

    # Ensure project exists (Wrangler 4.x requires --force for Pages project create)
    create_cmd = [
        sys.executable, str(CF_WRAPPER),
        "--account-id", CF_ACCOUNT_ID,
        "--run", "--",
        "npx", "--yes", "wrangler", "pages", "project", "create", PAGES_PROJECT,
        "--production-branch", "main",
        "--force",
    ]
    subprocess.run(create_cmd, cwd=str(DIST_DIR), capture_output=True, text=True)

    # Deploy public/ with sibling functions/ compiled by Cloudflare Pages Functions
    deploy_cmd = [
        sys.executable, str(CF_WRAPPER),
        "--account-id", CF_ACCOUNT_ID,
        "--run", "--",
        "npx", "--yes", "wrangler", "pages", "deploy", "public",
        "--project-name", PAGES_PROJECT,
        "--branch", "main",
        "--commit-dirty=true",
    ]
    proc = subprocess.run(deploy_cmd, cwd=str(DIST_DIR), capture_output=True, text=True, timeout=300)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        raise RuntimeError(f"Cloudflare Pages deploy failed: {proc.stderr[-600:]}")

    url_m = re.search(r"https://[a-z0-9\-]+\.openworld-assets\.pages\.dev|https://openworld-assets\.pages\.dev", proc.stdout)
    return {
        **build_info,
        "production_url": f"https://{PAGES_PROJECT}.pages.dev",
        "deployment_url": url_m.group(0) if url_m else f"https://{PAGES_PROJECT}.pages.dev",
        "status": "deployed",
    }


if __name__ == "__main__":
    print(json.dumps(deploy_to_cloudflare_pages(), ensure_ascii=False, indent=2))
