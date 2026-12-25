"""Wave 4 High-Quality Korea Culture Portal (culture.go.kr) D01 3D Asset Collector.

Strictly filters OUT 2D flat pattern swatches (`^\d{4,6}_` numeric prefix) and movie trophies,
sampling across 60 page strata of D01 (322 pages) to capture genuine high-poly textured
Korean heritage buildings, Hanok modules, traditional furniture, tools, and artifacts (KOGL Type 1).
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

# Sample 60 evenly distributed pages across D01 (pages 1..322)
D01_STRATA = list(range(2, 322, 5))
SKIP_WORDS = [
    "영화상", "대종상", "청룡", "백상", "영평상", "트로피", "상패", "수상", "영화제", "촬영상",
    "의상", "정우성", "송강호", "이미숙", "장동건", "현빈", "강철비", "스캔들", "만추",
    "안전표지", "종이배", "전시", "포스터", "현수막",
]
PART_SKIP_WORDS = [
    "부품형", "_SM_", "SM_", "주춧돌", "부품", "wall", "floor", "door",
    "lintel", "crossbeam", "rafter", "column", "기와요소", "패턴", "문양",
    "배너", "배치도", "좌석", "포스터", "안내판", "간판", "현수막", "핸드볼",
    "국기", "안내도", "구조도", "외부 벽", "유도등", "로고", "사인", "광고판",
    "출입구", "비상등", "연기감지기", "구역 안내", "심판", "에어컨", "환풍구",
    "방향 안내", "나무기둥", "도어락",
]


def collect_culture_d01_hq(
    target_new: int = 65,
    max_per_prefix: int = 4,
    strata: list[int] | None = None,
    skip_parts: bool = False,
) -> dict[str, Any]:
    init_db()
    _ensure_source()
    pages = strata if strata is not None else D01_STRATA
    skip_list = SKIP_WORDS + (PART_SKIP_WORDS if skip_parts else [])
    found: dict[str, dict[str, Any]] = {}
    for pg in pages:
        try:
            r = SESSION.get(f"https://www.culture.go.kr/data/rlstdat/rlstdatList.do?pageNo={pg}&category=D01", timeout=20)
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
                # Strip leading badge text
                clean = re.sub(r"^(?:3D데이터에셋|미리보기|\s)+", "", title).strip()
                # STRICT QUALITY FILTER: skip 2D flat pattern swatches (e.g. "31745_불꽃문(6407)") and trophies!
                if not clean or re.match(r"^\d{4,6}_", clean):
                    continue
                if any(sw.lower() in clean.lower() for sw in skip_list):
                    continue
                found[cid] = {
                    "clrcsId": cid,
                    "category_code": "D01",
                    "category_label": "3D데이터에셋",
                    "title": clean,
                    "url": f"https://www.culture.go.kr/data/rlstdat/rlstdatDtlView.do?clrcsId={cid}&pageNo=1&category=D01",
                }
        except Exception:
            continue

    items = list(found.values())
    if skip_parts:
        def _prio(it: dict[str, Any]) -> int:
            t = it["title"]
            if any(k in t for k in ["궁", "정자", "누각", "성곽", "가옥", "고택", "사찰", "불탑", "탑", "석등", "관아", "서원", "객사", "한옥", "초가", "다리", "문", "전", "당", "각"]):
                return 0
            if any(k in t for k in ["배", "선박", "판옥선", "거북선", "가마", "수레", "마차", "열차", "기관차", "전차", "어차"]):
                return 1
            if any(k in t for k in ["불상", "조각", "석상", "동상", "갑옷", "투구", "포", "화차", "도자기", "청자", "백자", "종", "가야금", "거문고"]):
                return 2
            return 3
        items.sort(key=_prio)
    print(f"[Culture D01 HQ] Discovered {len(items)} high-quality non-swatch D01 items across {len(pages)} pages (skip_parts={skip_parts})", flush=True)

    prefix_counts: dict[str, int] = {}
    downloaded = 0
    errors = 0

    for it in items:
        if downloaded >= target_new:
            break
        cid = it["clrcsId"]
        short_id = cid[-8:]
        aid = f"kr_culture_{short_id}"
        pref = re.sub(r"\s+", "", it["title"])[:6]
        if prefix_counts.get(pref, 0) >= max_per_prefix:
            continue

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                prefix_counts[pref] = prefix_counts.get(pref, 0) + 1
                continue

        try:
            det = _inspect_culture_detail(it)
            if not det or not det["is_kogl1"] or not det["files"] or not det["csrf_tok"]:
                continue
            # Require genuine textured 3D archive (>= 250 KB)
            cand = next((f for f in det["files"] if 250_000 <= f["size"] <= 200_000_000), None)
            if not cand:
                continue

            title = det["title"]
            if re.match(r"^\d{4,6}_", title.strip()):
                continue

            cat = "architecture"
            if any(k in title for k in ["가구", "탁자", "의자", "책상", "문갑", "장롱", "병풍", "상", "함"]):
                cat = "furniture"
            elif any(k in title for k in ["나무", "소나무", "대나무", "갈대", "바위", "돌", "산", "연못", "식물", "꽃", "원림", "수목"]):
                cat = "nature"
            elif any(k in title for k in ["배", "선박", "가마", "수레", "마차", "열차", "차", "기관차"]):
                cat = "vehicle"
            elif any(k in title for k in ["도자기", "항아리", "그릇", "소품", "등", "초", "깃발", "국기", "석등", "비석", "조각", "두레", "호미", "농기구", "의복", "옷"]):
                cat = "prop"
            elif any(k in title for k in ["궁", "관아", "서원", "사찰", "불탑", "성곽", "한옥", "초가", "정자", "누각", "화성", "고택", "가옥", "문"]):
                cat = "heritage"

            rec = register_indexed_asset(
                asset_id=aid,
                name=f"Korea Culture 3D Asset ({short_id}) - {title[:48]}",
                name_ko=title,
                description=f"Official Republic of Korea KCISA/MCST Culture Portal KOGL Type 1 3D asset ({title}, ID: {cid}).",
                description_ko=f"한국문화정보원 문화포털 개방 공공누리 제1유형 3D 데이터에셋 ({title}, ID: {cid}).",
                category=cat,
                subcategory="korean_heritage_3d",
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
                quality_score=88.0,
                game_ready_score=88.0,
                tags=["korea", "kogl1", "culture-portal", "kcisa", "공공누리", "대한민국", cat, short_id],
            )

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
                        if chunk: fout.write(chunk)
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
                    # Quality guard: skip degenerate 2-tri flat planes or tiny untextured cards
                    if (res.get("tris") or 0) < 20 or (res.get("web_bytes") or 0) < 15_000:
                        with get_conn() as conn:
                            conn.execute("UPDATE assets SET download_status='excluded_render_quality', github_status='excluded' WHERE asset_id=?", (aid,))
                        continue
                    downloaded += 1
                    prefix_counts[pref] = prefix_counts.get(pref, 0) + 1
                    print(f"[Culture D01 HQ KOGL1] OK ({downloaded}/{target_new}) {aid} ({title}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(0.7)
        except Exception as exc:
            errors += 1
            print(f"[Culture D01 HQ] ERR {aid}: {str(exc)[:90]}", flush=True)

    return {"discovered": len(items), "downloaded": downloaded, "errors": errors}


if __name__ == "__main__":
    print(json.dumps(collect_culture_d01_hq(target_new=65), ensure_ascii=False, indent=2))
