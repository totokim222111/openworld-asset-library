"""OpenGameArt.org CC BY-SA 3D Asset Collector (Dedicated ShareAlike Verified Models).

Collects genuine CC BY-SA 4.0 / CC BY-SA 3.0 3D models (OBJ/GLB/ZIP) from OpenGameArt.org
so the isolated `openworld-assets-cc-by-sa` public GitHub repository complies cleanly with ShareAlike.
"""
from __future__ import annotations

import re
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "OpenGameArt.org (CC BY-SA Contributors)"
SOURCE_ID = "intl_opengameart_3d"

# Search OpenGameArt 3D Art explicitly filtered to CC-BY-SA 4.0 (tid=17982) and CC-BY-SA 3.0 (tid=3)
SEARCH_URLS = [
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=17982&sort_by=count&sort_order=DESC",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=17982&sort_by=count&sort_order=DESC&page=1",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=17982&sort_by=count&sort_order=DESC&page=2",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=17982&sort_by=count&sort_order=DESC&page=3",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=3&sort_by=count&sort_order=DESC",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=3&sort_by=count&sort_order=DESC&page=1",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=3&sort_by=count&sort_order=DESC&page=2",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=3&sort_by=count&sort_order=DESC&page=3",
    "https://opengameart.org/art-search-advanced?keys=&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D=3&sort_by=count&sort_order=DESC&page=4",
]


def discover_oga_ccbysa(limit: int = 30) -> list[dict[str, str]]:
    pages: list[dict[str, str]] = []
    seen: set[str] = set()
    for su in SEARCH_URLS:
        try:
            r = SESSION.get(su, timeout=25)
            if not r.ok:
                continue
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.select(".art-preview-title a, .field-name-title a"):
                href = a.get("href") or ""
                if not href.startswith("/content/"):
                    continue
                full = "https://opengameart.org" + href
                if full in seen:
                    continue
                seen.add(full)
                pages.append({"url": full, "title": a.get_text(" ", strip=True)})
                if len(pages) >= limit:
                    return pages
        except Exception:
            continue
    return pages


def parse_oga_page(url: str) -> dict[str, Any] | None:
    r = SESSION.get(url, timeout=25)
    if not r.ok:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    txt = r.text
    # Verify CC-BY-SA license explicitly appears on the asset page!
    lic = ""
    if "CC-BY-SA 4.0" in txt or "licenses/by-sa/4.0" in txt:
        lic = "CC BY-SA 4.0"
    elif "CC-BY-SA 3.0" in txt or "licenses/by-sa/3.0" in txt:
        lic = "CC BY-SA 3.0"
    if not lic:
        return None

    author_el = soup.select_one(".username, .field-name-author a")
    author = author_el.get_text(strip=True) if author_el else "OpenGameArt Contributor"

    # Find downloadable direct file links (.glb, .gltf, .obj, .zip)
    dl_links: list[str] = []
    for a in soup.select(".field-name-field-art-files a, a[href*='/sites/default/files/']"):
        h = a.get("href") or ""
        if any(h.lower().endswith(ext) for ext in (".glb", ".obj", ".fbx", ".dae", ".zip", ".ply", ".stl")):
            dl_links.append(urllib.parse.urljoin(url, h))
    if not dl_links:
        return None

    # Prefer glb > obj > fbx > dae > zip
    dl_links.sort(key=lambda u: 0 if u.lower().endswith(".glb") else (1 if u.lower().endswith(".obj") else (2 if u.lower().endswith((".fbx", ".dae")) else 3)))
    return {"license": lic, "author": author, "download_url": dl_links[0]}


def index_and_collect_oga_ccbysa(download_limit: int = 8) -> dict[str, Any]:
    init_db()
    pages = discover_oga_ccbysa(limit=150)
    indexed = 0
    downloaded = 0

    for p in pages:
        try:
            meta = parse_oga_page(p["url"])
            if not meta:
                continue
            title = p["title"]
            aid = f"oga_ccbysa_{slugify(title, 34)}"
            tl = title.lower()
            cat = "prop"
            if any(k in tl for k in ["building", "house", "castle", "tower", "dungeon", "wall", "bridge", "church", "temple"]):
                cat = "architecture"
            elif any(k in tl for k in ["car", "truck", "ship", "tank", "plane", "space", "boat", "vehicle"]):
                cat = "vehicle"
            elif any(k in tl for k in ["tree", "rock", "plant", "forest", "grass", "terrain", "nature"]):
                cat = "nature"
            elif any(k in tl for k in ["chair", "table", "desk", "bed", "furniture", "shelf"]):
                cat = "furniture"
            elif any(k in tl for k in ["factory", "barrel", "crate", "pipe", "industrial", "sci-fi", "machine"]):
                cat = "industrial"

            dl_url = meta["download_url"]
            ext = Path(urllib.parse.urlparse(dl_url).path).suffix.lstrip(".").upper() or "ZIP"
            rec = register_indexed_asset(
                asset_id=aid,
                name=title,
                name_ko=f"{title} (OpenGameArt CC BY-SA)",
                description=f"Community open-source 3D asset by {meta['author']} on OpenGameArt.org under {meta['license']} (ShareAlike).",
                description_ko=f"OpenGameArt 공개 CC BY-SA 동일조건변경허락 3D 에셋 ({title}, 제작: {meta['author']}).",
                category=cat,
                subcategory="opengameart_3d",
                asset_tier="A",
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=meta["author"],
                source_url=p["url"],
                download_url=dl_url,
                raw_license=meta["license"],
                fmt=ext,
                has_texture=True,
                has_pbr=False,
                quality_score=78.0,
                game_ready_score=80.0,
                tags=["opengameart", "cc-by-sa", "sharealike", "game-asset", cat, slugify(title)],
            )
            indexed += 1

            if downloaded >= download_limit:
                continue
            with get_conn() as conn:
                r0 = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if r0 and r0["download_status"] == "verified":
                    downloaded += 1
                    continue

            head = SESSION.head(dl_url, timeout=15, allow_redirects=True)
            clen = int(head.headers.get("Content-Length", "0") or 0)
            if clen > 40_000_000:
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                fname = Path(urllib.parse.urlparse(dl_url).path).name or f"{aid}.{ext.lower()}"
                fp = download_file(dl_url, Path(td) / fname)
                res = finalize_downloaded_asset(rec, fp, "opengameart_ccbysa", archive_source_path=fp)
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[OGA CC-BY-SA] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[OGA CC-BY-SA] SKIP {p.get('title')}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_oga_ccbysa(8))
