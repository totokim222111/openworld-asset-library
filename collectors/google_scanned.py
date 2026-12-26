"""Google Scanned Objects (GSO) Collector via Gazebo Fuel Official API — CC BY 4.0 Photogrammetry Scans."""
from __future__ import annotations

import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Google Research (Google Scanned Objects)"
SOURCE_ID = "google_scanned_objects"
FUEL_LIST_URL = "https://fuel.gazebosim.org/1.0/GoogleResearch/models"

PREFERRED_GSO = [
    "chair", "lamp", "kettle", "toaster", "coffee", "teapot", "vase", "mug", "bowl", "shoe", "boot",
    "backpack", "bag", "camera", "speaker", "keyboard", "mouse", "phone", "laptop", "clock", "bottle",
    "box", "tool", "hammer", "wrench", "pot", "pan", "plant", "figurine", "sculpture", "helmet", "hat",
]


GSO_SKIP_WORDS = (
    "tampon", "stool_softener", "laxative", "diaper", "sanitary", "kotex", "suppositor", "feminine",
    # Commercial entertainment IP / branded characters / blank white cosmetic boxes
    "marvel", "avengers", "thor", "spider", "iron_man", "captain_america", "hulk", "deadpool",
    "nintendo", "mario", "luigi", "yoshi", "pokemon", "pikachu", "zelda", "kirby", "amiibo", "3ds",
    "lego", "transformer", "optimus", "bumblebee", "tmnt", "ninja_turtle", "star_wars", "darth",
    "superman", "batman", "dc_comics", "justice_league", "disney", "mickey", "minnie", "frozen",
    "barbie", "persona", "xbox", "playstation", "ubisoft", "tetris", "sonic", "minecraft", "halo",
    "funko", "hot_wheels", "nerf", "hasbro", "mattel", "playmobil", "peppa", "paw_patrol",
    "snoopy", "garfield", "hello_kitty", "sanrio", "my_little_pony", "thomas_and_friends",
    "sesame_street", "perricone", "granimals",
)

def index_and_collect_gso(pages: int = 4, download_limit: int = 12) -> dict[str, Any]:
    init_db()
    all_models: list[dict[str, Any]] = []
    for p in range(1, pages + 1):
        r = SESSION.get(f"{FUEL_LIST_URL}?page={p}&per_page=50", timeout=25)
        if not r.ok:
            break
        batch = r.json()
        if not batch:
            break
        all_models.extend(batch)

    indexed = 0
    scored: list[tuple[int, dict[str, Any]]] = []
    with get_conn() as conn:
        for m in all_models:
            name = m.get("name") or ""
            if not name:
                continue
            enc = urllib.parse.quote(name, safe="")
            aid = f"gso_{slugify(name, 42)}"
            dl_url = f"https://fuel.gazebosim.org/1.0/GoogleResearch/models/{enc}/tip/{enc}.zip"
            src_url = f"https://app.gazebosim.org/GoogleResearch/fuel/models/{enc}"
            desc = m.get("description") or f"High-resolution real-world photogrammetry 3D scan by Google Research ({name})."
            tags = [t.lower() for t in (m.get("tags") or [])] + ["google-scanned-objects", "photogrammetry", "cc-by", "scan", "생활용품", "실측"]
            cat = "furniture" if any(k in name.lower() for k in ["chair", "table", "lamp", "stool", "clock"]) else "prop"
            rec = register_indexed_asset(
                asset_id=aid,
                name=name.replace("_", " "),
                name_ko=f"{name.replace('_', ' ')} (Google 실측 스캔)",
                description=desc,
                description_ko=f"Google Research 고해상도 포토그래메트리 실측 3D 스캔 ({name}).",
                category=cat,
                subcategory="photogrammetry_prop",
                asset_tier="A",
                country="US",
                region="North America",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="Google Research",
                source_url=src_url,
                download_url=dl_url,
                raw_license="CC BY 4.0",
                fmt="OBJ",
                file_size=int(m.get("filesize") or 0),
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=87.0,
                game_ready_score=84.0,
                tags=list(set(tags)),
                conn=conn,
            )
            indexed += 1
            bonus = sum(1 for k in PREFERRED_GSO if k in name.lower())
            scored.append((bonus, rec))

    scored.sort(key=lambda x: x[0], reverse=True)
    downloaded = 0
    for _, rec in scored[:download_limit]:
        aid = rec["asset_id"]
        if any(bad in aid.lower() for bad in GSO_SKIP_WORDS):
            continue
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    downloaded += 1
                    continue
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                zp = download_file(rec["download_url"], Path(td) / f"{aid}.zip")
                res = finalize_downloaded_asset(rec, zp, "google_scanned_objects", archive_source_path=zp)
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[GSO CC-BY] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[GSO CC-BY] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_gso())
