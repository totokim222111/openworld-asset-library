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
    # Wave 11 Expansion: 40 European Castles, Shipyards, University Quarters & Historic Fortified Centers (CC BY 4.0)
    ("amsterdam_centraal", "Amsterdam Centraal Station Quarter 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 중앙역 지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "121500,487700,122000,488200"),
    ("amsterdam_ndsm", "Amsterdam NDSM Historic Shipyard 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 NDSM 역사 조선소 3DBAG 실측 타일", "Amsterdam, Netherlands", "120000,490200,120500,490700"),
    ("amsterdam_depijp", "Amsterdam De Pijp Quarter 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 더 페이프 지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "121200,485100,121700,485600"),
    ("amsterdam_oosterdok", "Amsterdam Oosterdok Maritime Quarter 3DBAG LoD2.2 Tile", "네덜란드 암스테르담 오스터르독 해양지구 3DBAG 실측 타일", "Amsterdam, Netherlands", "122500,487200,123000,487700"),
    ("rotterdam_euromast", "Rotterdam Park & Euromast Quarter 3DBAG LoD2.2 Tile", "네덜란드 로테르담 유로마스트 공원지구 3DBAG 실측 타일", "Rotterdam, Netherlands", "91000,435700,91500,436200"),
    ("rotterdam_maashaven", "Rotterdam Maashaven Industrial Harbor 3DBAG LoD2.2 Tile", "네덜란드 로테르담 마스하번 산업항구 3DBAG 실측 타일", "Rotterdam, Netherlands", "92400,434500,92900,435000"),
    ("rotterdam_kralingen", "Rotterdam Kralingen Quarter 3DBAG LoD2.2 Tile", "네덜란드 로테르담 크랄링언 지구 3DBAG 실측 타일", "Rotterdam, Netherlands", "94800,437600,95300,438100"),
    ("eindhoven_strijps", "Eindhoven Strijp-S Industrial Campus 3DBAG LoD2.2 Tile", "네덜란드 에인트호번 스트레이프S 산업단지 3DBAG 실측 타일", "Eindhoven, Netherlands", "159600,384200,160100,384700"),
    ("denhaag_peacepalace", "The Hague Peace Palace Quarter 3DBAG LoD2.2 Tile", "네덜란드 헤이그 평화궁 지구 3DBAG 실측 타일", "The Hague, Netherlands", "80300,456000,80800,456500"),
    ("leiden_rapenburg", "Leiden Rapenburg University Canal 3DBAG LoD2.2 Tile", "네덜란드 레이던 라펀뷔르흐 대학운하 3DBAG 실측 타일", "Leiden, Netherlands", "93100,463400,93600,463900"),
    ("delft_prinsenhof", "Delft Prinsenhof Historic Quarter 3DBAG LoD2.2 Tile", "네덜란드 델프트 프린선호프 역사지구 3DBAG 실측 타일", "Delft, Netherlands", "84000,446900,84500,447400"),
    ("haarlem_spaarne", "Haarlem Spaarne Riverfront 3DBAG LoD2.2 Tile", "네덜란드 하를럼 스파르너 강변지구 3DBAG 실측 타일", "Haarlem, Netherlands", "104100,488000,104600,488500"),
    ("groningen_martini", "Groningen Martinitoren Historic Core 3DBAG LoD2.2 Tile", "네덜란드 흐로닝언 마르티니탑 구도심 3DBAG 실측 타일", "Groningen, Netherlands", "233800,582000,234300,582500"),
    ("maastricht_servaas", "Maastricht Sint Servaas Bridge Quarter 3DBAG LoD2.2 Tile", "네덜란드 마스트리흐트 성세르바스교 지구 3DBAG 실측 타일", "Maastricht, Netherlands", "176400,317500,176900,318000"),
    ("nijmegen_valkhof", "Nijmegen Valkhof Fortress Hill 3DBAG LoD2.2 Tile", "네덜란드 네이메헌 발크호프 성채언덕 3DBAG 실측 타일", "Nijmegen, Netherlands", "187900,428500,188400,429000"),
    ("utrecht_centraal", "Utrecht Centraal & Jaarbeurs District 3DBAG LoD2.2 Tile", "네덜란드 위트레흐트 중앙역 지구 3DBAG 실측 타일", "Utrecht, Netherlands", "135500,455500,136000,456000"),
    ("breda_kasteel", "Breda Castle & Begijnhof Quarter 3DBAG LoD2.2 Tile", "네덜란드 브레다 성채·베긴호프 지구 3DBAG 실측 타일", "Breda, Netherlands", "112700,400300,113200,400800"),
    ("denbosch_sintjan", "s-Hertogenbosch Sint-Jan Cathedral Quarter 3DBAG LoD2.2 Tile", "네덜란드 스헤르토헨보스 성요한 대성당 지구 3DBAG 실측 타일", "'s-Hertogenbosch, Netherlands", "149400,410800,149900,411300"),
    ("muiden_muiderslot", "Muiden Muiderslot Castle Town 3DBAG LoD2.2 Tile", "네덜란드 마위던 마위더르슬롯 고성마을 3DBAG 실측 타일", "Muiden, Netherlands", "133300,482800,133800,483300"),
    ("weesp_fortress", "Weesp Historic Fortress & Windmills 3DBAG LoD2.2 Tile", "네덜란드 베이습 역사 성곽마을 3DBAG 실측 타일", "Weesp, Netherlands", "131400,479600,131900,480100"),
    ("culemborg_oldtown", "Culemborg Historic Market Town 3DBAG LoD2.2 Tile", "네덜란드 퀼럼보르흐 역사 구도심 3DBAG 실측 타일", "Culemborg, Netherlands", "143600,440700,144100,441200"),
    ("buren_fortress", "Buren Historic Orange Fortress Town 3DBAG LoD2.2 Tile", "네덜란드 뷔런 역사 성곽마을 3DBAG 실측 타일", "Buren, Netherlands", "150500,435700,151000,436200"),
    ("tiel_waalfront", "Tiel Historic Waal Riverfront 3DBAG LoD2.2 Tile", "네덜란드 틸 발강변 구도심 3DBAG 실측 타일", "Tiel, Netherlands", "157900,433000,158400,433500"),
    ("wageningen_center", "Wageningen Historic Town Center 3DBAG LoD2.2 Tile", "네덜란드 바헤닝언 역사 구도심 3DBAG 실측 타일", "Wageningen, Netherlands", "174000,441800,174500,442300"),
    ("hattem_hanseatic", "Hattem Hanseatic Walled Town 3DBAG LoD2.2 Tile", "네덜란드 하텀 한자동맹 성벽마을 3DBAG 실측 타일", "Hattem, Netherlands", "200600,498500,201100,499000"),
    ("hasselt_hanseatic", "Hasselt Hanseatic Canal Town 3DBAG LoD2.2 Tile", "네덜란드 하설트 한자동맹 운하마을 3DBAG 실측 타일", "Hasselt, Netherlands", "203000,511500,203500,512000"),
    ("steenwijk_fortress", "Steenwijk Historic Fortress Town 3DBAG LoD2.2 Tile", "네덜란드 스테인베이크 성곽도시 3DBAG 실측 타일", "Steenwijk, Netherlands", "204000,533400,204500,533900"),
    ("blokzijl_port", "Blokzijl Historic Zuiderzee Harbor 3DBAG LoD2.2 Tile", "네덜란드 블로크제일 역사 항구마을 3DBAG 실측 타일", "Blokzijl, Netherlands", "193400,526700,193900,527200"),
    ("vollehove_oldtown", "Vollenhove Historic Coastal Town 3DBAG LoD2.2 Tile", "네덜란드 폴런호버 역사 해안도시 3DBAG 실측 타일", "Vollenhove, Netherlands", "192700,521400,193200,521900"),
    ("harderwijk_hanseatic", "Harderwijk Hanseatic Harbor Town 3DBAG LoD2.2 Tile", "네덜란드 하르더르베이크 한자동맹 항구 3DBAG 실측 타일", "Harderwijk, Netherlands", "170600,484600,171100,485100"),
    ("helmond_castle", "Helmond Moated Castle Quarter 3DBAG LoD2.2 Tile", "네덜란드 헬몬트 해자성채 지구 3DBAG 실측 타일", "Helmond, Netherlands", "173600,387400,174100,387900"),
    ("wijchen_castle", "Wijchen Historic Castle Center 3DBAG LoD2.2 Tile", "네덜란드 베이헌 고성 중심지구 3DBAG 실측 타일", "Wijchen, Netherlands", "178400,424100,178900,424600"),
    ("hoensbroek_castle", "Hoensbroek Medieval Castle District 3DBAG LoD2.2 Tile", "네덜란드 훈스브룩 중세 고성지구 3DBAG 실측 타일", "Hoensbroek, Netherlands", "192800,323900,193300,324400"),
    ("sittard_oldtown", "Sittard Historic Fortified Core 3DBAG LoD2.2 Tile", "네덜란드 시타르트 역사 구도심 3DBAG 실측 타일", "Sittard, Netherlands", "188400,334100,188900,334600"),
    ("goes_harbor", "Goes Historic City Harbor 3DBAG LoD2.2 Tile", "네덜란드 후스 역사 도심항구 3DBAG 실측 타일", "Goes, Netherlands", "51100,391500,51600,392000"),
    ("tholen_fortress", "Tholen Historic Fortress Town 3DBAG LoD2.2 Tile", "네덜란드 톨런 역사 요새도시 3DBAG 실측 타일", "Tholen, Netherlands", "74400,394400,74900,394900"),
    ("oudbeijerland_core", "Oud-Beijerland Historic Market Quarter 3DBAG LoD2.2 Tile", "네덜란드 아우트베이어를란트 역사지구 3DBAG 실측 타일", "Oud-Beijerland, Netherlands", "87600,426500,88100,427000"),
    ("woerden_castle", "Woerden Roman & Medieval Castle Town 3DBAG LoD2.2 Tile", "네덜란드 부르던 중세 성곽도시 3DBAG 실측 타일", "Woerden, Netherlands", "120300,455000,120800,455500"),
    ("montfoort_castle", "Montfoort Medieval Castle Town 3DBAG LoD2.2 Tile", "네덜란드 몬트포르트 중세 성곽마을 3DBAG 실측 타일", "Montfoort, Netherlands", "124700,450800,125200,451300"),
    ("ijsselstein_oldtown", "IJsselstein Medieval Walled Town 3DBAG LoD2.2 Tile", "네덜란드 에이설스테인 중세 성벽도시 3DBAG 실측 타일", "IJsselstein, Netherlands", "131200,447800,131700,448300"),
    # Wave 11B Expansion: 60 More European Historic Towns, Castles, Ports & Modern Urban Cores (CC BY 4.0)
    ("apeldoorn_hetloo", "Apeldoorn Paleis Het Loo Quarter 3DBAG LoD2.2 Tile", "네덜란드 아펠도른 헤트 로 궁전 지구 3DBAG 실측 타일", "Apeldoorn, Netherlands", "193600,470800,194100,471300"),
    ("apeldoorn_center", "Apeldoorn City Center 3DBAG LoD2.2 Tile", "네덜란드 아펠도른 도심 3DBAG 실측 타일", "Apeldoorn, Netherlands", "194300,469600,194800,470100"),
    ("hilversum_media", "Hilversum Historic Center 3DBAG LoD2.2 Tile", "네덜란드 힐베르쉼 구도심 3DBAG 실측 타일", "Hilversum, Netherlands", "140300,470800,140800,471300"),
    ("almere_stad", "Almere Stad Modern Architecture Core 3DBAG LoD2.2 Tile", "네덜란드 알메러 현대건축 도심 3DBAG 실측 타일", "Almere, Netherlands", "143500,486900,144000,487400"),
    ("assen_center", "Assen Historic Drenthe Center 3DBAG LoD2.2 Tile", "네덜란드 아선 역사 도심 3DBAG 실측 타일", "Assen, Netherlands", "233500,556700,234000,557200"),
    ("emmen_center", "Emmen City Center 3DBAG LoD2.2 Tile", "네덜란드 에먼 도심 3DBAG 실측 타일", "Emmen, Netherlands", "255700,533600,256200,534100"),
    ("hengelo_center", "Hengelo Historic Industrial Center 3DBAG LoD2.2 Tile", "네덜란드 헹엘로 산업도심 3DBAG 실측 타일", "Hengelo, Netherlands", "250700,475900,251200,476400"),
    ("almelo_center", "Almelo Historic Canal Center 3DBAG LoD2.2 Tile", "네덜란드 알멜로 운하도심 3DBAG 실측 타일", "Almelo, Netherlands", "241900,486200,242400,486700"),
    ("meppel_harbor", "Meppel Historic Canal Port 3DBAG LoD2.2 Tile", "네덜란드 메펄 운하항구 3DBAG 실측 타일", "Meppel, Netherlands", "209200,523600,209700,524100"),
    ("hoogeveen_center", "Hoogeveen City Center 3DBAG LoD2.2 Tile", "네덜란드 호허베인 도심 3DBAG 실측 타일", "Hoogeveen, Netherlands", "228500,526700,229000,527200"),
    ("drachten_center", "Drachten Modernist Center 3DBAG LoD2.2 Tile", "네덜란드 드라흐턴 도심 3DBAG 실측 타일", "Drachten, Netherlands", "202600,569200,203100,569700"),
    ("heerenveen_center", "Heerenveen Historic Canal Town 3DBAG LoD2.2 Tile", "네덜란드 헤이렌베인 운하도시 3DBAG 실측 타일", "Heerenveen, Netherlands", "190600,552400,191100,552900"),
    ("denhelder_naval", "Den Helder Willemsoord Naval Dockyard 3DBAG LoD2.2 Tile", "네덜란드 덴헬더르 해군조선소 3DBAG 실측 타일", "Den Helder, Netherlands", "113500,552600,114000,553100"),
    ("purmerend_center", "Purmerend Historic Market Square 3DBAG LoD2.2 Tile", "네덜란드 퓌르머런트 구도심 3DBAG 실측 타일", "Purmerend, Netherlands", "125100,502000,125600,502500"),
    ("beverwijk_center", "Beverwijk Historic Town Center 3DBAG LoD2.2 Tile", "네덜란드 베베르베이크 구도심 3DBAG 실측 타일", "Beverwijk, Netherlands", "105100,499400,105600,499900"),
    ("ijmuiden_port", "IJmuiden North Sea Industrial Port 3DBAG LoD2.2 Tile", "네덜란드 에이마위던 북해 산업항구 3DBAG 실측 타일", "IJmuiden, Netherlands", "101300,496600,101800,497100"),
    ("katwijk_coast", "Katwijk Coastal Town Center 3DBAG LoD2.2 Tile", "네덜란드 카트베이크 해안마을 3DBAG 실측 타일", "Katwijk, Netherlands", "87200,468800,87700,469300"),
    ("noordwijk_oldtown", "Noordwijk-Binnen Historic Village 3DBAG LoD2.2 Tile", "네덜란드 노르트베이크 구도심 3DBAG 실측 타일", "Noordwijk, Netherlands", "90600,471800,91100,472300"),
    ("alphen_center", "Alphen aan den Rijn Riverfront 3DBAG LoD2.2 Tile", "네덜란드 알펀안덴레인 강변도심 3DBAG 실측 타일", "Alphen aan den Rijn, Netherlands", "105200,460200,105700,460700"),
    ("zoetermeer_old", "Zoetermeer Historic Dorpsstraat 3DBAG LoD2.2 Tile", "네덜란드 주터르메이르 구도심 3DBAG 실측 타일", "Zoetermeer, Netherlands", "93200,452600,93700,453100"),
    ("vlaardingen_port", "Vlaardingen Historic Herring Port 3DBAG LoD2.2 Tile", "네덜란드 블라르딩언 역사 항구 3DBAG 실측 타일", "Vlaardingen, Netherlands", "83200,435700,83700,436200"),
    ("maassluis_harbor", "Maassluis Historic Maritime Port 3DBAG LoD2.2 Tile", "네덜란드 마스슬라위스 역사 항구 3DBAG 실측 타일", "Maassluis, Netherlands", "76800,437200,77300,437700"),
    ("spijkenisse_core", "Spijkenisse Market & Mill Quarter 3DBAG LoD2.2 Tile", "네덜란드 스페이커니서 도심 3DBAG 실측 타일", "Spijkenisse, Netherlands", "82200,429800,82700,430300"),
    ("roosendaal_center", "Roosendaal Historic Market Core 3DBAG LoD2.2 Tile", "네덜란드 로선달 구도심 3DBAG 실측 타일", "Roosendaal, Netherlands", "90800,393600,91300,394100"),
    ("oss_center", "Oss Historic Town Center 3DBAG LoD2.2 Tile", "네덜란드 오스 도심 3DBAG 실측 타일", "Oss, Netherlands", "164100,419500,164600,420000"),
    ("uden_center", "Uden Historic Brabant Center 3DBAG LoD2.2 Tile", "네덜란드 위던 브라반트 도심 3DBAG 실측 타일", "Uden, Netherlands", "170700,407900,171200,408400"),
    ("veghel_harbor", "Veghel Historic Canal Industrial Harbor 3DBAG LoD2.2 Tile", "네덜란드 베헐 운하 산업항구 3DBAG 실측 타일", "Veghel, Netherlands", "166000,402800,166500,403300"),
    ("weert_oldtown", "Weert Historic Castle & Church Quarter 3DBAG LoD2.2 Tile", "네덜란드 베이르트 성당 구도심 3DBAG 실측 타일", "Weert, Netherlands", "177100,362200,177600,362700"),
    ("heerlen_center", "Heerlen Roman & Mining Heritage Core 3DBAG LoD2.2 Tile", "네덜란드 헤이르런 로마유적 도심 3DBAG 실측 타일", "Heerlen, Netherlands", "196400,321800,196900,322300"),
    ("kerkrade_center", "Kerkrade Historic Limburg Center 3DBAG LoD2.2 Tile", "네덜란드 케르크라더 도심 3DBAG 실측 타일", "Kerkrade, Netherlands", "202000,319200,202500,319700"),
    ("geleen_center", "Geleen Historic Town Center 3DBAG LoD2.2 Tile", "네덜란드 헬레인 도심 3DBAG 실측 타일", "Geleen, Netherlands", "185700,331200,186200,331700"),
    ("oosterhout_markt", "Oosterhout Historic Market Square 3DBAG LoD2.2 Tile", "네덜란드 오스터르하우트 광장 3DBAG 실측 타일", "Oosterhout, Netherlands", "118300,406000,118800,406500"),
    ("waalwijk_center", "Waalwijk Historic Leather Town 3DBAG LoD2.2 Tile", "네덜란드 발베이크 역사도심 3DBAG 실측 타일", "Waalwijk, Netherlands", "133100,410800,133600,411300"),
    ("boxtel_oldtown", "Boxtel Historic Dommel Center 3DBAG LoD2.2 Tile", "네덜란드 복스텔 역사도심 3DBAG 실측 타일", "Boxtel, Netherlands", "150500,399900,151000,400400"),
    ("veldhoven_old", "Veldhoven Historic Village Core 3DBAG LoD2.2 Tile", "네덜란드 벨트호번 구도심 3DBAG 실측 타일", "Veldhoven, Netherlands", "156100,380700,156600,381200"),
    ("ede_center", "Ede Historic Veluwe Center 3DBAG LoD2.2 Tile", "네덜란드 에더 도심 3DBAG 실측 타일", "Ede, Netherlands", "174000,450600,174500,451100"),
    ("veenendaal_core", "Veenendaal Historic Canal Core 3DBAG LoD2.2 Tile", "네덜란드 베이넌달 운하도심 3DBAG 실측 타일", "Veenendaal, Netherlands", "166400,448400,166900,448900"),
    ("barneveld_center", "Barneveld Historic Market Town 3DBAG LoD2.2 Tile", "네덜란드 바르너벨트 구도심 3DBAG 실측 타일", "Barneveld, Netherlands", "168300,460800,168800,461300"),
    ("nijkerk_harbor", "Nijkerk Historic Trade Town 3DBAG LoD2.2 Tile", "네덜란드 네이케르크 역사도심 3DBAG 실측 타일", "Nijkerk, Netherlands", "161200,470200,161700,470700"),
    ("zeist_slot", "Zeist Historic Castle & Town Quarter 3DBAG LoD2.2 Tile", "네덜란드 제이스트 궁전·도심지구 3DBAG 실측 타일", "Zeist, Netherlands", "143800,455200,144300,455700"),
    ("baarn_center", "Baarn Historic Royal Village 3DBAG LoD2.2 Tile", "네덜란드 바른 왕실마을 구도심 3DBAG 실측 타일", "Baarn, Netherlands", "147800,469000,148300,469500"),
    ("soest_center", "Soest Historic Village Core 3DBAG LoD2.2 Tile", "네덜란드 수스트 구도심 3DBAG 실측 타일", "Soest, Netherlands", "148100,465300,148600,465800"),
    ("bussum_center", "Bussum Historic Gooi Town Center 3DBAG LoD2.2 Tile", "네덜란드 뷔쉼 구도심 3DBAG 실측 타일", "Bussum, Netherlands", "139400,476100,139900,476600"),
    ("huizen_harbor", "Huizen Historic Zuiderzee Harbor 3DBAG LoD2.2 Tile", "네덜란드 하위전 역사 항구마을 3DBAG 실측 타일", "Huizen, Netherlands", "144800,478900,145300,479400"),
    ("doetinchem_core", "Doetinchem Historic Achterhoek Center 3DBAG LoD2.2 Tile", "네덜란드 두틴험 역사도심 3DBAG 실측 타일", "Doetinchem, Netherlands", "216800,441900,217300,442400"),
    ("winterswijk_core", "Winterswijk Historic Market Square 3DBAG LoD2.2 Tile", "네덜란드 빈터르스베이크 광장 3DBAG 실측 타일", "Winterswijk, Netherlands", "245800,443100,246300,443600"),
    ("oldenzaal_core", "Oldenzaal Medieval Basilica Quarter 3DBAG LoD2.2 Tile", "네덜란드 올던잘 중세 대성당 지구 3DBAG 실측 타일", "Oldenzaal, Netherlands", "260100,481200,260600,481700"),
    ("ootmarsum_art", "Ootmarsum Medieval Half-Timbered Town 3DBAG LoD2.2 Tile", "네덜란드 오트마르쉼 중세 목조마을 3DBAG 실측 타일", "Ootmarsum, Netherlands", "257700,491800,258200,492300"),
    ("delden_castle", "Delden Twickel Castle Historic Town 3DBAG LoD2.2 Tile", "네덜란드 델던 트비컬 고성마을 3DBAG 실측 타일", "Delden, Netherlands", "245200,475400,245700,475900"),
    ("rijssen_center", "Rijssen Historic Twente Town 3DBAG LoD2.2 Tile", "네덜란드 레이선 역사도심 3DBAG 실측 타일", "Rijssen, Netherlands", "232000,480500,232500,481000"),
    ("raalte_center", "Raalte Historic Salland Center 3DBAG LoD2.2 Tile", "네덜란드 랄터 역사도심 3DBAG 실측 타일", "Raalte, Netherlands", "215700,488600,216200,489100"),
    ("ommen_river", "Ommen Historic Vecht River Town 3DBAG LoD2.2 Tile", "네덜란드 오먼 강변 구도심 3DBAG 실측 타일", "Ommen, Netherlands", "224700,504100,225200,504600"),
    ("hardenberg_core", "Hardenberg Historic River Center 3DBAG LoD2.2 Tile", "네덜란드 하르던베르흐 강변도심 3DBAG 실측 타일", "Hardenberg, Netherlands", "238500,510600,239000,511100"),
    ("winschoten_core", "Winschoten Historic Windmill Town 3DBAG LoD2.2 Tile", "네덜란드 빈스호턴 풍차도시 3DBAG 실측 타일", "Winschoten, Netherlands", "264600,573700,265100,574200"),
    ("appelscha_core", "Delfzijl Historic Fortified Seaport 3DBAG LoD2.2 Tile", "네덜란드 델프제일 성곽항구도시 3DBAG 실측 타일", "Delfzijl, Netherlands", "257200,594200,257700,594700"),
    ("appingedam_hang", "Appingedam Medieval Hanging Kitchens 3DBAG LoD2.2 Tile", "네덜란드 아핑어담 중세 운하마을 3DBAG 실측 타일", "Appingedam, Netherlands", "252900,593400,253400,593900"),
    ("veendam_canal", "Veendam Historic Peat Canal Town 3DBAG LoD2.2 Tile", "네덜란드 베인담 운하도시 3DBAG 실측 타일", "Veendam, Netherlands", "253700,569200,254200,569700"),
    ("stadskanaal_core", "Stadskanaal Historic Canal Quarter 3DBAG LoD2.2 Tile", "네덜란드 스타츠카날 운하지구 3DBAG 실측 타일", "Stadskanaal, Netherlands", "260100,556600,260600,557100"),
    ("terneuzen_port", "Terneuzen Scheldt Maritime Port 3DBAG LoD2.2 Tile", "네덜란드 테르뇌전 항구도시 3DBAG 실측 타일", "Terneuzen, Netherlands", "46800,373100,47300,373600"),
    ("vlissingen_boulevard", "Vlissingen Seafront Bastion 3DBAG LoD2.2 Tile", "네덜란드 블리싱언 해안 요새지구 3DBAG 실측 타일", "Vlissingen, Netherlands", "28800,384500,29300,385000"),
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
            if row and row["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                if row["download_status"] == "verified":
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
