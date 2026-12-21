"""Convert the 2 additional verified KOGL Type 1 Gyeongbokgung FBX measured scans (data.go.kr 15115257 & 15115258)."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from collectors.common import finalize_downloaded_asset, register_indexed_asset
from converters.preprocess import fbx_to_glb
from database.db import get_conn, init_db

KHS_READONLY = Path("<KOREA_HERITAGE_ARCHIVE_DIR>")

EXTRA_KOGL1_FBX = [
    {
        "asset_id": "khs_gyeongbokgung_geunjeongmun_east_corridor",
        "name": "Gyeongbokgung Geunjeongmun East Corridor Measured Scan",
        "name_ko": "경복궁 근정문 및 행각 동행각 실측모델링",
        "description": "Official measured 3D architectural scan of Geunjeongmun East Corridor at Gyeongbokgung Palace (Korea Public Data Portal 15115257, KOGL Type 1).",
        "description_ko": "공공데이터포털(15115257) 개방 공공누리 제1유형 경복궁 근정문 및 행각 동행각 실측 3D 건축 모델.",
        "source_url": "https://www.data.go.kr/data/15115257/fileData.do",
        "fbx": KHS_READONLY / "01_경복궁/작업용/근정문및행각_동행각_실측모델링_15115257/경복궁 근정문및행각_동행각_실측모델링_저용량.fbx",
        "zip": KHS_READONLY / "01_경복궁/원본/근정문및행각_동행각_실측모델링_15115257.zip",
        "tags": ["korea", "gyeongbokgung", "geunjeongmun", "palace", "corridor", "hanok", "kogl1", "경복궁", "근정문", "동행각", "전통건축"],
    },
    {
        "asset_id": "khs_gyeongbokgung_heungnyemun_east_corridor",
        "name": "Gyeongbokgung Heungnyemun East Corridor Measured Scan",
        "name_ko": "경복궁 흥례문 동행각 실측모델링",
        "description": "Official measured 3D architectural scan of Heungnyemun East Corridor at Gyeongbokgung Palace (Korea Public Data Portal 15115258, KOGL Type 1).",
        "description_ko": "공공데이터포털(15115258) 개방 공공누리 제1유형 경복궁 흥례문 동행각 실측 3D 건축 모델.",
        "source_url": "https://www.data.go.kr/data/15115258/fileData.do",
        "fbx": KHS_READONLY / "01_경복궁/작업용/흥례문_동행각_실측모델링_15115258/경복궁_흥례문동행각_실측모델링_저용량.fbx",
        "zip": KHS_READONLY / "01_경복궁/원본/흥례문_동행각_실측모델링_15115258.zip",
        "tags": ["korea", "gyeongbokgung", "heungnyemun", "palace", "corridor", "hanok", "kogl1", "경복궁", "흥례문", "동행각", "전통건축"],
    },
]


def collect_extra_kogl1_fbx() -> dict[str, Any]:
    init_db()
    converted = 0
    for item in EXTRA_KOGL1_FBX:
        aid = item["asset_id"]
        fbx_p = item["fbx"]
        zip_p = item["zip"]
        if not fbx_p.exists():
            continue
        rec = register_indexed_asset(
            asset_id=aid,
            name=item["name"],
            name_ko=item["name_ko"],
            description=item["description"],
            description_ko=item["description_ko"],
            category="heritage",
            subcategory="korean_palace",
            asset_tier="S",
            country="KR",
            region="Asia",
            location="Gyeongbokgung Palace, Seoul, South Korea",
            provider="대한민국 국가유산청 / 공공데이터포털 (KOGL Type 1)",
            source_id="kr_data_go_kr_3d",
            author="국가유산청 (Korea Heritage Service)",
            source_url=item["source_url"],
            download_url=item["source_url"],
            raw_license="KOGL Type 1",
            fmt="FBX/GLB",
            has_texture=True,
            has_pbr=True,
            real_world_scale=True,
            quality_score=94.0,
            game_ready_score=84.0,
            tags=item["tags"],
        )
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                converted += 1
                continue
        try:
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                glb_out = fbx_to_glb(fbx_p, Path(td) / f"{aid}.glb")
                res = finalize_downloaded_asset(rec, glb_out, "korea_heritage_service", archive_source_path=zip_p if zip_p.exists() else fbx_p)
                if res.get("status") == "verified":
                    converted += 1
                    print(f"[KHS FBX KOGL1] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
        except Exception as exc:
            print(f"[KHS FBX] ERR {aid}: {exc}", flush=True)
    return {"kogl1_fbx_converted": converted}


if __name__ == "__main__":
    print(collect_extra_kogl1_fbx())
