"""Central configuration loader for OpenWorld Asset Library."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = PROJECT_ROOT / "config.json"


def load_config() -> dict[str, Any]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if os.environ.get("OWAL_NAS_ROOT"):
        cfg["nas_root"] = os.environ["OWAL_NAS_ROOT"]
    if os.environ.get("OWAL_DB_PATH"):
        cfg["db_path"] = os.environ["OWAL_DB_PATH"]
    return cfg


CFG = load_config()
LOCAL_ROOT = Path(CFG["local_root"])
NAS_ROOT = Path(CFG["nas_root"].replace("/", "\\")) if os.name == "nt" and CFG["nas_root"].startswith("//") else Path(CFG["nas_root"])
DB_PATH = Path(CFG["db_path"])


def nas_available() -> bool:
    try:
        return NAS_ROOT.exists() and os.access(str(NAS_ROOT), os.W_OK)
    except OSError:
        return False


def get_policy(category: str) -> dict[str, Any]:
    policies = CFG["optimization_policies"]
    key = (category or "prop").lower()
    if key in policies:
        return policies[key]
    mapping = {
        "building": "architecture",
        "castle": "heritage",
        "palace": "heritage",
        "monument": "heritage",
        "artifact": "heritage",
        "statue": "heritage",
        "sculpture": "heritage",
        "archaeology": "heritage",
        "tree": "nature",
        "plant": "nature",
        "rock": "nature",
        "terrain": "nature",
        "animal": "nature",
        "car": "vehicle",
        "ship": "vehicle",
        "aircraft": "vehicle",
        "spacecraft": "vehicle",
        "machinery": "industrial",
        "factory": "industrial",
        "texture": "pbr_material",
        "material": "pbr_material",
        "city": "city_tile",
    }
    return policies.get(mapping.get(key, "prop"), policies["prop"])
