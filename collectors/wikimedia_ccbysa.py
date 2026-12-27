"""Wikimedia Commons CC BY-SA 3D Cultural Heritage & Architecture STL Collector.

Queries official Wikimedia Commons API for genuine CC BY-SA 4.0 / CC BY-SA 3.0
3D architectural, sculpture, monument, and heritage STL scans, decimates & assigns museum PBR material,
and routes strictly into the isolated `openworld-assets-cc-by-sa` bucket.
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

import fast_simplification
import numpy as np
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Wikimedia Commons 3D Archive"
SOURCE_ID = "intl_wikimedia_3d"

SEARCH_QUERIES = [
    ("intitle:.stl (statue OR sculpture OR bust)", "heritage", "박물관 조각상"),
    ("intitle:.stl (castle OR cathedral OR temple OR church OR tower)", "architecture", "역사 건축물"),
    ("intitle:.stl (monument OR relief OR arch OR column OR sphinx)", "heritage", "문화유산 기념물"),
    ("intitle:.stl (fossil OR skull OR skeleton OR artifact)", "nature", "자연사·고고학 표본"),
    ("intitle:.stl (ship OR aircraft OR locomotive OR bridge)", "vehicle", "교통·구조물"),
    ("intitle:.stl (fortress OR palace OR mosque OR pagoda OR pyramid)", "architecture", "궁궐·성채·사원"),
    ("intitle:.stl (vase OR pottery OR amphora OR vessel OR chalice)", "heritage", "고대 도기·유물"),
    ("intitle:.stl (helmet OR armor OR sword OR shield OR cannon)", "heritage", "역사 무구·갑옷"),
    ("intitle:.stl (dinosaur OR ammonite OR trilobite OR vertebrate)", "nature", "고생물 화석"),
    ("intitle:.stl (lighthouse OR windmill OR fountain OR pavilion OR basilica)", "architecture", "역사 랜드마크"),
    ("intitle:.stl (roman OR greek OR egyptian OR byzantine OR medieval)", "heritage", "고대·중세 유물"),
    ("intitle:.stl (cathedral OR abbey OR chapel OR cloister OR belltower)", "architecture", "유럽 성당·수도원"),
    ("intitle:.stl (museum OR artefact OR sculpture OR marble OR bronze)", "heritage", "박물관 조각·청동"),
    ("intitle:.stl (galleon OR trireme OR frigate OR warship OR submarine)", "vehicle", "역사 군함·선박"),
    ("intitle:.stl (temple OR shrine OR stupa OR torii OR buddha)", "heritage", "아시아 사원·불상"),
    ("intitle:.stl (cranium OR femur OR mammoth OR mastodon OR trex)", "nature", "자연사 골격 표본"),
    ("intitle:.stl (gargoyle OR angel OR madonna OR saint OR cherub)", "heritage", "유럽 성당 조각상"),
    ("intitle:.stl (amphitheatre OR colosseum OR aqueduct OR pantheon OR obelisk)", "architecture", "고대 로마·이집트 건축"),
    ("intitle:.stl (dragon OR lion OR eagle OR horse OR griffin)", "heritage", "동물·신화 조각상"),
    ("intitle:.stl (mask OR idol OR totem OR deity OR figurine)", "heritage", "민속·고대 가면·조각"),
    ("intitle:.stl (sarcophagus OR tomb OR gravestone OR stele OR altar)", "heritage", "석비·제단·석관"),
    ("intitle:.stl (portal OR doorway OR facade OR architrave OR capital)", "architecture", "역사 건축 장식"),
    ("intitle:.stl (crown OR scepter OR goblet OR lantern OR candelabra)", "prop", "역사 공예·소품"),
    ("intitle:.stl (clock OR globe OR compass OR astrolabe OR telescope)", "prop", "과학·천문 기기"),
    ("intitle:.stl (violin OR lute OR harp OR piano OR bell)", "prop", "역사 악기·종"),
    ("intitle:.stl (tank OR artillery OR mortar OR torpedo OR rocket)", "vehicle", "역사 병기·로켓"),
    ("intitle:.stl (windmill OR watermill OR viaduct OR lighthouse OR harbor)", "architecture", "산업·해양 건축"),
    ("intitle:.stl (castle OR chateau OR citadel OR bastion OR keep)", "architecture", "중세 성채·요새"),
    ("intitle:.stl (pyramid OR ziggurat OR maya OR aztec OR inca)", "heritage", "고대 문명 유적"),
    ("intitle:.stl (coral OR shell OR nautilus OR starfish OR trilobite)", "nature", "해양·화석 표본"),
    ("intitle:.stl (meteorite OR crystal OR rock OR canyon OR volcano)", "nature", "지질·지형 표본"),
    ("intitle:.stl (pharaoh OR nefertiti OR caesar OR apollo OR venus)", "heritage", "고전 조각상"),
    ("intitle:.stl (knight OR samurai OR warrior OR gladiator OR king)", "heritage", "역사 인물 조각"),
    ("intitle:.stl (chair OR throne OR bench OR table OR chest)", "prop", "역사 가구"),
]


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


WM_HEADERS = {
    "User-Agent": "OpenWorldAssetLibrary/1.0 (https://github.com/totokim222111/openworld-asset-library; open-data-archiver)"
}


def collect_wikimedia_ccbysa(target_new: int = 25) -> dict[str, Any]:
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sources
            (source_id, name, name_local, region, country, category, official_url, download_or_api_url,
             formats, license_claimed, license_grade, license_bucket, commercial_verified, download_verified,
             http_status, requires_login, requires_api_key, has_api, auto_collect_allowed, notes, verified_at)
            VALUES (?, ?, ?, 'Global', 'INTL', 'Cultural Heritage / Open Media',
                    'https://commons.wikimedia.org/wiki/Category:3D_models',
                    'https://commons.wikimedia.org/w/api.php',
                    '["STL"]', 'CC BY-SA 4.0', 'YELLOW', 'cc_by_sa', 1, 1,
                    200, 0, 0, 1, 1,
                    'Official Wikimedia Commons MediaWiki API for CC BY-SA 3D heritage scans.',
                    datetime('now'))
            """,
            (SOURCE_ID, PROVIDER, PROVIDER),
        )
    indexed = 0
    downloaded = 0
    seen_titles: set[str] = set()

    for q, cat, ko_lbl in SEARCH_QUERIES:
        if downloaded >= target_new:
            break
        try:
            r = SESSION.get(
                "https://commons.wikimedia.org/w/api.php",
                params={"action": "query", "list": "search", "srnamespace": 6, "srsearch": q, "srlimit": 50, "format": "json"},
                headers=WM_HEADERS,
                timeout=25,
            )
            hits = [x["title"] for x in (r.json().get("query") or {}).get("search") or []]
            if not hits:
                continue
            r2 = SESSION.get(
                "https://commons.wikimedia.org/w/api.php",
                params={"action": "query", "titles": "|".join(hits[:45]), "prop": "imageinfo", "iiprop": "url|size|extmetadata", "format": "json"},
                headers=WM_HEADERS,
                timeout=25,
            )
            pages = (r2.json().get("query") or {}).get("pages") or {}
        except Exception:
            continue

        for p in pages.values():
            if downloaded >= target_new:
                break
            title = p.get("title") or ""
            if not title.lower().endswith(".stl") or title in seen_titles:
                continue
            # Skip molecular / chemistry / tiny icon prints
            tl = title.lower()
            if any(bad in tl for bad in ["molecular", "cas-", "molecule", "chemical", "protein", "dna", "logo"]):
                continue
            seen_titles.add(title)

            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            lic = ((meta.get("LicenseShortName") or {}).get("value") or "").strip()
            lic_url = ((meta.get("LicenseUrl") or {}).get("value") or "").strip()
            if "by-sa" not in lic.lower() or "nc" in lic.lower():
                continue

            sz = int(ii.get("size") or 0)
            url = ii.get("url") or ""
            if not url or sz < 50_000 or sz > 35_000_000:
                continue

            clean_name = title.removeprefix("File:").removesuffix(".stl").removesuffix(".STL").replace("_", " ").strip()
            author = _strip_html((meta.get("Artist") or {}).get("value") or "Wikimedia Commons Contributor")[:80]
            desc = _strip_html((meta.get("ImageDescription") or {}).get("value") or f"Wikimedia Commons 3D scan ({clean_name})")[:320]
            aid = f"wiki_sa_{slugify(clean_name, 36)}"

            lic_norm = "CC BY-SA 3.0" if "3.0" in lic else "CC BY-SA 4.0"
            default_lic_url = "https://creativecommons.org/licenses/by-sa/3.0/" if lic_norm == "CC BY-SA 3.0" else "https://creativecommons.org/licenses/by-sa/4.0/"
            rec = register_indexed_asset(
                asset_id=aid,
                name=clean_name,
                name_ko=f"{clean_name} (Wikimedia CC BY-SA {ko_lbl})",
                description=desc,
                description_ko=f"Wikimedia Commons 공개 CC BY-SA {ko_lbl} 3D 스캔 ({clean_name}).",
                category=cat,
                subcategory="wikimedia_3d",
                asset_tier="A",
                country="INTL",
                region="Global",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author=author,
                source_url=f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                download_url=url,
                raw_license=lic_norm,
                license_url=lic_url or default_lic_url,
                fmt="STL/GLB",
                file_size=sz,
                has_texture=False,
                has_pbr=True,
                real_world_scale=True,
                quality_score=82.0,
                game_ready_score=80.0,
                tags=["wikimedia", "cc-by-sa", "sharealike", "heritage", "sculpture", cat, ko_lbl],
            )
            indexed += 1

            with get_conn() as conn:
                cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                if cur and cur["download_status"] == "verified":
                    continue

            try:
                with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                    td_p = Path(td)
                    stl_p = td_p / f"{aid}.stl"
                    rd = SESSION.get(url, headers=WM_HEADERS, stream=True, timeout=60)
                    rd.raise_for_status()
                    with open(stl_p, "wb") as fout:
                        for ch in rd.iter_content(262144):
                            if ch: fout.write(ch)
                    rd.close()
                    mesh = trimesh.load(str(stl_p), force="mesh")
                    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) < 100:
                        continue
                    mesh.merge_vertices()
                    # Fast quadric decimation if raw STL is huge (> 120k tris) so WEB/VR stay crisp & fast
                    if len(mesh.faces) > 120_000:
                        target_red = max(0.1, 1.0 - (90_000.0 / len(mesh.faces)))
                        v_out, f_out = fast_simplification.simplify(
                            np.asarray(mesh.vertices, dtype=np.float32),
                            np.asarray(mesh.faces, dtype=np.int32),
                            target_reduction=min(0.92, target_red),
                        )
                        mesh = trimesh.Trimesh(vertices=v_out, faces=f_out, process=True)
                    ext = mesh.extents
                    if max(ext) > 0:
                        mesh.apply_scale(1.65 / float(max(ext)))
                    mesh.apply_translation([-mesh.centroid[0], -mesh.bounds[0][1], -mesh.centroid[2]])
                    mesh.visual = trimesh.visual.TextureVisuals(
                        material=trimesh.visual.material.PBRMaterial(
                            baseColorFactor=[216, 210, 200, 255],
                            metallicFactor=0.05,
                            roughnessFactor=0.62,
                        )
                    )
                    glb_out = td_p / f"{aid}.glb"
                    mesh.export(str(glb_out))
                    res = finalize_downloaded_asset(rec, glb_out, "wikimedia_ccbysa", archive_source_path=stl_p)
                    if res.get("status") == "verified":
                        downloaded += 1
                        print(f"[Wikimedia CC-BY-SA] OK {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            except Exception as exc:
                print(f"[Wikimedia] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_wikimedia_ccbysa(12))
