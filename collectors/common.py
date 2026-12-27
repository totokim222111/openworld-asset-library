"""Shared collector utilities: resumable download, SHA-256 dedup, license classification, and DB registration."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

import requests

from converters.preprocess import optimize_glb_pipeline, sha256_file
from database.db import get_conn, now_iso, upsert_asset, upsert_variant
from licenses.policy import build_attribution, classify_license
from owal_config import LOCAL_ROOT

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "OpenWorldAssetLibrary/1.0 (https://github.com/totokim222111/openworld-asset-library)"
})


def slugify(text: str, max_len: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text or "asset").strip("_").lower()
    return (s or "asset")[:max_len]


def download_file(url: str, dest: Path, timeout: int = 120, retries: int = 3) -> Path:
    """Download file with resume support and retry."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(retries):
        try:
            headers = {}
            mode = "wb"
            existing = part.stat().st_size if part.exists() else 0
            if existing > 0:
                headers["Range"] = f"bytes={existing}-"
                mode = "ab"
            with SESSION.get(url, stream=True, timeout=timeout, headers=headers) as r:
                if r.status_code == 416:
                    # Already complete or range unsupported; restart cleanly
                    part.unlink(missing_ok=True)
                    continue
                if r.status_code == 200 and mode == "ab":
                    mode = "wb"
                r.raise_for_status()
                with open(part, mode) as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)
            if dest.exists():
                dest.unlink()
            part.rename(dest)
            return dest
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 * (attempt + 1))
    return dest


def register_indexed_asset(
    asset_id: str,
    name: str,
    provider: str,
    source_id: str,
    source_url: str,
    raw_license: str,
    category: str,
    *,
    name_ko: str = "",
    description: str = "",
    description_ko: str = "",
    subcategory: str = "",
    asset_tier: str = "A",
    country: str = "INTL",
    region: str = "Global",
    location: str = "",
    author: str = "",
    download_url: str = "",
    license_url: str = "",
    fmt: str = "GLB",
    file_size: int = 0,
    vertices: int = 0,
    triangles: int = 0,
    materials: int = 0,
    texture_resolution: int = 0,
    has_texture: bool = True,
    has_pbr: bool = False,
    has_animation: bool = False,
    real_world_scale: bool = False,
    quality_score: float = 70.0,
    game_ready_score: float = 65.0,
    tags: list[str] | None = None,
    download_status: str = "indexed",
    conn=None,
) -> dict[str, Any]:
    profile = classify_license(raw_license)
    lic_url = license_url or profile.default_url
    attribution = build_attribution(
        name=name,
        author=author or provider,
        provider=provider,
        source_url=source_url,
        profile=profile,
        license_url=lic_url,
    )
    record: dict[str, Any] = {
        "asset_id": asset_id,
        "name": name,
        "name_ko": name_ko or name,
        "description": description,
        "description_ko": description_ko,
        "category": category,
        "subcategory": subcategory,
        "asset_tier": asset_tier,
        "country": country,
        "region": region,
        "location": location,
        "provider": provider,
        "source_id": source_id,
        "author": author or provider,
        "source_url": source_url,
        "download_url": download_url,
        "license": profile.canonical_name,
        "license_bucket": profile.license_bucket,
        "license_grade": profile.license_grade,
        "license_url": lic_url,
        "copyright_notice": attribution,
        "attribution": attribution,
        **profile.flags,
        "format": fmt,
        "file_size": file_size,
        "vertices": vertices,
        "triangles": triangles,
        "materials": materials,
        "texture_resolution": texture_resolution,
        "has_texture": 1 if has_texture else 0,
        "has_pbr": 1 if has_pbr else 0,
        "has_animation": 1 if has_animation else 0,
        "real_world_scale": 1 if real_world_scale else 0,
        "quality_score": quality_score,
        "game_ready_score": game_ready_score,
        "optimization_status": "indexed",
        "download_status": download_status,
        "verified_at": now_iso(),
        "tags": tags or [],
    }
    def _safe_upsert(c):
        existing = c.execute(
            "SELECT * FROM assets WHERE asset_id = ?", (asset_id,)
        ).fetchone()
        if existing and existing["download_status"] in ("verified", "excluded_render_quality"):
            return dict(existing)
        upsert_asset(c, record)
        return record

    if conn is not None:
        return _safe_upsert(conn)
    with get_conn() as c:
        return _safe_upsert(c)


def finalize_downloaded_asset(
    asset_record: dict[str, Any],
    input_path: Path,
    provider_slug: str,
    archive_source_path: Path | None = None,
) -> dict[str, Any]:
    """Run full optimization pipeline, check SHA-256 dedup, update DB asset + all variants."""
    import shutil as _shutil
    from owal_config import NAS_ROOT as _NAS_ROOT

    try:
        _nas_free_gb = _shutil.disk_usage(_NAS_ROOT).free / (1024 ** 3)
        if _nas_free_gb < 7.5:
            raise RuntimeError(
                f"NAS_QUOTA_GUARD: Only {_nas_free_gb:.2f} GB free on {_NAS_ROOT} (< 7.50 GB safety floor). Halting write."
            )
    except RuntimeError:
        raise
    except Exception:
        pass

    aid = asset_record["asset_id"]
    src_path = archive_source_path or input_path
    checksum = sha256_file(src_path)

    with get_conn() as conn:
        dup = conn.execute(
            "SELECT asset_id FROM assets WHERE checksum = ? AND asset_id != ? AND download_status = 'verified'",
            (checksum, aid),
        ).fetchone()
        if dup:
            return {"asset_id": aid, "skipped_duplicate_of": dup["asset_id"]}

    opt = optimize_glb_pipeline(
        asset_id=aid,
        input_path=input_path,
        category=asset_record["category"],
        license_bucket=asset_record["license_bucket"],
        provider_slug=provider_slug,
        real_world_scale=bool(asset_record.get("real_world_scale")),
        archive_source_path=archive_source_path,
    )

    sm = opt["source_metrics"]
    web_v = opt["final_variants"]["WEB"]
    vr_v = opt["final_variants"]["VR"]
    src_v = opt["final_variants"]["SOURCE"]

    notes = (
        f"Normalized ({opt['variants']['WEB']['normalization']}); "
        f"SOURCE {src_v['file_size']:,} B ({sm['triangles']:,} tris) -> "
        f"WEB {web_v['file_size']:,} B ({web_v['triangles']:,} tris, {web_v['compression']}) / "
        f"VR {vr_v['file_size']:,} B ({vr_v['triangles']:,} tris, {vr_v['draw_calls']} drawcalls) + COLLISION mesh."
    )

    updated = dict(asset_record)
    updated.update({
        "file_size": src_v["file_size"],
        "vertices": sm["vertices"],
        "triangles": sm["triangles"],
        "materials": sm["materials"],
        "texture_resolution": sm["texture_resolution"],
        "has_texture": 1 if sm["has_texture"] else 0,
        "has_pbr": 1 if sm["has_pbr"] else 0,
        "has_animation": 1 if sm["has_animation"] else 0,
        "bounding_box": opt["variants"]["WEB"]["bounding_box"],
        "quality_score": opt["quality_score"],
        "game_ready_score": opt["game_ready_score"],
        "optimization_status": "optimized",
        "optimization_notes": notes,
        "local_path": web_v["local_path"],
        "nas_path": opt["nas_source_path"],
        "download_status": "verified",
        "downloaded_at": now_iso(),
        "verified_at": now_iso(),
        "checksum": opt["source_checksum"],
        "github_status": "queued" if asset_record.get("redistribution") == "allowed" else "ineligible",
    })

    with get_conn() as conn:
        upsert_asset(conn, updated)
        for tier_name, vdata in opt["final_variants"].items():
            vrow = dict(vdata)
            vrow["asset_id"] = aid
            upsert_variant(conn, vrow)
        conn.execute(
            "INSERT INTO download_queue(asset_id, job_type, status, progress, retries, message, created_at, updated_at) VALUES (?, 'optimize', 'done', 100.0, 0, ?, ?, ?)",
            (aid, notes[:240], now_iso(), now_iso()),
        )

    # Lean-local policy: once DESKTOP/VR/COLLISION are safely verified on NAS, immediately free local DESKTOP (largest tier!)
    for tier_prune in ("DESKTOP", "COLLISION"):
        vd = opt["final_variants"].get(tier_prune) or {}
        lp = Path(vd.get("local_path") or "") if vd.get("local_path") else None
        np_p = Path(vd.get("nas_path") or "") if vd.get("nas_path") else None
        if lp and np_p and lp.exists() and np_p.exists() and lp.stat().st_size == np_p.stat().st_size:
            try:
                lp.unlink()
            except Exception:
                pass

    return {"asset_id": aid, "status": "verified", "web_glb": web_v["local_path"], "tris": sm["triangles"], "web_bytes": web_v["file_size"]}
