"""Poly Haven Collector (Official Public API — CC0 1.0 Models, PBR Textures, HDRIs)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset
from converters.preprocess import create_pbr_preview_sphere_glb
from database.db import get_conn, init_db

PROVIDER = "Poly Haven"
SOURCE_ID = "poly_haven"

# Curated high-utility 3D models covering urban/street, medieval/castle, industrial/backrooms, office/furniture, nature
PREFERRED_KEYWORDS = [
    # Industrial / Backrooms
    "barrel", "industrial", "pipe", "crate", "pallet", "utility", "fire_extinguisher", "trash", "dumpster",
    "electrical", "cabinet", "shelf", "locker", "ventil", "lamp", "fluorescent", "cone", "barrier",
    # Urban / Japanese night / Street
    "lantern", "street", "bollard", "bench", "vending", "sign", "post", "hydrant", "chair", "table",
    "desk", "office", "monitor", "stool", "sofa", "armchair",
    # Medieval / Nature
    "rock", "boulder", "tree", "fern", "shrub", "bush", "stone", "barrel", "chest", "cart", "cannon",
    "chandelier", "candelabra", "vase", "statue", "bust", "column", "pillar", "wall", "fence",
]

PREFERRED_PBR_KEYWORDS = [
    "asphalt", "cobblestone", "concrete", "brick", "castle", "stone_wall", "rust", "metal", "wood", "plaster", "tile", "moss", "bark"
]

CATEGORY_KO = {
    "furniture": "가구",
    "industrial": "산업시설",
    "nature": "자연환경",
    "prop": "환경소품",
    "architecture": "건축",
    "pbr_material": "PBR 재질",
    "hdri": "HDRI 환경광",
}


def map_ph_category(cats: list[str], name: str) -> tuple[str, str]:
    c = " ".join(cats).lower() + " " + name.lower()
    if any(k in c for k in ["tree", "plant", "rock", "boulder", "nature", "foliage", "fern", "grass", "moss"]):
        return "nature", "A"
    if any(k in c for k in ["industrial", "barrel", "machinery", "tool", "crate", "metal", "electrical", "factory"]):
        return "industrial", "A"
    if any(k in c for k in ["chair", "table", "desk", "sofa", "cabinet", "shelf", "furniture", "bench", "stool", "bed"]):
        return "furniture", "A"
    if any(k in c for k in ["building", "wall", "arch", "pillar", "column", "gate", "fence", "architecture"]):
        return "architecture", "S"
    return "prop", "A"


def index_all_polyhaven() -> dict[str, Any]:
    """Index all Poly Haven 3D models + top textures & HDRIs via official REST API."""
    init_db()
    models = SESSION.get("https://api.polyhaven.com/assets?t=models", timeout=30).json()
    textures = SESSION.get("https://api.polyhaven.com/assets?t=textures", timeout=30).json()
    hdris = SESSION.get("https://api.polyhaven.com/assets?t=hdris", timeout=30).json()

    indexed_models = 0
    indexed_tex = 0
    indexed_hdri = 0

    with get_conn() as conn:
        for slug, info in models.items():
            name = info.get("name") or slug
            cats = info.get("categories") or []
            tags = list(set((info.get("tags") or []) + cats + ["polyhaven", "cc0", "pbr", "3d-model"]))
            cat, tier = map_ph_category(cats, name)
            authors = ", ".join(info.get("authors", {}).keys()) or "Poly Haven"
            register_indexed_asset(
                asset_id=f"ph_model_{slug}",
                name=name,
                name_ko=f"{name} ({CATEGORY_KO.get(cat, '3D 에셋')})",
                description=f"Production-ready CC0 3D asset from Poly Haven ({', '.join(cats)}).",
                description_ko=f"Poly Haven 공개 CC0 PBR 3D 에셋 ({', '.join(cats)}).",
                category=cat,
                subcategory=cats[0] if cats else "prop",
                asset_tier=tier,
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=authors,
                source_url=f"https://polyhaven.com/a/{slug}",
                download_url=f"https://api.polyhaven.com/files/{slug}",
                raw_license="CC0 1.0",
                fmt="GLTF",
                texture_resolution=4096,
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=90.0,
                game_ready_score=88.0,
                tags=tags,
                conn=conn,
            )
            indexed_models += 1

        # Index top 150 PBR textures by download count
        tex_sorted = sorted(textures.items(), key=lambda kv: kv[1].get("download_count", 0), reverse=True)[:150]
        for slug, info in tex_sorted:
            name = info.get("name") or slug
            cats = info.get("categories") or []
            tags = list(set((info.get("tags") or []) + cats + ["polyhaven", "cc0", "pbr", "texture", "4k"]))
            authors = ", ".join(info.get("authors", {}).keys()) or "Poly Haven"
            register_indexed_asset(
                asset_id=f"ph_tex_{slug}",
                name=f"{name} PBR Material",
                name_ko=f"{name} PBR 텍스처",
                description=f"4K/8K scanned CC0 PBR material from Poly Haven ({', '.join(cats)}).",
                description_ko=f"Poly Haven 스캔 CC0 4K PBR 재질 ({', '.join(cats)}).",
                category="pbr_material",
                subcategory=cats[0] if cats else "surface",
                asset_tier="B",
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=authors,
                source_url=f"https://polyhaven.com/a/{slug}",
                download_url=f"https://api.polyhaven.com/files/{slug}",
                raw_license="CC0 1.0",
                fmt="PNG",
                texture_resolution=4096,
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=92.0,
                game_ready_score=90.0,
                tags=tags,
                conn=conn,
            )
            indexed_tex += 1

        # Index top 60 HDRIs
        hdri_sorted = sorted(hdris.items(), key=lambda kv: kv[1].get("download_count", 0), reverse=True)[:60]
        for slug, info in hdri_sorted:
            name = info.get("name") or slug
            cats = info.get("categories") or []
            tags = list(set((info.get("tags") or []) + cats + ["polyhaven", "cc0", "hdri", "environment"]))
            authors = ", ".join(info.get("authors", {}).keys()) or "Poly Haven"
            register_indexed_asset(
                asset_id=f"ph_hdri_{slug}",
                name=f"{name} HDRI",
                name_ko=f"{name} 환경광 HDRI",
                description=f"High-dynamic-range CC0 environment map from Poly Haven ({', '.join(cats)}).",
                description_ko=f"Poly Haven CC0 환경광 HDRI ({', '.join(cats)}).",
                category="hdri",
                subcategory=cats[0] if cats else "sky",
                asset_tier="B",
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=authors,
                source_url=f"https://polyhaven.com/a/{slug}",
                download_url=f"https://api.polyhaven.com/files/{slug}",
                raw_license="CC0 1.0",
                fmt="HDR",
                texture_resolution=4096,
                has_texture=True,
                has_pbr=True,
                quality_score=94.0,
                game_ready_score=92.0,
                tags=tags,
                conn=conn,
            )
            indexed_hdri += 1

    return {"models": indexed_models, "textures": indexed_tex, "hdris": indexed_hdri}


def download_polyhaven_models(limit: int = 28, max_per_cat: int = 500) -> list[dict[str, Any]]:
    """Download & optimize top diverse CC0 3D models from Poly Haven via official glTF API."""
    models = SESSION.get("https://api.polyhaven.com/assets?t=models", timeout=30).json()
    # Rank models: prioritize preferred demo/world categories + high download count
    scored = []
    for slug, info in models.items():
        hay = (slug + " " + " ".join(info.get("tags", [])) + " " + " ".join(info.get("categories", []))).lower()
        bonus = sum(1 for kw in PREFERRED_KEYWORDS if kw in hay)
        scored.append((bonus, info.get("download_count", 0), slug, info))
    scored.sort(key=lambda x: (x[0] > 0, x[0], x[1]), reverse=True)

    # Pick diverse spread across categories
    chosen: list[tuple[str, dict[str, Any]]] = []
    cat_counts: dict[str, int] = {}
    for _, _, slug, info in scored:
        if len(chosen) >= limit:
            break
        cat, _ = map_ph_category(info.get("categories", []), info.get("name", slug))
        if cat_counts.get(cat, 0) >= max_per_cat:
            continue
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
        chosen.append((slug, info))

    results = []
    for slug, info in chosen:
        aid = f"ph_model_{slug}"
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    results.append({"asset_id": aid, "status": f"skip_{row['download_status']}"})
                    continue
                asset_rec = dict(row) if row else None

            files = SESSION.get(f"https://api.polyhaven.com/files/{slug}", timeout=25).json()
            gltf_node = files.get("gltf", {})
            # Prefer 2k for balanced high quality + speed, fallback to 1k or 4k
            res_key = next((k for k in ("2k", "1k", "4k") if k in gltf_node), None)
            if not res_key:
                continue
            gltf_entry = gltf_node[res_key].get("gltf")
            if not gltf_entry:
                continue

            with tempfile.TemporaryDirectory(prefix=f"ph_{slug}_") as td:
                td_p = Path(td)
                main_url = gltf_entry["url"]
                main_gltf = td_p / Path(main_url).name
                download_file(main_url, main_gltf)
                # Download all referenced bin & texture includes
                for rel_path, inc_info in (gltf_entry.get("include") or {}).items():
                    inc_dst = td_p / rel_path
                    download_file(inc_info["url"], inc_dst)

                if asset_rec is None:
                    cats = info.get("categories", [])
                    cat, tier = map_ph_category(cats, info.get("name", slug))
                    asset_rec = register_indexed_asset(
                        asset_id=aid,
                        name=info.get("name", slug),
                        category=cat,
                        asset_tier=tier,
                        provider=PROVIDER,
                        source_id=SOURCE_ID,
                        source_url=f"https://polyhaven.com/a/{slug}",
                        download_url=main_url,
                        raw_license="CC0 1.0",
                        fmt="GLTF",
                    )
                asset_rec["download_url"] = main_url
                res = finalize_downloaded_asset(asset_rec, main_gltf, "poly_haven")
                results.append(res)
                print(f"[PolyHaven] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            results.append({"asset_id": aid, "status": "error", "error": str(exc)})
            print(f"[PolyHaven] ERR {aid}: {exc}")

    return results


def download_polyhaven_pbr_materials(limit: int = 8) -> list[dict[str, Any]]:
    """Download top CC0 PBR texture sets (albedo+normal+roughness) and generate 3D shaderball GLBs."""
    textures = SESSION.get("https://api.polyhaven.com/assets?t=textures", timeout=30).json()
    scored = []
    for slug, info in textures.items():
        hay = (slug + " " + " ".join(info.get("tags", []))).lower()
        bonus = sum(1 for kw in PREFERRED_PBR_KEYWORDS if kw in hay)
        scored.append((bonus, info.get("download_count", 0), slug, info))
    scored.sort(key=lambda x: (x[0] > 0, x[0], x[1]), reverse=True)

    results = []
    for _, _, slug, info in scored[:limit]:
        aid = f"ph_tex_{slug}"
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    results.append({"asset_id": aid, "status": f"skip_{row['download_status']}"})
                    continue
                asset_rec = dict(row) if row else None
            if not asset_rec:
                asset_rec = register_indexed_asset(
                    asset_id=aid,
                    name=f"{info.get('name') or slug} PBR",
                    name_ko=f"{info.get('name') or slug} PBR 재질",
                    description=f"Photoscanned CC0 PBR texture set from Poly Haven ({slug}).",
                    category="pbr_material",
                    subcategory=(info.get("categories") or ["surface"])[0],
                    asset_tier="B",
                    country="INTL",
                    region="Global",
                    provider=PROVIDER,
                    source_id=SOURCE_ID,
                    author=", ".join(info.get("authors", {}).keys()) or "Poly Haven",
                    source_url=f"https://polyhaven.com/a/{slug}",
                    download_url=f"https://api.polyhaven.com/files/{slug}",
                    raw_license="CC0 1.0",
                    fmt="GLB+PBR",
                    texture_resolution=4096,
                    has_texture=True,
                    has_pbr=True,
                    real_world_scale=True,
                    quality_score=92.0,
                    game_ready_score=90.0,
                    tags=list(set((info.get("tags") or []) + ["polyhaven", "cc0", "pbr", "texture", "4k"])),
                )

            files = SESSION.get(f"https://api.polyhaven.com/files/{slug}", timeout=25).json()
            diff_node = files.get("Diffuse", {})
            nor_node = files.get("nor_gl", {})
            rough_node = files.get("Rough", {})
            res_key = next((k for k in ("2k", "1k", "4k") if k in diff_node), None)
            if not res_key:
                continue
            fmt_key = next((f for f in ("jpg", "png") if f in diff_node[res_key]), None)
            if not fmt_key:
                continue

            with tempfile.TemporaryDirectory(prefix=f"phtex_{slug}_") as td:
                td_p = Path(td)
                albedo_url = diff_node[res_key][fmt_key]["url"]
                albedo_p = download_file(albedo_url, td_p / f"{slug}_albedo.{fmt_key}")
                nor_p = None
                if res_key in nor_node:
                    nfmt = next((f for f in ("jpg", "png") if f in nor_node[res_key]), None)
                    if nfmt:
                        nor_p = download_file(nor_node[res_key][nfmt]["url"], td_p / f"{slug}_normal.{nfmt}")
                rough_p = None
                if res_key in rough_node:
                    rfmt = next((f for f in ("jpg", "png") if f in rough_node[res_key]), None)
                    if rfmt:
                        rough_p = download_file(rough_node[res_key][rfmt]["url"], td_p / f"{slug}_rough.{rfmt}")

                sphere_glb = create_pbr_preview_sphere_glb(albedo_p, td_p / f"{slug}_pbr.glb", nor_p, rough_p)
                asset_rec["download_url"] = albedo_url
                asset_rec["format"] = "GLB+PBR"
                res = finalize_downloaded_asset(asset_rec, sphere_glb, "poly_haven_pbr")
                results.append(res)
                print(f"[PolyHaven PBR] OK {aid}")
        except Exception as exc:
            results.append({"asset_id": aid, "status": "error", "error": str(exc)})
            print(f"[PolyHaven PBR] ERR {aid}: {exc}")
    return results


if __name__ == "__main__":
    print("Indexing Poly Haven...")
    idx = index_all_polyhaven()
    print("Indexed:", idx)
    print("Downloading sample models & PBR...")
    download_polyhaven_models(limit=28)
    download_polyhaven_pbr_materials(limit=8)
