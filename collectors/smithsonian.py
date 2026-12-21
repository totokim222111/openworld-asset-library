"""Smithsonian 3D Digitization Collector (Official 3d-api.si.edu Open Access API — CC0 1.0)."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Smithsonian Institution 3D Digitization"
SOURCE_ID = "smithsonian_3d_digitization"
SEARCH_API = "https://3d-api.si.edu/api/v1.0/content/file/search"


def index_and_collect_smithsonian(rows_limit: int = 80, download_limit: int = 12) -> dict[str, Any]:
    init_db()
    # Query official Smithsonian 3D file search API for GLB assets
    items: list[dict[str, Any]] = []
    for query_params in [
        {"q": "filetype:glb", "rows": rows_limit, "start": 0},
        {"q": "glb", "rows": rows_limit, "start": 0},
    ]:
        try:
            r = SESSION.get(SEARCH_API, params=query_params, timeout=30)
            if r.ok:
                data = r.json()
                rows = data.get("rows") or data.get("results") or []
                if rows:
                    items = rows
                    break
        except Exception:
            continue

    # Also query Smithsonian EDAN Open Access API fallback if 3d-api returns alternate shape
    if not items:
        try:
            r = SESSION.get("https://3d.si.edu/api/v1/content/search?q=*&rows=60", timeout=25)
            if r.ok:
                items = r.json().get("rows") or []
        except Exception:
            pass

    indexed = 0
    candidates: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    with get_conn() as conn:
        for row in items:
            content = row.get("content") or row
            title = (row.get("title") or content.get("title") or content.get("name") or "").strip()
            url = content.get("url") or content.get("uri") or ""
            # Check nested file URLs
            if not url and isinstance(content.get("resources"), list):
                for res in content["resources"]:
                    u = res.get("url") or ""
                    if u.lower().endswith(".glb"):
                        url = u
                        break
            if not title:
                title = Path(url).stem.replace("-", " ").replace("_", " ").strip() if url else ""
            if not title or title.lower() in seen_titles:
                continue
            seen_titles.add(title.lower())

            rid = str(row.get("id") or slugify(title, 36))
            aid = f"si3d_{slugify(title, 34)}_{slugify(rid, 6)}"
            is_glb = url.lower().endswith(".glb")
            cat = "heritage"
            tl = title.lower()
            if any(k in tl for k in ["apollo", "flyer", "aircraft", "plane", "shuttle", "capsule", "car", "locomotive"]):
                cat = "vehicle"
            elif any(k in tl for k in ["skull", "fossil", "mammoth", "whale", "trex", "dinosaur", "coral", "skeleton", "bird"]):
                cat = "nature"

            rec = register_indexed_asset(
                asset_id=aid,
                name=title,
                name_ko=f"{title} (스미소니언 3D CC0)",
                description=f"Smithsonian Institution Open Access CC0 3D digitization scan ({title}).",
                description_ko=f"미국 스미소니언 박물관 공식 Open Access CC0 3D 실측 스캔 ({title}).",
                category=cat,
                subcategory="museum_scan",
                asset_tier="S" if cat == "heritage" else "A",
                country="US",
                region="North America",
                location="Smithsonian Institution, Washington DC, USA",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="Smithsonian Institution Digitization Program Office",
                source_url="https://3d.si.edu/",
                download_url=url or "https://3d.si.edu/",
                raw_license="CC0 1.0",
                fmt="GLB" if is_glb else "GLB/OBJ",
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=93.0,
                game_ready_score=84.0,
                tags=["smithsonian", "cc0", "museum", "photogrammetry", "heritage", "usa", "유물", "실측", cat],
                conn=conn,
            )
            indexed += 1
            if is_glb and url.startswith("http"):
                candidates.append(rec)

    downloaded = 0
    for rec in candidates:
        if downloaded >= download_limit:
            break
        aid = rec["asset_id"]
        try:
            with get_conn() as conn:
                r0 = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if r0 and r0["download_status"] == "verified":
                    downloaded += 1
                    continue
            head = SESSION.head(rec["download_url"], timeout=15, allow_redirects=True)
            clen = int(head.headers.get("Content-Length", "0") or 0)
            if clen > 45_000_000:
                continue
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                dst = download_file(rec["download_url"], Path(td) / f"{aid}.glb")
                res = finalize_downloaded_asset(rec, dst, "smithsonian_3d")
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[Smithsonian CC0] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[Smithsonian] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded, "candidates_with_glb": len(candidates)}


if __name__ == "__main__":
    print(index_and_collect_smithsonian())
