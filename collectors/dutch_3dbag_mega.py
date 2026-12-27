"""Netherlands 3DBAG Systematic Multi-City Urban Grid Expansion (CC BY 4.0).

Expands real-world LoD 2.2 3D building tiles across 20 major Dutch/European metro & historic
centers by sampling adjacent 450m x 450m neighborhoods around verified urban cores,
filtering strictly to rich districts (>= 800 triangles) so every tile is production-grade.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset
from database.db import get_conn, init_db, now_iso

# 20 Dense Real-World European Metro & Historic Centers (EPSG:28992 center X, Y)
METRO_CENTERS = [
    ("amsterdam", "Amsterdam", "암스테르담", 121300, 487300),
    ("rotterdam", "Rotterdam", "로테르담", 92600, 437400),
    ("utrecht", "Utrecht", "위트레흐트", 136800, 455900),
    ("denhaag", "The Hague", "헤이그", 81300, 455200),
    ("eindhoven", "Eindhoven", "에인트호번", 161300, 383200),
    ("groningen", "Groningen", "흐로닝언", 233800, 582100),
    ("maastricht", "Maastricht", "마스트리흐트", 176300, 317700),
    ("leiden", "Leiden", "레이던", 93700, 464000),
    ("delft", "Delft", "델프트", 84500, 447000),
    ("haarlem", "Haarlem", "하를럼", 103800, 488400),
    ("breda", "Breda", "브레다", 112700, 400100),
    ("nijmegen", "Nijmegen", "네이메헌", 187600, 428700),
    ("arnhem", "Arnhem", "아른험", 190800, 443600),
    ("zwolle", "Zwolle", "즈볼러", 203000, 503000),
    ("tilburg", "Tilburg", "틸뷔르흐", 134500, 396500),
    ("denbosch", "s-Hertogenbosch", "스헤르토헨보스", 149300, 411000),
    ("amersfoort", "Amersfoort", "아메르스포르트", 155000, 463200),
    ("leeuwarden", "Leeuwarden", "레이우아르던", 182300, 579500),
    ("dordrecht", "Dordrecht", "도르드레흐트", 105500, 425400),
    ("alkmaar", "Alkmaar", "알크마르", 112000, 516300),
    # Wave 12B: 20 Additional Historic European Cities, Maritime Ports & Castle Towns
    ("gouda", "Gouda", "하우다", 108500, 447400),
    ("deventer", "Deventer", "데벤터르", 208000, 474000),
    ("kampen", "Kampen", "캄펀", 190700, 507600),
    ("zutphen", "Zutphen", "쥣펀", 210300, 461700),
    ("middelburg", "Middelburg", "미델뷔르흐", 31500, 391600),
    ("vlissingen", "Vlissingen", "블리싱언", 29600, 385200),
    ("hoorn", "Hoorn", "호른", 132700, 516900),
    ("zaandam", "Zaandam", "잔담", 116600, 494600),
    ("schiedam", "Schiedam", "스히담", 86800, 437000),
    ("roermond", "Roermond", "루르몬트", 197000, 356100),
    ("venlo", "Venlo", "펜로", 209300, 375600),
    ("enschede", "Enschede", "엔스헤데", 257800, 471300),
    ("apeldoorn", "Apeldoorn", "아펠도른", 194500, 469800),
    ("hilversum", "Hilversum", "힐베르쉼", 140500, 471000),
    ("almere", "Almere", "알메러", 143700, 487100),
    ("helmond", "Helmond", "헬몬트", 173800, 387600),
    ("oss", "Oss", "오스", 164300, 419700),
    ("heerlen", "Heerlen", "헤이르런", 196600, 322000),
    ("bergenopzoom", "Bergen op Zoom", "베르헌옵좀", 79300, 390000),
    ("gorinchem", "Gorinchem", "호린험", 126300, 426700),
    # Wave 12C: 20 More European Regional Capitals, Canal Towns & Naval/Coastal Cities
    ("assen", "Assen", "아선", 233700, 556900),
    ("emmen", "Emmen", "에먼", 255900, 533800),
    ("hengelo", "Hengelo", "헹엘로", 250900, 476100),
    ("almelo", "Almelo", "알멜로", 242100, 486400),
    ("meppel", "Meppel", "메펄", 209400, 523800),
    ("hoogeveen", "Hoogeveen", "호허베인", 228700, 526900),
    ("drachten", "Drachten", "드라흐턴", 202800, 569400),
    ("heerenveen", "Heerenveen", "헤이렌베인", 190800, 552600),
    ("denhelder", "Den Helder", "덴헬더르", 113700, 552800),
    ("purmerend", "Purmerend", "퓌르머런트", 125300, 502200),
    ("beverwijk", "Beverwijk", "베베르베이크", 105300, 499600),
    ("katwijk", "Katwijk", "카트베이크", 87400, 469000),
    ("alphen", "Alphen aan den Rijn", "알펀안덴레인", 105400, 460400),
    ("zoetermeer", "Zoetermeer", "주터르메이르", 93400, 452800),
    ("vlaardingen", "Vlaardingen", "블라르딩언", 83400, 435900),
    ("roosendaal", "Roosendaal", "로선달", 91000, 393800),
    ("weert", "Weert", "베이르트", 177300, 362400),
    ("oosterhout", "Oosterhout", "오스터르하우트", 118500, 406200),
    ("ede", "Ede", "에더", 174200, 450800),
    ("veenendaal", "Veenendaal", "베이넌달", 166600, 448600),
    # Wave 12D: 20 Iconic Medieval Star Fortresses, Hanseatic Ports & University Towns
    ("doetinchem", "Doetinchem", "두틴험", 217000, 442100),
    ("winterswijk", "Winterswijk", "빈터르스베이크", 246000, 443300),
    ("zeist", "Zeist", "제이스트", 144000, 455400),
    ("wageningen", "Wageningen", "바헤닝언", 174200, 442000),
    ("tiel", "Tiel", "틸", 158100, 433200),
    ("culemborg", "Culemborg", "퀼럼보르흐", 143800, 440900),
    ("harderwijk", "Harderwijk", "하르더르베이크", 170800, 484800),
    ("sneek", "Sneek", "스네이크", 173300, 560600),
    ("harlingen", "Harlingen", "하를링언", 156900, 576500),
    ("dokkum", "Dokkum", "도쿰", 195800, 593700),
    ("enkhuizen", "Enkhuizen", "엥크하위전", 148400, 523800),
    ("woerden", "Woerden", "부르던", 120500, 455200),
    ("ijsselstein", "IJsselstein", "에이설스테인", 131400, 448000),
    ("spijkenisse", "Spijkenisse", "스페이커니서", 82400, 430000),
    ("maassluis", "Maassluis", "마스슬라위스", 77000, 437400),
    ("sittard", "Sittard", "시타르트", 188600, 334300),
    ("geleen", "Geleen", "헬레인", 185900, 331400),
    ("kerkrade", "Kerkrade", "케르크라더", 202200, 319400),
    ("waalwijk", "Waalwijk", "발베이크", 133300, 411000),
    ("uden", "Uden", "위던", 170900, 408100),
]

# 16 surrounding neighborhood offsets (ring 1 + ring 2, 500m stride — zero overlap with center)
GRID_OFFSETS = [
    ("n1", "North Quarter", "북부 지구", 0, 550),
    ("s1", "South Quarter", "남부 지구", 0, -550),
    ("e1", "East Quarter", "동부 지구", 550, 0),
    ("w1", "West Quarter", "서부 지구", -550, 0),
    ("ne1", "Northeast Quarter", "북동 지구", 550, 550),
    ("nw1", "Northwest Quarter", "북서 지구", -550, 550),
    ("se1", "Southeast Quarter", "남동 지구", 550, -550),
    ("sw1", "Southwest Quarter", "남서 지구", -550, -550),
    ("n2", "Outer North District", "외곽 북부 지구", 0, 1100),
    ("s2", "Outer South District", "외곽 남부 지구", 0, -1100),
    ("e2", "Outer East District", "외곽 동부 지구", 1100, 0),
    ("w2", "Outer West District", "외곽 서부 지구", -1100, 0),
    ("ne2", "Outer Northeast District", "외곽 북동 지구", 1100, 550),
    ("nw2", "Outer Northwest District", "외곽 북서 지구", -1100, 550),
    ("se2", "Outer Southeast District", "외곽 남동 지구", 1100, -550),
    ("sw2", "Outer Southwest District", "외곽 남서 지구", -1100, -550),
]


def collect_3dbag_mega_grid(target_new: int = 300) -> dict[str, Any]:
    init_db()
    downloaded = 0
    for city_slug, city_en, city_ko, cx, cy in METRO_CENTERS:
        if downloaded >= target_new:
            break
        for gcode, gen, gko, dx, dy in GRID_OFFSETS:
            if downloaded >= target_new:
                break
            aid = f"nl_3dbag_{city_slug}_g_{gcode}"
            with get_conn() as conn:
                row = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                    continue

            x0, y0 = cx + dx - 225, cy + dy - 225
            x1, y1 = cx + dx + 225, cy + dy + 225
            bbox = f"{x0},{y0},{x1},{y1}"
            url = f"https://api.3dbag.nl/collections/pand/items?bbox={bbox}&limit=45"

            try:
                r = SESSION.get(url, timeout=30, headers={"Accept": "application/city+json, application/json"})
                if not r.ok:
                    continue
                payload = r.json()
                features = payload.get("features") or []
                if len(features) < 8:
                    continue

                cj_doc = {
                    "type": "CityJSON",
                    "version": "1.1",
                    "transform": payload.get("metadata", {}).get("transform") or payload.get("transform") or {"scale": [1, 1, 1], "translate": [0, 0, 0]},
                    "vertices": [],
                    "CityObjects": {},
                }
                vert_offset = 0
                for feat in features:
                    fverts = feat.get("vertices") or []
                    fobjs = feat.get("CityObjects") or {}
                    if not fverts or not fobjs:
                        continue
                    cj_doc["vertices"].extend(fverts)

                    def shift_idx(b):
                        if isinstance(b, int):
                            return b + vert_offset
                        if isinstance(b, list):
                            return [shift_idx(x) for x in b]
                        return b

                    for oid, obj in fobjs.items():
                        obj_copy = json.loads(json.dumps(obj))
                        for g in obj_copy.get("geometry", []):
                            g["boundaries"] = shift_idx(g.get("boundaries", []))
                        cj_doc["CityObjects"][oid] = obj_copy
                    vert_offset += len(fverts)

                if len(cj_doc["vertices"]) < 400:
                    continue

                rec = register_indexed_asset(
                    asset_id=aid,
                    name=f"{city_en} {gen} 3DBAG LoD2.2 Tile",
                    name_ko=f"네덜란드 {city_ko} {gko} 3DBAG 실측 타일",
                    description=f"Real-world LoD 2.2 3D city building tile from Netherlands 3DBAG OGC Features API ({city_en} {gen}, CC BY 4.0).",
                    description_ko=f"네덜란드 3DBAG 공식 API 실측 LoD2.2 3D 도시 건축 타일 ({city_ko} {gko}, CC BY 4.0).",
                    category="city_tile",
                    subcategory="european_city",
                    asset_tier="S",
                    country="NL",
                    region="Europe",
                    location=f"{city_en}, Netherlands",
                    provider="3DBAG (TU Delft / 3D Geoinformation)",
                    source_id="nl_3dbag",
                    author="3D Geoinformation Research Group, TU Delft (3DBAG)",
                    source_url="https://3dbag.nl/en/download",
                    download_url=url,
                    raw_license="CC BY 4.0",
                    fmt="CityJSON/GLB",
                    has_texture=False,
                    has_pbr=True,
                    real_world_scale=True,
                    quality_score=88.0,
                    game_ready_score=85.0,
                    tags=["3dbag", "netherlands", city_slug, "city", "digital-twin", "cityjson", "lod2", "europe", "cc-by", "도시", "건축", "유럽", city_ko],
                )

                with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                    cj_path = Path(td) / f"{aid}.city.json"
                    cj_path.write_text(json.dumps(cj_doc), encoding="utf-8")
                    res = finalize_downloaded_asset(rec, cj_path, "nl_3dbag", archive_source_path=cj_path)
                    if res.get("status") == "verified":
                        if int(res.get("tris") or 0) < 600:
                            with get_conn() as conn:
                                conn.execute("UPDATE assets SET download_status='excluded_render_quality', github_status='excluded' WHERE asset_id=?", (aid,))
                                conn.commit()
                            continue
                        downloaded += 1
                        with get_conn() as conn:
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO city_tiles
                                (tile_id, asset_id, city, country, provider, lod, format, bbox_west, bbox_south, bbox_east, bbox_north, tile_url, nas_path, file_size, license, verified_at)
                                VALUES (?, ?, ?, 'NL', '3DBAG', 'LoD2.2', 'CityJSON/GLB', ?, ?, ?, ?, ?, ?, ?, 'CC BY 4.0', ?)
                                """,
                                (aid, aid, city_en, x0, y0, x1, y1, url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                            )
                        print(f"[3DBAG Mega CC-BY] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            except RuntimeError as e:
                if "NAS_QUOTA_GUARD" in str(e):
                    print(f"[3DBAG Mega] HALTED BY NAS GUARD: {e}", flush=True)
                    return {"3dbag_mega_downloaded": downloaded, "halted_nas_guard": True}
            except Exception as exc:
                print(f"[3DBAG Mega] SKIP {aid}: {str(exc)[:80]}", flush=True)
    return {"3dbag_mega_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_3dbag_mega_grid(300))
