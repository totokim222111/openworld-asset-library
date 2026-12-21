"""Expanded Official Babylon.js Assets (CC BY 4.0) & Three.js Curated Models Collector."""
from __future__ import annotations

import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

# Curated high-quality Three.js official GLB models with verified per-model licenses from Three.js repo
THREEJS_EXTRA = [
    ("examples/models/gltf/AVIFTest/forest_house.glb", "Forest Cottage House", "숲속 오두막 건축물", "architecture", "S", "CC BY 4.0", "Three.js / Sketchfab Contributor"),
    ("examples/models/gltf/CarbonFrameBike.glb", "Carbon Frame Road Bicycle", "카본 프레임 로드 바이크", "vehicle", "A", "CC BY 4.0", "Three.js Contributors"),
    ("examples/models/gltf/Flamingo.glb", "Animated Flamingo Bird", "플라밍고 조류 애니메이션", "nature", "A", "CC0 1.0", "Mirada / Three.js"),
    ("examples/models/gltf/Horse.glb", "Animated Running Horse", "달리는 말 애니메이션", "nature", "A", "CC0 1.0", "Mirada / Three.js"),
    ("examples/models/gltf/Parrot.glb", "Animated Tropical Parrot", "열대 앵무새 애니메이션", "nature", "A", "CC0 1.0", "Mirada / Three.js"),
    ("examples/models/gltf/Flower/Flower.glb", "Botanical Flower Specimen", "식물 꽃 3D 모델", "nature", "A", "CC0 1.0", "Three.js Contributors"),
    ("examples/models/gltf/IridescentDishWithOlives.glb", "Ceramic Dish With Olives (PBR)", "도자기 접시와 올리브 소품", "prop", "A", "CC BY 4.0", "Wayfair / Khronos / Three.js"),
    ("examples/models/gltf/LeePerrySmith/LeePerrySmith.glb", "Lee Perry-Smith Photogrammetry Head Scan", "실측 인물 두상 포토그래메트리 스캔", "heritage", "A", "CC BY 3.0", "Lee Perry-Smith (Infinite Realities)"),
]

BABYLON_SKIP_TOKENS = [
    "test", "sphere", "cube", "box", "shadowcatcher", "navmesh", "shaderball", "material",
    "normal", "alpha", "morph", "blend", "rig", "axis", "plane", "grid", "quad", "arrow",
    "debug", "sample", "camera", "dummy", "ground", "snowball", "logo", "text",
]


def _guess_babylon_cat(rel_path: str) -> tuple[str, str, str]:
    pl = rel_path.lower()
    if "building" in pl or "road" in pl or "cornell" in pl or "house" in pl or "room" in pl:
        return "architecture", "S", "건축·공간 모듈"
    if "car" in pl or "wheel" in pl or "ship" in pl or "plane" in pl or "boat" in pl or "truck" in pl or "space" in pl:
        return "vehicle", "A", "차량·기계"
    if "fish" in pl or "bee" in pl or "shark" in pl or "bird" in pl or "tree" in pl or "rock" in pl or "underwater" in pl or "snow" in pl or "plant" in pl:
        return "nature", "A", "자연·생물"
    if "lamp" in pl or "light" in pl or "chair" in pl or "sofa" in pl or "table" in pl or "furniture" in pl:
        return "furniture", "A", "가구·조명"
    if "barrel" in pl or "fan" in pl or "factory" in pl or "engine" in pl or "pipe" in pl or "industrial" in pl:
        return "industrial", "A", "산업시설"
    return "prop", "A", "3D 소품"


def collect_threejs_and_babylon_expanded(babylon_limit: int = 24) -> dict[str, Any]:
    init_db()
    downloaded = 0

    # 1. Three.js curated extra GLBs
    for rel, name, name_ko, cat, tier, lic, author in THREEJS_EXTRA:
        aid = f"threejs_{slugify(Path(rel).stem, 32)}"
        url = f"https://raw.githubusercontent.com/mrdoob/three.js/dev/{urllib.parse.quote(rel, safe='/')}"
        src_url = f"https://github.com/mrdoob/three.js/blob/dev/{urllib.parse.quote(rel, safe='/')}"
        rec = register_indexed_asset(
            asset_id=aid,
            name=name,
            name_ko=name_ko,
            description=f"Official Three.js curated 3D GLB asset ({name}).",
            description_ko=f"Three.js 공식 큐레이션 PBR 3D 에셋 ({name_ko}).",
            category=cat,
            subcategory="threejs_curated",
            asset_tier=tier,
            country="INTL",
            region="Global",
            provider="Three.js Official Model Library",
            source_id="intl_threejs_models",
            author=author,
            source_url=src_url,
            download_url=url,
            raw_license=lic,
            fmt="GLB",
            has_texture=True,
            has_pbr=True,
            quality_score=90.0,
            game_ready_score=91.0,
            tags=["threejs", "glb", "pbr", cat, slugify(name)],
        )
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                continue
        try:
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                dst = download_file(url, Path(td) / Path(rel).name)
                res = finalize_downloaded_asset(rec, dst, "intl_threejs_models")
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[ThreeJS+ {rec['license_bucket']}] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[ThreeJS+] SKIP {aid}: {str(exc)[:90]}", flush=True)

    # 2. Babylon.js Assets tree scan (CC BY 4.0)
    try:
        tree = SESSION.get("https://api.github.com/repos/BabylonJS/Assets/git/trees/master?recursive=1", timeout=25).json().get("tree", [])
    except Exception:
        tree = []

    bab_cands = []
    for node in tree:
        p = node.get("path", "")
        sz = int(node.get("size") or 0)
        if not p.startswith("meshes/") or not p.lower().endswith(".glb"):
            continue
        if sz < 45_000 or sz > 25_000_000:
            continue
        pl = p.lower()
        if any(tok in pl for tok in BABYLON_SKIP_TOKENS):
            continue
        bab_cands.append((p, sz))

    # Prefer rich scenes & architectural modules first
    bab_cands.sort(key=lambda x: ("building" in x[0].lower() or "underwater" in x[0].lower() or "scene" in x[0].lower(), x[1]), reverse=True)

    bab_dl = 0
    for rel, sz in bab_cands:
        if bab_dl >= babylon_limit:
            break
        stem = Path(rel).stem
        parent_hint = Path(rel).parent.name
        aid = f"babylon_{slugify(parent_hint + '_' + stem if parent_hint != 'meshes' else stem, 36)}"
        pretty = stem.replace("_", " ").replace("-", " ").strip().title()
        cat, tier, ko_cat = _guess_babylon_cat(rel)
        url = f"https://raw.githubusercontent.com/BabylonJS/Assets/master/{urllib.parse.quote(rel, safe='/')}"
        src_url = f"https://github.com/BabylonJS/Assets/blob/master/{urllib.parse.quote(rel, safe='/')}"

        rec = register_indexed_asset(
            asset_id=aid,
            name=f"Babylon {pretty}",
            name_ko=f"{pretty} (Babylon.js {ko_cat})",
            description=f"Official Babylon.js PBR 3D asset ({rel}, CC BY 4.0).",
            description_ko=f"Babylon.js 공식 오픈 3D 에셋 ({pretty}, CC BY 4.0).",
            category=cat,
            subcategory=slugify(parent_hint, 24),
            asset_tier=tier,
            country="INTL",
            region="Global",
            provider="Babylon.js Official Assets",
            source_id="intl_babylonjs_assets",
            author="Babylon.js Contributors",
            source_url=src_url,
            download_url=url,
            raw_license="CC BY 4.0",
            fmt="GLB",
            file_size=sz,
            has_texture=True,
            has_pbr=True,
            quality_score=87.0,
            game_ready_score=89.0,
            tags=["babylonjs", "glb", "pbr", "cc-by", cat, slugify(stem)],
        )
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                continue
        try:
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                dst = download_file(url, Path(td) / Path(rel).name)
                res = finalize_downloaded_asset(rec, dst, "intl_babylonjs_assets")
                if res.get("status") == "verified":
                    bab_dl += 1
                    downloaded += 1
                    print(f"[Babylon+ CC-BY] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[Babylon+] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_threejs_and_babylon_expanded(24))
