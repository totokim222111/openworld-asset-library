"""Parallel NVIDIA RTX ModernGL PBR Studio Batch Renderer for Wave 13+ unrendered assets.

Usage: python -u -m converters.render_wave13_gl_shard <shard_idx> <num_shards>
"""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

from converters.render_preview_gl import StudioGLRenderer
from database.db import get_conn
from owal_config import LOCAL_ROOT


def _resolve_glb(aid: str, conn: sqlite3.Connection) -> Path | None:
    # Prefer DESKTOP first (uncompressed 1K-2K GLB, 3-4x smaller over SMB than MASTER), then MASTER, WEB, VR
    for tier in ("DESKTOP", "MASTER", "WEB", "VR"):
        row = conn.execute(
            "SELECT local_path, nas_path FROM asset_variants WHERE asset_id=? AND tier=?",
            (aid, tier),
        ).fetchone()
        if not row:
            continue
        for raw_p in (row["local_path"], row["nas_path"]):
            if raw_p:
                p = Path(raw_p)
                if p.exists() and p.stat().st_size > 100:
                    return p.resolve()
    return None


def main() -> None:
    shard_idx = int(sys.argv[1])
    num_shards = int(sys.argv[2])

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT asset_id, COALESCE(render_verified, 0) AS rv
            FROM assets
            WHERE download_status = 'verified'
              AND license_bucket IN ('cc0', 'public_domain', 'cc_by', 'kogl1', 'cc_by_sa')
            ORDER BY asset_id
            """
        ).fetchall()

    todo: list[str] = []
    for r in rows:
        aid = r["asset_id"]
        p = (LOCAL_ROOT / "previews" / aid / "preview.png").resolve()
        if r["rv"] != 1 or not p.exists() or p.stat().st_size < 1800:
            todo.append(aid)

    my_jobs = [aid for i, aid in enumerate(todo) if i % num_shards == shard_idx]
    print(f"[GL Shard {shard_idx}/{num_shards}] {len(my_jobs)} / {len(todo)} unrendered assets", flush=True)

    renderer = StudioGLRenderer()
    ok_cnt = 0
    fail_cnt = 0
    t0 = time.time()

    try:
        for idx, aid in enumerate(my_jobs, start=1):
            with get_conn() as conn:
                glb = _resolve_glb(aid, conn)
            if not glb:
                fail_cnt += 1
                print(f"[GL Shard {shard_idx}] MISS GLB: {aid}", flush=True)
                continue

            prev_out = (LOCAL_ROOT / "previews" / aid / "preview.png").resolve()
            turn_out = (LOCAL_ROOT / "previews" / aid / "turntable.png").resolve()
            try:
                res = renderer.render_asset(glb, prev_out, turn_out)
                is_city = aid.startswith(("jp_plateau_", "nl_3dbag_"))
                ok_render = bool(res.get("ok")) or (is_city and float(res.get("non_bg_pct") or 0) >= 0.15)
                if ok_render and prev_out.exists() and prev_out.stat().st_size > 1500:
                    ok_cnt += 1
                    for attempt in range(8):
                        try:
                            with get_conn() as conn:
                                conn.execute(
                                    """
                                    UPDATE assets
                                    SET render_verified = 1,
                                        thumbnail_path = ?,
                                        turntable_path = ?
                                    WHERE asset_id = ?
                                    """,
                                    (str(prev_out), str(turn_out), aid),
                                )
                            break
                        except sqlite3.OperationalError:
                            time.sleep(0.2 * (attempt + 1))
                else:
                    fail_cnt += 1
                    print(f"[GL Shard {shard_idx}] BLANK/LOW {aid}: non_bg={res.get('non_bg_pct')}", flush=True)
            except Exception as exc:
                fail_cnt += 1
                print(f"[GL Shard {shard_idx}] ERR {aid}: {str(exc)[:100]}", flush=True)

            if idx % 100 == 0 or idx == len(my_jobs):
                dt = time.time() - t0
                rate = idx / max(dt, 0.1)
                eta_m = (len(my_jobs) - idx) / max(rate, 0.01) / 60.0
                print(
                    f"[GL Shard {shard_idx}/{num_shards}] {idx}/{len(my_jobs)} (ok={ok_cnt}, fail={fail_cnt}) | {rate:.2f}/s | ETA {eta_m:.1f}m",
                    flush=True,
                )
    finally:
        renderer.close()

    print(f"[GL Shard {shard_idx}/{num_shards}] DONE: ok={ok_cnt}, fail={fail_cnt}, elapsed={(time.time()-t0)/60:.1f}m", flush=True)


if __name__ == "__main__":
    main()
