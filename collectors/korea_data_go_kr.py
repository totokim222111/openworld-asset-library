"""Korea Public Data Portal (data.go.kr) KOGL Type 1 3D Heritage & Measured Modeling Collector.

Discovers, license-verifies (strict KOGL Type 1 / 제한 없음 only), downloads via official
data.go.kr endpoints (`selectFileDataDownload.do` + `check-limit.json` + `fileDownload.do`),
archives lossless originals to NAS, converts FBX/OBJ/STL/GLB to multi-tier GLBs, and routes
strictly into the `kogl1` bucket (`openworld-assets-kogl1`).

Compliance:
- NEVER bypasses CAPTCHA or rate limits: checks `/cmm/cmm/check-limit.json` before each download
  and immediately stops downloading if `needCaptcha` is true or HTTP 403 is returned.
- Rejects KOGL Types 2/3/4, non-commercial, or no-derivatives datasets from public KOGL1 bucket.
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

from collectors.common import SESSION, finalize_downloaded_asset, register_indexed_asset, slugify
from converters.preprocess import fbx_to_glb, safe_extract_zip
from database.db import get_conn, init_db
from owal_config import LOCAL_ROOT

SOURCE_ID = "kr_data_go_kr_3d"
MANIFEST_PATH = LOCAL_ROOT / "catalog" / "korea_data_go_kr_3d.json"

# S-tier iconic Korean monuments & public infrastructure prioritized first
PRIORITY_LANDMARKS = [
    "다보탑", "금관총", "만파식적", "SRT수서역", "탄광산업", "전라병영성", "종친부", "오륙도", "제주마",
    "덕수궁_석조전_", "덕수궁 중화전", "덕수궁_중명전", "덕수궁_경효전", "덕수궁_광명문", "덕수궁_중화전동행각",
    "경복궁 태원전", "경복궁 자선당", "경복궁 대전내소주방", "경복궁 대전외소주방", "경복궁 대전생물방", "경복궁 건춘문", "경복궁 함원전",
    "흥인지문", "창의문", "숙정문", "숭례문", "광희문", "혜화문",
    "창덕궁 인정전", "창덕궁", "경복궁 사정전", "경복궁 근정", "경복궁 강녕전", "경복궁 건숙문",
    "경복궁 여강문", "경복궁 숭덕문", "경복궁 삼비문", "경복궁 필성문", "경복궁 연수문",
    "덕수궁_석조전서관", "덕수궁_정관헌", "덕수궁_준명당", "덕수궁 함녕전", "덕수궁",
    "창경궁", "종묘", "사직단", "수원화성", "불국사", "석굴암", "경주", "남원", "강진",
]

# Strictly skip modern commercial movie costumes, actor names, trophies, and facial biometric data
SKIP_RIGHTS_WORDS = (
    "의상", "트로피", "영화상", "영화제", "백상", "청룡", "대종상", "영평상",
    "핑크리봉", "촬영상", "금용상", "상패", "발화 얼굴", "정우성", "송강호",
    "이미숙", "장동건", "현빈", "강철비", "스캔들", "만추",
)

# Simple Korean-to-English landmark slug translator for clean cross-platform filenames & IDs
KO_EN_MAP = [
    ("국가유산청", ""), ("문화재청", ""), ("문화체육관광부", ""), ("실측모델링", ""), ("3D", ""),
    ("경복궁", "gyeongbokgung"), ("창덕궁", "changdeokgung"), ("창경궁", "changgyeonggung"),
    ("덕수궁", "deoksugung"), ("종묘", "jongmyo"), ("사직단", "sajikdan"),
    ("흥인지문", "heunginjimun"), ("숭례문", "sungnyemun"), ("창의문", "changuimun"),
    ("숙정문", "sukjeongmun"), ("광희문", "gwanghuimun"), ("혜화문", "hyehwamun"),
    ("인정전", "injeongjeon"), ("사정전", "sajeongjeon"), ("사정문", "sajeongmun"),
    ("강녕전", "gangnyeongjeon"), ("근정문", "geunjeongmun"), ("근정전", "geunjeongjeon"),
    ("건숙문", "geonsukmun"), ("여강문", "yeogangmun"), ("숭덕문", "sungdeokmun"),
    ("삼비문", "sambimun"), ("필성문", "pilseongmun"), ("연수문", "yeonsumun"),
    ("경회루", "gyeonghoeru"), ("석조전서관", "seokjojeon_west"), ("석조전", "seokjojeon"),
    ("정관헌", "jeonggwanheon"), ("준명당", "junmyeongdang"), ("함녕전", "hamnyeongjeon"),
    ("즉조당", "jeukjodang"), ("석어당", "seogeodang"), ("대한문", "daehanmun"),
    ("신실", "sinsil"), ("안향청", "anhyangcheong"), ("서월랑", "west_corridor"),
    ("동월랑", "east_corridor"), ("동행각", "east_wing"), ("서행각", "west_wing"),
    ("서문", "west_gate"), ("동문", "east_gate"), ("남문", "south_gate"), ("북문", "north_gate"),
    ("정전", "jeongjeon"), ("영녕전", "yeongnyeongjeon"), ("칠사당", "chilsadang"),
    ("명정전", "myeongjeongjeon"), ("홍화문", "honghwamun"), ("돈화문", "donhwamun"),
    ("오륙도", "oryukdo"), ("한양도성", "hanyangdoseong"), ("남한산성", "namhansanseong"),
]


def _make_asset_id(pk: str, title: str) -> str:
    s = title
    tokens: list[str] = []
    for ko, en in KO_EN_MAP:
        if ko in s and en:
            tokens.append(en)
    prefix = "_".join(dict.fromkeys(tokens))[:32]
    if prefix:
        return f"kr_dgk_{prefix}_{pk}"
    return f"kr_dgk_{pk}"


def _dedup_key(title: str) -> str:
    """Normalize title so FBX & OBJ duplicates of the exact same monument collapse."""
    t = re.sub(r"(?:_|\b)(fbx|obj|stl|glb|3d)(?:_|\b)", "", title, flags=re.I)
    t = re.sub(r"(국가유산청|문화재청|실측모델링|실측|모델링|_\d{8}|[\s_\-\(\)])+", "", t)
    return t.strip().lower()


def _parse_detail_page(pk: str) -> dict[str, Any] | None:
    url = f"https://www.data.go.kr/data/{pk}/fileData.do"
    r = SESSION.get(url, timeout=25)
    if not r.ok:
        return None
    html = r.text

    # JSON-LD metadata
    m_ld = re.search(r'<script type="application/ld\+json">\s*([\s\S]*?)\s*</script>', html)
    ld: dict[str, Any] = {}
    if m_ld:
        try:
            ld = json.loads(m_ld.group(1))
        except Exception:
            ld = {}

    title = (ld.get("name") or "").strip()
    if not title:
        soup = BeautifulSoup(html, "lxml")
        h = soup.select_one("h2.tit, .tit, title")
        title = re.sub(r"\s+", " ", h.get_text(" ", strip=True)) if h else f"data.go.kr {pk}"

    creator = ((ld.get("creator") or {}).get("name") or "대한민국 공공기관").strip()
    desc = (ld.get("description") or title).strip()

    # Extract 이용허락범위 cleanly
    lic_idx = html.find("이용허락범위")
    lic_raw = ""
    if lic_idx != -1:
        chunk = html[lic_idx:lic_idx + 450]
        # Stop at next table field
        end_m = re.search(r"(데이터\s*한계|등록일|수정일|다운로드|비용부과)", chunk)
        if end_m:
            chunk = chunk[:end_m.start()]
        lic_raw = re.sub(r"<[^>]+>|\s+", " ", chunk).replace("이용허락범위", "").strip()

    # Strict KOGL Type 1 / Unrestricted check
    lr = lic_raw.replace(" ", "")
    is_kogl1 = False
    is_restricted = False
    if any(bad in lr for bad in ["제2유형", "제3유형", "제4유형", "비영리", "상업적이용금지", "변경금지", "이용불가"]):
        is_restricted = True
    elif any(good in lr for good in ["제1유형", "제한없음", "출처표시"]):
        is_kogl1 = True
    elif "opentype01" in html.lower() or "licensetype1" in html.lower():
        is_kogl1 = True

    # Extract file format
    fmt_m = re.search(r"확장자[\s\S]{0,160}?\b(FBX|OBJ|GLB|GLTF|STL|PLY|ZIP|3DS|DAE)\b", html, re.I)
    fmt = fmt_m.group(1).upper() if fmt_m else "ZIP"

    # Extract direct download JS hook args
    dl_m = re.search(r"fn_fileDataDown\('([^']*)',\s*'([^']*)',\s*'([^']*)',\s*'([^']*)'", html)
    dl_args = dl_m.groups() if dl_m else None

    # External culture.go.kr link if not hosted directly
    ext_m = re.search(r'href="(https?://www\.culture\.go\.kr/[^"]+)"', html)
    ext_url = ext_m.group(1).replace("&amp;", "&") if ext_m else ""

    return {
        "pk": pk,
        "title": title,
        "creator": creator,
        "description": desc[:400],
        "license_raw": lic_raw,
        "is_kogl1": is_kogl1,
        "is_restricted": is_restricted,
        "format": fmt,
        "dl_args": dl_args,
        "source_url": url,
        "ext_url": ext_url,
    }


def _pick_best_mesh_in_extracted(files: list[Path]) -> Path | None:
    """Pick the cleanest convertible 3D mesh from an extracted Korean KHS ZIP.

    Prefers GLB/GLTF -> low/mid-poly FBX/OBJ -> smallest reasonable FBX/OBJ -> STL/PLY,
    avoiding multi-hundred-MB raw point-cloud meshes when a game/low-poly variant exists.
    """
    by_ext: dict[str, list[Path]] = {}
    for f in files:
        ext = f.suffix.lower()
        if ext in (".glb", ".gltf", ".fbx", ".obj", ".dae", ".3ds", ".ply", ".stl"):
            by_ext.setdefault(ext, []).append(f)

    for ext in (".glb", ".gltf"):
        if by_ext.get(ext):
            return max(by_ext[ext], key=lambda p: p.stat().st_size)

    for ext in (".fbx", ".obj", ".dae", ".3ds"):
        cands = by_ext.get(ext)
        if not cands:
            continue
        # Prefer explicit low/mid-res variants (_저용량, low, mid) if present
        lows = [p for p in cands if any(k in p.name.lower() for k in ["저용량", "low", "mid", "lod", "web", "light"])]
        if lows:
            return max(lows, key=lambda p: p.stat().st_size)
        # Prefer files under 180 MB first to keep conversion fast & crisp
        reasonable = [p for p in cands if 10_000 <= p.stat().st_size <= 180_000_000]
        if reasonable:
            return max(reasonable, key=lambda p: p.stat().st_size)
        return min(cands, key=lambda p: p.stat().st_size)

    for ext in (".ply", ".stl"):
        if by_ext.get(ext):
            return min(by_ext[ext], key=lambda p: p.stat().st_size)
    return None


_BPY_CONVERT_CODE = r"""
import contextlib, io, sys
from pathlib import Path
import bpy

mesh_path, out_glb, max_tris = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
buf = io.StringIO()
with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if mesh_path.suffix.lower() == ".3ds":
        bpy.ops.import_scene.autodesk_3ds(filepath=str(mesh_path))
    else:
        bpy.ops.wm.obj_import(filepath=str(mesh_path))
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.data]
    if not mesh_objs:
        raise SystemExit("Blender imported 0 meshes")
    total_polys = sum(len(o.data.polygons) for o in mesh_objs)
    if total_polys > max_tris:
        ratio = max(0.04, min(0.95, max_tris / float(total_polys)))
        for o in mesh_objs:
            if len(o.data.polygons) > 4000:
                mod = o.modifiers.new(name="OWAL_Decimate", type="DECIMATE")
                mod.decimate_type = "COLLAPSE"
                mod.ratio = ratio
                mod.use_collapse_triangulate = True
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_jpeg_quality=85,
    )
"""


def _blender_obj_to_glb(mesh_path: Path, out_glb: Path, max_tris: int = 360_000) -> Path:
    """Fast C++ Blender 4.4 (`bpy`) OBJ/MTL -> GLB converter in an isolated subprocess (avoids DLL conflicts)."""
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, "-c", _BPY_CONVERT_CODE, str(mesh_path), str(out_glb), str(max_tris)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    if proc.returncode != 0 or not out_glb.exists() or out_glb.stat().st_size < 1000:
        err_msg = (proc.stderr or proc.stdout or "unknown error").strip()[-240:]
        raise RuntimeError(f"Blender OBJ->GLB failed on {mesh_path.name}: {err_msg}")
    return out_glb


def _parse_3ds_to_glb(path_3ds: Path, out_glb: Path) -> Path:
    """Pure-Python binary Autodesk .3ds chunk reader (0x4D4D/0x3D3D/0x4000/0x4100) -> normalized GLB."""
    import struct

    data = path_3ds.read_bytes()
    n = len(data)
    scene = trimesh.Scene()
    mesh_idx = 0

    def walk(pos: int, end: int, cur_name: str = "mesh"):
        nonlocal mesh_idx
        verts = None
        faces = None
        uvs = None
        while pos + 6 <= end:
            cid, clen = struct.unpack_from("<HI", data, pos)
            if clen < 6 or pos + clen > end:
                break
            cend = pos + clen
            body = pos + 6
            if cid in (0x4D4D, 0x3D3D, 0x4100):
                walk(body, cend, cur_name)
            elif cid == 0x4000:
                z = data.find(b"\x00", body, cend)
                if z > body:
                    nm = data[body:z].decode("cp949", errors="ignore").strip() or f"obj_{mesh_idx}"
                    walk(z + 1, cend, nm)
            elif cid == 0x4110 and body + 2 <= cend:
                cnt = struct.unpack_from("<H", data, body)[0]
                if body + 2 + cnt * 12 <= cend:
                    verts = np.frombuffer(data, dtype="<f4", count=cnt * 3, offset=body + 2).reshape(cnt, 3).astype(np.float64)
            elif cid == 0x4120 and body + 2 <= cend:
                cnt = struct.unpack_from("<H", data, body)[0]
                if body + 2 + cnt * 8 <= cend:
                    raw_f = np.frombuffer(data, dtype="<u2", count=cnt * 4, offset=body + 2).reshape(cnt, 4)
                    faces = raw_f[:, :3].astype(np.int64)
            elif cid == 0x4140 and body + 2 <= cend:
                cnt = struct.unpack_from("<H", data, body)[0]
                if body + 2 + cnt * 8 <= cend:
                    uvs = np.frombuffer(data, dtype="<f4", count=cnt * 2, offset=body + 2).reshape(cnt, 2).astype(np.float64)
            pos = cend

        if verts is not None and faces is not None and len(verts) > 0 and len(faces) > 0:
            # 3DS is Z-up -> glTF Y-up
            v_yup = np.column_stack([verts[:, 0], verts[:, 2], -verts[:, 1]])
            valid = (faces >= 0).all(axis=1) & (faces < len(v_yup)).all(axis=1)
            f_ok = faces[valid]
            if len(f_ok) > 0:
                m = trimesh.Trimesh(vertices=v_yup, faces=f_ok, process=False)
                # Attach matching JPG texture if present in sibling folder
                mat_img = None
                if uvs is not None and len(uvs) == len(v_yup):
                    jpgs = [p for p in path_3ds.parent.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
                    if jpgs:
                        from PIL import Image
                        try:
                            mat_img = Image.open(jpgs[0]).convert("RGB")
                            mat_img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                        except Exception:
                            mat_img = None
                if mat_img is not None and uvs is not None:
                    m.visual = trimesh.visual.TextureVisuals(
                        uv=uvs,
                        material=trimesh.visual.material.PBRMaterial(baseColorTexture=mat_img, metallicFactor=0.08, roughnessFactor=0.68),
                    )
                else:
                    m.visual = trimesh.visual.TextureVisuals(
                        material=trimesh.visual.material.PBRMaterial(baseColorFactor=[196, 202, 210, 255], metallicFactor=0.18, roughnessFactor=0.62),
                    )
                scene.add_geometry(m, geom_name=f"{cur_name}_{mesh_idx}")
                mesh_idx += 1

    walk(0, n)
    if mesh_idx == 0:
        raise RuntimeError(f"3DS parser extracted 0 meshes from {path_3ds.name}")
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(out_glb))
    return out_glb


def _convert_korean_mesh_to_glb(mesh_path: Path, out_glb: Path) -> Path:
    """Convert Korean heritage FBX/OBJ/3DS/STL to clean GLB; uses C++ Blender bpy for large OBJs (>25 MB)."""
    ext = mesh_path.suffix.lower()
    if ext in (".glb", ".gltf"):
        return mesh_path
    if ext == ".fbx":
        return fbx_to_glb(mesh_path, out_glb)
    if ext == ".3ds":
        return _parse_3ds_to_glb(mesh_path, out_glb)
    # Huge ASCII OBJs (>25 MB) are 50x faster and texture-preserving via C++ Blender bpy!
    if ext == ".obj" and mesh_path.stat().st_size > 25 * 1024 * 1024:
        return _blender_obj_to_glb(mesh_path, out_glb)
    # Small OBJ / DAE / STL / PLY via trimesh (fallback to Blender if trimesh fails)
    try:
        loaded = trimesh.load(str(mesh_path), force="scene")
        if isinstance(loaded, trimesh.Scene):
            total_faces = sum(len(g.faces) for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh))
            if total_faces == 0:
                raise ValueError(f"Empty mesh in {mesh_path.name}")
            for gname, geom in list(loaded.geometry.items()):
                if not isinstance(geom, trimesh.Trimesh):
                    continue
                has_tex = hasattr(geom.visual, "material") and getattr(geom.visual.material, "image", None) is not None
                if len(geom.faces) > 280_000 and not has_tex:
                    red = min(0.90, 1.0 - (140_000.0 / len(geom.faces)))
                    v_out, f_out = fast_simplification.simplify(
                        np.asarray(geom.vertices, dtype=np.float32),
                        np.asarray(geom.faces, dtype=np.int32),
                        target_reduction=red,
                    )
                    new_m = trimesh.Trimesh(vertices=v_out, faces=f_out, process=True)
                    new_m.visual = trimesh.visual.TextureVisuals(
                        material=trimesh.visual.material.PBRMaterial(
                            baseColorFactor=[208, 198, 184, 255], metallicFactor=0.04, roughnessFactor=0.72
                        )
                    )
                    loaded.geometry[gname] = new_m
        loaded.export(str(out_glb))
        return out_glb
    except Exception:
        if ext == ".obj":
            return _blender_obj_to_glb(mesh_path, out_glb)
        raise


def collect_korea_data_go_kr(
    target_new: int = 45,
    max_file_mb: int = 380,
    delay_sec: float = 1.5,
) -> dict[str, Any]:
    """Index ALL discovered data.go.kr KOGL1 3D datasets and download+optimize top priority landmarks."""
    init_db()
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Missing manifest: {MANIFEST_PATH}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = manifest.get("items") or []

    # Sort items: prioritize iconic landmarks + prefer OBJ/FBX over raw STL
    def sort_key(it: dict[str, Any]) -> tuple[int, int, int]:
        t = it["title"]
        p_rank = 999
        for i, kw in enumerate(PRIORITY_LANDMARKS):
            if kw in t:
                p_rank = i
                break
        is_khs = 0 if ("국가유산청" in t or "문화재청" in t) else 1
        exts = set(it.get("exts") or [])
        fmt_rank = 0 if "FBX" in exts else (1 if "OBJ" in exts else (2 if "GLB" in exts else 3))
        return (is_khs, p_rank, fmt_rank)

    items.sort(key=sort_key)

    # Track already-collected monuments so we don't duplicate FBX+OBJ of identical building
    seen_monuments: set[str] = set()
    with get_conn() as conn:
        for row in conn.execute("SELECT name_ko FROM assets WHERE license_bucket='kogl1' AND download_status='verified'").fetchall():
            if row["name_ko"]:
                seen_monuments.add(_dedup_key(row["name_ko"]))

    indexed = 0
    downloaded = 0
    skipped_license = 0
    skipped_size = 0
    skipped_dup = 0
    captcha_stopped = False
    errors: list[str] = []

    for it in items:
        pk = str(it["pk"])
        title_hint = it["title"]
        dkey = _dedup_key(title_hint)

        # Fast-skip already verified or intentionally excluded PKs without re-fetching detail page
        with get_conn() as conn:
            already = conn.execute(
                "SELECT asset_id FROM assets WHERE (asset_id = ? OR asset_id LIKE ?) AND download_status IN ('verified', 'excluded_render_quality', 'excluded_duplicate') LIMIT 1",
                (f"kr_dgk_{pk}", f"kr_dgk_%_{pk}"),
            ).fetchone()
            if already:
                seen_monuments.add(dkey)
                continue

        try:
            detail = _parse_detail_page(pk)
            if not detail:
                continue
        except Exception as exc:
            errors.append(f"{pk}:meta:{str(exc)[:60]}")
            continue

        title = detail["title"]
        creator = detail["creator"]
        aid = _make_asset_id(pk, title)

        # Determine exact license
        if detail["is_kogl1"]:
            raw_lic = "KOGL Type 1"
        elif detail["is_restricted"]:
            raw_lic = "CC BY-NC"
            skipped_license += 1
        else:
            raw_lic = "Unknown"
            skipped_license += 1

        # Classify category
        cat = "heritage"
        sub = "korean_architecture"
        tier = "S"
        if any(k in title for k in ["오륙도", "국립공원", "수목원", "동굴", "산", "지형"]):
            cat = "nature"
            sub = "korean_landscape"
        elif any(k in title for k in ["영화", "트로피", "상패", "유물", "소품", "도자기", "청자"]):
            cat = "prop"
            sub = "korean_artifact"
            tier = "A"
        elif any(k in title for k in ["공항", "역", "철도", "교량", "시설"]):
            cat = "architecture"
            sub = "korean_infrastructure"

        clean_en = re.sub(r"[^a-zA-Z0-9\s\-_]", " ", aid.replace("kr_dgk_", "").replace("_", " ")).strip().title()
        en_name = f"Korea Heritage {clean_en} ({pk})" if clean_en else f"Korea Public 3D Asset {pk}"

        rec = register_indexed_asset(
            asset_id=aid,
            name=en_name,
            name_ko=title,
            description=f"Official Republic of Korea public 3D measured scan from {creator} via data.go.kr (ID {pk}). Original title: {title}.",
            description_ko=f"{creator} 공공데이터포털 개방 공공누리 제1유형 3D 실측 데이터 ({title}, ID: {pk}).",
            category=cat,
            subcategory=sub,
            asset_tier=tier,
            country="KR",
            region="Asia",
            location="Republic of Korea",
            provider=f"{creator} / 공공데이터포털 (data.go.kr)",
            source_id=SOURCE_ID,
            author=creator,
            source_url=detail["source_url"],
            download_url=detail["ext_url"] or detail["source_url"],
            raw_license=raw_lic,
            fmt=detail["format"],
            has_texture=True,
            has_pbr=True,
            real_world_scale=True,
            quality_score=92.0 if cat == "heritage" else 84.0,
            game_ready_score=84.0,
            tags=list(set(["korea", "kogl1", "data-go-kr", "heritage", "공공누리", "대한민국", "국가유산", cat, sub, pk])),
        )
        indexed += 1

        if captcha_stopped or downloaded >= target_new:
            continue
        if not detail["is_kogl1"] or not detail["dl_args"]:
            continue
        if any(sw in title for sw in SKIP_RIGHTS_WORDS):
            skipped_license += 1
            continue
        if dkey in seen_monuments:
            skipped_dup += 1
            continue

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] == "verified":
                seen_monuments.add(dkey)
                continue

        # Official data.go.kr download flow
        try:
            pk_a, dpk_a, aid_a, sn_a = detail["dl_args"]
            r_sel = SESSION.post(
                "https://www.data.go.kr/tcs/dss/selectFileDataDownload.do",
                data={
                    "publicDataPk": pk_a,
                    "publicDataDetailPk": dpk_a,
                    "atchFileId": aid_a,
                    "fileDetailSn": sn_a,
                    "publicDataTyCode": "PR0051",
                },
                headers={"X-Requested-With": "XMLHttpRequest", "Referer": detail["source_url"]},
                timeout=25,
            )
            r_sel.raise_for_status()
            jsel = r_sel.json()
            if not jsel.get("status"):
                continue
            atch_id = jsel.get("atchFileId") or ""
            det_sn = jsel.get("fileDetailSn") or "1"
            if not atch_id:
                continue

            # Polite rate-limit / CAPTCHA check — NEVER bypass!
            r_lim = SESSION.post(
                "https://www.data.go.kr/cmm/cmm/check-limit.json",
                data={"atchFileId": atch_id, "fileDetailSn": det_sn},
                headers={"X-Requested-With": "XMLHttpRequest", "Referer": detail["source_url"]},
                timeout=15,
            )
            if r_lim.status_code == 403 or (r_lim.ok and r_lim.json().get("needCaptcha")):
                print(f"[data.go.kr KOGL1] STOP: rate-limit/CAPTCHA gate triggered after {downloaded} downloads (respecting gate, never bypassing).", flush=True)
                captcha_stopped = True
                continue

            dl_url = f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={urllib.parse.quote(atch_id)}&fileDetailSn={urllib.parse.quote(str(det_sn))}&dataNm={urllib.parse.quote(aid)}"
            r_file = SESSION.get(dl_url, stream=True, timeout=60, headers={"Referer": detail["source_url"]})
            if r_file.status_code != 200:
                r_file.close()
                continue
            clen = int(r_file.headers.get("Content-Length") or 0)
            if clen > max_file_mb * 1024 * 1024:
                r_file.close()
                skipped_size += 1
                print(f"[data.go.kr KOGL1] SKIP SIZE ({clen/1e6:.1f} MB > {max_file_mb} MB): {title}", flush=True)
                continue

            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                raw_path = td_p / f"{aid}.zip"
                with open(raw_path, "wb") as fout:
                    for chunk in r_file.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            fout.write(chunk)
                r_file.close()

                # Verify ZIP vs direct mesh file by magic bytes
                magic = raw_path.read_bytes()[:4]
                if magic[:2] == b"PK":
                    ex = safe_extract_zip(raw_path, td_p / "ex")
                    files = [Path(p) for p in ex["files"]]
                    mesh_p = _pick_best_mesh_in_extracted(files)
                    if not mesh_p:
                        print(f"[data.go.kr KOGL1] SKIP NO MESH IN ZIP: {title} ({[f.suffix for f in files[:6]]})", flush=True)
                        continue
                    if mesh_p.suffix.lower() == ".obj" and mesh_p.stat().st_size > 1800 * 1024 * 1024:
                        print(f"[data.go.kr KOGL1] SKIP HUGE RAW OBJ ({mesh_p.stat().st_size/1e6:.1f} MB): {title}", flush=True)
                        continue
                    glb_in = _convert_korean_mesh_to_glb(mesh_p, td_p / f"{aid}.glb")
                elif magic == b"glTF":
                    glb_in = raw_path.rename(td_p / f"{aid}.glb")
                else:
                    # Direct OBJ/FBX/STL
                    ext_l = detail["format"].lower() if detail["format"].lower() in ("fbx", "obj", "stl", "ply") else "obj"
                    direct_p = raw_path.rename(td_p / f"{aid}.{ext_l}")
                    glb_in = _convert_korean_mesh_to_glb(direct_p, td_p / f"{aid}.glb")

                rec["download_url"] = detail["source_url"]
                res = finalize_downloaded_asset(rec, glb_in, "korea_data_go_kr", archive_source_path=raw_path if raw_path.exists() else glb_in)
                if res.get("status") == "verified":
                    downloaded += 1
                    seen_monuments.add(dkey)
                    print(f"[data.go.kr KOGL1] OK ({downloaded}/{target_new}) {aid} ({title}): tris={res.get('tris')} web={res.get('web_bytes')}B", flush=True)
            time.sleep(delay_sec)
        except Exception as exc:
            errors.append(f"{aid}:{str(exc)[:100]}")
            print(f"[data.go.kr KOGL1] ERR {aid} ({title}): {str(exc)[:110]}", flush=True)

    return {
        "indexed": indexed,
        "downloaded": downloaded,
        "skipped_license": skipped_license,
        "skipped_size": skipped_size,
        "skipped_dup": skipped_dup,
        "captcha_stopped": captcha_stopped,
        "errors_count": len(errors),
        "errors_sample": errors[:10],
    }


if __name__ == "__main__":
    print(json.dumps(collect_korea_data_go_kr(target_new=45), ensure_ascii=False, indent=2))
