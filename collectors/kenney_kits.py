"""Kenney.nl All-50 Official CC0 Modular 3D Game Kits Collector (https://kenney.nl/assets/category:3D).

Uses Kenney's official zero-login JSON download-link endpoint (`/download-link/<hex_id>`)
to download all 50 official CC0 1.0 3D asset kits, extracts clean modular GLB models
(filtering out degenerate/tiny primitives), optimizes to WEB/VR/COLLISION GLBs,
and routes strictly into the `cc0` bucket.
"""
from __future__ import annotations

import re
import tempfile
import time
from pathlib import Path
from typing import Any

import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db

PROVIDER = "Kenney.nl"
SOURCE_ID = "intl_kenney_3d"

# Curated category, tier, Korean label & tags per Kenney 3D kit slug
KIT_META: dict[str, tuple[str, str, str, list[str]]] = {
    "city-kit-commercial": ("architecture", "S", "상업 도심 건축 모듈", ["city", "urban", "building", "commercial", "skyscraper", "도시", "건축", "상업"]),
    "city-kit-industrial": ("industrial", "S", "산업시설 공장 모듈", ["industrial", "factory", "warehouse", "backrooms", "산업시설", "폐공장", "백룸"]),
    "city-kit-suburban": ("architecture", "S", "교외 주택 건축 모듈", ["suburban", "house", "residential", "neighborhood", "주택", "마을", "건축"]),
    "city-kit-roads": ("architecture", "A", "도시 도로·교차로 모듈", ["road", "street", "bridge", "highway", "urban", "도로", "거리"]),
    "building-kit": ("architecture", "S", "모듈형 도심 빌딩 키트", ["building", "modular", "architecture", "facade", "빌딩", "건축"]),
    "modular-buildings": ("architecture", "S", "모듈형 클래식 건축 키트", ["building", "modular", "european", "architecture", "건축", "유럽"]),
    "retro-urban-kit": ("architecture", "S", "레트로 도심 거리 모듈", ["retro", "urban", "1990s", "street", "city", "레트로", "거리", "1992"]),
    "factory-kit": ("industrial", "S", "자동화 공장·설비 모듈", ["factory", "conveyor", "machine", "industrial", "공장", "산업기계"]),
    "castle-kit": ("heritage", "S", "중세 유럽 성채 모듈", ["castle", "medieval", "fortress", "europe", "tower", "중세", "성채", "유럽"]),
    "fantasy-town-kit": ("heritage", "S", "유럽 중세 판타지 마을 모듈", ["medieval", "village", "town", "timber", "fantasy", "중세", "마을", "유럽"]),
    "retro-fantasy-kit": ("heritage", "A", "레트로 판타지 건축·유적 모듈", ["fantasy", "medieval", "ruins", "dungeon", "판타지", "유적"]),
    "graveyard-kit": ("architecture", "A", "고딕 묘지·철책·예배당 모듈", ["graveyard", "gothic", "horror", "crypt", "fence", "묘지", "고딕"]),
    "mini-dungeon": ("architecture", "A", "던전·지하통로 모듈", ["dungeon", "underground", "corridor", "medieval", "던전", "지하공간"]),
    "modular-cave-kit": ("nature", "S", "동굴·지하 암반 모듈", ["cave", "cavern", "underground", "rock", "cliff", "동굴", "지하공간"]),
    "nature-kit": ("nature", "A", "자연환경 수목·바위 모듈", ["nature", "forest", "tree", "pine", "rock", "숲", "나무", "바위"]),
    "mini-forest": ("nature", "A", "미니 숲·자연 지형 모듈", ["forest", "tree", "nature", "woods", "숲", "자연"]),
    "car-kit": ("vehicle", "A", "도심 차량·택시·트럭 모듈", ["vehicle", "car", "taxi", "truck", "van", "webxr", "차량", "자동차"]),
    "racing-kit": ("vehicle", "A", "레이싱카·서킷 트랙 모듈", ["racing", "car", "vehicle", "track", "motorsport", "레이싱", "차량"]),
    "coaster-kit": ("vehicle", "A", "롤러코스터·테마파크 모듈", ["coaster", "theme-park", "track", "ride", "테마파크"]),
    "watercraft-pack": ("vehicle", "A", "선박·보트·해양 이동수단", ["ship", "boat", "watercraft", "harbor", "선박", "보트"]),
    "train-kit": ("vehicle", "A", "열차·기관차·철도 모듈", ["train", "locomotive", "railway", "station", "열차", "철도"]),
    "space-kit": ("vehicle", "S", "우주선·우주기지·SF 모듈", ["space", "spaceship", "scifi", "moonbase", "rover", "우주선", "우주"]),
    "furniture-kit": ("furniture", "A", "실내·사무실 가구 모듈", ["furniture", "interior", "office", "desk", "chair", "sofa", "가구", "사무실", "실내"]),
    "food-kit": ("prop", "A", "음식·식기·카페 소품", ["food", "kitchen", "restaurant", "dining", "prop", "음식", "소품"]),
    "mini-shop": ("prop", "A", "상점·진열대·리테일 소품", ["shop", "store", "market", "shelf", "retail", "상점", "진열대"]),
    "mini-arcade": ("prop", "A", "아케이드 게임기·오락실 소품", ["arcade", "retro", "cabinet", "gaming", "1990s", "오락실", "레트로"]),
    "mini-arena": ("architecture", "A", "경기장·아레나 모듈", ["arena", "stadium", "sport", "경기장"]),
    "mini-skate": ("prop", "A", "스케이트파크 램프·소품", ["skatepark", "ramp", "urban", "street", "스케이트"]),
    "minigolf-kit": ("prop", "A", "미니골프 코스·장애물 모듈", ["golf", "course", "sport", "레저"]),
    "survival-kit": ("prop", "A", "생존·캠핑·야외 장비 소품", ["survival", "camping", "tent", "campfire", "tool", "캠핑", "생존"]),
    "blaster-kit": ("prop", "A", "SF 블래스터·장비 소품", ["scifi", "blaster", "equipment", "prop", "장비"]),
    "pirate-kit": ("heritage", "A", "해적선·항구·대포 모듈", ["pirate", "ship", "harbor", "cannon", "해적", "선박"]),
    "holiday-kit": ("prop", "A", "시즌 장식·겨울 소품", ["holiday", "winter", "tree", "decoration", "소품"]),
    "marble-kit": ("prop", "A", "마블 트랙·기구 모듈", ["track", "marble", "modular", "장치"]),
    "brick-kit": ("prop", "A", "모듈형 브릭·블록 키트", ["brick", "modular", "block", "블록"]),
    "hexagon-kit": ("nature", "A", "육각 타일 지형·전략맵 모듈", ["hexagon", "terrain", "tile", "map", "지형"]),
    "prototype-kit": ("architecture", "B", "레벨 프로토타이핑 블록아웃 모듈", ["prototype", "greybox", "level-design", "modular", "블록아웃"]),
    "animated-characters-protagonists": ("prop", "A", "애니메이션 캐릭터(주인공)", ["character", "animated", "rigged", "캐릭터"]),
    "animated-characters-retro": ("prop", "A", "레트로 애니메이션 캐릭터", ["character", "retro", "animated", "캐릭터"]),
    "animated-characters-survivors": ("prop", "A", "생존자 애니메이션 캐릭터", ["character", "survivor", "animated", "캐릭터"]),
    "blocky-characters": ("prop", "A", "블록 스타일 캐릭터", ["character", "stylized", "캐릭터"]),
    "mini-characters": ("prop", "A", "미니멀 캐릭터 모듈", ["character", "stylized", "캐릭터"]),
    "cube-pets": ("nature", "A", "스타일라이즈드 동물 펫", ["animal", "pet", "creature", "동물"]),
}

# Prioritized kit order so highest-impact S/A architectural, city, industrial, vehicle, furniture & nature packs run first
PRIORITY_SLUGS = [
    "city-kit-commercial", "city-kit-industrial", "city-kit-suburban", "city-kit-roads",
    "retro-urban-kit", "factory-kit", "building-kit", "modular-buildings",
    "castle-kit", "fantasy-town-kit", "retro-fantasy-kit", "graveyard-kit",
    "modular-cave-kit", "nature-kit", "mini-forest", "mini-dungeon",
    "furniture-kit", "mini-shop", "mini-arcade", "food-kit", "survival-kit",
    "car-kit", "racing-kit", "space-kit", "coaster-kit", "mini-arena", "mini-skate",
    "blaster-kit", "holiday-kit", "minigolf-kit", "marble-kit", "hexagon-kit",
    "prototype-kit", "brick-kit", "cube-pets",
]


def discover_all_kenney_3d_slugs() -> list[str]:
    found: list[str] = []
    for pg in range(1, 6):
        url = "https://kenney.nl/assets/category:3D" if pg == 1 else f"https://kenney.nl/assets/category:3D/page:{pg}"
        try:
            r = SESSION.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            if not r.ok:
                break
            slugs = sorted(set(re.findall(r"href=['\"](?:https://kenney\.nl)?/assets/([a-z0-9-]+)['\"]", r.text)))
            fresh = [s for s in slugs if s not in ("random", "series", "category") and s not in found]
            if not fresh:
                break
            found.extend(fresh)
        except Exception:
            break
    # Order by PRIORITY_SLUGS first, then remaining discovered slugs
    ordered = [s for s in PRIORITY_SLUGS if s in found]
    ordered.extend(s for s in found if s not in ordered)
    return ordered


def resolve_kenney_signed_zip(slug: str) -> str:
    """Resolve official signed ZIP URL via Kenney's public `/download-link/<hex>` JSON endpoint."""
    page_url = f"https://kenney.nl/assets/{slug}"
    hex_id = f"assets/{slug}".encode("utf-8").hex()
    r = SESSION.get(
        f"https://kenney.nl/download-link/{hex_id}",
        timeout=20,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Referer": page_url,
            "Accept": "application/json",
        },
    )
    if not r.ok:
        # Fallback: inspect page HTML for explicit data-download-id
        pr = SESSION.get(page_url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        m = re.search(r"data-download-id=['\"]([0-9a-f]+)['\"]", pr.text)
        if not m:
            return ""
        r = SESSION.get(
            f"https://kenney.nl/download-link/{m.group(1)}",
            timeout=20,
            headers={"User-Agent": "Mozilla/5.0", "Referer": page_url},
        )
        if not r.ok:
            return ""
    data = r.json()
    return str(data.get("url") or "")


def _glb_face_count(glb_path: Path) -> int:
    try:
        loaded = trimesh.load(str(glb_path), force="scene")
        if isinstance(loaded, trimesh.Trimesh):
            return len(loaded.faces)
        if isinstance(loaded, trimesh.Scene):
            return sum(len(g.faces) for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh))
    except Exception:
        return 0
    return 0


def index_and_collect_kenney(max_kits: int = 45, max_per_kit: int = 42, target_total: int = 1400) -> dict[str, Any]:
    init_db()
    slugs = discover_all_kenney_3d_slugs()
    print(f"[Kenney CC0] Discovered {len(slugs)} official 3D kits (collecting up to {max_kits} kits / {target_total} models)", flush=True)

    indexed = 0
    downloaded = 0
    kits_done = 0

    for slug in slugs[:max_kits]:
        if downloaded >= target_total:
            break
        cat, tier, ko_label, tags = KIT_META.get(
            slug,
            ("prop", "A", f"Kenney 3D 모듈 ({slug})", ["kenney", "modular", "3d", slug]),
        )
        page_url = f"https://kenney.nl/assets/{slug}"
        try:
            zurl = resolve_kenney_signed_zip(slug)
            if not zurl:
                print(f"[Kenney] SKIP (no signed zip): {slug}", flush=True)
                continue

            with tempfile.TemporaryDirectory(prefix=f"kenney_{slug[:16]}_") as td:
                td_p = Path(td)
                zp = td_p / f"{slug}.zip"
                with SESSION.get(
                    zurl,
                    stream=True,
                    timeout=90,
                    headers={"User-Agent": "Mozilla/5.0", "Referer": page_url},
                ) as resp:
                    resp.raise_for_status()
                    with open(zp, "wb") as f:
                        for chunk in resp.iter_content(chunk_size=1 << 16):
                            if chunk:
                                f.write(chunk)

                if zp.stat().st_size < 1000:
                    continue
                ex = safe_extract_zip(zp, td_p / "ex")
                # Prefer GLB format folder; deduplicate by filename stem (case-insensitive)
                raw_glbs = [Path(p) for p in ex["files"] if Path(p).suffix.lower() == ".glb"]
                if not raw_glbs:
                    print(f"[Kenney] No GLBs in {slug} ({len(ex['files'])} files)", flush=True)
                    continue

                by_stem: dict[str, Path] = {}
                for g in sorted(raw_glbs, key=lambda p: p.stat().st_size, reverse=True):
                    st_lo = g.stem.lower()
                    if st_lo not in by_stem:
                        by_stem[st_lo] = g

                # Sort richest/largest GLBs first so buildings, hero vehicles, trees, furniture come before tiny pegs
                candidates = sorted(by_stem.values(), key=lambda p: p.stat().st_size, reverse=True)
                kit_ok = 0

                for g in candidates:
                    if kit_ok >= max_per_kit or downloaded >= target_total:
                        break
                    aid = f"kenney_{slugify(slug, 18)}_{slugify(g.stem, 24)}"
                    with get_conn() as conn:
                        cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                        if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                            kit_ok += 1
                            continue

                    faces = _glb_face_count(g)
                    if faces < 28:
                        continue

                    pretty_piece = g.stem.replace("-", " ").replace("_", " ").strip().title()
                    pretty_kit = slug.replace("-", " ").title()
                    rec = register_indexed_asset(
                        asset_id=aid,
                        name=f"Kenney {pretty_kit} — {pretty_piece}",
                        name_ko=f"{ko_label} — {pretty_piece}",
                        description=f"Official Kenney.nl CC0 1.0 modular game-ready 3D GLB model from {pretty_kit} ({pretty_piece}). Zero attribution required.",
                        description_ko=f"Kenney.nl 공식 CC0 1.0 모듈형 게임 레디 3D GLB 에셋 ({ko_label} · {pretty_piece}).",
                        category=cat,
                        subcategory=slug,
                        asset_tier=tier,
                        country="NL",
                        region="Europe",
                        location="Netherlands (Kenney.nl Open Studio)",
                        provider=PROVIDER,
                        source_id=SOURCE_ID,
                        author="Kenney Vleugels (Kenney.nl)",
                        source_url=page_url,
                        download_url=page_url,
                        raw_license="CC0 1.0",
                        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                        fmt="GLB",
                        file_size=g.stat().st_size,
                        has_texture=True,
                        has_pbr=True,
                        real_world_scale=True,
                        quality_score=87.0,
                        game_ready_score=97.0,
                        tags=list(dict.fromkeys(tags + ["kenney", "cc0", "modular", "game-ready", "webxr", slugify(g.stem)])),
                    )
                    indexed += 1

                    res = finalize_downloaded_asset(rec, g, "kenney_cc0", archive_source_path=g)
                    if res.get("status") == "verified":
                        kit_ok += 1
                        downloaded += 1

                kits_done += 1
                print(f"[Kenney CC0] Kit {kits_done}/{min(len(slugs), max_kits)} '{slug}' -> +{kit_ok} models (total={downloaded}/{target_total})", flush=True)
                time.sleep(0.4)
        except RuntimeError as exc:
            if "NAS_QUOTA_GUARD" in str(exc):
                print(f"[Kenney CC0] HALTED BY NAS GUARD: {exc}", flush=True)
                break
            print(f"[Kenney CC0] ERR {slug}: {str(exc)[:100]}", flush=True)
        except Exception as exc:
            print(f"[Kenney CC0] ERR {slug}: {str(exc)[:100]}", flush=True)

    return {"kits_processed": kits_done, "indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_kenney())
