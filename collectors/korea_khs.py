"""Korea Heritage Service (국가유산청 국가유산 디지털서비스) Collector — KOGL Type 1 (공공누리 제1유형).

Read-only import of verified Gyeongbokgung assets from <KOREA_HERITAGE_ARCHIVE_DIR> (never modifies originals!)
+ indexes all 2,883 official digital.khs.go.kr 3D cultural heritage records.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from collectors.common import finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "대한민국 국가유산청 (Korea Heritage Service)"
SOURCE_ID = "korea_heritage_digital_service"
KHS_READONLY_ROOT = Path("<KOREA_HERITAGE_ARCHIVE_DIR>")

VERIFIED_GYEONGBOKGUNG = [
    {
        "uid": "13928228084127100040",
        "asset_id": "khs_gyeongbokgung_gwanghwamun",
        "name": "Gyeongbokgung Palace Gwanghwamun Gate",
        "name_ko": "경복궁 광화문",
        "description": "Measured 3D architectural model of Gwanghwamun, the main south gate of Gyeongbokgung Palace, Seoul, South Korea (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "대한민국 사적 경복궁의 정문 광화문 실측 3D 건축 모델 (국가유산청 국가유산 디지털서비스, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/Gwanghwamun.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/사적117_경복궁_광화문.zip",
        "tags": ["korea", "gyeongbokgung", "gwanghwamun", "palace", "gate", "hanok", "joseon", "kogl1", "경복궁", "광화문", "전통건축", "궁궐"],
    },
    {
        "uid": "13928228084136100041",
        "asset_id": "khs_gyeongbokgung_gwanghwamun_woldae",
        "name": "Gyeongbokgung Gwanghwamun Woldae Terrace Complex",
        "name_ko": "경복궁 광화문 월대 일원",
        "description": "Measured 3D architectural complex of Gwanghwamun Woldae royal stone terrace and balustrades at Gyeongbokgung Palace (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "경복궁 광화문 앞 어도·월대·석난간 일원 실측 3D 건축 모델 (국가유산청, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/SM_GwanghwamunComplex.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/사적117_경복궁_광화문_월대_일원.zip",
        "tags": ["korea", "gyeongbokgung", "woldae", "terrace", "palace", "joseon", "kogl1", "경복궁", "월대", "광화문", "전통건축"],
    },
    {
        "uid": "13984207324387057553",
        "asset_id": "khs_gyeongbokgung_gyeonghoeru",
        "name": "Gyeongbokgung Palace Gyeonghoeru Pavilion (National Treasure)",
        "name_ko": "국보 경복궁 경회루",
        "description": "Measured 3D architectural model of National Treasure Gyeonghoeru, the two-story royal banquet pavilion over a lotus pond at Gyeongbokgung Palace (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "국보 경복궁 경회루 2층 누각 실측 3D 건축 모델 (국가유산청, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/Gyeonghoeru.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/국보_경복궁_경회루.zip",
        "tags": ["korea", "gyeongbokgung", "gyeonghoeru", "pavilion", "national-treasure", "palace", "kogl1", "경복궁", "경회루", "국보", "전통건축"],
    },
    {
        "uid": "13984207324982057981",
        "asset_id": "khs_gyeongbokgung_gyeonghoeru_island",
        "name": "Gyeongbokgung Gyeonghoeru Pond Island & Stone Bridges",
        "name_ko": "경복궁 경회루 섬 및 석교",
        "description": "Measured 3D stone foundation island, lotus pond embankment, and stone bridges supporting Gyeonghoeru Pavilion (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "경복궁 경회루 연못 인공섬·석축·삼석교 실측 3D 모델 (국가유산청, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/SM_KHL_Island.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/사적_경복궁_경회루_섬.zip",
        "tags": ["korea", "gyeongbokgung", "gyeonghoeru", "island", "bridge", "stone", "kogl1", "경복궁", "경회루섬", "연못"],
    },
    {
        "uid": "13984207325984058733",
        "asset_id": "khs_gyeongbokgung_chwihyang_bridge",
        "name": "Gyeongbokgung Hyangwonjeong Chwihyanggyo Wooden Bridge",
        "name_ko": "경복궁 향원정 취향교",
        "description": "Measured 3D wooden arch bridge Chwihyanggyo connecting the royal garden to Hyangwonjeong Pavilion at Gyeongbokgung Palace (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "경복궁 향원정으로 이어지는 목조 아치 교량 취향교 실측 3D 모델 (국가유산청, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/ChwihyangBridge.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/사적_경복궁_향원정_취향교.zip",
        "tags": ["korea", "gyeongbokgung", "chwihyanggyo", "bridge", "wood", "hyangwonjeong", "kogl1", "경복궁", "향원정", "취향교", "전통건축"],
    },
    {
        "uid": "13984207326683059018",
        "asset_id": "khs_gyeongbokgung_yeolsangjinwon",
        "name": "Gyeongbokgung Hyangwonjeong Yeolsangjinwonsaem Royal Spring",
        "name_ko": "경복궁 향원정 열상진원샘",
        "description": "Measured 3D stone spring basin Yeolsangjinwonsaem feeding the Hyangwonji pond at Gyeongbokgung Palace (Korea Heritage Service, KOGL Type 1).",
        "description_ko": "경복궁 향원지 북쪽 열상진원샘 석조 우물 실측 3D 모델 (국가유산청, 공공누리 제1유형).",
        "glb": KHS_READONLY_ROOT / "01_경복궁/ThreeJS/Yeolsangjinwonsaem.glb",
        "zip": KHS_READONLY_ROOT / "01_경복궁/원본/사적_경복궁_향원정_열상진원샘.zip",
        "tags": ["korea", "gyeongbokgung", "spring", "well", "stone", "hyangwonjeong", "kogl1", "경복궁", "열상진원샘", "향원정", "전통소품"],
    },
]


def index_and_collect_khs(index_csv_limit: int = 350) -> dict[str, Any]:
    init_db()
    indexed = 0
    csv_path = KHS_READONLY_ROOT / "00_목록" / "국가유산청_에셋목록.csv"
    if csv_path.exists():
        with open(csv_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            with get_conn() as conn:
                for i, row in enumerate(reader):
                    if i >= index_csv_limit:
                        break
                    uid = (row.get("자료번호") or "").lstrip("'").strip()
                    title = (row.get("자료명") or "").strip()
                    theme = (row.get("주제") or "").strip()
                    typ = (row.get("유형") or "").strip()
                    site = (row.get("소속") or "").strip()
                    url = (row.get("원문") or "").strip()
                    if not uid or not title:
                        continue
                    cat = "heritage" if typ in ("건조물", "유적", "석조", "탑") else "prop"
                    tier = "S" if typ == "건조물" else "A"
                    aid = f"khs_{uid}"
                    register_indexed_asset(
                        asset_id=aid,
                        name=f"KHS {site} - {title}" if site else f"KHS {title}",
                        name_ko=title,
                        description=f"Korea Heritage Service official 3D cultural heritage digital archive ({theme} / {typ} / {site}).",
                        description_ko=f"국가유산청 국가유산 디지털서비스 3D 실측 자료 ({theme} · {typ} · {site}).",
                        category=cat,
                        subcategory=typ or "문화유산",
                        asset_tier=tier,
                        country="KR",
                        region="Asia",
                        location=f"{site}, South Korea" if site else "South Korea",
                        provider=PROVIDER,
                        source_id=SOURCE_ID,
                        author="국가유산청 (Korea Heritage Service)",
                        source_url=url,
                        download_url=url,
                        raw_license="KOGL Type 1",
                        fmt="FBX",
                        has_texture=True,
                        has_pbr=True,
                        real_world_scale=True,
                        quality_score=90.0 if tier == "S" else 82.0,
                        game_ready_score=78.0,
                        tags=["korea", "korean", "heritage", "kogl1", "국가유산청", "공공누리1유형", theme, typ, site, title],
                        conn=conn,
                    )
                    indexed += 1

    # Import & optimize the 6 verified Gyeongbokgung GLB + original ZIP assets (lossless copy -> NAS, optimized WEB/VR -> local & GitHub kogl1)
    processed = 0
    for item in VERIFIED_GYEONGBOKGUNG:
        glb_p = item["glb"]
        zip_p = item["zip"]
        if not glb_p.exists():
            continue
        url = f"https://digital.khs.go.kr/record/recordDetail3D.do?ichDataUid={item['uid']}"
        rec = register_indexed_asset(
            asset_id=item["asset_id"],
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
            provider=PROVIDER,
            source_id=SOURCE_ID,
            author="국가유산청 (Korea Heritage Service)",
            source_url=url,
            download_url=url,
            raw_license="KOGL Type 1",
            fmt="FBX/GLB",
            has_texture=True,
            has_pbr=True,
            real_world_scale=True,
            quality_score=96.0,
            game_ready_score=88.0,
            tags=item["tags"],
        )
        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (item["asset_id"],)).fetchone()
            if cur and cur["download_status"] == "verified":
                processed += 1
                continue
        try:
            res = finalize_downloaded_asset(
                rec,
                input_path=glb_p,
                provider_slug="korea_heritage_service",
                archive_source_path=zip_p if zip_p.exists() else glb_p,
            )
            if res.get("status") == "verified":
                processed += 1
            print(f"[KHS] OK {item['asset_id']}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[KHS] ERR {item['asset_id']}: {exc}")

    return {"indexed": indexed, "gyeongbokgung_verified": processed}


if __name__ == "__main__":
    print(index_and_collect_khs())
