"""NASA 3D Resources Collector (Official GitHub Repository — NASA Public Domain)."""
from __future__ import annotations

import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "NASA 3D Resources"
SOURCE_ID = "nasa_3d_resources"
RAW_BASE = "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/"
BLOB_BASE = "https://github.com/nasa/NASA-3D-Resources/blob/master/"

PRIORITY_SPACECRAFT = [
    "iss", "apollo", "voyager", "james_webb", "jwst", "hubble", "curiosity", "perseverance",
    "ingenuity", "cassini", "juno", "orion", "artemis", "shuttle", "lunar", "mars", "pioneer", "osiris",
]


def fetch_nasa_glb_entries() -> list[dict[str, Any]]:
    tree = SESSION.get(
        "https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1",
        timeout=30,
    ).json()
    entries = []
    for item in tree.get("tree", []):
        p = item.get("path", "")
        if item.get("type") != "blob":
            continue
        ext = Path(p).suffix.lower()
        if ext in (".glb", ".stl", ".obj"):
            entries.append({"path": p, "ext": ext.lstrip(".").upper(), "size": item.get("size", 0)})
    return entries


def index_and_collect_nasa(download_limit: int = 16) -> dict[str, Any]:
    init_db()
    entries = fetch_nasa_glb_entries()
    # Deduplicate by stem preferring GLB over OBJ over STL
    by_stem: dict[str, dict[str, Any]] = {}
    rank = {"GLB": 3, "OBJ": 2, "STL": 1}
    for e in entries:
        stem = slugify(Path(e["path"]).stem, 42)
        prev = by_stem.get(stem)
        if not prev or rank.get(e["ext"], 0) > rank.get(prev["ext"], 0):
            by_stem[stem] = e

    indexed = 0
    with get_conn() as conn:
        for stem, e in by_stem.items():
            rel = e["path"]
            enc_rel = urllib.parse.quote(rel, safe="/")
            pretty = Path(rel).stem.replace("_", " ").replace("-", " ").strip()
            aid = f"nasa_{stem}"
            is_glb = e["ext"] == "GLB"
            register_indexed_asset(
                asset_id=aid,
                name=f"NASA {pretty}",
                name_ko=f"NASA {pretty} 우주선/탐사선",
                description=f"Official NASA 3D Resource ({rel}). Public Domain spacecraft, rover, satellite, or planetary terrain model.",
                description_ko=f"미국 항공우주국(NASA) 공식 공개 퍼블릭 도메인 3D 우주선·탐사선·행성 모델 ({rel}).",
                category="vehicle" if not any(k in stem for k in ["crater", "moon", "mars_surface", "asteroid", "terrain"]) else "nature",
                subcategory="spacecraft",
                asset_tier="A" if is_glb else "B",
                country="US",
                region="North America",
                location="NASA / United States",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="NASA / JPL / Goddard Space Flight Center",
                source_url=BLOB_BASE + enc_rel,
                download_url=RAW_BASE + enc_rel,
                raw_license="NASA Public Domain",
                fmt=e["ext"],
                file_size=e["size"],
                has_texture=is_glb,
                has_pbr=is_glb,
                quality_score=86.0 if is_glb else 68.0,
                game_ready_score=82.0 if is_glb else 60.0,
                tags=["nasa", "spacecraft", "spaceship", "aerospace", "public-domain", "우주선", "기계장치", stem],
                conn=conn,
            )
            indexed += 1

    # Select top GLB spacecraft models (reasonable size: 100 KB .. 45 MB) for download & optimization
    glb_candidates = [
        (stem, e) for stem, e in by_stem.items()
        if e["ext"] == "GLB" and 80_000 <= e["size"] <= 45_000_000
    ]
    glb_candidates.sort(
        key=lambda x: (
            any(k in x[0] for k in PRIORITY_SPACECRAFT),
            x[1]["size"] <= 20_000_000,
            x[1]["size"],
        ),
        reverse=True,
    )

    downloaded = []
    for stem, e in glb_candidates[:download_limit]:
        aid = f"nasa_{stem}"
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    downloaded.append({"asset_id": aid, "status": f"skip_{row['download_status']}"})
                    continue
                rec = dict(row)
            with tempfile.TemporaryDirectory(prefix=f"nasa_{stem}_") as td:
                dst = download_file(rec["download_url"], Path(td) / Path(e["path"]).name)
                res = finalize_downloaded_asset(rec, dst, "nasa_3d")
                downloaded.append(res)
                print(f"[NASA] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            downloaded.append({"asset_id": aid, "status": "error", "error": str(exc)})
            print(f"[NASA] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": len([d for d in downloaded if d.get("status") in ("verified", "already_verified")])}


if __name__ == "__main__":
    print(index_and_collect_nasa(16))
