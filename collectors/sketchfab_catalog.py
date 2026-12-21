"""Sketchfab Official Museum & Cultural Heritage Public API v3 Catalog Indexer.

Indexes real museum photogrammetry 3D models (metadata + verified license + polygon counts + Sketchfab links)
from official museum accounts without bypassing login gates (download requires Sketchfab user auth).
"""
from __future__ import annotations

import time
from typing import Any

from collectors.common import SESSION, register_indexed_asset, slugify
from database.db import get_conn, init_db

MUSEUM_ACCOUNTS = [
    ("GlobalDigitalHeritage", "Global Digital Heritage", "intl_global_digital_heritage", "INTL", "Global", "heritage"),
    ("clevelandart", "Cleveland Museum of Art", "cleveland_museum_of_art_3d", "US", "North America", "heritage"),
    ("Museovirasto", "Finnish Heritage Agency (Museovirasto)", "fi_museovirasto_3d", "FI", "Europe", "heritage"),
    ("ethlibrary", "ETH Library Zurich", "ch_eth_library_3d", "CH", "Europe", "heritage"),
    ("giravolt", "Giravolt (Catalonia Cultural Heritage)", "es_giravolt_catalunya", "ES", "Europe", "heritage"),
    ("britishmuseum", "The British Museum", "gb_british_museum_3d", "GB", "Europe", "heritage"),
    ("WirtualneMuzeaMalopolski", "Małopolska's Virtual Museums", "pl_wirtualne_muzea_malopolski", "PL", "Europe", "heritage"),
    ("MinisteriodeCulturaPeru", "Ministry of Culture of Peru", "ministerio_cultura_peru_3d", "PE", "South America", "heritage"),
    ("MaritimeAsiaHeritageSurvey", "Maritime Asia Heritage Survey", "intl_maritime_asia_heritage_survey", "ID", "Asia", "heritage"),
    ("historiska", "Swedish History Museum (Historiska)", "se_shm_historiska_museet", "SE", "Europe", "heritage"),
    ("museesaintraymond", "Musée Saint-Raymond Toulouse", "fr_musee_saint_raymond", "FR", "Europe", "heritage"),
]

SF_LICENSE_MAP = {
    "cc0": "CC0 1.0",
    "by": "CC BY 4.0",
    "by-sa": "CC BY-SA 4.0",
    "by-nc": "CC BY-NC",
    "by-nc-sa": "CC BY-NC",
    "by-nd": "Research / No-Derivs / Restricted",
    "by-nc-nd": "Research / No-Derivs / Restricted",
}


def index_sketchfab_museums(per_museum: int = 24) -> dict[str, Any]:
    init_db()
    total_indexed = 0
    by_museum: dict[str, int] = {}

    for username, provider_name, source_id, country, region, cat in MUSEUM_ACCOUNTS:
        try:
            r = SESSION.get(
                f"https://api.sketchfab.com/v3/models?user={username}&downloadable=true&count={per_museum}&sort_by=-likeCount",
                timeout=25,
            )
            if not r.ok:
                continue
            items = r.json().get("results") or []
            cnt = 0
            with get_conn() as conn:
                for m in items:
                    uid = m.get("uid") or ""
                    name = (m.get("name") or "").strip()
                    if not uid or not name:
                        continue
                    lic_slug = ((m.get("license") or {}).get("slug") or "").lower()
                    raw_lic = SF_LICENSE_MAP.get(lic_slug, "Unknown")
                    lic_url = (m.get("license") or {}).get("url") or ""
                    faces = int(m.get("faceCount") or 0)
                    verts = int(m.get("vertexCount") or 0)
                    tags = [t.get("name", "").lower() for t in (m.get("tags") or []) if isinstance(t, dict)]
                    tags.extend(["sketchfab", "photogrammetry", "museum", "heritage", country.lower(), "유물", "실측"])
                    aid = f"sf_{slugify(username, 12)}_{uid[:10]}"
                    register_indexed_asset(
                        asset_id=aid,
                        name=name,
                        name_ko=f"{name} ({provider_name})",
                        description=(m.get("description") or f"Museum 3D scan from {provider_name} on Sketchfab.")[:400],
                        description_ko=f"{provider_name} 공식 Sketchfab 문화유산 3D 포토그래메트리 스캔 (다운로드는 Sketchfab 로그인 필요).",
                        category=cat,
                        subcategory="museum_scan",
                        asset_tier="S" if faces >= 50000 else "A",
                        country=country,
                        region=region,
                        provider=provider_name,
                        source_id=source_id,
                        author=(m.get("user") or {}).get("displayName") or provider_name,
                        source_url=m.get("viewerUrl") or f"https://sketchfab.com/3d-models/{uid}",
                        download_url=m.get("viewerUrl") or f"https://sketchfab.com/3d-models/{uid}",
                        raw_license=raw_lic,
                        license_url=lic_url,
                        fmt="GLTF/GLB",
                        vertices=verts,
                        triangles=faces,
                        has_texture=True,
                        has_pbr=True,
                        quality_score=88.0 if faces >= 30000 else 78.0,
                        game_ready_score=74.0,
                        tags=list(set(tags)),
                        download_status="manual_login_required",
                        conn=conn,
                    )
                    cnt += 1
                    total_indexed += 1
            by_museum[username] = cnt
            time.sleep(0.4)
        except Exception as exc:
            by_museum[username] = -1
            print(f"[Sketchfab] ERR {username}: {exc}")

    return {"total_indexed": total_indexed, "by_museum": by_museum}


if __name__ == "__main__":
    print(index_sketchfab_museums(24))
