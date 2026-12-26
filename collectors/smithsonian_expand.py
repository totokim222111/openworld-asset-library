"""Smithsonian 3D Targeted Multi-Topic Collector (28,735+ Open Access CC0 GLB Archive)."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Smithsonian Institution 3D Digitization"
SOURCE_ID = "smithsonian_3d_digitization"
SEARCH_API = "https://3d-api.si.edu/api/v1.0/content/file/search"

TOPIC_QUERIES = [
    ("apollo glb", "vehicle", "S", "우주선·항공"),
    ("buddha glb", "heritage", "S", "불교 문화유산"),
    ("statue glb", "heritage", "S", "조각상·유물"),
    ("sculpture glb", "heritage", "A", "조각상"),
    ("mammoth glb", "nature", "S", "자연사 화석"),
    ("fossil glb", "nature", "A", "화석·표본"),
    ("skull glb", "nature", "A", "두개골 표본"),
    ("vase glb", "heritage", "A", "도자기·유물"),
    ("armor glb", "heritage", "S", "갑옷·무구"),
    ("aircraft glb", "vehicle", "S", "역사 항공기"),
    ("coral glb", "nature", "A", "해양 생물"),
    ("mask glb", "heritage", "A", "전통 가면"),
    ("dinosaur glb", "nature", "S", "공룡 화석"),
    ("triceratops glb", "nature", "S", "공룡 골격"),
    ("whale glb", "nature", "S", "고래 표본"),
    ("ship glb", "vehicle", "S", "역사 선박"),
    ("locomotive glb", "vehicle", "S", "증기기관차"),
    ("spacesuit glb", "vehicle", "S", "우주복·우주장비"),
    ("capsule glb", "vehicle", "S", "우주 캡슐"),
    ("bust glb", "heritage", "A", "흉상 조각"),
    ("bowl glb", "heritage", "A", "고대 그릇"),
    ("jar glb", "heritage", "A", "전통 항아리"),
    ("bronze glb", "heritage", "A", "청동 유물"),
    ("jade glb", "heritage", "A", "옥기 유물"),
    ("temple glb", "architecture", "S", "사원·건축 유물"),
    ("relief glb", "heritage", "A", "부조 조각"),
    ("sword glb", "heritage", "A", "역사 도검"),
    ("helmet glb", "heritage", "A", "투구·갑주"),
    ("chair glb", "furniture", "A", "역사 가구"),
    ("clock glb", "prop", "A", "고대 시계"),
    ("engine glb", "industrial", "S", "역사 엔진·기계"),
    ("telescope glb", "industrial", "A", "천체 망원경"),
    ("pottery glb", "heritage", "A", "고대 토기·도기"),
    ("ceramic glb", "heritage", "A", "도자기 유물"),
    ("skeleton glb", "nature", "S", "자연사 골격 표본"),
    ("mineral glb", "nature", "A", "광물·결정 표본"),
    ("crystal glb", "nature", "A", "광물 결정"),
    ("vessel glb", "heritage", "A", "고대 용기 유물"),
    ("instrument glb", "prop", "A", "역사 악기·계측기"),
    ("cannon glb", "heritage", "S", "역사 대포·화포"),
    ("bird glb", "nature", "A", "조류 표본"),
    ("turtle glb", "nature", "A", "파충류·거북 표본"),
    ("shell glb", "nature", "A", "패류·해양 표본"),
    ("lamp glb", "prop", "A", "고대 등잔·조명"),
    ("coin glb", "heritage", "A", "고대 화폐·주화"),
    ("tool glb", "prop", "A", "고대 도구·유물"),
    ("statuette glb", "heritage", "A", "소형 조각상"),
    ("cranium glb", "nature", "A", "두개골 화석"),
    ("meteorite glb", "nature", "A", "운석 표본"),
    ("rocket glb", "vehicle", "S", "로켓·우주 발사체"),
    ("satellite glb", "vehicle", "S", "인공위성"),
    ("rover glb", "vehicle", "S", "행성 탐사 로버"),
    ("airplane glb", "vehicle", "S", "역사 항공기"),
    ("plane glb", "vehicle", "S", "항공기·비행기"),
    ("car glb", "vehicle", "S", "역사 차량"),
    ("boat glb", "vehicle", "A", "역사 선박·보트"),
    ("building glb", "architecture", "S", "역사 건축물"),
    ("house glb", "architecture", "S", "전통 가옥·건축"),
    ("column glb", "architecture", "A", "고대 기둥·건축"),
    ("arch glb", "architecture", "A", "아치·건축 유물"),
    ("figurine glb", "heritage", "A", "박물관 인물상"),
    ("figure glb", "heritage", "A", "박물관 조각상"),
    ("head glb", "heritage", "A", "박물관 두상 조각"),
    ("horse glb", "nature", "A", "동물·말 표본"),
    ("lion glb", "heritage", "A", "사자 조각·표본"),
    ("eagle glb", "nature", "A", "독수리·조류"),
    ("dragon glb", "heritage", "A", "동아시아 용 유물"),
    ("elephant glb", "nature", "A", "코끼리·포유류 표본"),
    ("fish glb", "nature", "A", "어류 표본"),
    ("porcelain glb", "heritage", "A", "청자·백자 도자기"),
    ("stoneware glb", "heritage", "A", "석기·도기 유물"),
    ("pitcher glb", "heritage", "A", "고대 주전자·항아리"),
    ("cup glb", "heritage", "A", "역사 잔·기물"),
    ("plate glb", "heritage", "A", "고대 접시·도자기"),
    ("chest glb", "furniture", "A", "역사 궤짝·가구"),
    ("table glb", "furniture", "A", "역사 탁자·가구"),
    ("box glb", "prop", "A", "고대 함·상자"),
    ("camera glb", "prop", "A", "역사 카메라"),
    ("globe glb", "prop", "A", "역사 지구의"),
    ("bell glb", "heritage", "A", "고대 종·범종"),
    ("drum glb", "heritage", "A", "전통 북·악기"),
    ("shield glb", "heritage", "A", "방패·고대 무구"),
    ("bone glb", "nature", "A", "고생물 뼈 화석"),
    ("tooth glb", "nature", "A", "화석 치아 표본"),
    ("plant glb", "nature", "A", "식물 표본"),
    ("wood glb", "heritage", "A", "목조 유물"),
    ("gold glb", "heritage", "A", "금제 유물"),
    ("silver glb", "heritage", "A", "은제 유물"),
    # Wave 10 museum & natural history expansion topics
    ("egypt glb", "heritage", "S", "고대 이집트 유물"),
    ("roman glb", "heritage", "S", "고대 로마 유물"),
    ("greek glb", "heritage", "S", "고대 그리스 유물"),
    ("china glb", "heritage", "S", "중국 고대 유물"),
    ("japan glb", "heritage", "S", "일본 전통 유물"),
    ("korea glb", "heritage", "S", "한국 문화유산"),
    ("maya glb", "heritage", "S", "마야 문명 유물"),
    ("aztec glb", "heritage", "S", "아즈텍 문명 유물"),
    ("inca glb", "heritage", "S", "잉카 문명 유물"),
    ("medieval glb", "heritage", "S", "중세 유럽 유물"),
    ("samurai glb", "heritage", "S", "사무라이 무구"),
    ("crown glb", "heritage", "S", "왕관·보관 유물"),
    ("amphora glb", "heritage", "A", "고대 암포라 토기"),
    ("sarcophagus glb", "heritage", "S", "고대 석관 유물"),
    ("trilobite glb", "nature", "A", "삼엽충 화석"),
    ("ammonite glb", "nature", "A", "암모나이트 화석"),
    ("shark glb", "nature", "A", "상어·해양 화석"),
    ("bear glb", "nature", "A", "포유류 표본"),
    ("wolf glb", "nature", "A", "늑대·포유류 표본"),
    ("deer glb", "nature", "A", "사슴·포유류 표본"),
    ("astronaut glb", "vehicle", "S", "우주비행사 장비"),
    ("lunar glb", "vehicle", "S", "달 탐사 장비"),
    ("mars glb", "vehicle", "S", "화성 탐사 장비"),
    ("microscope glb", "industrial", "A", "역사 현미경"),
    ("violin glb", "prop", "A", "역사 바이올린"),
    ("guitar glb", "prop", "A", "역사 기타 악기"),
    ("compass glb", "prop", "A", "역사 나침반·항해기구"),
    ("sextant glb", "prop", "A", "역사 육분의"),
    ("dagger glb", "heritage", "A", "역사 단검·무구"),
    ("lantern glb", "prop", "A", "역사 랜턴·등잔"),
]


SI_IP_SKIP_WORDS = (
    "worn by", "starfleet", "star trek", "costume", "sneakers", "chest binder",
    "flight suit", "uniform", "jersey", "swimsuit", "dress worn", "jacket worn",
)


def collect_smithsonian_expanded(target_new: int = 20, pages_per_topic: int = 2, max_per_topic: int = 16) -> dict[str, Any]:
    init_db()
    indexed = 0
    downloaded = 0
    seen_titles: set[str] = set()

    for query, default_cat, tier, ko_hint in TOPIC_QUERIES:
        if downloaded >= target_new:
            break
        rows = []
        for pg in range(pages_per_topic):
            try:
                r = SESSION.get(SEARCH_API, params={"q": query, "rows": 50, "start": pg * 50}, timeout=25)
                if not r.ok:
                    break
                batch = (r.json() or {}).get("rows") or []
                if not batch:
                    break
                rows.extend(batch)
            except Exception:
                break

        topic_dl = 0
        for row in rows:
            if topic_dl >= max_per_topic or downloaded >= target_new:
                break
            content = row.get("content") or row
            title = (row.get("title") or content.get("title") or "").strip()
            tl = title.lower()
            if any(bad in tl for bad in SI_IP_SKIP_WORDS):
                continue
            url = content.get("url") or content.get("uri") or ""
            if not url or not url.lower().endswith(".glb"):
                # Check if document URL returns glb
                if not url.startswith("http"):
                    continue
            if not title or title.lower() in seen_titles:
                continue
            seen_titles.add(title.lower())

            rid = str(row.get("id") or slugify(title, 30))
            aid = f"si3d_{slugify(title, 34)}_{slugify(rid, 6)}"

            rec = register_indexed_asset(
                asset_id=aid,
                name=title,
                name_ko=f"{title} (스미소니언 {ko_hint})",
                description=f"Smithsonian Institution Open Access CC0 3D scan ({title}).",
                description_ko=f"미국 스미소니언 박물관 Open Access CC0 3D 실측 스캔 ({title}).",
                category=default_cat,
                subcategory="smithsonian_scan",
                asset_tier=tier,
                country="US",
                region="North America",
                location="Smithsonian Institution, Washington DC, USA",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="Smithsonian Institution Digitization Program Office",
                source_url="https://3d.si.edu/",
                download_url=url,
                raw_license="CC0 1.0",
                fmt="GLB",
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=93.0,
                game_ready_score=84.0,
                tags=["smithsonian", "cc0", "museum", "photogrammetry", "heritage", "usa", default_cat, ko_hint],
            )
            indexed += 1

            with get_conn() as conn:
                cur = conn.execute("SELECT download_status, license_bucket FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if cur and (cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate") or cur["license_bucket"] == "red_noncommercial"):
                    continue

            try:
                head = SESSION.head(url, timeout=15, allow_redirects=True)
                clen = int(head.headers.get("Content-Length", "0") or 0)
                ctype = (head.headers.get("Content-Type") or "").lower()
                if clen > 55_000_000 or (clen > 0 and clen < 25_000):
                    continue
                if "html" in ctype:
                    continue
                with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                    dst = download_file(url, Path(td) / f"{aid}.glb")
                    # Verify GLB magic bytes 'glTF'
                    with open(dst, "rb") as f:
                        if f.read(4) != b"glTF":
                            continue
                    res = finalize_downloaded_asset(rec, dst, "smithsonian_3d")
                    if res.get("status") == "verified":
                        downloaded += 1
                        topic_dl += 1
                        print(f"[Smithsonian+ CC0] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            except Exception as exc:
                print(f"[Smithsonian+] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_smithsonian_expanded(20))
