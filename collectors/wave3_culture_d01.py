"""Wave 3 Korea Culture Portal (culture.go.kr) Diverse KOGL Type 1 3D Architecture & Heritage Collector.

Targets non-trophy high-value KOGL Type 1 3D assets across:
  - D01 (3D데이터에셋): traditional Korean architecture, Hanok, Jeju Mok Gwana, Changwon House, Culture Station Seoul 284 modules, traditional props
  - Remaining 실감형3D (0000007656): remaining Korean traditional instruments & historic equipment
Samples across multiple page strata of D01 (pages 1..300) for maximum architectural & cultural diversity!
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

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset
from collectors.korea_culture_go_kr import PROVIDER, SOURCE_ID, _ensure_source, _inspect_culture_detail
from collectors.korea_data_go_kr import _convert_korean_mesh_to_glb, _pick_best_mesh_in_extracted
from converters.preprocess import safe_extract_zip
from database.db import get_conn, init_db
from owal_config import LOCAL_ROOT

# Sample diverse pages across D01's 322 pages (different heritage complexes live on different page ranges!)
D01_SAMPLE_PAGES = [
    1, 5, 12, 22, 35, 50, 65, 80, 95, 110, 125, 140, 155, 170, 185, 200, 220, 240, 260, 280, 300, 315
]

SKIP_WORDS = ["영화상", "대종상", "청룡", "백상", "영평상", "트로피", "상패", "수상", "영화제", "촬영상"]


def discover_d01_diverse() -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for pg in D01_SAMPLE_PAGES:
        try:
            r = SESSION.get(
                f"https://www.culture.go.kr/data/rlstdat/rlstdatList.do?pageNo={pg}&category=D01",
                timeout=20,
            )
            if not r.ok:
                continue
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.select('a[href*="fnMoveDtlView"]'):
                m = re.search(r"fnMoveDtlView\('(DCM\d+)'", a.get("href") or "")
                if not m:
                    continue
                cid = m.group(1)
                if cid in found:
                    continue
                li = a.find_parent("li") or a.parent
                tit_el = li.select_one(".board__title, h3, h4, strong") if li else None
                img_el = li.select_one("img[alt]") if li else None
                title = re.sub(r"\s+", " ", tit_el.get_text(" ", strip=True)) if tit_el else ""
                if not title and img_el:
                    title = (img_el.get("alt") or "").removesuffix("이미지").strip()
                if not title:
                    title = cid
                if any(sw in title for sw in SKIP_WORDS):
                    continue
                found[cid] = {
                    "clrcsId": cid,
                    "category_code": "D01",
                    "category_label": "3D데이터에셋",
                    "title": title,
                    "page": pg,
                    "url": f"https://www.culture.go.kr/data/rlstdat/rlstdatDtlView.do?clrcsId={cid}&pageNo=1&category=D01",
                }
        except Exception:
            continue
    return list(found.values())


def collect_culture_d01_wave3(target_new: int = 45, max_per_prefix: int = 3) -> dict[str, Any]:
    init_db()
    _ensure_source()
    items = discover_d01_diverse()
    print(f"[Culture D01 W3] Discovered {len(items)} diverse D01 items across {len(D01_SAMPLE_PAGES)} page strata", flush=True)

    # Pick diverse items across different complexes/prefixes
    prefix_counts: dict[str, int] = {}
    indexed = 0
    downloaded = 0
    errors = 0

    for it in items:
        if downloaded >= target_new:
            break
        cid = it["clrcsId"]
        short_id = cid[-8:]
        aid = f"kr_culture_{short_id}"

        # Diversity cap per building/series prefix (first 6 Korean chars)
        clean_t = re.sub(r"(3D데이터에셋|미리보기|\s+)", "", it["title"])
        pref = clean_t[:6]
        if prefix_counts.get(pref, 0) >= max_per_prefix:
            continue

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                prefix_counts[pref] = prefix_counts.get(pref, 0) + 1
                continue

        try:
            det = _inspect_culture_detail(it)
            if not det or not det["is_kogl1"] or not det["files"] or not det["csrf_tok"]:
                continue
            cand = next((f for f in det["files"] if 20_000 <= f["size"] <= 220_000_000), None)
            if not cand:
                continue

            title = det["title"]
            cat = "architecture"
            if any(k in title for k in ["가구", "탁자", "의자", "책상", "문갑", "장롱", "병풍"]):
                cat = "furniture"
            elif any(k in title for k in ["나무", "바위", "돌", "산", "연못", "식물", "꽃"]):
                cat = "nature"
            elif any(k in title for k in ["배", "선박", "가마", "수레", "마차", "열차", "차"]):
                cat = "vehicle"
            elif any(k in title for k in ["도자기", "항아리", "그릇", "소품", "등", "초", "깃발", "국기", "석등", "비석", "조각"]):
                cat = "prop"
            elif any(k in title for k in ["궁", "관아", "서원", "사찰", "불탑", "성곽", "한옥", "초가", "정자", "누각"]):
                cat = "heritage"

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"Korea Culture 3D Asset ({short_id}) - {title[:48]}",
                name_ko=title,
                description=f"Official Republic of Korea KCISA/MCST Culture Portal KOGL Type 1 modular 3D asset ({title}, ID: {cid}).",
                description_ko=f"한국문화정보원 문화포털 개방 공공누리 제1유형 3D 데이터에셋 ({title}, ID: {cid}).",
                category=cat,
                subcategory="korean_modular_3d",
                asset_tier="A",
                country="KR",
                region="Asia",
                location="Republic of Korea",
                provider=PROVIDER,
                source_id=SOURCE_ID,
                author="한국문화정보원 (KCISA) / 문화체육관광부",
                source_url=det["url"],
                download_url=det["url"],
                raw_license="KOGL Type 1",
                fmt="FBX/OBJ/ZIP",
                file_size=cand["size"],
                has_texture=True,
                has_pbr=True,
                real_world_scale=True,
                quality_score=87.0,
                game_ready_score=88.0,
                tags=["korea", "kogl1", "culture-portal", "kcisa", "modular", "공공누리", "대한민국", cat, short_id],
            )
            indexed += 1

            r_ap = SESSION.post(
                "https://www.culture.go.kr/data/contents/aplyContentsRlstAjax.do",
                json={
                    "entNm": "", "aplcntDviCd": "01", "mblTelno": "", "ageDivCd": "30",
                    "trinesCd": "01", "contentUseUsagCd": "01", "contentUseUsagCn": "",
                    "aplyResnCn": "", "ipAddr": "", "ntnCd": "KR", "contentId": cid,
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
                f"&pType=selectOne&prdctSn={urllib.parse.quote(cand['sn'])}"
                f"&fileName={urllib.parse.quote(cand['fname'])}&fileFullPath="
            )
            r_dl = SESSION.get(dl_u, stream=True, headers={"Referer": det["url"]}, timeout=90)
            if r_dl.status_code != 200:
                r_dl.close()
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                raw_ext = Path(cand["fname"]).suffix.lower() or ".zip"
                raw_path = td_p / f"{aid}{raw_ext}"
                with open(raw_path, "wb") as fout:
                    for chunk in r_dl.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            fout.write(chunk)
                r_dl.close()

                magic = raw_path.read_bytes()[:4]
                if magic[:2] == b"PK":
                    ex = safe_extract_zip(raw_path, td_p / "ex")
                    mesh_p = _pick_best_mesh_in_extracted([Path(p) for p in ex["files"]])
                    if not mesh_p:
                        continue
                    glb_in = _convert_korean_mesh_to_glb(mesh_p, td_p / f"{aid}.glb")
                elif magic == b"glTF":
                    glb_in = raw_path
                else:
                    glb_in = _convert_korean_mesh_to_glb(raw_path, td_p / f"{aid}.glb")

                res = finalize_downloaded_asset(rec, glb_in, "korea_culture_portal", archive_source_path=raw_path)
                if res.get("status") == "verified":
                    downloaded += 1
                    prefix_counts[pref] = prefix_counts.get(pref, 0) + 1
                    print(f"[Culture D01 W3 KOGL1] OK ({downloaded}/{target_new}) {aid} ({title}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(0.8)
        except Exception as exc:
            errors += 1
            print(f"[Culture D01 W3] ERR {aid}: {str(exc)[:90]}", flush=True)

    return {"discovered": len(items), "indexed": indexed, "downloaded": downloaded, "errors": errors}


if __name__ == "__main__":
    print(json.dumps(collect_culture_d01_wave3(target_new=45), ensure_ascii=False, indent=2))
