"""ShareTextures Official CC0 3D Models & PBR Materials Collector (https://www.sharetextures.com/).

Uses ShareTextures' public v0 frontend API (`https://api2.sharetextures.com/api/v0/for-frontend/items`)
and direct Backblaze B2 CDN downloads (`https://files.sharetextures.com/file/Share-Textures/...`)
to collect:
  1. CC0 3D Models (FBX + 1K/2K PBR texture ZIPs -> textured GLBs via Blender/fbx_to_glb)
  2. CC0 PBR Materials (1K ZIP -> seamless PBR preview orb GLBs)

All assets are verified CC0 1.0 Universal (https://www.sharetextures.com/p/license) and routed into `cc0`.
"""
from __future__ import annotations

import json
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import create_pbr_preview_sphere_glb, fbx_to_glb, safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "ShareTextures"
SOURCE_ID = "intl_sharetextures"
API_BASE = "https://api2.sharetextures.com/api/v0/for-frontend/items"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Origin": "https://www.sharetextures.com",
    "Referer": "https://www.sharetextures.com/",
}

MODEL_CAT_MAP = {
    "furniture": ("furniture", "A", "가구 3D 모델"),
    "nature": ("nature", "A", "자연·식물 3D 모델"),
    "architecture": ("architecture", "S", "건축 3D 모델"),
    "food": ("prop", "A", "음식·식기 3D 모델"),
    "interior": ("furniture", "A", "실내 소품·가구 3D 모델"),
    "outdoor": ("prop", "A", "야외·도시 소품 3D 모델"),
    "decoration": ("prop", "A", "인테리어 장식 3D 모델"),
    "electronics": ("prop", "A", "전자제품 3D 모델"),
    "industrial": ("industrial", "A", "산업·기계 3D 모델"),
    "vehicle": ("vehicle", "A", "차량 3D 모델"),
}


def _fetch_catalog_items(item_type: str, max_pages: int = 45, per_page: int = 40) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pg in range(1, max_pages + 1):
        try:
            r = SESSION.get(
                API_BASE,
                params={"itemType": item_type, "page": pg, "perPage": per_page},
                headers=HEADERS,
                timeout=25,
            )
            if not r.ok:
                break
            data = (r.json() or {}).get("data") or {}
            batch = data.get("items") or []
            if not batch:
                break
            for it in batch:
                slug = it.get("slug") or ""
                if slug and slug not in seen:
                    seen.add(slug)
                    items.append(it)
            pag = data.get("pagination") or {}
            total_pg = int(pag.get("totalPage") or 1)
            if pg >= total_pg:
                break
            time.sleep(0.15)
        except Exception as exc:
            print(f"[ShareTextures {item_type}] page {pg} ERR: {str(exc)[:90]}", flush=True)
            break
    return items


def _fetch_detail_download_links(detail_url: str) -> list[str]:
    r = SESSION.get(detail_url, headers=HEADERS, timeout=25)
    if not r.ok:
        return []
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.S)
    if not m:
        return []
    raw = m.group(1)
    urls = re.findall(r'https://files\.sharetextures\.com/file/Share-Textures/[^"\'\\<>]+', raw)
    # Deduplicate preserving order
    return list(dict.fromkeys(urls))


def collect_sharetextures_models(target_new: int = 380) -> dict[str, Any]:
    init_db()
    items = _fetch_catalog_items("models", max_pages=15, per_page=40)
    print(f"[ShareTextures Models CC0] Discovered {len(items)} models (target={target_new})", flush=True)

    indexed = 0
    downloaded = 0

    for idx, it in enumerate(items, start=1):
        if downloaded >= target_new:
            break
        slug = (it.get("slug") or "").strip()
        title = (it.get("title") or slug).strip()
        cat_obj = it.get("category") or {}
        cat_slug = (cat_obj.get("slug") or "props").strip().lower()
        cat_name = (cat_obj.get("name") or cat_slug).strip()
        if not slug:
            continue

        aid = f"st3d_{slugify(slug, 38)}"
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                continue

        detail_url = f"https://www.sharetextures.com/models/{cat_slug}/{slug}"
        cat, tier, ko_hint = MODEL_CAT_MAP.get(cat_slug, ("prop", "A", f"{cat_name} 3D 모델"))

        try:
            links = _fetch_detail_download_links(detail_url)
            if not links:
                continue

            # Identify mesh file (.glb / .fbx / .obj) and texture pack (-1K.zip / -2K.zip)
            glb_u = next((u for u in links if u.lower().endswith(".glb")), "")
            fbx_u = next((u for u in links if u.lower().endswith(".fbx")), "")
            obj_u = next((u for u in links if u.lower().endswith(".obj")), "")
            tex_zip_u = next((u for u in links if "-1k.zip" in u.lower()), "") or next((u for u in links if "-2k.zip" in u.lower()), "") or next((u for u in links if u.lower().endswith(".zip")), "")

            mesh_u = glb_u or fbx_u or obj_u or tex_zip_u
            if not mesh_u:
                continue

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"{title} (ShareTextures 3D Model)",
                name_ko=f"{title} ({ko_hint} · CC0)",
                description=f"Photogrammetry & studio CC0 3D model from ShareTextures ({cat_name}).",
                description_ko=f"ShareTextures 공식 CC0 1.0 3D 모델 ({cat_name} · {title}).",
                category=cat,
                subcategory=cat_slug,
                asset_tier=tier,
                country="TR",
                region="Europe",
                location="ShareTextures Open Studio",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="ShareTextures (M. Tolga Arslan & Ozgen Karagol Arslan)",
                source_url=detail_url,
                download_url=mesh_u,
                raw_license="CC0 1.0",
                license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                fmt="GLB" if glb_u else ("FBX" if fbx_u else "OBJ"),
                has_texture=bool(tex_zip_u or glb_u),
                has_pbr=True,
                real_world_scale=True,
                quality_score=90.0,
                game_ready_score=91.0,
                tags=["sharetextures", "cc0", "pbr", "3d-model", cat, cat_slug, slugify(title)],
            )
            indexed += 1

            with tempfile.TemporaryDirectory(prefix=f"{aid[:18]}_") as td:
                td_p = Path(td)
                # Extract texture pack first into work dir so Blender FBX->GLB picks up PBR textures cleanly
                if tex_zip_u and tex_zip_u != mesh_u:
                    try:
                        hd_t = SESSION.head(tex_zip_u, timeout=15, allow_redirects=True)
                        if int(hd_t.headers.get("Content-Length") or 0) <= 60_000_000:
                            tzp = download_file(tex_zip_u, td_p / "textures.zip")
                            safe_extract_zip(tzp, td_p)
                    except Exception:
                        pass

                hd_m = SESSION.head(mesh_u, timeout=15, allow_redirects=True)
                clen = int(hd_m.headers.get("Content-Length") or 0)
                if clen > 75_000_000:
                    continue

                ext = Path(mesh_u.split("?")[0]).suffix.lower() or ".fbx"
                mp = download_file(mesh_u, td_p / f"model{ext}")

                glb_src: Path | None = None
                if ext == ".glb":
                    glb_src = mp
                elif ext == ".zip":
                    ex = safe_extract_zip(mp, td_p / "ex")
                    files = [Path(p) for p in ex["files"]]
                    g_f = next((f for f in files if f.suffix.lower() == ".glb"), None)
                    f_f = next((f for f in files if f.suffix.lower() == ".fbx"), None)
                    o_f = next((f for f in files if f.suffix.lower() == ".obj"), None)
                    if g_f:
                        glb_src = g_f
                    elif f_f:
                        glb_out = td_p / f"{aid}.glb"
                        fbx_to_glb(f_f, glb_out)
                        glb_src = glb_out if glb_out.exists() else None
                    elif o_f:
                        glb_out = td_p / f"{aid}.glb"
                        fbx_to_glb(o_f, glb_out)
                        glb_src = glb_out if glb_out.exists() else None
                elif ext in (".fbx", ".obj"):
                    glb_out = td_p / f"{aid}.glb"
                    fbx_to_glb(mp, glb_out)
                    glb_src = glb_out if glb_out.exists() else None

                if not glb_src or not glb_src.exists() or glb_src.stat().st_size < 1000:
                    continue

                res = finalize_downloaded_asset(rec, glb_src, "sharetextures_models", archive_source_path=mp)
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[ShareTextures 3D CC0] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(0.15)
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[ShareTextures 3D] HALTED BY NAS GUARD: {exc}", flush=True)
                break
            print(f"[ShareTextures 3D] SKIP {aid}: {str(exc)[:90]}", flush=True)
        except Exception as exc:
            print(f"[ShareTextures 3D] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


def collect_sharetextures_textures(target_new: int = 1200, reverse_order: bool = False, start_index: int = 0) -> dict[str, Any]:
    init_db()
    items = _fetch_catalog_items("textures", max_pages=50, per_page=40)
    if reverse_order:
        items = list(reversed(items))
    if start_index > 0:
        items = items[start_index:]
    print(f"[ShareTextures PBR CC0] Discovered {len(items)} PBR textures (target={target_new}, reverse={reverse_order}, start={start_index})", flush=True)

    indexed = 0
    downloaded = 0

    for idx, it in enumerate(items, start=1):
        if downloaded >= target_new:
            break
        slug = (it.get("slug") or "").strip()
        title = (it.get("title") or slug).strip()
        cat_obj = it.get("category") or {}
        cat_slug = (cat_obj.get("slug") or "material").strip().lower()
        cat_name = (cat_obj.get("name") or cat_slug).strip()
        if not slug:
            continue

        aid = f"sttex_{slugify(slug, 36)}"
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                continue

        detail_url = f"https://www.sharetextures.com/textures/{cat_slug}/{slug}"
        try:
            links = _fetch_detail_download_links(detail_url)
            zip_u = (
                next((u for u in links if "-1k.zip" in u.lower()), "")
                or next((u for u in links if "-2k.zip" in u.lower()), "")
                or next((u for u in links if u.lower().endswith(".zip")), "")
            )
            if not zip_u:
                continue

            hd = SESSION.head(zip_u, timeout=15, allow_redirects=True)
            clen = int(hd.headers.get("Content-Length") or 0)
            if clen > 35_000_000:
                continue

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"{title} PBR Material (ShareTextures)",
                name_ko=f"{title} PBR 재질 ({cat_name} · CC0)",
                description=f"Seamless CC0 PBR material set from ShareTextures ({cat_name}).",
                description_ko=f"ShareTextures 공개 CC0 1.0 PBR 텍스처 세트 ({cat_name} · {title}).",
                category="pbr_material",
                subcategory=cat_slug,
                asset_tier="B",
                country="TR",
                region="Europe",
                location="ShareTextures Open Studio",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="ShareTextures (M. Tolga Arslan & Ozgen Karagol Arslan)",
                source_url=detail_url,
                download_url=zip_u,
                raw_license="CC0 1.0",
                license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                fmt="PNG/JPG",
                file_size=clen,
                texture_resolution=2048,
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=90.0,
                game_ready_score=92.0,
                tags=["sharetextures", "cc0", "pbr", "texture", "material", cat_slug, "재질", "텍스처"],
            )
            indexed += 1

            with tempfile.TemporaryDirectory(prefix=f"{aid[:18]}_") as td:
                td_p = Path(td)
                zp = download_file(zip_u, td_p / f"{aid}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                imgs = [Path(p) for p in ex["files"] if Path(p).suffix.lower() in (".png", ".jpg", ".jpeg")]
                if not imgs:
                    continue

                def pick_map(keys: tuple[str, ...]) -> Path | None:
                    for k in keys:
                        m = next((p for p in imgs if k in p.stem.lower()), None)
                        if m:
                            return m
                    return None

                albedo = pick_map(("basecolor", "base_color", "diffuse", "albedo", "color", "col")) or imgs[0]
                normal = pick_map(("normal", "nor", "nrm"))
                rough = pick_map(("roughness", "rough", "rgh"))
                metal = pick_map(("metallic", "metal", "met"))

                orb_glb = td_p / f"{aid}.glb"
                create_pbr_preview_sphere_glb(
                    albedo,
                    orb_glb,
                    normal_path=normal,
                    roughness_path=rough,
                )
                if not orb_glb.exists():
                    continue
                res = finalize_downloaded_asset(rec, orb_glb, "sharetextures_pbr", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                    if downloaded % 25 == 0 or downloaded <= 5:
                        print(f"[ShareTextures PBR CC0] OK ({downloaded}/{target_new}) {aid}: web={res.get('web_bytes')}B", flush=True)
            time.sleep(0.1)
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[ShareTextures PBR] HALTED BY NAS GUARD: {exc}", flush=True)
                break
            print(f"[ShareTextures PBR] SKIP {aid}: {str(exc)[:85]}", flush=True)
        except Exception as exc:
            print(f"[ShareTextures PBR] SKIP {aid}: {str(exc)[:85]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(json.dumps(collect_sharetextures_models(30), ensure_ascii=False, indent=2))
