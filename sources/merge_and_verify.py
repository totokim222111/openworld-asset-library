"""Merge all 4 regional global source JSON files and run live async HTTP verification."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from owal_config import LOCAL_ROOT
from sources.verify_sources import verify_all


def main() -> None:
    src_dir = LOCAL_ROOT / "sources"
    parts = [
        src_dir / "part_asia.json",
        src_dir / "part_europe.json",
        src_dir / "part_americas.json",
        src_dir / "part_oceania_africa_global.json",
    ]
    merged = []
    # Also add Three.js & Babylon.js official open asset repositories
    extra = [
        {
            "source_id": "intl_threejs_models",
            "name": "Three.js Official Example 3D Models",
            "name_local": "Three.js Official Models",
            "region": "Global",
            "country": "INTL",
            "category": "game_assets",
            "official_url": "https://github.com/mrdoob/three.js/tree/dev/examples/models/gltf",
            "download_or_api_url": "https://api.github.com/repos/mrdoob/three.js/contents/examples/models/gltf",
            "formats": ["GLB", "GLTF"],
            "license_claimed": "CC BY 4.0",
            "requires_login": False,
            "has_api": True,
            "notes": "Curated WebGL/Three.js showcase GLB models including LittlestTokyo (CC BY 4.0), PrimaryIonDrive (CC BY 4.0), RobotExpressive (CC0), Nefertiti (CC BY-SA 4.0).",
        },
        {
            "source_id": "intl_babylonjs_assets",
            "name": "Babylon.js Official Open 3D Assets",
            "name_local": "Babylon.js Official Assets",
            "region": "Global",
            "country": "INTL",
            "category": "game_assets",
            "official_url": "https://github.com/BabylonJS/Assets",
            "download_or_api_url": "https://api.github.com/repos/BabylonJS/Assets/contents/meshes",
            "formats": ["GLB", "GLTF", "HDR", "ENV"],
            "license_claimed": "CC BY 4.0",
            "requires_login": False,
            "has_api": True,
            "notes": "Official Babylon.js open 3D GLB assets including Pirate Fort, Cannon, Vintage Fan, Aerobatic Plane, Exploding Barrel, Candle Stand under CC BY 4.0.",
        },
    ]
    for p in parts:
        if p.exists():
            merged.extend(json.loads(p.read_text(encoding="utf-8")))
    merged.extend(extra)

    raw_out = src_dir / "global_sources_raw.json"
    ver_out = src_dir / "global_sources_verified.json"
    raw_out.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    asyncio.run(verify_all(raw_out, ver_out))


if __name__ == "__main__":
    main()
