"""Safe Local-Disk Cache Pruner (NAS + GitHub Primary Storage Policy, Non-Blocking SQLite).

Reads DB rows quickly, releases DB lock completely during slow NAS SMB copies & local unlinks,
then commits nas_path updates in a fast final transaction.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from database.db import get_conn
from owal_config import LOCAL_ROOT, NAS_ROOT, nas_available


def prune_local_cache(include_published_web_vr: bool = True) -> dict[str, Any]:
    if not nas_available():
        return {"skipped": True, "reason": "NAS not reachable — refusing to prune local files."}

    with get_conn() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT v.variant_id, v.asset_id, v.tier, v.local_path, v.nas_path, v.file_size,
                       a.download_status, a.render_verified, a.github_status, a.license_bucket,
                       a.thumbnail_path, a.turntable_path
                FROM asset_variants v
                JOIN assets a ON a.asset_id = v.asset_id
                """
            ).fetchall()
        ]

    freed_bytes = 0
    freed_files = 0
    mirrored_to_nas = 0
    kept_pending = 0
    nas_updates: list[tuple[str, int]] = []

    # 1. Mirror previews to NAS (no DB lock held!)
    seen_prev: set[str] = set()
    for r in rows:
        aid = r["asset_id"]
        if aid in seen_prev:
            continue
        seen_prev.add(aid)
        for pcol, fname in (("thumbnail_path", "preview.png"), ("turntable_path", "turntable.png")):
            lp_s = r[pcol] or ""
            if lp_s and Path(lp_s).exists():
                dst = NAS_ROOT / "previews" / aid / fname
                try:
                    if not dst.exists() or dst.stat().st_size != Path(lp_s).stat().st_size:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(lp_s, dst)
                        mirrored_to_nas += 1
                except Exception:
                    pass

    # 2. Verify NAS copy & prune local heavy files (no DB lock held!)
    for r in rows:
        lp_s = r["local_path"] or ""
        np_s = r["nas_path"] or ""
        if not lp_s:
            continue
        lp = Path(lp_s)
        if not lp.exists() or not lp.is_file():
            continue

        tier = r["tier"]
        is_done = (
            r["render_verified"] == 1
            and (r["github_status"] == "published" or r["license_bucket"] == "red_noncommercial" or r["download_status"] != "verified")
        )
        should_prune = (
            tier in ("SOURCE", "MASTER", "DESKTOP")
            or (include_published_web_vr and is_done and tier in ("WEB", "VR", "COLLISION"))
            or (r["download_status"] in ("excluded_render_quality", "excluded_duplicate"))
        )
        if not should_prune:
            kept_pending += 1
            continue

        np_p = Path(np_s) if np_s else None
        try:
            if not np_p or not np_p.exists() or np_p.stat().st_size != lp.stat().st_size:
                rel_tier = tier.lower()
                fallback_nas = NAS_ROOT / "optimized" / rel_tier / lp.name
                fallback_nas.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(lp, fallback_nas)
                nas_updates.append((str(fallback_nas), r["variant_id"]))
                np_p = fallback_nas
                mirrored_to_nas += 1

            if np_p.exists() and np_p.stat().st_size == lp.stat().st_size:
                sz = lp.stat().st_size
                lp.unlink()
                freed_bytes += sz
                freed_files += 1
        except Exception:
            pass

    # 3. Also prune orphan DESKTOP files already on NAS
    opt_root = LOCAL_ROOT / "optimized"
    if opt_root.exists():
        d = opt_root / "desktop"
        if d.exists():
            for f in d.glob("*.glb"):
                nas_f = NAS_ROOT / "optimized" / "desktop" / f.name
                try:
                    if nas_f.exists() and nas_f.stat().st_size == f.stat().st_size:
                        sz = f.stat().st_size
                        f.unlink()
                        freed_bytes += sz
                        freed_files += 1
                except Exception:
                    pass

    # 4. Fast final commit
    if nas_updates:
        with get_conn() as conn:
            conn.executemany("UPDATE asset_variants SET nas_path = ? WHERE variant_id = ?", nas_updates)

    return {
        "freed_files": freed_files,
        "freed_gb": round(freed_bytes / (1024 ** 3), 3),
        "mirrored_to_nas": mirrored_to_nas,
        "kept_pending_local": kept_pending,
    }


if __name__ == "__main__":
    print(json.dumps(prune_local_cache(), ensure_ascii=False, indent=2))
