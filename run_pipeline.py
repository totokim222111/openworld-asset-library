"""Master Pipeline Runner for OpenWorld Asset Library:
1. Run all modular collectors (index 1,500+ assets, download & optimize 110+ real assets from 12+ providers)
2. Batch-render studio 800x600 preview.png + 4-angle turntable.png for EVERY downloaded asset via isolated Playwright WebGL
3. Update SQLite DB with render_verified=1, preview paths, rebuild FTS5, export unified catalog.json & CREDITS.txt
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any

from converters.render_preview_py import render_batch
from database.db import get_conn, init_db, now_iso, rebuild_fts
from owal_config import LOCAL_ROOT, NAS_ROOT, nas_available


def run_collectors() -> dict[str, Any]:
    init_db()
    summary: dict[str, Any] = {}

    steps = [
        ("korea_khs", lambda: __import__("collectors.korea_khs", fromlist=["index_and_collect_khs"]).index_and_collect_khs(index_csv_limit=400)),
        ("polyhaven_index", lambda: __import__("collectors.polyhaven", fromlist=["index_all_polyhaven"]).index_all_polyhaven()),
        ("polyhaven_models", lambda: {"downloaded": len([r for r in __import__("collectors.polyhaven", fromlist=["download_polyhaven_models"]).download_polyhaven_models(limit=28) if r.get("status") in ("verified", "already_verified")])}),
        ("polyhaven_pbr", lambda: {"downloaded": len([r for r in __import__("collectors.polyhaven", fromlist=["download_polyhaven_pbr_materials"]).download_polyhaven_pbr_materials(limit=8) if r.get("status") in ("verified", "already_verified")])}),
        ("ambientcg", lambda: __import__("collectors.ambientcg", fromlist=["index_and_collect_ambientcg"]).index_and_collect_ambientcg(index_limit=220, download_limit=10)),
        ("nasa3d", lambda: __import__("collectors.nasa3d", fromlist=["index_and_collect_nasa"]).index_and_collect_nasa(download_limit=14)),
        ("khronos", lambda: __import__("collectors.khronos", fromlist=["index_and_collect_khronos"]).index_and_collect_khronos(download_limit=20)),
        ("kenney", lambda: __import__("collectors.kenney_kits", fromlist=["index_and_collect_kenney"]).index_and_collect_kenney()),
        ("babylon_three", lambda: __import__("collectors.babylon_three_assets", fromlist=["collect_curated_official_repos"]).collect_curated_official_repos()),
        ("google_scanned", lambda: __import__("collectors.google_scanned", fromlist=["index_and_collect_gso"]).index_and_collect_gso(pages=3, download_limit=10)),
        ("threedscans", lambda: __import__("collectors.threedscans", fromlist=["index_and_collect_threedscans"]).index_and_collect_threedscans(download_limit=7)),
        ("city_3dbag", lambda: __import__("collectors.city_twins", fromlist=["collect_3dbag_tiles"]).collect_3dbag_tiles()),
        ("city_plateau", lambda: __import__("collectors.city_twins", fromlist=["index_japan_plateau"]).index_japan_plateau(limit=80)),
        ("smithsonian", lambda: __import__("collectors.smithsonian", fromlist=["index_and_collect_smithsonian"]).index_and_collect_smithsonian(rows_limit=80, download_limit=8)),
        ("opengameart_ccbysa", lambda: __import__("collectors.opengameart_ccbysa", fromlist=["index_and_collect_oga_ccbysa"]).index_and_collect_oga_ccbysa(download_limit=8)),
        ("sketchfab_museums", lambda: __import__("collectors.sketchfab_catalog", fromlist=["index_sketchfab_museums"]).index_sketchfab_museums(per_museum=24)),
    ]

    for name, fn in steps:
        print(f"\n=== COLLECTOR: {name} ===", flush=True)
        try:
            res = fn()
            summary[name] = res
            print(f"DONE {name}: {res}", flush=True)
        except Exception as exc:
            summary[name] = {"error": str(exc)}
            print(f"FAIL {name}: {exc}", flush=True)
            traceback.print_exc()

    with get_conn() as conn:
        n_fts = rebuild_fts(conn)
        summary["fts_rebuilt"] = n_fts

    return summary


def render_all_missing_previews(use_bpy: bool = True, shard_idx: int = 0, num_shards: int = 1) -> dict[str, Any]:
    """Render hero preview.png + 4-angle turntable.png for every verified asset lacking rendered previews.

    Defaults to headless Blender 4.4 Cycles RTX OPTIX/GPU (`render_preview_bpy`) for zero-browser
    studio ray-traced PBR renders, falling back to isolated Chromium WebGL if `use_bpy=False`.
    Supports parallel sharding via `shard_idx` / `num_shards`.
    """
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT a.asset_id, a.name, a.local_path, a.thumbnail_path, a.render_verified,
                   vd.local_path AS desktop_path,
                   vd.nas_path AS desktop_nas_path,
                   vm.local_path AS master_path,
                   vw.local_path AS web_path,
                   vw.nas_path AS web_nas_path
            FROM assets a
            LEFT JOIN asset_variants vd ON vd.asset_id = a.asset_id AND vd.tier = 'DESKTOP'
            LEFT JOIN asset_variants vm ON vm.asset_id = a.asset_id AND vm.tier = 'MASTER'
            LEFT JOIN asset_variants vw ON vw.asset_id = a.asset_id AND vw.tier = 'WEB'
            WHERE a.download_status = 'verified'
            ORDER BY a.asset_id
            """
        ).fetchall()

    jobs = []
    for r in rows:
        aid = r["asset_id"]
        if use_bpy:
            # Prefer lean WEB/DESKTOP (<=22 MB) locally, falling back to NAS seamlessly
            cands = []
            if r["desktop_path"] and Path(r["desktop_path"]).exists() and Path(r["desktop_path"]).stat().st_size <= 22 * 1024 * 1024:
                cands.append(r["desktop_path"])
            cands.extend([r["web_path"], r["web_nas_path"], r["desktop_path"], r["desktop_nas_path"], r["master_path"], r["local_path"]])
        else:
            cands = [r["web_path"], r["web_nas_path"], r["desktop_path"], r["local_path"]]
        glb = next((c for c in cands if c and Path(c).exists()), "")
        if not glb:
            continue
        prev_out = LOCAL_ROOT / "previews" / aid / "preview.png"
        turn_out = LOCAL_ROOT / "previews" / aid / "turntable.png"
        if r["render_verified"] == 1 and prev_out.exists() and turn_out.exists():
            continue
        jobs.append({
            "asset_id": aid,
            "glb_path": glb,
            "preview_out": str(prev_out),
            "turntable_out": str(turn_out),
            "label": r["name"],
        })

    if num_shards > 1:
        jobs = [j for idx, j in enumerate(jobs) if idx % num_shards == shard_idx]

    if use_bpy:
        from converters.render_preview_bpy import render_batch_bpy
        batch_fn = render_batch_bpy
        chunk_sz = 10
        print(f"\n=== RENDERING {len(jobs)} STUDIO PREVIEWS + TURNTABLES (Blender Cycles OPTIX shard {shard_idx+1}/{num_shards}) ===", flush=True)
    else:
        batch_fn = render_batch
        chunk_sz = 25
        print(f"\n=== RENDERING {len(jobs)} STUDIO PREVIEWS + TURNTABLES (WebGL Chromium) ===", flush=True)

    ok_cnt = 0
    fail_cnt = 0
    for i in range(0, len(jobs), chunk_sz):
        chunk = jobs[i : i + chunk_sz]
        res_list = batch_fn(chunk)
        with get_conn() as conn:
            for res in res_list:
                aid = res["asset_id"]
                if res.get("ok"):
                    ok_cnt += 1
                    conn.execute(
                        "UPDATE assets SET thumbnail_path = ?, turntable_path = ?, render_verified = 1 WHERE asset_id = ?",
                        (res["preview_out"], res["turntable_out"], aid),
                    )
                else:
                    fail_cnt += 1
                    if res.get("preview_out") and Path(res["preview_out"]).exists():
                        conn.execute(
                            "UPDATE assets SET thumbnail_path = ?, turntable_path = ?, render_verified = 0 WHERE asset_id = ?",
                            (res["preview_out"], res.get("turntable_out", ""), aid),
                        )
                    print(f"[Render] WARN {aid}: {res.get('error') or res.get('errors') or res.get('non_bg_pct')}", flush=True)
        print(f"[Render] Chunk {i//chunk_sz + 1}/{(len(jobs) + chunk_sz - 1)//chunk_sz}: ok={ok_cnt}, fail={fail_cnt}", flush=True)

    return {"queued": len(jobs), "render_ok": ok_cnt, "render_fail": fail_cnt}


def export_catalogs_and_credits() -> dict[str, Any]:
    """Write unified catalog/catalog.json, licenses/CREDITS.txt, and backup DB to NAS."""
    with get_conn() as conn:
        assets = [dict(r) for r in conn.execute("SELECT * FROM assets ORDER BY download_status DESC, asset_tier ASC, quality_score DESC").fetchall()]
        sources = [dict(r) for r in conn.execute("SELECT * FROM sources ORDER BY region, country, name").fetchall()]
        verified = [a for a in assets if a["download_status"] == "verified"]

    cat_dir = LOCAL_ROOT / "catalog"
    cat_dir.mkdir(parents=True, exist_ok=True)
    (cat_dir / "catalog.json").write_text(
        json.dumps({"generated_at": now_iso(), "total_sources": len(sources), "total_assets": len(assets), "verified_assets": len(verified), "assets": verified}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (cat_dir / "sources_verified.json").write_text(
        json.dumps({"generated_at": now_iso(), "total_sources": len(sources), "sources": sources}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    credits_lines = [
        "# OpenWorld Asset Library — Master CREDITS.txt",
        f"# Generated: {now_iso()}",
        f"# Verified Downloaded Assets: {len(verified)}",
        "=" * 88,
        "",
    ]
    for a in verified:
        credits_lines.append(f"[{a['asset_id']}] {a['name']} ({a.get('name_ko', '')})")
        credits_lines.append(f"  Provider : {a['provider']} | License: {a['license']} ({a['license_bucket']})")
        credits_lines.append(f"  URL      : {a['source_url']}")
        credits_lines.append(f"  Credit   : {a['attribution']}")
        credits_lines.append("")
    lic_dir = LOCAL_ROOT / "licenses"
    lic_dir.mkdir(parents=True, exist_ok=True)
    (lic_dir / "CREDITS.txt").write_text("\n".join(credits_lines), encoding="utf-8")

    if nas_available():
        import shutil
        shutil.copy2(cat_dir / "catalog.json", NAS_ROOT / "catalog" / "catalog.json")
        shutil.copy2(cat_dir / "sources_verified.json", NAS_ROOT / "catalog" / "sources_verified.json")
        shutil.copy2(lic_dir / "CREDITS.txt", NAS_ROOT / "licenses" / "CREDITS.txt")
        shutil.copy2(LOCAL_ROOT / "database" / "openworld_assets.db", NAS_ROOT / "database_backups" / "openworld_assets.db")

    return {"total_sources": len(sources), "total_assets": len(assets), "verified_assets": len(verified)}


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = {}
    if mode in ("all", "collect"):
        out["collectors"] = run_collectors()
    if mode in ("all", "render"):
        out["render"] = render_all_missing_previews()
    if mode in ("all", "export"):
        out["export"] = export_catalogs_and_credits()
    log_p = LOCAL_ROOT / "logs" / "last_pipeline_run.json"
    log_p.parent.mkdir(parents=True, exist_ok=True)
    log_p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== PIPELINE SUMMARY ===")
    print(json.dumps(out, ensure_ascii=False, indent=2))
