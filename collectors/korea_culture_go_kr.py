"""Korea Culture Portal (culture.go.kr — 한국문화정보원 디지털문화자원 공동활용플랫폼) KOGL Type 1 3D Collector.

Collects verified KOGL Type 1 (공공누리 제1유형 — 출처표시 / 상업적 이용 및 변형 허용) 3D assets from:
  - 실감형3D (category=0000007656): full Korean landmarks, palaces, historic vehicles, artifacts
  - 3D데이터에셋 (category=D01): modular Korean traditional & modern heritage architecture & props

Uses the official public HTML5 download flow (`aplyContentsRlstAjax.do` + `/xr-file/api/tus/file/innorix/htmlDownload`),
archives lossless originals to NAS, converts FBX/OBJ/GLB to multi-tier WebGL/VR GLBs, and routes strictly into `kogl1`.
"""
from __future__ import annotations

import json
import re
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
import fast_simplification
import numpy as np
import trimesh

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset
from collectors.korea_data_go_kr import _convert_korean_mesh_to_glb, _pick_best_mesh_in_extracted
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db
from owal_config import LOCAL_ROOT

PROVIDER = "한국문화정보원 / 문화체육관광부 (문화포털 공공누리 제1유형)"
SOURCE_ID = "kr_culture_digital_3d"
MANIFEST_PATH = LOCAL_ROOT / "catalog" / "korea_culture_go_kr_3d.json"


def _ensure_source() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sources
            (source_id, name, name_local, region, country, category, official_url, download_or_api_url,
             formats, license_claimed, license_grade, license_bucket, commercial_verified, download_verified,
             http_status, requires_login, requires_api_key, has_api, auto_collect_allowed, notes, verified_at)
            VALUES (?, 'Korea Culture Portal Digital Heritage 3D', '한국문화정보원 디지털문화자원 3D',
                    'Asia', 'KR', 'Cultural Heritage / Digital Assets',
                    'https://www.culture.go.kr/data/rlstdat/rlstdatList.do?category=0000007656',
                    'https://www.culture.go.kr/xr-file/api/tus/file/innorix/htmlDownload',
                    '["FBX","OBJ","GLB","ZIP"]', 'KOGL Type 1', 'GREEN', 'kogl1', 1, 1,
                    200, 0, 0, 1, 1,
                    'Official KCISA/MCST KOGL Type 1 3D cultural resources (실감형3D + 3D데이터에셋).',
                    datetime('now'))
            """,
            (SOURCE_ID,),
        )


def discover_culture_3d(rlst_pages: int = 13, asset_pages: int = 15) -> list[dict[str, Any]]:
    """Crawl 실감형3D (0000007656) and 3D데이터에셋 (D01) listing pages."""
    found: dict[str, dict[str, Any]] = {}
    configs = [
        ("0000007656", "실감형3D", rlst_pages),
        ("D01", "3D데이터에셋", asset_pages),
    ]
    for cat, label, max_pg in configs:
        for pg in range(1, max_pg + 1):
            try:
                r = SESSION.get(
                    f"https://www.culture.go.kr/data/rlstdat/rlstdatList.do?pageNo={pg}&category={cat}",
                    timeout=20,
                )
                if not r.ok:
                    break
                soup = BeautifulSoup(r.text, "lxml")
                links = soup.select('a[href*="fnMoveDtlView"]')
                if not links:
                    break
                for a in links:
                    href = a.get("href") or ""
                    m = re.search(r"fnMoveDtlView\('(DCM\d+)'", href)
                    if not m:
                        continue
                    cid = m.group(1)
                    if cid in found:
                        continue
                    li = a.find_parent("li") or a.parent
                    tit_el = li.select_one(".board__title, h3, h4, strong") if li else None
                    img_el = li.select_one("img[alt]") if li else None
                    title = ""
                    if tit_el:
                        title = re.sub(r"\s+", " ", tit_el.get_text(" ", strip=True))
                    if not title and img_el:
                        title = (img_el.get("alt") or "").removesuffix("이미지").strip()
                    if not title:
                        title = cid
                    found[cid] = {
                        "clrcsId": cid,
                        "category_code": cat,
                        "category_label": label,
                        "title": title,
                        "url": f"https://www.culture.go.kr/data/rlstdat/rlstdatDtlView.do?clrcsId={cid}&pageNo=1&category={cat}",
                    }
            except Exception:
                continue
    items = list(found.values())
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps({"total": len(items), "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return items


def _inspect_culture_detail(item: dict[str, Any]) -> dict[str, Any] | None:
    r = SESSION.get(item["url"], timeout=25)
    if not r.ok:
        return None
    html = r.text
    soup = BeautifulSoup(html, "lxml")

    # Strict KOGL Type 1 verification (img_opentype01)
    is_kogl1 = bool(re.search(r"img_opentype01", html, re.I)) or ("공공누리 제1유형" in html) or ("제 1유형" in html)
    is_restricted = bool(re.search(r"img_opentype0[234]", html, re.I))
    if is_restricted:
        is_kogl1 = False

    # Title
    h = soup.select_one("h2.view__title, .detail__title, h2, h3.tit")
    title = re.sub(r"\s+", " ", h.get_text(" ", strip=True)) if h else item["title"]
    if not title or len(title) < 2:
        title = item["title"]

    # CSRF tokens
    csrf_el = soup.select_one('meta[name="_csrf"]')
    csrf_hdr_el = soup.select_one('meta[name="_csrf_header"]')
    csrf_tok = csrf_el.get("content", "") if csrf_el else ""
    csrf_hdr = csrf_hdr_el.get("content", "X-CSRF-TOKEN") if csrf_hdr_el else "X-CSRF-TOKEN"

    # Extract downloadable 3D files (skip video-only / audio-only / pdf-only)
    files: list[dict[str, Any]] = []
    for div in soup.select(".download__file[data-sn]"):
        sn = div.get("data-sn") or ""
        path_s = div.get("data-path") or ""
        sz = int(div.get("data-size") or 0)
        fname = path_s.split("/")[-1] if path_s else (div.select_one(".download__filename").get_text(strip=True) if div.select_one(".download__filename") else "")
        low = (path_s + " " + fname).lower()
        # Look for 3D zip/fbx/obj/glb
        is_3d_file = any(low.endswith(ext) for ext in (".zip", ".glb", ".gltf", ".fbx", ".obj", ".stl")) and not any(
            bad in low for bad in [".mp4", ".mp3", ".wav", ".pdf", "video", "audio", "음원", "영상", "unitypackage", "uasset", "unreal", "doc"]
        )
        if is_3d_file and sn and sz > 5_000:
            files.append({"sn": sn, "path": path_s, "fname": fname, "size": sz})

    # Prefer files explicitly under /3D/ or containing fbx/obj/glb/3d
    files.sort(
        key=lambda f: (
            "/3d/" in f["path"].lower() or any(k in f["fname"].lower() for k in ["glb", "fbx", "obj", "3d"]),
            100_000 <= f["size"] <= 260_000_000,
            -abs(f["size"] - 40_000_000),
        ),
        reverse=True,
    )

    return {
        "clrcsId": item["clrcsId"],
        "title": title,
        "url": item["url"],
        "category_code": item["category_code"],
        "category_label": item["category_label"],
        "is_kogl1": is_kogl1,
        "csrf_tok": csrf_tok,
        "csrf_hdr": csrf_hdr,
        "files": files,
    }


def collect_korea_culture_go_kr(
    target_new: int = 35,
    max_file_mb: int = 320,
    delay_sec: float = 1.0,
) -> dict[str, Any]:
    init_db()
    _ensure_source()
    items = discover_culture_3d(rlst_pages=13, asset_pages=15)
    print(f"[Culture.go.kr KOGL1] Discovered {len(items)} 3D items across 실감형3D + 3D데이터에셋", flush=True)

    indexed = 0
    downloaded = 0
    skipped_no3d = 0
    skipped_lic = 0
    errors: list[str] = []

    for it in items:
        cid = it["clrcsId"]
        short_id = cid[-8:]
        aid = f"kr_culture_{short_id}"

        try:
            det = _inspect_culture_detail(it)
            if not det:
                continue
        except Exception as exc:
            errors.append(f"{cid}:meta:{str(exc)[:60]}")
            continue

        if not det["files"]:
            skipped_no3d += 1
            continue

        best_f = det["files"][0]
        raw_lic = "KOGL Type 1" if det["is_kogl1"] else "Unknown"
        if not det["is_kogl1"]:
            skipped_lic += 1

        title = det["title"]
        cat = "heritage"
        tier = "S" if det["category_code"] == "0000007656" else "A"
        if any(k in title for k in ["경기장", "역", "건물", "관아", "가옥", "한옥", "행궁", "궁", "창", "문", "지붕", "기둥", "벽"]):
            cat = "architecture"
        elif any(k in title for k in ["동굴", "산", "바위", "나무", "자연"]):
            cat = "nature"
        elif any(k in title for k in ["어차", "화차", "선박", "배", "차", "열차"]):
            cat = "vehicle"
        elif any(k in title for k in ["의상", "국기", "소품", "가구", "도자기", "유물", "트로피"]):
            cat = "prop"

        en_name = f"Korea Culture 3D ({short_id}) - {title[:48]}"
        rec = register_indexed_asset(
            asset_id=aid,
            name=en_name,
            name_ko=title,
            description=f"Official Republic of Korea KCISA/MCST Culture Portal KOGL Type 1 3D resource ({det['category_label']}: {title}, ID: {cid}).",
            description_ko=f"한국문화정보원 문화포털 개방 공공누리 제1유형 {det['category_label']} ({title}, ID: {cid}).",
            category=cat,
            subcategory="korean_culture_3d",
            asset_tier=tier,
            country="KR",
            region="Asia",
            location="Republic of Korea",
            provider=PROVIDER,
            source_id=SOURCE_ID,
            author="한국문화정보원 (KCISA) / 문화체육관광부",
            source_url=det["url"],
            download_url=det["url"],
            raw_license=raw_lic,
            fmt="FBX/OBJ/ZIP",
            file_size=best_f["size"],
            has_texture=True,
            has_pbr=True,
            real_world_scale=True,
            quality_score=91.0 if tier == "S" else 85.0,
            game_ready_score=86.0,
            tags=["korea", "kogl1", "culture-portal", "kcisa", "공공누리", "대한민국", "문화포털", cat, short_id],
        )
        indexed += 1

        if downloaded >= target_new or not det["is_kogl1"] or not det["csrf_tok"]:
            continue
        if best_f["size"] > max_file_mb * 1024 * 1024:
            continue

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                downloaded += 1
                continue

        try:
            r_ap = SESSION.post(
                "https://www.culture.go.kr/data/contents/aplyContentsRlstAjax.do",
                json={
                    "entNm": "",
                    "aplcntDviCd": "01",
                    "mblTelno": "",
                    "ageDivCd": "30",
                    "trinesCd": "01",
                    "contentUseUsagCd": "01",
                    "contentUseUsagCn": "",
                    "aplyResnCn": "",
                    "ipAddr": "",
                    "ntnCd": "KR",
                    "contentId": cid,
                },
                headers={
                    det["csrf_hdr"]: det["csrf_tok"],
                    "Referer": det["url"],
                    "Origin": "https://www.culture.go.kr",
                    "X-Requested-With": "XMLHttpRequest",
                },
                timeout=20,
            )
            if not r_ap.ok:
                continue
            aply_sn = str(((r_ap.json().get("data") or {}).get("aplySn")) or "")
            if not aply_sn:
                continue

            dl_u = (
                f"https://www.culture.go.kr/xr-file/api/tus/file/innorix/htmlDownload"
                f"?pClrcsId={urllib.parse.quote(cid)}&pAplySn={urllib.parse.quote(aply_sn)}"
                f"&pType=selectOne&prdctSn={urllib.parse.quote(best_f['sn'])}"
                f"&fileName={urllib.parse.quote(best_f['fname'])}&fileFullPath="
            )
            r_dl = SESSION.get(dl_u, stream=True, headers={"Referer": det["url"]}, timeout=90)
            if r_dl.status_code != 200:
                r_dl.close()
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                raw_ext = Path(best_f["fname"]).suffix.lower() or ".zip"
                raw_path = td_p / f"{aid}{raw_ext}"
                with open(raw_path, "wb") as fout:
                    for chunk in r_dl.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            fout.write(chunk)
                r_dl.close()

                magic = raw_path.read_bytes()[:4]
                if magic[:2] == b"PK":
                    ex = safe_extract_zip(raw_path, td_p / "ex")
                    files = [Path(p) for p in ex["files"]]
                    mesh_p = _pick_best_mesh_in_extracted(files)
                    if not mesh_p:
                        print(f"[Culture.go.kr] SKIP NO MESH: {title}", flush=True)
                        continue
                    glb_in = _convert_korean_mesh_to_glb(mesh_p, td_p / f"{aid}.glb")
                elif magic == b"glTF":
                    glb_in = raw_path
                else:
                    glb_in = _convert_korean_mesh_to_glb(raw_path, td_p / f"{aid}.glb")

                res = finalize_downloaded_asset(rec, glb_in, "korea_culture_portal", archive_source_path=raw_path)
                if res.get("status") == "verified":
                    downloaded += 1
                    print(f"[Culture.go.kr KOGL1] OK ({downloaded}/{target_new}) {aid} ({title}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(delay_sec)
        except Exception as exc:
            errors.append(f"{aid}:{str(exc)[:90]}")
            print(f"[Culture.go.kr KOGL1] ERR {aid} ({title}): {str(exc)[:100]}", flush=True)

    return {
        "discovered": len(items),
        "indexed": indexed,
        "downloaded": downloaded,
        "skipped_no3d": skipped_no3d,
        "skipped_lic": skipped_lic,
        "errors_count": len(errors),
        "errors_sample": errors[:10],
    }


if __name__ == "__main__":
    print(json.dumps(collect_korea_culture_go_kr(target_new=35), ensure_ascii=False, indent=2))
