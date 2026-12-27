"""ambientCG Collector (Official API v2 — 100% CC0 4K PBR Materials & Decals)."""
from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import create_pbr_preview_sphere_glb, safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "ambientCG"
SOURCE_ID = "intl_ambientcg"

TARGET_TAGS = [
    "concrete", "rust", "asphalt", "brick", "stone", "metal", "wood", "tiles", "moss", "grunge", "plaster", "fabric", "paving",
    "marble", "ground", "rock", "roof", "carpet", "leather", "sand", "snow", "grass", "bark", "soil", "ceramic", "painted",
    "terrazzo", "granite", "clay", "plastic", "corrugated", "wall", "floor", "slate", "plank", "stucco", "copper", "steel",
]


def index_and_collect_ambientcg(index_limit: int = 220, download_limit: int = 10, compact_mode: bool = False) -> dict[str, Any]:
    init_db()
    r = SESSION.get(
        f"https://ambientcg.com/api/v2/full_json?type=Material&limit={index_limit}&include=downloadData,tagData",
        timeout=35,
    )
    r.raise_for_status()
    data = r.json()
    assets = data.get("foundAssets") or []

    indexed = 0
    download_candidates: list[tuple[int, dict[str, Any], str]] = []

    with get_conn() as conn:
        for item in assets:
            aid_raw = item.get("assetId") or ""
            if not aid_raw:
                continue
            aid = f"acg_{slugify(aid_raw)}"
            tags = [t.lower() for t in (item.get("tags") or [])]
            cat_str = item.get("category") or "Material"
            # Find compact (1K-JPG) or standard (2K-JPG) zip download URL from downloadFolders
            dl_url = ""
            file_sz = 0
            folders = (item.get("downloadFolders") or {}).get("default", {})
            if isinstance(folders, dict):
                folders = folders.get("downloadFiletypeCategories", {})
            if not isinstance(folders, dict):
                continue
            zip_node = folders.get("zip", {})
            zip_cats = zip_node.get("downloads", []) if isinstance(zip_node, dict) else []
            pref_order = ("1K-JPG", "1K-PNG", "2K-JPG", "2K-PNG") if compact_mode else ("2K-JPG", "2K-PNG", "1K-JPG", "4K-JPG")
            by_attr = {(d.get("attribute") or "").upper(): d for d in zip_cats}
            for pattr in pref_order:
                if pattr in by_attr:
                    d = by_attr[pattr]
                    dl_url = d.get("fullDownloadPath") or ""
                    file_sz = int(d.get("size") or 0)
                    break
            if not dl_url and zip_cats:
                dl_url = zip_cats[0].get("fullDownloadPath") or ""
                file_sz = int(zip_cats[0].get("size") or 0)

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"{aid_raw} PBR Material",
                name_ko=f"{aid_raw} PBR 재질 (4K CC0)",
                description=f"Seamless CC0 PBR material set from ambientCG ({cat_str}; tags: {', '.join(tags[:8])}).",
                description_ko=f"ambientCG 공개 CC0 PBR 텍스처 세트 ({cat_str}).",
                category="pbr_material",
                subcategory=cat_str.lower(),
                asset_tier="B",
                country="DE",
                region="Europe",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="Lennart Demes (ambientCG)",
                source_url=f"https://ambientcg.com/view?id={aid_raw}",
                download_url=dl_url,
                raw_license="CC0 1.0",
                fmt="PNG/JPG",
                file_size=file_sz,
                texture_resolution=4096,
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=91.0,
                game_ready_score=92.0,
                tags=list(set(tags + ["ambientcg", "cc0", "pbr", "texture", "4k", "재질", "텍스처"])),
                conn=conn,
            )
            indexed += 1
            if dl_url:
                score = sum(1 for tk in TARGET_TAGS if tk in aid_raw.lower() or tk in tags)
                if file_sz <= 30_000_000:
                    download_candidates.append((score, rec, dl_url))

    download_candidates.sort(key=lambda x: x[0], reverse=True)
    # Pick diverse materials across all PBR families
    picked: list[tuple[dict[str, Any], str]] = []
    pref_counts: dict[str, int] = {}
    pref_cap = 260 if compact_mode else 95
    for _, rec, dl_url in download_candidates:
        if len(picked) >= download_limit:
            break
        pref = rec["asset_id"].split("_")[1][:5]
        if pref_counts.get(pref, 0) >= pref_cap:
            continue
        pref_counts[pref] = pref_counts.get(pref, 0) + 1
        picked.append((rec, dl_url))

    downloaded = 0
    for rec, dl_url in picked:
        aid = rec["asset_id"]
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] == "verified":
                    downloaded += 1
                    continue
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                zp = download_file(dl_url, td_p / f"{aid}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                files = [Path(p) for p in ex["files"]]
                albedo = next((f for f in files if "color" in f.name.lower() and f.suffix.lower() in (".jpg", ".png")), None)
                normal = next((f for f in files if "normalgl" in f.name.lower() and f.suffix.lower() in (".jpg", ".png")), None)
                rough = next((f for f in files if "roughness" in f.name.lower() and f.suffix.lower() in (".jpg", ".png")), None)
                if not albedo:
                    continue
                sphere = create_pbr_preview_sphere_glb(albedo, td_p / f"{aid}.glb", normal, rough)
                rec["format"] = "GLB+PBR"
                res = finalize_downloaded_asset(rec, sphere, "ambientcg", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[ambientCG] OK {aid}")
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[ambientCG] HALTED BY NAS GUARD: {exc}", flush=True)
                return {"indexed": indexed, "downloaded": downloaded, "halted_nas_guard": True}
            print(f"[ambientCG] ERR {aid}: {exc}")
        except Exception as exc:
            print(f"[ambientCG] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_ambientcg())
