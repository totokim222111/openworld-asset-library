"""Kenney CC0 Modular 3D Game Kits Collector (https://kenney.nl/assets — 100% CC0 1.0).

Downloads official zero-login CC0 modular 3D packs (Commercial City, Industrial City, Castle, Nature, Vehicles, Furniture)
and extracts curated production-ready GLB models for our library and 4 Three.js Demo Worlds.
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "Kenney.nl"
SOURCE_ID = "intl_kenney_3d"

KENNEY_KITS = [
    {
        "slug": "city-kit-commercial",
        "page": "https://kenney.nl/assets/city-kit-commercial",
        "category": "architecture",
        "tier": "S",
        "ko_label": "상업 도심 건축 모듈",
        "tags": ["city", "urban", "building", "commercial", "street", "japan", "night", "도시", "건축", "야간"],
        "pick_patterns": ["building-skyscraper", "building-a", "building-b", "building-c", "building-d", "building-e"],
        "max_pick": 5,
    },
    {
        "slug": "city-kit-industrial",
        "page": "https://kenney.nl/assets/city-kit-industrial",
        "category": "industrial",
        "tier": "S",
        "ko_label": "산업시설 공장 모듈",
        "tags": ["industrial", "factory", "warehouse", "abandoned", "backrooms", "chimney", "산업시설", "폐공장", "백룸"],
        "pick_patterns": ["building-a", "building-b", "building-c", "chimney-large", "detail-tank"],
        "max_pick": 5,
    },
    {
        "slug": "castle-kit",
        "page": "https://kenney.nl/assets/castle-kit",
        "category": "heritage",
        "tier": "S",
        "ko_label": "유럽 중세 성채 모듈",
        "tags": ["castle", "medieval", "fortress", "europe", "tower", "wall", "gate", "중세", "성채", "유럽"],
        "pick_patterns": ["tower-square-build-a", "tower-hexagon-base", "gatehouse", "wall-doorway", "bridge-draw"],
        "max_pick": 5,
    },
    {
        "slug": "nature-kit",
        "page": "https://kenney.nl/assets/nature-kit",
        "category": "nature",
        "tier": "A",
        "ko_label": "자연환경 수목·암석 모듈",
        "tags": ["nature", "forest", "tree", "pine", "oak", "rock", "boulder", "나무", "숲", "바위"],
        "pick_patterns": ["tree_pineDefaultA", "tree_oak", "tree_detailed", "rock_largeA", "cliff_large_rock"],
        "max_pick": 5,
    },
    {
        "slug": "car-kit",
        "page": "https://kenney.nl/assets/car-kit",
        "category": "vehicle",
        "tier": "A",
        "ko_label": "WebXR 저폴리곤 차량",
        "tags": ["vehicle", "car", "taxi", "sedan", "truck", "van", "webxr", "차량", "자동차"],
        "pick_patterns": ["taxi", "sedan", "police", "delivery", "van"],
        "max_pick": 5,
    },
    {
        "slug": "furniture-kit",
        "page": "https://kenney.nl/assets/furniture-kit",
        "category": "furniture",
        "tier": "A",
        "ko_label": "실내·사무실 가구 모듈",
        "tags": ["furniture", "office", "desk", "chair", "lamp", "cabinet", "interior", "가구", "사무실"],
        "pick_patterns": ["desk", "chairDesk", "bookcaseOpen", "loungeSofa", "lampRoundFloor"],
        "max_pick": 4,
    },
]


def resolve_kenney_zip(page_url: str) -> str:
    r = SESSION.get(page_url, timeout=25)
    r.raise_for_status()
    m = re.search(r'https?://kenney\.nl/media/pages/assets/[^"\'\s>]+\.zip', r.text)
    return m.group(0) if m else ""


def index_and_collect_kenney() -> dict[str, Any]:
    init_db()
    indexed = 0
    downloaded = 0

    for kit in KENNEY_KITS:
        try:
            zurl = resolve_kenney_zip(kit["page"])
            if not zurl:
                print(f"[Kenney] Could not locate zip URL on {kit['page']}")
                continue

            with tempfile.TemporaryDirectory(prefix=f"kenney_{kit['slug']}_") as td:
                td_p = Path(td)
                zp = download_file(zurl, td_p / f"{kit['slug']}.zip")
                ex = safe_extract_zip(zp, td_p / "ex")
                glb_files = sorted([Path(p) for p in ex["files"] if Path(p).suffix.lower() == ".glb"])
                if not glb_files:
                    continue

                # Index up to 25 modular pieces per kit into DB
                for g in glb_files[:25]:
                    aid = f"kenney_{slugify(kit['slug'], 18)}_{slugify(g.stem, 24)}"
                    register_indexed_asset(
                        asset_id=aid,
                        name=f"Kenney {kit['slug'].replace('-', ' ').title()} - {g.stem}",
                        name_ko=f"{kit['ko_label']} ({g.stem})",
                        description=f"Modular CC0 game-ready 3D asset from Kenney {kit['slug']} pack.",
                        description_ko=f"Kenney CC0 모듈형 3D 게임 에셋 ({kit['ko_label']} · {g.stem}).",
                        category=kit["category"],
                        subcategory=kit["slug"],
                        asset_tier=kit["tier"],
                        country="NL",
                        region="Europe",
                        provider=PROVIDER,
                        source_id=SOURCE_ID,
                        author="Kenney Vleugels (Kenney.nl)",
                        source_url=kit["page"],
                        download_url=zurl,
                        raw_license="CC0 1.0",
                        fmt="GLB",
                        file_size=g.stat().st_size,
                        has_texture=True,
                        has_pbr=True,
                        real_world_scale=True,
                        quality_score=84.0,
                        game_ready_score=96.0,
                        tags=kit["tags"] + ["kenney", "cc0", "modular", "lowpoly", slugify(g.stem)],
                    )
                    indexed += 1

                # Select curated pieces to fully optimize + archive + publish
                picked: list[Path] = []
                for pat in kit["pick_patterns"]:
                    match = next((g for g in glb_files if pat.lower() in g.stem.lower() and g not in picked), None)
                    if match:
                        picked.append(match)
                for g in glb_files:
                    if len(picked) >= kit["max_pick"]:
                        break
                    if g not in picked and "detail" not in g.stem.lower():
                        picked.append(g)

                for g in picked[: kit["max_pick"]]:
                    aid = f"kenney_{slugify(kit['slug'], 18)}_{slugify(g.stem, 24)}"
                    with get_conn() as conn:
                        row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                        if not row:
                            continue
                        if row["download_status"] == "verified":
                            downloaded += 1
                            continue
                        rec = dict(row)
                    res = finalize_downloaded_asset(rec, g, f"kenney_{kit['slug']}")
                    if res.get("status") == "verified":
                        downloaded += 1
                    print(f"[Kenney CC0] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[Kenney] ERR {kit['slug']}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_kenney())
