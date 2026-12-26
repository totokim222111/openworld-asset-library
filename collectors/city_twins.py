"""Global Open 3D City Digital Twins Collector (Japan PLATEAU CC BY 4.0 + Netherlands 3DBAG CC BY 4.0 + Spatial Tile Index)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db, now_iso

# Verified Dutch city districts in EPSG:28992 (Amersfoort / RD New) for 3DBAG OGC API
DUTCH_DISTRICTS = [
    ("delft_centrum", "Delft Historic Center 3DBAG LoD2.2 Tile", "네덜란드 델프트 구도심 3DBAG 실측 타일", "Delft, Netherlands", "84300,446800,84650,447150"),
    ("amsterdam_canal", "Amsterdam Canal Ring 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 운하 지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "121100,487100,121450,487450"),
    ("rotterdam_center", "Rotterdam City Center 3DBAG LoD2.2 Tile", "네덜란드 로테르담 도심 3DBAG 실측 타일", "Rotterdam, Netherlands", "92400,437200,92800,437600"),
    ("utrecht_dom", "Utrecht Dom Quarter 3DBAG LoD2.2 Tile", "네덜란드 위트레흐트 도심 3DBAG 실측 타일", "Utrecht, Netherlands", "136600,455700,137000,456100"),
    ("den_haag_binnenhof", "The Hague Binnenhof 3DBAG LoD2.2 Tile", "네덜란드 헤이그 비넨호프 3DBAG 실측 타일", "The Hague, Netherlands", "81100,455000,81500,455400"),
    ("leiden_centrum", "Leiden Historic Center 3DBAG LoD2.2 Tile", "네덜란드 레이던 구도심 3DBAG 실측 타일", "Leiden, Netherlands", "93500,463800,93900,464200"),
    ("haarlem_grote_markt", "Haarlem Grote Markt 3DBAG LoD2.2 Tile", "네덜란드 하를럼 광장 3DBAG 실측 타일", "Haarlem, Netherlands", "103600,488200,104000,488600"),
    ("groningen_center", "Groningen City Center 3DBAG LoD2.2 Tile", "네덜란드 흐로닝언 도심 3DBAG 실측 타일", "Groningen, Netherlands", "233600,581900,234000,582300"),
    ("maastricht_vrijthof", "Maastricht Vrijthof 3DBAG LoD2.2 Tile", "네덜란드 마스트리흐트 광장 3DBAG 실측 타일", "Maastricht, Netherlands", "176100,317500,176500,317900"),
    ("eindhoven_center", "Eindhoven City Center 3DBAG LoD2.2 Tile", "네덜란드 에인트호번 도심 3DBAG 실측 타일", "Eindhoven, Netherlands", "161100,383000,161500,383400"),
    ("nijmegen_waalkade", "Nijmegen Waalkade 3DBAG LoD2.2 Tile", "네덜란드 네이메헌 구도심 3DBAG 실측 타일", "Nijmegen, Netherlands", "187400,428500,187800,428900"),
    ("alkmaar_kaasmarkt", "Alkmaar Cheese Market 3DBAG LoD2.2 Tile", "네덜란드 알크마르 구도심 3DBAG 실측 타일", "Alkmaar, Netherlands", "111800,516100,112200,516500"),
    ("breda_centrum", "Breda Historic Center 3DBAG LoD2.2 Tile", "네덜란드 브레다 구도심 3DBAG 실측 타일", "Breda, Netherlands", "112500,399900,112900,400300"),
    ("arnhem_centrum", "Arnhem City Center 3DBAG LoD2.2 Tile", "네덜란드 아른험 도심 3DBAG 실측 타일", "Arnhem, Netherlands", "190600,443400,191000,443800"),
    ("zwolle_sassenpoort", "Zwolle Historic Center 3DBAG LoD2.2 Tile", "네덜란드 즈볼러 구도심 3DBAG 실측 타일", "Zwolle, Netherlands", "202800,502800,203200,503200"),
    ("gouda_markt", "Gouda Market Square 3DBAG LoD2.2 Tile", "네덜란드 하우다 광장 3DBAG 실측 타일", "Gouda, Netherlands", "108300,447200,108700,447600"),
    ("middelburg_abdij", "Middelburg Abbey Quarter 3DBAG LoD2.2 Tile", "네덜란드 미델뷔르흐 수도원 지구 3DBAG 실측 타일", "Middelburg, Netherlands", "31300,391400,31700,391800"),
    ("amersfoort_koppelpoort", "Amersfoort Old Town 3DBAG LoD2.2 Tile", "네덜란드 아메르스포르트 구도심 3DBAG 실측 타일", "Amersfoort, Netherlands", "154800,463000,155200,463400"),
    ("amsterdam_dam", "Amsterdam Dam Square 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 담 광장 3DBAG 실측 타일", "Amsterdam, Netherlands", "121150,487150,121550,487550"),
    ("amsterdam_museumplein", "Amsterdam Museum Quarter 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 박물관 지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "120200,485400,120600,485800"),
    ("rotterdam_kopvanzuid", "Rotterdam Kop van Zuid 3DBAG LoD2.2 Tile", "네덜란드 로테르담 콥 판 자위트 3DBAG 실측 타일", "Rotterdam, Netherlands", "92600,435400,93050,435850"),
    ("deventer_brink", "Deventer Historic Brink 3DBAG LoD2.2 Tile", "네덜란드 데벤터르 구도심 3DBAG 실측 타일", "Deventer, Netherlands", "207800,473800,208200,474200"),
    ("kampen_ijssel", "Kampen Hanseatic Quarter 3DBAG LoD2.2 Tile", "네덜란드 캄펀 한자동맹 구도심 3DBAG 실측 타일", "Kampen, Netherlands", "190500,507400,190900,507800"),
    ("zutphen_oldtown", "Zutphen Medieval Old Town 3DBAG LoD2.2 Tile", "네덜란드 쥣펀 중세 구도심 3DBAG 실측 타일", "Zutphen, Netherlands", "210100,461500,210500,461900"),
    ("denbosch_markt", "s-Hertogenbosch Historic Center 3DBAG LoD2.2 Tile", "네덜란드 스헤르토헨보스 구도심 3DBAG 실측 타일", "'s-Hertogenbosch, Netherlands", "149100,410800,149500,411200"),
    ("leeuwarden_center", "Leeuwarden Historic Center 3DBAG LoD2.2 Tile", "네덜란드 레이우아르던 구도심 3DBAG 실측 타일", "Leeuwarden, Netherlands", "182100,579300,182500,579700"),
    ("dordrecht_harbor", "Dordrecht Old Harbor 3DBAG LoD2.2 Tile", "네덜란드 도르드레흐트 구항구 3DBAG 실측 타일", "Dordrecht, Netherlands", "105300,425200,105700,425600"),
    ("hoorn_harbor", "Hoorn Historic Port 3DBAG LoD2.2 Tile", "네덜란드 호른 역사 항구 3DBAG 실측 타일", "Hoorn, Netherlands", "132500,516700,132900,517100"),
    ("harlingen_port", "Harlingen Historic Port 3DBAG LoD2.2 Tile", "네덜란드 하를링언 역사 항구 3DBAG 실측 타일", "Harlingen, Netherlands", "156700,576300,157100,576700"),
    ("enschede_center", "Enschede City Center 3DBAG LoD2.2 Tile", "네덜란드 엔스헤데 도심 3DBAG 실측 타일", "Enschede, Netherlands", "257600,471100,258000,471500"),
    # Wave 9 Expansion: 20 Historic Star Fortresses, Canals & European Old Towns (CC BY 4.0)
    ("naarden_vesting", "Naarden Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 나르던 성곽도시(별요새) 3DBAG 실측 타일", "Naarden, Netherlands", "139600,478400,140100,478900"),
    ("brielle_vesting", "Brielle Historic Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 브릴러 요새도시 3DBAG 실측 타일", "Brielle, Netherlands", "70400,435200,70900,435700"),
    ("willemstad_vesting", "Willemstad Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 빌럼스타트 별요새 3DBAG 실측 타일", "Willemstad, Netherlands", "89800,411700,90300,412200"),
    ("heusd_vesting", "Heusden Fortified Town 3DBAG LoD2.2 Tile", "네덜란드 회스던 중세 성곽도시 3DBAG 실측 타일", "Heusden, Netherlands", "137500,415900,138000,416400"),
    ("amsterdam_jordaan", "Amsterdam Jordaan Quarter 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 요르단 지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "120300,487300,120700,487700"),
    ("amsterdam_zuidas", "Amsterdam Zuidas Financial District 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 자위다스 고층지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "119900,483100,120400,483600"),
    ("rotterdam_delfshaven", "Rotterdam Historic Delfshaven 3DBAG LoD2.2 Tile", "네덜란드 로테르담 델프스하번 구항구 3DBAG 실측 타일", "Rotterdam, Netherlands", "89800,435800,90200,436200"),
    ("utrecht_oudegracht", "Utrecht Oudegracht Canal 3DBAG LoD2.2 Tile", "네덜란드 위트레흐트 아우더흐라흐트 운하 3DBAG 실측 타일", "Utrecht, Netherlands", "136300,455400,136700,455800"),
    ("denhaag_scheveningen", "The Hague Scheveningen Pier District 3DBAG LoD2.2 Tile", "네덜란드 헤이그 스헤베닝언 해변지구 3DBAG 실측 타일", "The Hague, Netherlands", "78700,458700,79100,459100"),
    ("delft_tucampus", "TU Delft Campus Architecture 3DBAG LoD2.2 Tile", "네덜란드 델프트 공대 캠퍼스 3DBAG 실측 타일", "Delft, Netherlands", "85100,445900,85600,446400"),
    ("enkhuizen_port", "Enkhuizen Historic Harbor 3DBAG LoD2.2 Tile", "네덜란드 엥크하위전 역사 항구 3DBAG 실측 타일", "Enkhuizen, Netherlands", "148200,523600,148700,524100"),
    ("edam_oldtown", "Edam Historic Cheese Town 3DBAG LoD2.2 Tile", "네덜란드 에담 전통 구도심 3DBAG 실측 타일", "Edam, Netherlands", "131900,502700,132300,503100"),
    ("volendam_harbor", "Volendam Traditional Fishing Harbor 3DBAG LoD2.2 Tile", "네덜란드 볼렌담 전통 어촌항구 3DBAG 실측 타일", "Volendam, Netherlands", "133800,500600,134200,501000"),
    ("zaandam_zaanseschans", "Zaanse Schans Windmill Village 3DBAG LoD2.2 Tile", "네덜란드 잔세스칸스 풍차마을 3DBAG 실측 타일", "Zaandam, Netherlands", "116100,498200,116600,498700"),
    ("maastricht_wyck", "Maastricht Wyck Riverside Quarter 3DBAG LoD2.2 Tile", "네덜란드 마스트리흐트 베이크 강변지구 3DBAG 실측 타일", "Maastricht, Netherlands", "176800,317500,177200,317900"),
    ("roermond_munster", "Roermond Munster Square 3DBAG LoD2.2 Tile", "네덜란드 루르몬트 구도심 3DBAG 실측 타일", "Roermond, Netherlands", "196800,355900,197200,356300"),
    ("venlo_centrum", "Venlo Historic Center 3DBAG LoD2.2 Tile", "네덜란드 펜로 구도심 3DBAG 실측 타일", "Venlo, Netherlands", "209100,375400,209500,375800"),
    ("tilburg_centrum", "Tilburg City Center 3DBAG LoD2.2 Tile", "네덜란드 틸뷔르흐 도심 3DBAG 실측 타일", "Tilburg, Netherlands", "134300,396300,134700,396700"),
    ("vlissingen_port", "Vlissingen Maritime Port 3DBAG LoD2.2 Tile", "네덜란드 블리싱언 항구도시 3DBAG 실측 타일", "Vlissingen, Netherlands", "29400,385000,29900,385500"),
    ("elburg_grid", "Elburg Medieval Grid Fortress Town 3DBAG LoD2.2 Tile", "네덜란드 엘뷔르흐 중세 격자성곽도시 3DBAG 실측 타일", "Elburg, Netherlands", "185200,495500,185600,495900"),
    # Wave 10 Expansion: 30 Historic Star Fortresses, Frisian Eleven Cities, Castles & Maritime Towns (CC BY 4.0)
    ("bourtange_fortress", "Bourtange Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 부르탕어 별요새 성곽마을 3DBAG 실측 타일", "Bourtange, Netherlands", "274400,558600,274900,559100"),
    ("sluis_fortress", "Sluis Medieval Fortified Town 3DBAG LoD2.2 Tile", "네덜란드 슬라위스 중세 성곽도시 3DBAG 실측 타일", "Sluis, Netherlands", "14700,371100,15200,371600"),
    ("hulst_fortress", "Hulst Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 휠스트 별요새 도시 3DBAG 실측 타일", "Hulst, Netherlands", "61900,366700,62400,367200"),
    ("veere_harbor", "Veere Historic VOC Harbor 3DBAG LoD2.2 Tile", "네덜란드 베러 역사 항구마을 3DBAG 실측 타일", "Veere, Netherlands", "35500,396600,36000,397100"),
    ("zierikzee_oldtown", "Zierikzee Medieval Monument Town 3DBAG LoD2.2 Tile", "네덜란드 지릭제이 중세 유산도시 3DBAG 실측 타일", "Zierikzee, Netherlands", "52700,407400,53200,407900"),
    ("doesburg_hanseatic", "Doesburg Hanseatic City 3DBAG LoD2.2 Tile", "네덜란드 두스뷔르흐 한자동맹 도시 3DBAG 실측 타일", "Doesburg, Netherlands", "206300,447500,206800,448000"),
    ("monnickendam_port", "Monnickendam Historic Fishing Town 3DBAG LoD2.2 Tile", "네덜란드 모니컨담 역사 항구도시 3DBAG 실측 타일", "Monnickendam, Netherlands", "130600,496600,131100,497100"),
    ("medemblik_castle", "Medemblik Radboud Castle Quarter 3DBAG LoD2.2 Tile", "네덜란드 메덤블릭 성곽항구 지구 3DBAG 실측 타일", "Medemblik, Netherlands", "135800,531500,136300,532000"),
    ("dokkum_fortress", "Dokkum Frisian Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 도쿰 프리슬란트 성곽도시 3DBAG 실측 타일", "Dokkum, Netherlands", "195600,593500,196100,594000"),
    ("sneek_waterpoort", "Sneek Historic Watergate Center 3DBAG LoD2.2 Tile", "네덜란드 스네이크 수문 구도심 3DBAG 실측 타일", "Sneek, Netherlands", "173100,560400,173600,560900"),
    ("franeker_planetarium", "Franeker Historic University Town 3DBAG LoD2.2 Tile", "네덜란드 프라네커 역사 대학도시 3DBAG 실측 타일", "Franeker, Netherlands", "165300,577400,165800,577900"),
    ("bolsward_hanseatic", "Bolsward Hanseatic Town 3DBAG LoD2.2 Tile", "네덜란드 볼스바르트 한자동맹 구도심 3DBAG 실측 타일", "Bolsward, Netherlands", "163900,563600,164400,564100"),
    ("hindeloopen_port", "Hindeloopen Traditional Zuiderzee Port 3DBAG LoD2.2 Tile", "네덜란드 힌덜로펀 전통 어촌항구 3DBAG 실측 타일", "Hindeloopen, Netherlands", "155900,550400,156400,550900"),
    ("stavoren_harbor", "Stavoren Ancient Frisian Harbor 3DBAG LoD2.2 Tile", "네덜란드 스타보런 고대 항구도시 3DBAG 실측 타일", "Stavoren, Netherlands", "153100,543600,153600,544100"),
    ("workum_center", "Workum Historic Frisian Town 3DBAG LoD2.2 Tile", "네덜란드 보르쿰 프리슬란트 구도심 3DBAG 실측 타일", "Workum, Netherlands", "158300,554500,158800,555000"),
    ("sloten_fortress", "Sloten Miniature Star Fortress 3DBAG LoD2.2 Tile", "네덜란드 슬로턴 소형 성곽도시 3DBAG 실측 타일", "Sloten, Netherlands", "172100,545000,172600,545500"),
    ("wijk_duurstede", "Wijk bij Duurstede Castle Town 3DBAG LoD2.2 Tile", "네덜란드 베이크베이뒤르스테더 성곽도시 3DBAG 실측 타일", "Wijk bij Duurstede, Netherlands", "151900,442800,152400,443300"),
    ("vianen_oldtown", "Vianen Historic Walled Town 3DBAG LoD2.2 Tile", "네덜란드 비아넌 성벽 구도심 3DBAG 실측 타일", "Vianen, Netherlands", "134400,444700,134900,445200"),
    ("schoonhoven_silver", "Schoonhoven Historic Silver Town 3DBAG LoD2.2 Tile", "네덜란드 스혼호번 역사 구도심 3DBAG 실측 타일", "Schoonhoven, Netherlands", "117700,439800,118200,440300"),
    ("oudewater_center", "Oudewater Historic Canal Town 3DBAG LoD2.2 Tile", "네덜란드 아우더바터르 운하 구도심 3DBAG 실측 타일", "Oudewater, Netherlands", "119100,448100,119600,448600"),
    ("gorinchem_fortress", "Gorinchem Fortified River City 3DBAG LoD2.2 Tile", "네덜란드 호린험 강변 요새도시 3DBAG 실측 타일", "Gorinchem, Netherlands", "126100,426500,126600,427000"),
    ("woudrichem_fortress", "Woudrichem Medieval River Fortress 3DBAG LoD2.2 Tile", "네덜란드 바우드리험 중세 강변요새 3DBAG 실측 타일", "Woudrichem, Netherlands", "128300,425200,128800,425700"),
    ("zaltbommel_oldtown", "Zaltbommel Medieval Waal Town 3DBAG LoD2.2 Tile", "네덜란드 잘트보멀 중세 강변도시 3DBAG 실측 타일", "Zaltbommel, Netherlands", "145100,424400,145600,424900"),
    ("ravenstein_fortress", "Ravenstein Fortified Maas Town 3DBAG LoD2.2 Tile", "네덜란드 라번스테인 성곽마을 3DBAG 실측 타일", "Ravenstein, Netherlands", "173600,422900,174100,423400"),
    ("grave_fortress", "Grave Historic Fortified Town 3DBAG LoD2.2 Tile", "네덜란드 흐라버 역사 요새도시 3DBAG 실측 타일", "Grave, Netherlands", "179100,418900,179600,419400"),
    ("thorn_white_town", "Thorn Historic White Village 3DBAG LoD2.2 Tile", "네덜란드 토른 역사 백색마을 3DBAG 실측 타일", "Thorn, Netherlands", "186200,352300,186700,352800"),
    ("valkenburg_castle", "Valkenburg Castle Ruin Town 3DBAG LoD2.2 Tile", "네덜란드 팔컨뷔르흐 고성마을 3DBAG 실측 타일", "Valkenburg, Netherlands", "185700,319200,186200,319700"),
    ("bergen_op_zoom", "Bergen op Zoom Markiezenhof Quarter 3DBAG LoD2.2 Tile", "네덜란드 베르헌옵좀 구도심 3DBAG 실측 타일", "Bergen op Zoom, Netherlands", "79100,389800,79600,390300"),
    ("coevorden_fortress", "Coevorden Star Fortress City 3DBAG LoD2.2 Tile", "네덜란드 쿠보르던 별요새 도시 3DBAG 실측 타일", "Coevorden, Netherlands", "246800,520100,247300,520600"),
    ("schiedam_windmills", "Schiedam Historic Windmill Canal 3DBAG LoD2.2 Tile", "네덜란드 스히담 풍차 운하지구 3DBAG 실측 타일", "Schiedam, Netherlands", "86500,436700,87000,437200"),
]


def collect_3dbag_tiles() -> dict[str, Any]:
    """Fetch real live CityJSON 3D building tiles from Netherlands 3DBAG API (CC BY 4.0) and convert to GLB."""
    init_db()
    downloaded = 0
    for slug, name, name_ko, loc, bbox in DUTCH_DISTRICTS:
        aid = f"nl_3dbag_{slug}"
        url = f"https://api.3dbag.nl/collections/pand/items?bbox={bbox}&limit=45"
        rec = register_indexed_asset(
            asset_id=aid,
            name=name,
            name_ko=name_ko,
            description=f"Real-world LoD 2.2 3D city building tile from Netherlands 3DBAG OGC Features API ({loc}, CC BY 4.0).",
            description_ko=f"네덜란드 3DBAG 공식 API에서 수집한 실측 LoD2.2 3D 도시 건축 타일 ({loc}, CC BY 4.0).",
            category="city_tile",
            subcategory="european_city",
            asset_tier="S",
            country="NL",
            region="Europe",
            location=loc,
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
            tags=["3dbag", "netherlands", "city", "digital-twin", "cityjson", "lod2", "europe", "cc-by", "도시", "건축", "유럽"],
        )
        with get_conn() as conn:
            row = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if row and row["download_status"] == "verified":
                downloaded += 1
                continue
        try:
            r = SESSION.get(url, timeout=40, headers={"Accept": "application/city+json, application/json"})
            r.raise_for_status()
            payload = r.json()
            # 3DBAG API returns CityJSONFeatures wrapped inside {metadata, feature: ...} or FeatureCollection
            # Build valid CityJSON v1.1 document from API response
            cj_doc = {
                "type": "CityJSON",
                "version": "1.1",
                "transform": payload.get("metadata", {}).get("transform") or payload.get("transform") or {"scale": [1, 1, 1], "translate": [0, 0, 0]},
                "vertices": [],
                "CityObjects": {},
            }
            features = payload.get("features") or []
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

            if not cj_doc["vertices"]:
                print(f"[3DBAG] Empty vertices for {slug}")
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                cj_path = Path(td) / f"{slug}.city.json"
                cj_path.write_text(json.dumps(cj_doc), encoding="utf-8")
                res = finalize_downloaded_asset(rec, cj_path, "nl_3dbag", archive_source_path=cj_path)
                if res.get("status") == "verified":
                    downloaded += 1
                    bparts = [float(x) for x in bbox.split(",")]
                    with get_conn() as conn:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO city_tiles
                            (tile_id, asset_id, city, country, provider, lod, format, bbox_west, bbox_south, bbox_east, bbox_north, tile_url, nas_path, file_size, license, verified_at)
                            VALUES (?, ?, ?, 'NL', '3DBAG', 'LoD2.2', 'CityJSON/GLB', ?, ?, ?, ?, ?, ?, ?, 'CC BY 4.0', ?)
                            """,
                            (aid, aid, loc.split(",")[0], bparts[0], bparts[1], bparts[2], bparts[3], url, res.get("web_glb", ""), res.get("web_bytes", 0), now_iso()),
                        )
                print(f"[3DBAG CC-BY] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B")
        except Exception as exc:
            print(f"[3DBAG] ERR {slug}: {exc}")

    return {"3dbag_downloaded": downloaded}


def index_japan_plateau(limit: int = 80) -> dict[str, Any]:
    """Index official Japanese MLIT PLATEAU 3D City Models via G-Spatial CKAN API (CC BY 4.0)."""
    init_db()
    r = SESSION.get(
        f"https://www.geospatial.jp/ckan/api/3/action/package_search?q=PLATEAU+3D&rows={limit}",
        timeout=35,
    )
    r.raise_for_status()
    results = r.json().get("result", {}).get("results", [])

    indexed = 0
    tiles_added = 0
    with get_conn() as conn:
        for pkg in results:
            name_slug = pkg.get("name") or ""
            title = pkg.get("title") or name_slug
            if not name_slug or "plateau" not in (name_slug + title).lower():
                continue
            aid = f"jp_plateau_{slugify(name_slug, 38)}"
            resources = pkg.get("resources") or []
            # Find OBJ / 3D Tiles / CityGML download link
            best_res = None
            for res in resources:
                fmt_u = (res.get("format") or res.get("name") or "").upper()
                if any(k in fmt_u for k in ["3D TILES", "OBJ", "FBX", "CITYGML", "ZIP", "GLB"]):
                    best_res = res
                    if "OBJ" in fmt_u or "3D TILES" in fmt_u:
                        break
            dl_url = best_res.get("url", "") if best_res else f"https://www.geospatial.jp/ckan/dataset/{name_slug}"
            fmt = (best_res.get("format") or "CityGML/OBJ/3DTiles") if best_res else "CityGML"
            src_url = f"https://www.geospatial.jp/ckan/dataset/{name_slug}"

            register_indexed_asset(
                asset_id=aid,
                name=f"PLATEAU Japan 3D City - {title}",
                name_ko=f"일본 국토교통성 PLATEAU 3D 도시모델 ({title})",
                description=f"Official Japanese Ministry of Land, Infrastructure, Transport and Tourism (MLIT) Project PLATEAU 3D City Model ({title}). Open data under CC BY 4.0.",
                description_ko=f"일본 국토교통성 PLATEAU 프로젝트 공식 3D 도시모델 ({title}, CC BY 4.0).",
                category="city_tile",
                subcategory="japanese_city",
                asset_tier="S",
                country="JP",
                region="Asia",
                location="Japan",
                provider="MLIT Project PLATEAU (Japan)",
                source_id="jp_mlit_plateau",
                author="Ministry of Land, Infrastructure, Transport and Tourism (MLIT Japan)",
                source_url=src_url,
                download_url=dl_url,
                raw_license="CC BY 4.0",
                fmt=fmt[:24],
                has_texture=True,
                has_pbr=False,
                real_world_scale=True,
                quality_score=93.0,
                game_ready_score=80.0,
                tags=["japan", "japanese", "plateau", "mlit", "city", "urban", "digital-twin", "3dtiles", "citygml", "cc-by", "일본", "도시", "건축", "야간"],
                conn=conn,
            )
            indexed += 1

            conn.execute(
                """
                INSERT OR REPLACE INTO city_tiles
                (tile_id, asset_id, city, country, provider, lod, format, tile_url, license, verified_at)
                VALUES (?, ?, ?, 'JP', 'MLIT PLATEAU', 'LOD2', ?, ?, 'CC BY 4.0', ?)
                """,
                (aid, aid, title[:60], fmt[:24], dl_url, now_iso()),
            )
            tiles_added += 1

    return {"plateau_indexed": indexed, "city_tiles_added": tiles_added}


if __name__ == "__main__":
    print(collect_3dbag_tiles())
    print(index_japan_plateau(80))
