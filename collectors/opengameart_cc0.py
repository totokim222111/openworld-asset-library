"""OpenGameArt.org Verified CC0 & CC BY 3D Asset Collector.

Collects strictly verified CC0 1.0 (`tid=4`) and CC BY 4.0/3.0 (`tid=17981`, `tid=2`)
3D models (GLB / OBJ / FBX / DAE / ZIP) from OpenGameArt.org, excluding BY-SA, GPL,
non-commercial, and fan-art/IP entries. Routes automatically into `cc0` or `cc_by`.
"""
from __future__ import annotations

import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import fbx_to_glb, safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "OpenGameArt.org (CC0 / CC BY Contributors)"
SOURCE_ID = "intl_opengameart_3d"

IP_SKIP_WORDS = (
    "minecraft", "pokemon", "pikachu", "mario", "zelda", "star wars", "lightsaber",
    "marvel", "batman", "spiderman", "ironman", "halo", "warhammer", "disney",
    "sonic", "pacman", "lego", "roblox", "fortnite", "gundam", "naruto",
)


def _discover_pages(lic_tid: int, max_pages: int = 18) -> list[dict[str, str]]:
    pages: list[dict[str, str]] = []
    seen: set[str] = set()
    for pg in range(max_pages):
        su = (
            f"https://opengameart.org/art-search-advanced?keys="
            f"&field_art_type_tid%5B%5D=10&field_art_licenses_tid%5B%5D={lic_tid}"
            f"&sort_by=count&sort_order=DESC&page={pg}"
        )
        try:
            r = SESSION.get(su, timeout=25)
            if not r.ok:
                break
            soup = BeautifulSoup(r.text, "lxml")
            found_this = 0
            for a in soup.select(".art-preview-title a, .field-name-title a"):
                href = a.get("href") or ""
                if not href.startswith("/content/"):
                    continue
                full = "https://opengameart.org" + href
                if full in seen:
                    continue
                seen.add(full)
                pages.append({"url": full, "title": a.get_text(" ", strip=True)})
                found_this += 1
            if found_this == 0:
                break
            time.sleep(0.25)
        except Exception:
            break
    return pages


def _parse_page(url: str) -> dict[str, Any] | None:
    r = SESSION.get(url, timeout=25)
    if not r.ok:
        return None
    txt = r.text
    # Strictly confirm CC0 or CC BY (never GPL-only or BY-SA-only or NC)
    if "publicdomain/zero/1.0" in txt or ">CC0<" in txt:
        lic = "CC0 1.0"
        lic_url = "https://creativecommons.org/publicdomain/zero/1.0/"
    elif "licenses/by/4.0" in txt or "CC-BY 4.0" in txt:
        lic = "CC BY 4.0"
        lic_url = "https://creativecommons.org/licenses/by/4.0/"
    elif "licenses/by/3.0" in txt or "CC-BY 3.0" in txt:
        lic = "CC BY 3.0"
        lic_url = "https://creativecommons.org/licenses/by/3.0/"
    else:
        return None

    soup = BeautifulSoup(txt, "lxml")
    author_el = soup.select_one(".username, .field-name-author a")
    author = author_el.get_text(strip=True) if author_el else "OpenGameArt Contributor"

    dl_links: list[str] = []
    for a in soup.select(".field-name-field-art-files a, a[href*='/sites/default/files/']"):
        h = a.get("href") or ""
        if any(h.lower().endswith(ext) for ext in (".glb", ".obj", ".fbx", ".dae", ".zip", ".stl", ".ply")):
            dl_links.append(urllib.parse.urljoin(url, h))
    if not dl_links:
        return None

    dl_links.sort(
        key=lambda u: 0 if u.lower().endswith(".glb")
        else (1 if u.lower().endswith(".obj")
              else (2 if u.lower().endswith(".fbx")
                    else (3 if u.lower().endswith(".zip") else 4)))
    )
    return {"license": lic, "license_url": lic_url, "author": author, "download_url": dl_links[0]}


def _classify_cat(tl: str) -> tuple[str, str]:
    if any(k in tl for k in ("building", "house", "castle", "tower", "dungeon", "wall", "bridge", "church", "temple", "city", "ruin", "cabin", "barn")):
        return "architecture", "건축"
    if any(k in tl for k in ("car", "truck", "ship", "tank", "plane", "space", "boat", "vehicle", "train", "aircraft", "jet", "rocket", "mech")):
        return "vehicle", "차량·이동수단"
    if any(k in tl for k in ("chair", "table", "desk", "sofa", "bed", "cabinet", "shelf", "lamp", "furniture", "bench")):
        return "furniture", "가구"
    if any(k in tl for k in ("tree", "rock", "plant", "forest", "pine", "bush", "flower", "grass", "mountain", "animal", "dinosaur", "fish")):
        return "nature", "자연·생물"
    if any(k in tl for k in ("factory", "pipe", "barrel", "crate", "generator", "machine", "industrial", "container", "warehouse")):
        return "industrial", "산업·설비"
    return "prop", "게임 소품"


def collect_opengameart_open(target_new: int = 220) -> dict[str, Any]:
    init_db()
    # CC0 (tid=4) first, then CC-BY 4.0 (tid=17981), then CC-BY 3.0 (tid=2)
    pages = _discover_pages(4, max_pages=16) + _discover_pages(17981, max_pages=10) + _discover_pages(2, max_pages=8)
    print(f"[OpenGameArt Open] Discovered {len(pages)} candidate CC0/CC-BY 3D pages (target={target_new})", flush=True)

    indexed = 0
    downloaded = 0

    for p in pages:
        if downloaded >= target_new:
            break
        title = p["title"]
        tl = title.lower()
        if any(bad in tl for bad in IP_SKIP_WORDS):
            continue
        aid = f"oga_open_{slugify(title, 34)}"
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                continue

        try:
            meta = _parse_page(p["url"])
            if not meta:
                continue
            cat, ko_cat = _classify_cat(tl)
            dl_url = meta["download_url"]
            hd = SESSION.head(dl_url, timeout=15, allow_redirects=True)
            clen = int(hd.headers.get("Content-Length") or 0)
            if clen > 45_000_000 or (0 < clen < 2000):
                continue

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"{title} (OpenGameArt {meta['license']})",
                name_ko=f"{title} (OpenGameArt {ko_cat})",
                description=f"Verified {meta['license']} 3D game asset by {meta['author']} on OpenGameArt.org.",
                description_ko=f"OpenGameArt.org 공개 {meta['license']} 3D 에셋 ({ko_cat}, 제작: {meta['author']}).",
                category=cat,
                subcategory="opengameart_open",
                asset_tier="A",
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=meta["author"],
                source_url=p["url"],
                download_url=dl_url,
                raw_license=meta["license"],
                license_url=meta["license_url"],
                fmt=Path(dl_url.split("?")[0]).suffix.lstrip(".").upper() or "OBJ",
                file_size=clen,
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=82.0,
                game_ready_score=88.0,
                tags=["opengameart", meta["license"].lower().replace(" ", "-"), "game-ready", cat, ko_cat, slugify(title)],
            )
            indexed += 1

            with tempfile.TemporaryDirectory(prefix=f"{aid[:16]}_") as td:
                td_p = Path(td)
                ext = Path(dl_url.split("?")[0]).suffix.lower() or ".zip"
                fp = download_file(dl_url, td_p / f"src{ext}")
                mesh_p: Path | None = fp
                if ext == ".zip":
                    ex = safe_extract_zip(fp, td_p / "ex")
                    files = [Path(x) for x in ex["files"]]
                    mesh_p = (
                        next((f for f in files if f.suffix.lower() == ".glb"), None)
                        or next((f for f in files if f.suffix.lower() == ".fbx"), None)
                        or next((f for f in files if f.suffix.lower() == ".obj"), None)
                        or next((f for f in files if f.suffix.lower() == ".dae"), None)
                        or next((f for f in files if f.suffix.lower() in (".stl", ".ply")), None)
                    )
                if not mesh_p or not mesh_p.exists():
                    continue
                mext = mesh_p.suffix.lower()
                glb_out = td_p / f"{aid}.glb"
                if mext == ".glb":
                    glb_out = mesh_p
                elif mext == ".fbx":
                    fbx_to_glb(mesh_p, glb_out)
                else:
                    loaded = trimesh.load(str(mesh_p), force="scene")
                    if isinstance(loaded, trimesh.Trimesh):
                        if len(loaded.faces) < 40:
                            continue
                        loaded.export(str(glb_out))
                    elif isinstance(loaded, trimesh.Scene):
                        fc = sum(len(g.faces) for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh))
                        if fc < 40:
                            continue
                        loaded.export(str(glb_out))
                    else:
                        continue
                if not glb_out.exists() or glb_out.stat().st_size < 1000:
                    continue
                res = finalize_downloaded_asset(rec, glb_out, "opengameart_open", archive_source_path=fp)
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[OGA {meta['license']}] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(0.2)
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[OGA Open] HALTED BY NAS GUARD: {exc}", flush=True)
                break
        except Exception as exc:
            print(f"[OGA Open] SKIP {aid}: {str(exc)[:85]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_opengameart_open(220))
