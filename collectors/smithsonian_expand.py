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
    # Wave 11 global museum, paleontology, craft & aerospace expansion
    ("artifact glb", "heritage", "S", "박물관 고대 유물"),
    ("portrait glb", "heritage", "A", "역사 인물 조각"),
    ("terracotta glb", "heritage", "A", "테라코타 조각 유물"),
    ("marble glb", "heritage", "A", "대리석 조각상"),
    ("alabaster glb", "heritage", "A", "설화석고 유물"),
    ("obsidian glb", "heritage", "A", "흑요석 유물"),
    ("quartz glb", "nature", "A", "석영·광물 표본"),
    ("geode glb", "nature", "A", "정동 광물 표본"),
    ("basket glb", "prop", "A", "전통 바구니 공예"),
    ("textile glb", "prop", "A", "역사 직물·공예"),
    ("watch glb", "prop", "A", "역사 회중시계"),
    ("machine glb", "industrial", "S", "역사 산업기계"),
    ("bicycle glb", "vehicle", "A", "역사 자전거"),
    ("carriage glb", "vehicle", "S", "역사 마차·차량"),
    ("pistol glb", "heritage", "A", "역사 화기 유물"),
    ("rifle glb", "heritage", "A", "역사 소총 유물"),
    ("axe glb", "heritage", "A", "고대 도끼 유물"),
    ("spear glb", "heritage", "A", "고대 창·무구"),
    ("necklace glb", "heritage", "A", "고대 목걸이 장신구"),
    ("bracelet glb", "heritage", "A", "고대 팔찌 장신구"),
    ("ring glb", "heritage", "A", "고대 반지 장신구"),
    ("amulet glb", "heritage", "A", "고대 부적·호신부"),
    ("copper glb", "heritage", "A", "청동·동제 유물"),
    ("iron glb", "heritage", "A", "철제 유물"),
    ("bottle glb", "prop", "A", "역사 유리병·용기"),
    ("teapot glb", "prop", "A", "전통 찻주전자"),
    ("urn glb", "heritage", "A", "고대 항아리·유골함"),
    ("incense glb", "heritage", "A", "전통 향로"),
    ("altar glb", "heritage", "S", "고대 제단 유물"),
    ("gate glb", "architecture", "S", "역사 성문·건축"),
    ("bridge glb", "architecture", "S", "역사 교량·건축"),
    ("tower glb", "architecture", "S", "역사 탑·건축"),
    ("crab glb", "nature", "A", "갑각류 표본"),
    ("lobster glb", "nature", "A", "해양 갑각류 표본"),
    ("beetle glb", "nature", "A", "곤충·딱정벌레 표본"),
    # Wave 11 extra museum & natural history breadth
    ("cat glb", "nature", "A", "고양이과·포유류 표본"),
    ("dog glb", "nature", "A", "개과·포유류 표본"),
    ("owl glb", "nature", "A", "올빼미·조류 표본"),
    ("snake glb", "nature", "A", "파충류 표본"),
    ("frog glb", "nature", "A", "양서류 표본"),
    ("butterfly glb", "nature", "A", "나비·곤충 표본"),
    ("starfish glb", "nature", "A", "불가사리·해양 표본"),
    ("sponge glb", "nature", "A", "해면·해양 생물"),
    ("sea urchin glb", "nature", "A", "성게·해양 표본"),
    ("clam glb", "nature", "A", "패류 표본"),
    ("snail glb", "nature", "A", "고둥·패류 표본"),
    ("stone glb", "heritage", "A", "석조 유물·암석"),
    ("carving glb", "heritage", "A", "목조·석조 조각"),
    ("idol glb", "heritage", "A", "고대 우상·조각상"),
    ("deity glb", "heritage", "S", "고대 신상 조각"),
    ("totem glb", "heritage", "S", "전통 토템 조각"),
    ("bowl ceramic glb", "heritage", "A", "박물관 도자기 그릇"),
    ("jug glb", "heritage", "A", "고대 주전자·병"),
    ("flask glb", "heritage", "A", "고대 플라스크·병"),
    ("mortar glb", "prop", "A", "고대 절구·석기"),
    ("anchor glb", "vehicle", "A", "역사 해양 닻"),
    ("wheel glb", "vehicle", "A", "역사 수레바퀴·부품"),
    ("gear glb", "industrial", "A", "산업 기계 기어"),
    ("motor glb", "industrial", "A", "역사 전기 모터"),
    ("telegraph glb", "industrial", "A", "역사 전신기·통신기"),
    ("typewriter glb", "prop", "A", "빈티지 타자기"),
    ("phonograph glb", "prop", "A", "역사 축음기"),
    ("sewing glb", "prop", "A", "빈티지 재봉틀"),
    ("saddle glb", "prop", "A", "역사 말안장·마구"),
    ("canoe glb", "vehicle", "A", "전통 카누·선박"),
    ("kayak glb", "vehicle", "A", "전통 카약·선박"),
]


SI_IP_SKIP_WORDS = (
    "worn by", "starfleet", "star trek", "costume", "sneakers", "chest binder",
    "flight suit", "uniform", "jersey", "swimsuit", "dress worn", "jacket worn",
)


def collect_smithsonian_expanded(
    target_new: int = 20,
    pages_per_topic: int = 2,
    max_per_topic: int = 16,
    reverse_topics: bool = False,
) -> dict[str, Any]:
    init_db()
    indexed = 0
    downloaded = 0
    seen_titles: set[str] = set()
    topics = list(reversed(TOPIC_QUERIES)) if reverse_topics else list(TOPIC_QUERIES)

    for idx_t, (query, default_cat, tier, ko_hint) in enumerate(topics, start=1):
        if downloaded >= target_new:
            break
        rows = []
        for pg in range(pages_per_topic):
            try:
                r = SESSION.get(SEARCH_API, params={"q": query, "rows": 50, "start": pg * 50}, timeout=15)
                if not r.ok:
                    break
                batch = (r.json() or {}).get("rows") or []
                if not batch:
                    break
                rows.extend(batch)
            except Exception:
                break
        if idx_t % 5 == 1 or len(rows) > 0:
            print(f"[Smithsonian+] topic {idx_t}/{len(topics)} '{query}' -> {len(rows)} rows (dl={downloaded}/{target_new})", flush=True)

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


def collect_smithsonian_deep_catalog(
    target_new: int = 450,
    start_offset: int = 300,
    max_offset: int = 28000,
    step_rows: int = 100,
) -> dict[str, Any]:
    """Deep-paginate the 28,735-file Smithsonian Open Access CC0 3D API (preferring 150k/2K GLBs, skipping thumbs)."""
    import time

    init_db()
    indexed = 0
    downloaded = 0
    seen_titles: set[str] = set()
    # Pre-seed existing Smithsonian titles so we never re-fetch an already-collected specimen
    with get_conn() as conn:
        for r in conn.execute("SELECT lower(name) FROM assets WHERE source_id = ?", (SOURCE_ID,)):
            if r[0]:
                seen_titles.add(r[0])

    # Stride across the full 28,735 catalog using diverse slice offsets for rich category diversity
    # First sweep 300-stride from start_offset, then interleave +100 and +200 passes across the full archive
    offsets: list[int] = []
    for base in range(start_offset, max_offset, 300):
        offsets.append(base)
    for base in range(100, max_offset, 300):
        offsets.append(base)
    for base in range(200, max_offset, 300):
        offsets.append(base)

    consec_err = 0
    for off in offsets:
        if downloaded >= target_new:
            break
        try:
            r = SESSION.get(
                SEARCH_API,
                params={"q": "glb", "rows": step_rows, "start": off},
                timeout=20,
            )
            if not r.ok:
                consec_err += 1
                time.sleep(min(10, 2 * consec_err))
                continue
            rows = (r.json() or {}).get("rows") or []
            consec_err = 0
        except Exception as exc:
            consec_err += 1
            print(f"[Smithsonian Deep] offset={off} retry-sleep ({str(exc)[:70]})", flush=True)
            time.sleep(min(15, 3 * consec_err))
            continue

        # Group files by specimen title and choose the best non-thumb GLB per specimen
        by_title: dict[str, list[tuple[int, dict[str, Any], str]]] = {}
        for row in rows:
            content = row.get("content") or row
            title = (row.get("title") or content.get("title") or "").strip()
            tl = title.lower()
            if not title or tl in seen_titles or any(bad in tl for bad in SI_IP_SKIP_WORDS):
                continue
            url = content.get("url") or content.get("uri") or ""
            ul = url.lower()
            if not ul.endswith(".glb") or "thumb" in ul:
                continue
            # Prefer 150k-2048-medium > 100k-2048 > 150k-1024-low > 150k-4096-high > other
            prio = 10
            if "150k-2048" in ul or "medium" in ul:
                prio = 50
            elif "100k-2048" in ul and "draco" not in ul:
                prio = 45
            elif "150k-1024" in ul or "-low.glb" in ul:
                prio = 40
            elif "100k-2048" in ul:
                prio = 35
            elif "150k-4096" in ul or "-high.glb" in ul:
                prio = 30
            elif "-ar.glb" in ul:
                prio = 20
            by_title.setdefault(tl, []).append((prio, row, url))

        print(f"[Smithsonian Deep] offset={off} -> {len(by_title)} fresh specimens (dl={downloaded}/{target_new})", flush=True)
        for tl, cand_list in by_title.items():
            if downloaded >= target_new:
                break
            seen_titles.add(tl)
            cand_list.sort(key=lambda x: x[0], reverse=True)
            _, row, url = cand_list[0]
            content = row.get("content") or row
            title = (row.get("title") or content.get("title") or "").strip()

            # Smart category classification from specimen title
            if any(k in tl for k in ("apollo", "capsule", "shuttle", "aircraft", "plane", "rocket", "ship", "boat", "locomotive", "carriage", "lunar", "spacesuit", "rover", "engine")):
                cat, ko_hint = "vehicle", "항공·우주·역사 이동수단"
            elif any(k in tl for k in ("buddha", "statue", "sculpture", "bust", "vase", "bowl", "jar", "pottery", "mask", "sword", "helmet", "armor", "temple", "relief", "coin", "urn", "bronze", "jade", "porcelain", "stoneware", "stele", "altar", "idol", "ceramic")):
                cat, ko_hint = "heritage", "박물관 문화유산"
            elif any(k in tl for k in ("chair", "table", "chest", "desk", "bench", "cabinet")):
                cat, ko_hint = "furniture", "역사 가구"
            elif any(k in tl for k in ("clock", "lamp", "camera", "globe", "instrument", "violin", "drum", "bell", "tool", "box", "bottle", "teapot")):
                cat, ko_hint = "prop", "역사 공예·소품"
            else:
                cat, ko_hint = "nature", "자연사·고생물 표본"

            rid = str(row.get("id") or slugify(title, 30))
            aid = f"si3d_{slugify(title, 34)}_{slugify(rid, 6)}"

            rec = register_indexed_asset(
                asset_id=aid,
                name=title,
                name_ko=f"{title} (스미소니언 {ko_hint})",
                description=f"Smithsonian Institution Open Access CC0 3D scan ({title}).",
                description_ko=f"미국 스미소니언 박물관 Open Access CC0 3D 실측 스캔 ({title}).",
                category=cat,
                subcategory="smithsonian_scan",
                asset_tier="A",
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
                tags=["smithsonian", "cc0", "museum", "photogrammetry", "heritage", "usa", cat, ko_hint],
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
                if clen > 45_000_000 or (clen > 0 and clen < 40_000):
                    continue
                if "html" in ctype:
                    continue
                with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                    dst = download_file(url, Path(td) / f"{aid}.glb")
                    with open(dst, "rb") as f:
                        if f.read(4) != b"glTF":
                            continue
                    res = finalize_downloaded_asset(rec, dst, "smithsonian_3d")
                    if res.get("status") == "verified":
                        downloaded += 1
                        print(f"[Smithsonian Deep CC0] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
                time.sleep(0.2)
            except RuntimeError as exc:
                if "NAS_QUOTA_GUARD" in str(exc):
                    print(f"[Smithsonian Deep] HALTED BY NAS GUARD: {exc}", flush=True)
                    return {"indexed": indexed, "new_downloaded": downloaded, "halted_nas_guard": True}
                print(f"[Smithsonian Deep] SKIP {aid}: {str(exc)[:85]}", flush=True)
            except Exception as exc:
                print(f"[Smithsonian Deep] SKIP {aid}: {str(exc)[:85]}", flush=True)
                time.sleep(0.5)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_smithsonian_expanded(20))
