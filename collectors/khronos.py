"""Khronos Group glTF Sample Assets Collector (CC0, CC BY 4.0, CC BY-SA 4.0 — Verified Reference PBR Assets)."""
from __future__ import annotations

import re
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Khronos Group glTF Sample Assets"
SOURCE_ID = "khronos_gltf_samples"
INDEX_URL = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/model-index.json"
RAW_MODELS = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/"
BLOB_MODELS = "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/"

# Curated high-craft production/reference PBR models spanning CC0, CC BY 4.0, AND CC BY-SA 4.0!
CURATED_MODELS = [
    ("DamagedHelmet", "prop", "A", "손상된 SF 헬멧 (PBR)"),
    ("FlightHelmet", "prop", "A", "항공 비행 헬멧"),
    ("AntiqueCamera", "prop", "A", "앤티크 카메라"),
    ("Lantern", "prop", "A", "빈티지 가로등 랜턴"),
    ("SciFiHelmet", "prop", "A", "SF 기계 헬멧"),
    ("BoomBox", "prop", "A", "빈티지 붐박스 오디오"),
    ("ToyCar", "vehicle", "A", "클래식 모형 자동차"),
    ("SheenChair", "furniture", "A", "패브릭 의자 (Sheen PBR)"),
    ("GlamVelvetSofa", "furniture", "A", "벨벳 소파"),
    ("CommercialRefrigerator", "industrial", "A", "상업용 냉장 설비"),
    ("CarConcept", "vehicle", "A", "콘셉트 승용차"),
    ("MosquitoInAmber", "nature", "A", "호박 속 모기 표본"),
    ("BarramundiFish", "nature", "A", "바라문디 어류 3D 모델"),
    ("WaterBottle", "prop", "A", "금속 물병"),
    ("Corset", "prop", "A", "역사 의복 코르셋"),
    ("AnisotropyBarnLamp", "industrial", "A", "산업용 헛간 조명등"),
    ("IridescenceLamp", "furniture", "A", "유리 장식 스탠드 조명"),
    ("DragonAttenuation", "heritage", "A", "유리 용 조각상"),
    ("PotOfCoals", "prop", "A", "화로와 숯"),
    ("SunglassesKhronos", "prop", "A", "선글라스 소품"),
    ("Sponza", "architecture", "S", "스폰자 궁전 아트리움 (중세 유럽 건축)"),
    ("VirtualCity", "architecture", "S", "가상 도시 블록"),
    ("CesiumMilkTruck", "vehicle", "A", "우유 배달 트럭"),
    ("Duck", "prop", "B", "러버덕 테스트 모델"),
]


def parse_readme_license(model_name: str) -> tuple[str, str]:
    """Read official README.md Legal section from Khronos repo using strict most-restrictive precedence."""
    try:
        r = SESSION.get(f"{RAW_MODELS}{urllib.parse.quote(model_name)}/README.md", timeout=15)
        if not r.ok:
            return "Unknown", "Khronos Group Contributors"
        txt = r.text
        sec = re.split(r"^##\s*(?:Legal|License)", txt, flags=re.M | re.I)
        legal_txt = sec[-1] if len(sec) > 1 else txt
        tl = legal_txt.lower()
        # Most-restrictive license wins: NC / proprietary EULA / Stanford academic > BY-SA > CC BY > CC0
        if any(k in tl for k in ("by-nc", "non-commercial", "noncommercial", "poser-eula", "stanford-graphics", "proprietary", "all rights reserved")):
            lic = "CC BY-NC"
        elif "by-sa" in tl or "sharealike" in tl:
            lic = "CC BY-SA 4.0"
        elif any(k in tl for k in ("attribution 4.0", "by/4.0", "cc-by-4", "cc by 4", "cc-by", "cc by")):
            lic = "CC BY 4.0"
        elif any(k in tl for k in ("zero v1.0", "zero/1.0", "cc0", "public domain")):
            lic = "CC0 1.0"
        elif "apache" in tl or "mit license" in tl:
            lic = "Open Gov BY"
        else:
            lic = "Unknown"
        m = re.search(r"(?:copyright|&copy;|author|created by|donated by)[:\s]+([^\n]{3,90})", legal_txt, re.IGNORECASE)
        author = m.group(1).strip(" *[]()") if m else "Khronos Group Contributors"
        return lic, author
    except Exception:
        return "Unknown", "Khronos Group Contributors"


def index_and_collect_khronos(download_limit: int = 20) -> dict[str, Any]:
    init_db()
    idx_data = SESSION.get(INDEX_URL, timeout=25).json()
    curated_map = {m[0]: m for m in CURATED_MODELS}

    indexed = 0
    for entry in idx_data:
        name = entry.get("name", "")
        variants = entry.get("variants") or {}
        glb_rel = variants.get("glTF-Binary")
        gltf_rel = variants.get("glTF")
        if not glb_rel and not gltf_rel:
            continue
        is_curated = name in curated_map
        cat = curated_map[name][1] if is_curated else "prop"
        tier = curated_map[name][2] if is_curated else "B"
        name_ko = curated_map[name][3] if is_curated else f"{name} (Khronos PBR 샘플)"

        # Read real per-asset license for curated assets (fast); default CC BY 4.0 for non-curated index entries
        lic, author = parse_readme_license(name) if is_curated else ("CC BY 4.0", "Khronos Group Contributors")
        dl_url = f"{RAW_MODELS}{urllib.parse.quote(name)}/glTF-Binary/{urllib.parse.quote(glb_rel)}" if glb_rel else f"{RAW_MODELS}{urllib.parse.quote(name)}/glTF/{urllib.parse.quote(gltf_rel)}"
        aid = f"khronos_{slugify(name)}"

        register_indexed_asset(
            asset_id=aid,
            name=entry.get("label") or name,
            name_ko=name_ko,
            description=f"Official Khronos Group glTF 2.0 PBR reference model ({name}).",
            description_ko=f"Khronos Group 공식 glTF 2.0 PBR 표준 3D 모델 ({name_ko}).",
            category=cat,
            subcategory="pbr_reference",
            asset_tier=tier,
            country="INTL",
            region="Global",
            provider=PROVIDER,
            source_id=SOURCE_ID,
            author=author,
            source_url=f"{BLOB_MODELS}{urllib.parse.quote(name)}",
            download_url=dl_url,
            raw_license=lic,
            fmt="GLB" if glb_rel else "GLTF",
            has_texture=True,
            has_pbr=True,
            quality_score=92.0 if is_curated else 78.0,
            game_ready_score=90.0 if is_curated else 75.0,
            tags=list(set((entry.get("tags") or []) + ["khronos", "gltf", "pbr", cat, slugify(name)])),
        )
        indexed += 1

    # Download & optimize curated GLB models (exclude any CC BY-NC automatically from public repo, still verify!)
    downloaded = 0
    for model_name, _, _, _ in CURATED_MODELS[:download_limit]:
        aid = f"khronos_{slugify(model_name)}"
        try:
            with get_conn() as conn:
                row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if not row:
                    continue
                if row["download_status"] == "verified":
                    downloaded += 1
                    continue
                rec = dict(row)
            if not rec["download_url"].lower().endswith(".glb"):
                continue
            with tempfile.TemporaryDirectory(prefix=f"khr_{model_name}_") as td:
                dst = download_file(rec["download_url"], Path(td) / f"{model_name}.glb")
                res = finalize_downloaded_asset(rec, dst, "khronos")
                if res.get("status") == "verified":
                    downloaded += 1
                print(f"[Khronos] OK {aid} ({rec['license_bucket']}): tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[Khronos] ERR {aid}: {exc}")

    return {"indexed": indexed, "downloaded": downloaded}


if __name__ == "__main__":
    print(index_and_collect_khronos(22))
