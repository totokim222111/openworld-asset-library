"""Three D Scans Collector (https://threedscans.com/ — Public Domain Museum Sculptures)."""
from __future__ import annotations

import re
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "Three D Scans (Oliver Laric / Public Museums)"
SOURCE_ID = "intl_three_d_scans"


def discover_threedscans(max_items: int = 200) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    # 1. Official WordPress REST API returns the full 134+ European museum sculpture catalog
    for page in range(1, 5):
        if len(items) >= max_items:
            break
        try:
            r = SESSION.get(
                f"https://threedscans.com/wp-json/wp/v2/posts?per_page=100&page={page}",
                timeout=25,
            )
            if not r.ok:
                break
            posts = r.json()
            if not isinstance(posts, list) or not posts:
                break
            for post in posts:
                href = post.get("link") or ""
                if not href or href in seen:
                    continue
                parts = [p for p in urllib.parse.urlparse(href).path.split("/") if p]
                if len(parts) < 2:
                    continue
                seen.add(href)
                raw_title = (post.get("title") or {}).get("rendered") or parts[-1].replace("-", " ").title()
                title = BeautifulSoup(raw_title, "lxml").get_text(" ", strip=True)
                items.append({
                    "url": href,
                    "museum": parts[0].replace("-", " ").title(),
                    "slug": parts[-1],
                    "title": title,
                })
                if len(items) >= max_items:
                    break
        except Exception:
            break
    if items:
        return items

    r = SESSION.get("https://threedscans.com/", timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("https://threedscans.com/"):
            continue
        parts = [p for p in urllib.parse.urlparse(href).path.split("/") if p]
        if len(parts) < 2 or parts[0] in ("info", "page", "category", "tag", "wp-content"):
            continue
        if href in seen:
            continue
        seen.add(href)
        title = a.get_text(" ", strip=True) or parts[-1].replace("-", " ").title()
        items.append({"url": href, "museum": parts[0].replace("-", " ").title(), "slug": parts[-1], "title": title})
        if len(items) >= max_items:
            break
    return items


def find_zip_download(page_url: str) -> str:
    r = SESSION.get(page_url, timeout=20)
    if not r.ok:
        return ""
    m = re.search(r'https?://threedscans\.com/wp-content/uploads/[^"\'\s>]+\.zip', r.text)
    return m.group(0) if m else ""


def index_and_collect_threedscans(download_limit: int = 8) -> dict[str, Any]:
    init_db()
    pages = discover_threedscans(max_items=max(200, download_limit + 50))
    indexed = 0
    recs: list[dict[str, Any]] = []

    with get_conn() as conn:
        for p in pages:
            aid = f"tds_{slugify(p['slug'], 40)}"
            rec = register_indexed_asset(
                asset_id=aid,
                name=p["title"],
                name_ko=f"{p['title']} (유럽 박물관 3D 조각 스캔)",
                description=f"High-resolution museum 3D sculpture scan from {p['museum']} via Three D Scans (no copyright restrictions / Public Domain).",
                description_ko=f"Three D Scans 공개 퍼블릭 도메인 박물관 조각상 3D 실측 스캔 ({p['museum']}).",
                category="heritage",
                subcategory="sculpture",
                asset_tier="A",
                country="EU",
                region="Europe",
                location=p["museum"],
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=p["museum"],
                source_url=p["url"],
                download_url=p["url"],
                raw_license="Public Domain",
                fmt="STL",
                has_texture=False,
                has_pbr=True,
                real_world_scale=False,
                quality_score=85.0,
                game_ready_score=78.0,
                tags=["threedscans", "sculpture", "statue", "museum", "europe", "public-domain", "조각상", "유물", "유럽"],
                conn=conn,
            )
            recs.append(rec)
            indexed += 1

    downloaded = 0
    for rec in recs:
        if downloaded >= download_limit:
            break
        aid = rec["asset_id"]
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] == "verified":
                    downloaded += 1
                    continue
            zurl = find_zip_download(rec["source_url"])
            if not zurl:
                continue
            # Check file size before downloading (skip gigantic >120MB raw STLs for speed)
            head = SESSION.head(zurl, timeout=15, allow_redirects=True)
            clen = int(head.headers.get("Content-Length", "0") or 0)
            if clen > 90_000_000:
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                zp = download_file(zurl, td_p / f"{aid}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                stl_files = [Path(f) for f in ex["files"] if Path(f).suffix.lower() in (".stl", ".obj", ".ply")]
                if not stl_files:
                    continue
                mesh_file = max(stl_files, key=lambda x: x.stat().st_size)
                loaded = trimesh.load(str(mesh_file), force="mesh")
                # Assign museum marble PBR material so untextured scan renders with realistic surface sheen
                loaded.visual = trimesh.visual.TextureVisuals(
                    material=trimesh.visual.material.PBRMaterial(
                        baseColorFactor=[226, 221, 212, 255],
                        metallicFactor=0.04,
                        roughnessFactor=0.58,
                    )
                )
                glb_out = td_p / f"{aid}.glb"
                loaded.export(str(glb_out))
                rec["download_url"] = zurl
                rec["format"] = "STL/GLB"
                res = finalize_downloaded_asset(rec, glb_out, "threedscans", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[ThreeDScans PD] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[ThreeDScans PD] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_threedscans(8))
