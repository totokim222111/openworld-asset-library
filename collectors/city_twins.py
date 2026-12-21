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
