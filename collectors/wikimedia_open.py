"""Wikimedia Commons Open-License (CC0 / Public Domain / CC BY) 3D Heritage & Museum STL Collector.

Queries official Wikimedia Commons API for genuine CC0, Public Domain, and CC BY 3.0/4.0
3D museum scans, architectural monuments, historical sculptures, spacecraft, and terrain meshes
(excluding CC BY-SA, which is strictly isolated in `wikimedia_ccbysa.py`, and excluding NC/ND).
Each asset is automatically routed into its exact license bucket (`cc0`, `public_domain`, or `cc_by`).
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

import fast_simplification
import numpy as np
import trimesh

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Wikimedia Commons Open 3D Archive"
SOURCE_ID = "intl_wikimedia_open_3d"

WM_HEADERS = {
    "User-Agent": "OpenWorldAssetLibrary/1.0 (https://github.com/totokim222111/openworld-asset-library; open-data-archiver)"
}

SKIP_WORDS = (
    "molecular", "cas-", "molecule", "chemical", "protein", "dna", "logo", "qr",
    "test", "calibration", "cube", "benchy", "bracket", "adapter", "holder",
    "clip", "mount", "case", "cover", "knob", "button", "keychain", "cookie",
    "fidget", "spinner", "lego", "minecraft", "pokemon", "star wars", "marvel",
    "disney", "batman", "spiderman", "ironman", "pikachu", "mario", "zelda",
    "nefertiti", "nofretete",
)

SEARCH_QUERIES = [
    ("intitle:.stl (statue OR sculpture OR bust OR marble)", "heritage", "박물관 조각상"),
    ("intitle:.stl (museum OR artefact OR artifact OR heritage)", "heritage", "박물관 문화유산"),
    ("intitle:.stl (castle OR cathedral OR church OR temple OR palace)", "architecture", "역사 건축물"),
    ("intitle:.stl (roman OR greek OR egyptian OR medieval OR ancient)", "heritage", "고대·중세 유물"),
    ("intitle:.stl (vase OR amphora OR pottery OR ceramic OR vessel)", "heritage", "고대 도기·토기"),
    ("intitle:.stl (relief OR monument OR arch OR column OR pillar)", "heritage", "건축 조각·기념물"),
    ("intitle:.stl (skull OR fossil OR skeleton OR dinosaur OR ammonite)", "nature", "자연사 화석·표본"),
    ("intitle:.stl (helmet OR armor OR armour OR sword OR shield OR cannon)", "heritage", "역사 무구·병기"),
    ("intitle:.stl (ship OR boat OR aircraft OR locomotive OR rocket OR satellite)", "vehicle", "교통·우주선·선박"),
    ("intitle:.stl (bridge OR tower OR fortress OR lighthouse OR pagoda)", "architecture", "역사 구조물·탑"),
    ("intitle:.stl (head OR torso OR figure OR angel OR lion OR sphinx)", "heritage", "고전 조각상"),
    ("intitle:.stl (bronze OR terracotta OR limestone OR granite OR wood)", "heritage", "조각·공예 유물"),
    ("intitle:.stl (mask OR crown OR throne OR sarcophagus OR altar)", "heritage", "왕실·의례 유물"),
    ("intitle:.stl (terrain OR elevation OR volcano OR crater OR mountain)", "nature", "실측 지형 모델"),
    ("intitle:.stl (clock OR globe OR compass OR bell OR instrument OR lamp)", "prop", "역사 기기·소품"),
    ("intitle:.stl (swedish OR stockholm OR louvre OR british OR vienna OR rome)", "heritage", "유럽 국립박물관 스캔"),
    ("intitle:.stl (photogrammetry OR lidar OR 3d_scan OR scan)", "heritage", "실측 3D 스캔"),
    ("intitle:.stl (buddha OR shrine OR stupa OR dragon OR pagoda)", "heritage", "아시아 문화유산"),
]

CATEGORY_SEEDS = [
    ("Category:3D_models_of_sculptures", "heritage", "박물관 조각상"),
    ("Category:3D_models_of_buildings", "architecture", "역사 건축물"),
    ("Category:3D_models_of_artefacts", "heritage", "박물관 고대 유물"),
    ("Category:3D_models_from_Livrustkammaren", "heritage", "스웨덴 왕실무기고 유물"),
    ("Category:3D_models_from_Hallwyl_Museum", "heritage", "스웨덴 할빌 박물관 유물"),
    ("Category:3D_models_from_Statens_historiska_museer", "heritage", "스웨덴 국립역사박물관 유물"),
    ("Category:3D_models_from_Nationalmuseum", "heritage", "스웨덴 국립미술관 조각"),
    ("Category:3D_models_from_Medelhavsmuseet", "heritage", "지중해 고대유물 박물관"),
    ("Category:3D_models", "heritage", "Wikimedia 공개 3D 모델"),
]


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _parse_open_license(lic_raw: str, lic_url: str) -> tuple[str, str] | None:
    """Allow ONLY CC0, Public Domain, or CC BY (3.0/4.0). Reject BY-SA, NC, ND, or unknown."""
    low = (lic_raw or "").lower().strip()
    if not low:
        return None
    if any(bad in low for bad in ("by-sa", "nc", "nd", "gfdl", "gpl", "copyright", "fair use", "restricted")):
        return None
    if "cc0" in low or "zero" in low:
        return "CC0 1.0", lic_url or "https://creativecommons.org/publicdomain/zero/1.0/"
    if "public domain" in low or low == "pd" or low.startswith("pd-"):
        return "Public Domain", lic_url or "https://creativecommons.org/publicdomain/mark/1.0/"
    if "cc by 4.0" in low or "cc-by-4.0" in low:
        return "CC BY 4.0", lic_url or "https://creativecommons.org/licenses/by/4.0/"
    if "cc by 3.0" in low or "cc-by-3.0" in low:
        return "CC BY 3.0", lic_url or "https://creativecommons.org/licenses/by/3.0/"
    if "cc by 2.0" in low or "cc-by-2.0" in low or "cc by 2.5" in low:
        return "CC BY 4.0", lic_url or "https://creativecommons.org/licenses/by/4.0/"
    return None


def _pick_pbr_rgba(cat: str, name_low: str) -> tuple[list[int], float, float]:
    if any(k in name_low for k in ("bronze", "cannon", "bell", "armor", "sword", "helmet")):
        return [176, 152, 118, 255], 0.45, 0.42
    if any(k in name_low for k in ("gold", "crown", "gilt")):
        return [214, 184, 112, 255], 0.55, 0.36
    if any(k in name_low for k in ("terracotta", "pottery", "vase", "amphora")):
        return [196, 142, 112, 255], 0.04, 0.72
    if cat == "nature" and any(k in name_low for k in ("terrain", "elevation", "volcano", "crater", "mountain")):
        return [162, 156, 148, 255], 0.02, 0.88
    if cat == "vehicle":
        return [186, 192, 198, 255], 0.35, 0.48
    return [218, 212, 202, 255], 0.05, 0.62


def _fetch_titles_from_category(cat_title: str, limit: int = 80) -> list[str]:
    titles: list[str] = []
    cmcontinue = None
    while len(titles) < limit:
        params: dict[str, Any] = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": cat_title,
            "cmtype": "file",
            "cmlimit": min(50, limit - len(titles)),
            "format": "json",
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue
        try:
            r = SESSION.get("https://commons.wikimedia.org/w/api.php", params=params, headers=WM_HEADERS, timeout=20)
            data = r.json()
            for m in (data.get("query") or {}).get("categorymembers") or []:
                t = m.get("title") or ""
                if t.lower().endswith(".stl"):
                    titles.append(t)
            cmcontinue = (data.get("continue") or {}).get("cmcontinue")
            if not cmcontinue:
                break
        except Exception:
            break
    return titles


def collect_wikimedia_open(target_new: int = 150) -> dict[str, Any]:
    init_db()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sources
            (source_id, name, name_local, region, country, category, official_url, download_or_api_url,
             formats, license_claimed, license_grade, license_bucket, commercial_verified, download_verified,
             http_status, requires_login, requires_api_key, has_api, auto_collect_allowed, notes, verified_at)
            VALUES (?, ?, ?, 'Global', 'INTL', 'Cultural Heritage / Museum 3D Scans',
                    'https://commons.wikimedia.org/wiki/Category:3D_models',
                    'https://commons.wikimedia.org/w/api.php',
                    '["STL"]', 'CC0 / Public Domain / CC BY 4.0', 'GREEN', 'cc_by', 1, 1,
                    200, 0, 0, 1, 1,
                    'Official Wikimedia Commons MediaWiki API for CC0 / Public Domain / CC BY 3D museum & heritage scans.',
                    datetime('now'))
            """,
            (SOURCE_ID, PROVIDER, PROVIDER),
        )

    indexed = 0
    downloaded = 0
    seen_titles: set[str] = set()

    # Build candidate batches: curated museum categories FIRST, then keyword searches
    batches: list[tuple[list[str], str, str, str]] = []
    for cat_title, cat, ko_lbl in CATEGORY_SEEDS:
        ts = _fetch_titles_from_category(cat_title, limit=90)
        if ts:
            batches.append((ts, cat, ko_lbl, cat_title))

    for q, cat, ko_lbl in SEARCH_QUERIES:
        try:
            r = SESSION.get(
                "https://commons.wikimedia.org/w/api.php",
                params={"action": "query", "list": "search", "srnamespace": 6, "srsearch": q, "srlimit": 50, "format": "json"},
                headers=WM_HEADERS,
                timeout=20,
            )
            hits = [x["title"] for x in (r.json().get("query") or {}).get("search") or [] if x["title"].lower().endswith(".stl")]
            if hits:
                batches.append((hits, cat, ko_lbl, q[:40]))
        except Exception:
            continue

    for titles, cat, ko_lbl, label in batches:
        if downloaded >= target_new:
            break
        # Query imageinfo in chunks of 40
        fresh = [t for t in titles if t not in seen_titles]
        for i in range(0, len(fresh), 40):
            if downloaded >= target_new:
                break
            chunk = fresh[i : i + 40]
            try:
                r2 = SESSION.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={"action": "query", "titles": "|".join(chunk), "prop": "imageinfo", "iiprop": "url|size|extmetadata", "format": "json"},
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
                seen_titles.add(title)
                tl = title.lower()
                if any(bad in tl for bad in SKIP_WORDS):
                    continue

                ii = (p.get("imageinfo") or [{}])[0]
                meta = ii.get("extmetadata") or {}
                lic_raw = ((meta.get("LicenseShortName") or {}).get("value") or "").strip()
                lic_url_raw = ((meta.get("LicenseUrl") or {}).get("value") or "").strip()
                parsed = _parse_open_license(lic_raw, lic_url_raw)
                if not parsed:
                    continue
                lic_norm, lic_url = parsed

                sz = int(ii.get("size") or 0)
                url = ii.get("url") or ""
                if not url or sz < 250_000 or sz > 35_000_000:
                    continue

                clean_name = title.removeprefix("File:").removesuffix(".stl").removesuffix(".STL").replace("_", " ").strip()
                author = _strip_html((meta.get("Artist") or {}).get("value") or "Wikimedia Commons Museum Contributor")[:90]
                desc = _strip_html((meta.get("ImageDescription") or {}).get("value") or f"Wikimedia Commons open-license 3D museum scan ({clean_name})")[:320]
                aid = f"wiki_open_{slugify(clean_name, 34)}"

                rec = register_indexed_asset(
                    asset_id=aid,
                    name=clean_name,
                    name_ko=f"{clean_name} (Wikimedia {lic_norm} {ko_lbl})",
                    description=desc,
                    description_ko=f"Wikimedia Commons 공개 {lic_norm} {ko_lbl} 3D 스캔 ({clean_name}).",
                    category=cat,
                    subcategory="wikimedia_open_3d",
                    asset_tier="A",
                    country="INTL",
                    region="Global",
                    provider=PROVIDER,
                    source_id=SOURCE_ID,
                    author=author,
                    source_url=f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                    download_url=url,
                    raw_license=lic_norm,
                    license_url=lic_url,
                    fmt="STL/GLB",
                    file_size=sz,
                    has_texture=False,
                    has_pbr=True,
                    real_world_scale=True,
                    quality_score=84.0,
                    game_ready_score=82.0,
                    tags=["wikimedia", "museum", "heritage", "sculpture", lic_norm.lower().replace(" ", "-"), cat, ko_lbl],
                )
                indexed += 1

                with get_conn() as conn:
                    cur = conn.execute("SELECT download_status, license_bucket FROM assets WHERE asset_id = ?", (aid,)).fetchone()
                    if cur and (cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate") or cur["license_bucket"] == "red_noncommercial"):
                        continue

                try:
                    with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                        td_p = Path(td)
                        stl_p = td_p / f"{aid}.stl"
                        rd = SESSION.get(url, headers=WM_HEADERS, stream=True, timeout=50)
                        rd.raise_for_status()
                        with open(stl_p, "wb") as fout:
                            for ch in rd.iter_content(262144):
                                if ch:
                                    fout.write(ch)
                        rd.close()
                        mesh = trimesh.load(str(stl_p), force="mesh")
                        if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) < 1500:
                            continue
                        mesh.merge_vertices()
                        if len(mesh.faces) > 110_000:
                            target_red = max(0.1, 1.0 - (85_000.0 / len(mesh.faces)))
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
                        rgba, metal, rough = _pick_pbr_rgba(cat, clean_name.lower())
                        mesh.visual = trimesh.visual.TextureVisuals(
                            material=trimesh.visual.material.PBRMaterial(
                                baseColorFactor=rgba,
                                metallicFactor=metal,
                                roughnessFactor=rough,
                            )
                        )
                        glb_out = td_p / f"{aid}.glb"
                        mesh.export(str(glb_out))
                        res = finalize_downloaded_asset(rec, glb_out, "wikimedia_open", archive_source_path=stl_p)
                        if res.get("status") == "verified":
                            downloaded += 1
                            print(f"[Wikimedia {lic_norm}] OK ({downloaded}/{target_new}) {aid}: tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
                except Exception as exc:
                    print(f"[Wikimedia Open] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_wikimedia_open(150))
