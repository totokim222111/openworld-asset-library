"""Korean + English natural-language query parser and ranked SQLite search for AI agents."""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

KO_EN_SYNONYMS: dict[str, list[str]] = {
    "일본": ["japan", "japanese", "jp", "tokyo", "kyoto", "plateau", "shibuya"],
    "한국": ["korea", "korean", "kr", "gyeongbokgung", "joseon", "hanok", "palace", "경복궁", "전통"],
    "대한민국": ["korea", "korean", "kr", "gyeongbokgung", "경복궁"],
    "전통": ["traditional", "heritage", "historical", "ancient", "palace", "temple", "전통"],
    "가옥": ["house", "building", "architecture", "home", "hanok", "machiya", "가옥"],
    "건축": ["architecture", "building", "palace", "castle", "temple", "monument", "건조물"],
    "궁궐": ["palace", "gyeongbokgung", "royal", "궁궐", "경복궁"],
    "성채": ["castle", "fortress", "citadel", "medieval", "tower", "wall", "성채"],
    "중세": ["medieval", "gothic", "castle", "armor", "knight", "fortress", "중세"],
    "유럽": ["europe", "european", "medieval", "denmark", "uk", "germany", "france", "italy", "spain", "finland"],
    "포토그래메트리": ["photogrammetry", "scan", "scanned", "reality", "heritage", "실측"],
    "실측": ["photogrammetry", "scan", "scanned", "lidar", "heritage", "실측"],
    "백룸": ["backrooms", "abandoned", "industrial", "corridor", "concrete", "fluorescent", "rust", "derelict", "factory"],
    "폐병원": ["abandoned", "hospital", "industrial", "interior", "corridor", "derelict", "concrete"],
    "폐공장": ["abandoned", "factory", "industrial", "machinery", "rust", "pipe", "warehouse"],
    "산업시설": ["industrial", "factory", "machinery", "warehouse", "barrel", "pipe", "metal", "equipment"],
    "기계": ["machinery", "industrial", "equipment", "mechanical", "engine", "robot", "device"],
    "차량": ["vehicle", "car", "truck", "van", "sedan", "taxi", "bus", "automobile"],
    "자동차": ["car", "vehicle", "sedan", "taxi", "truck", "automobile"],
    "우주선": ["spacecraft", "spaceship", "apollo", "rover", "satellite", "nasa", "shuttle", "iss", "lunar"],
    "선박": ["ship", "boat", "vessel", "maritime", "shipwreck", "naval"],
    "침몰선": ["shipwreck", "ship", "maritime", "wreck", "underwater"],
    "사무실": ["office", "desk", "chair", "monitor", "cabinet", "shelf", "furniture", "lamp"],
    "가구": ["furniture", "chair", "table", "sofa", "desk", "cabinet", "shelf", "stool", "bench"],
    "나무": ["tree", "pine", "oak", "foliage", "plant", "forest", "nature", "wood"],
    "숲": ["forest", "tree", "nature", "foliage", "rock", "boulder", "moss"],
    "바위": ["rock", "boulder", "stone", "cliff", "nature", "terrain"],
    "유물": ["artifact", "statue", "sculpture", "relic", "antique", "museum", "heritage"],
    "조각상": ["statue", "sculpture", "bust", "marble", "bronze", "heritage"],
    "텍스처": ["pbr", "texture", "material", "surface", "concrete", "stone", "wood", "brick", "metal"],
    "재질": ["pbr", "texture", "material", "surface"],
    "야간": ["night", "lantern", "lamp", "street", "urban", "neon", "city"],
    "도시": ["city", "urban", "building", "street", "plateau", "3dbag", "tile"],
}

COUNTRY_HINTS: dict[str, str] = {
    "한국": "KR", "대한민국": "KR", "korea": "KR", "korean": "KR",
    "일본": "JP", "japan": "JP", "japanese": "JP",
    "미국": "US", "usa": "US", "american": "US", "nasa": "US",
    "영국": "GB", "uk": "GB", "british": "GB",
    "덴마크": "DK", "denmark": "DK", "danish": "DK",
    "독일": "DE", "germany": "DE", "german": "DE",
    "네덜란드": "NL", "netherlands": "NL", "dutch": "NL",
    "핀란드": "FI", "finland": "FI", "finnish": "FI",
    "스위스": "CH", "switzerland": "CH", "swiss": "CH",
    "프랑스": "FR", "france": "FR", "french": "FR",
    "이탈리아": "IT", "italy": "IT", "italian": "IT",
    "스페인": "ES", "spain": "ES", "spanish": "ES",
}


def parse_nl_query(raw_query: str) -> dict[str, Any]:
    """Extract structured constraints and expanded bilingual keywords from natural-language queries."""
    q = (raw_query or "").strip()
    ql = q.lower()
    constraints: dict[str, Any] = {
        "raw_query": q,
        "commercial_only": False,
        "no_attribution": False,
        "web_distribution_only": False,
        "max_triangles": None,
        "min_texture_res": None,
        "country": None,
        "region": None,
        "target_tier": None,
        "keywords": [],
    }

    # Commercial intent
    if any(k in ql for k in ["상업", "commercial", "수익", "monetiz", "cc0", "무료 상업"]):
        constraints["commercial_only"] = True

    # Attribution-free intent (CC0 / Public Domain)
    if any(k in ql for k in ["출처 표시가 필요 없", "출처표시 없", "출처 없", "no attribution", "cc0", "attribution free"]):
        constraints["no_attribution"] = True
        constraints["commercial_only"] = True

    # WebXR / VR / Quest / Three.js client distribution intent
    if any(k in ql for k in ["webxr", "quest", "vr", "웹게임", "three.js", "브라우저"]):
        constraints["web_distribution_only"] = True
        constraints["target_tier"] = "VR" if any(k in ql for k in ["webxr", "quest", "vr"]) else "WEB"

    # Polygon ceiling: e.g. "5만 폴리곤 이하", "50k tris", "under 30000 polygons"
    m_ko_poly = re.search(r"(\d+(?:\.\d+)?)\s*만\s*(?:폴리곤|삼각형|트라이)", ql)
    if m_ko_poly:
        constraints["max_triangles"] = int(float(m_ko_poly.group(1)) * 10000)
    else:
        m_en_k = re.search(r"(?:under|below|max|<=?)\s*(\d+(?:\.\d+)?)\s*k\s*(?:poly|tri)", ql)
        m_en_n = re.search(r"(?:under|below|max|<=?)\s*(\d{3,7})\s*(?:poly|tri)", ql)
        if m_en_k:
            constraints["max_triangles"] = int(float(m_en_k.group(1)) * 1000)
        elif m_en_n:
            constraints["max_triangles"] = int(m_en_n.group(1))

    # Texture resolution floor: e.g. "4K 이상", "2K", "4096"
    if re.search(r"8k|8192", ql):
        constraints["min_texture_res"] = 8192
    elif re.search(r"4k|4096", ql):
        constraints["min_texture_res"] = 4096
    elif re.search(r"2k|2048", ql):
        constraints["min_texture_res"] = 2048

    # Region/country hints
    if "유럽" in ql or "europe" in ql:
        constraints["region"] = "Europe"
    for tok, cc in COUNTRY_HINTS.items():
        if tok in ql:
            constraints["country"] = cc
            break

    # Tokenize and expand synonyms
    stop_words = {
        "상업적으로", "사용", "가능한", "할", "수", "있는", "기반", "영상에", "사용할",
        "웹에서", "이하", "이상", "필요", "없는", "출처", "표시가", "실제", "데이터",
        "텍스처가", "폴리곤", "만", "webxr에서", "에서", "와", "과", "의", "을", "를",
        "for", "with", "under", "below", "over", "free", "commercial", "use", "without", "attribution", "and", "the", "a", "in",
    }
    raw_tokens = re.findall(r"[A-Za-z0-9가-힣_-]+", ql)
    expanded: list[str] = []
    for t in raw_tokens:
        if len(t) < 2 or t in stop_words or re.fullmatch(r"\d+k?", t):
            continue
        expanded.append(t)
        for ko_key, syns in KO_EN_SYNONYMS.items():
            if ko_key in t:
                expanded.extend(syns)
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq = []
    for kw in expanded:
        if kw not in seen:
            seen.add(kw)
            uniq.append(kw)
    constraints["keywords"] = uniq
    return constraints


def search_assets_db(
    conn: sqlite3.Connection,
    q: str = "",
    category: str | None = None,
    country: str | None = None,
    region: str | None = None,
    license_grade: str | None = None,
    license_bucket: str | None = None,
    commercial_only: bool = False,
    no_attribution: bool = False,
    web_distribution_only: bool = False,
    include_unverified: bool = False,
    fmt: str | None = None,
    max_triangles: int | None = None,
    min_texture_res: int | None = None,
    download_status: str | None = None,
    github_status: str | None = None,
    provider: str | None = None,
    tier: str | None = None,
    favorites_only: bool = False,
    collection_id: int | None = None,
    sort: str = "relevance",
    page: int = 1,
    limit: int = 40,
) -> dict[str, Any]:
    parsed = parse_nl_query(q) if q else {"raw_query": "", "keywords": []}

    eff_commercial = commercial_only or parsed.get("commercial_only", False)
    eff_no_attr = no_attribution or parsed.get("no_attribution", False)
    eff_web_dist = web_distribution_only or parsed.get("web_distribution_only", False)
    eff_max_tris = max_triangles if max_triangles is not None else parsed.get("max_triangles")
    eff_min_tex = min_texture_res if min_texture_res is not None else parsed.get("min_texture_res")
    eff_country = country or parsed.get("country")
    eff_region = region or parsed.get("region")

    where = ["1=1"]
    params: list[Any] = []

    if not include_unverified:
        # Default commercial-safe API policy: exclude unknown licenses when commercial_only is set
        if eff_commercial:
            where.append("a.commercial_use = 'allowed' AND a.license_bucket != 'unknown'")
    if eff_no_attr:
        where.append("a.attribution_required = 'denied'")
    if eff_web_dist:
        where.append("a.web_distribution = 'allowed'")
    if category:
        where.append("LOWER(a.category) = LOWER(?)")
        params.append(category)
    if eff_country:
        where.append("UPPER(a.country) = UPPER(?)")
        params.append(eff_country)
    if eff_region:
        where.append("LOWER(a.region) = LOWER(?)")
        params.append(eff_region)
    if license_grade:
        where.append("UPPER(a.license_grade) = UPPER(?)")
        params.append(license_grade)
    if license_bucket:
        where.append("LOWER(a.license_bucket) = LOWER(?)")
        params.append(license_bucket)
    if fmt:
        where.append("UPPER(a.format) LIKE UPPER(?)")
        params.append(f"%{fmt}%")
    if eff_max_tris is not None:
        # Allow assets whose base triangles OR VR/WEB variant triangles fit the budget
        where.append("(a.triangles <= ? OR EXISTS (SELECT 1 FROM asset_variants v WHERE v.asset_id = a.asset_id AND v.tier IN ('WEB','VR') AND v.triangles > 0 AND v.triangles <= ?))")
        params.extend([eff_max_tris, eff_max_tris])
    if eff_min_tex is not None:
        where.append("a.texture_resolution >= ?")
        params.append(eff_min_tex)
    if download_status:
        where.append("LOWER(a.download_status) = LOWER(?)")
        params.append(download_status)
    if github_status:
        where.append("LOWER(a.github_status) = LOWER(?)")
        params.append(github_status)
    if provider:
        where.append("LOWER(a.provider) LIKE LOWER(?)")
        params.append(f"%{provider}%")
    if tier:
        where.append("UPPER(a.asset_tier) = UPPER(?)")
        params.append(tier)
    if favorites_only:
        where.append("EXISTS (SELECT 1 FROM favorites f WHERE f.asset_id = a.asset_id)")
    if collection_id is not None:
        where.append("EXISTS (SELECT 1 FROM collection_items ci WHERE ci.asset_id = a.asset_id AND ci.collection_id = ?)")
        params.append(collection_id)

    keywords = parsed.get("keywords", [])
    fts_ids: list[str] = []
    if keywords:
        # Build permissive OR FTS5 match query + fallback LIKE scoring
        safe_terms = [re.sub(r'[^A-Za-z0-9가-힣_-]', '', k) for k in keywords if len(k) >= 2]
        safe_terms = [t for t in safe_terms if t][:18]
        if safe_terms:
            fts_query = " OR ".join(f'"{t}"*' for t in safe_terms)
            try:
                fts_rows = conn.execute(
                    "SELECT asset_id, bm25(assets_fts) AS rank FROM assets_fts WHERE assets_fts MATCH ? ORDER BY rank LIMIT 400",
                    (fts_query,),
                ).fetchall()
                fts_ids = [r["asset_id"] for r in fts_rows]
            except sqlite3.OperationalError:
                fts_ids = []
            if fts_ids:
                placeholders = ",".join(["?"] * len(fts_ids))
                where.append(f"a.asset_id IN ({placeholders})")
                params.extend(fts_ids)
            else:
                # Fallback LIKE match across primary fields
                like_clauses = []
                for t in safe_terms[:6]:
                    like_clauses.append("(LOWER(a.name) LIKE ? OR LOWER(a.name_ko) LIKE ? OR LOWER(a.description) LIKE ? OR LOWER(a.tags) LIKE ? OR LOWER(a.category) LIKE ?)")
                    like_pat = f"%{t.lower()}%"
                    params.extend([like_pat] * 5)
                if like_clauses:
                    where.append("(" + " OR ".join(like_clauses) + ")")

    where_sql = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM assets a WHERE {where_sql}", params).fetchone()[0]

    order_map = {
        "relevance": "CASE WHEN a.download_status = 'verified' THEN 0 ELSE 1 END ASC, a.quality_score DESC, a.asset_tier ASC, a.name ASC",
        "quality": "a.quality_score DESC, a.game_ready_score DESC",
        "triangles_asc": "CASE WHEN a.triangles = 0 THEN 999999999 ELSE a.triangles END ASC",
        "triangles_desc": "a.triangles DESC",
        "newest": "a.verified_at DESC, a.downloaded_at DESC",
        "name": "a.name ASC",
    }
    order_sql = order_map.get(sort, order_map["relevance"])

    offset = max(0, (page - 1) * limit)
    rows = conn.execute(
        f"""
        SELECT a.*,
               EXISTS (SELECT 1 FROM favorites f WHERE f.asset_id = a.asset_id) AS is_favorite
        FROM assets a
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        params + [limit, offset],
    ).fetchall()

    items = []
    rank_pos = {aid: i for i, aid in enumerate(fts_ids)}
    for r in rows:
        d = dict(r)
        for jf in ("tags", "bounding_box"):
            if isinstance(d.get(jf), str):
                try:
                    d[jf] = json.loads(d[jf])
                except Exception:
                    pass
        d["is_favorite"] = bool(d.get("is_favorite"))
        d["_fts_rank"] = rank_pos.get(d["asset_id"], 9999)
        items.append(d)

    if sort == "relevance" and fts_ids:
        items.sort(key=lambda x: (0 if x.get("download_status") == "verified" else 1, x["_fts_rank"], -(x.get("quality_score") or 0)))

    for it in items:
        it.pop("_fts_rank", None)

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "parsed_constraints": parsed,
        "items": items,
    }
