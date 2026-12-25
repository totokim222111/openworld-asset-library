"""FastAPI REST Server + Static Web Asset Browser & Three.js Demo Worlds Host."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.nl_search import search_assets_db
from api.scene_planner import plan_scene_from_prompt
from database.db import get_conn, init_db, now_iso
from licenses.policy import generate_asset_license_md
from owal_config import CFG, LOCAL_ROOT, NAS_ROOT, nas_available

init_db()

app = FastAPI(
    title="OpenWorld Asset Library API",
    description="Global open 3D asset catalog, license verifier, Three.js/WebXR optimizer, and AI-agent search API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CollectionCreate(BaseModel):
    name: str
    description: str = ""


class CollectionItemAdd(BaseModel):
    asset_id: str


class ScenePlanRequest(BaseModel):
    prompt: str
    commercial_only: bool = True
    target: str = "web"
    max_assets: int = 16


@app.get("/")
def root_redirect():
    return RedirectResponse(url="/dashboard/")


@app.get("/favicon.ico")
def favicon_empty():
    return Response(status_code=204)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "nas_available": nas_available(),
        "time": now_iso(),
    }


@app.get("/api/stats")
def get_stats():
    with get_conn() as conn:
        src_total = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
        src_dl = conn.execute("SELECT COUNT(*) FROM sources WHERE download_verified = 1").fetchone()[0]
        src_comm = conn.execute("SELECT COUNT(*) FROM sources WHERE commercial_verified = 1").fetchone()[0]
        src_regions = [
            dict(r) for r in conn.execute(
                "SELECT region, COUNT(*) AS count, SUM(download_verified) AS dl_verified, SUM(commercial_verified) AS comm_verified FROM sources GROUP BY region ORDER BY count DESC"
            ).fetchall()
        ]
        src_countries = [
            dict(r) for r in conn.execute(
                "SELECT country, region, COUNT(*) AS count FROM sources GROUP BY country ORDER BY count DESC"
            ).fetchall()
        ]

        asset_total = conn.execute("SELECT COUNT(*) FROM assets WHERE download_status NOT IN ('excluded_render_quality', 'excluded_duplicate')").fetchone()[0]
        asset_verified = conn.execute("SELECT COUNT(*) FROM assets WHERE download_status = 'verified'").fetchone()[0]
        asset_rendered = conn.execute("SELECT COUNT(*) FROM assets WHERE download_status = 'verified' AND render_verified = 1").fetchone()[0]
        asset_github = conn.execute("SELECT COUNT(*) FROM assets WHERE github_status = 'published'").fetchone()[0]
        distinct_verified_providers = conn.execute(
            "SELECT COUNT(DISTINCT provider) FROM assets WHERE download_status = 'verified'"
        ).fetchone()[0]

        by_license_grade = [
            dict(r) for r in conn.execute(
                "SELECT license_grade, COUNT(*) AS total, SUM(CASE WHEN download_status='verified' THEN 1 ELSE 0 END) AS downloaded FROM assets GROUP BY license_grade"
            ).fetchall()
        ]
        by_license_bucket = [
            dict(r) for r in conn.execute(
                "SELECT license_bucket, COUNT(*) AS total, SUM(CASE WHEN download_status='verified' THEN 1 ELSE 0 END) AS downloaded, SUM(CASE WHEN github_status='published' THEN 1 ELSE 0 END) AS published FROM assets GROUP BY license_bucket ORDER BY total DESC"
            ).fetchall()
        ]
        by_category = [
            dict(r) for r in conn.execute(
                "SELECT category, COUNT(*) AS total, SUM(CASE WHEN download_status='verified' THEN 1 ELSE 0 END) AS downloaded FROM assets GROUP BY category ORDER BY total DESC"
            ).fetchall()
        ]
        by_provider = [
            dict(r) for r in conn.execute(
                "SELECT provider, country, COUNT(*) AS total, SUM(CASE WHEN download_status='verified' THEN 1 ELSE 0 END) AS downloaded FROM assets GROUP BY provider ORDER BY downloaded DESC, total DESC LIMIT 30"
            ).fetchall()
        ]
        by_country = [
            dict(r) for r in conn.execute(
                "SELECT country, COUNT(*) AS total, SUM(CASE WHEN download_status='verified' THEN 1 ELSE 0 END) AS downloaded FROM assets GROUP BY country ORDER BY total DESC"
            ).fetchall()
        ]
        variant_bytes = [
            dict(r) for r in conn.execute(
                "SELECT tier, COUNT(*) AS count, COALESCE(SUM(file_size), 0) AS total_bytes FROM asset_variants GROUP BY tier"
            ).fetchall()
        ]
        city_tile_count = conn.execute("SELECT COUNT(*) FROM city_tiles").fetchone()[0]

        gh_repos = [
            dict(r) for r in conn.execute(
                "SELECT github_repo, license_bucket, COUNT(*) AS asset_count FROM assets WHERE github_status = 'published' GROUP BY github_repo ORDER BY asset_count DESC"
            ).fetchall()
        ]

    return {
        "sources": {
            "total": src_total,
            "download_verified": src_dl,
            "commercial_verified": src_comm,
            "by_region": src_regions,
            "by_country": src_countries,
        },
        "assets": {
            "total_indexed": asset_total,
            "downloaded_verified": asset_verified,
            "render_verified": asset_rendered,
            "github_published": asset_github,
            "distinct_downloaded_providers": distinct_verified_providers,
            "city_tiles_indexed": city_tile_count,
            "by_license_grade": by_license_grade,
            "by_license_bucket": by_license_bucket,
            "by_category": by_category,
            "by_provider": by_provider,
            "by_country": by_country,
        },
        "storage": {
            "nas_available": nas_available(),
            "variant_tiers": variant_bytes,
        },
        "github_repos": gh_repos,
    }


@app.get("/api/sources")
def list_sources(
    region: str | None = None,
    country: str | None = None,
    category: str | None = None,
    download_verified: bool | None = None,
    commercial_verified: bool | None = None,
    q: str | None = None,
):
    where = ["1=1"]
    params: list[Any] = []
    if region:
        where.append("LOWER(region) = LOWER(?)")
        params.append(region)
    if country:
        where.append("UPPER(country) = UPPER(?)")
        params.append(country)
    if category:
        where.append("LOWER(category) = LOWER(?)")
        params.append(category)
    if download_verified is not None:
        where.append("download_verified = ?")
        params.append(1 if download_verified else 0)
    if commercial_verified is not None:
        where.append("commercial_verified = ?")
        params.append(1 if commercial_verified else 0)
    if q:
        where.append("(LOWER(name) LIKE ? OR LOWER(name_local) LIKE ? OR LOWER(notes) LIKE ?)")
        pat = f"%{q.lower()}%"
        params.extend([pat, pat, pat])

    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM sources WHERE {' AND '.join(where)} ORDER BY download_verified DESC, commercial_verified DESC, region ASC, country ASC, name ASC",
            params,
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            try:
                d["formats"] = json.loads(d.get("formats") or "[]")
            except Exception:
                d["formats"] = []
            items.append(d)
    return {"total": len(items), "items": items}


@app.get("/api/assets")
def list_assets(
    q: str = "",
    category: str | None = None,
    country: str | None = None,
    region: str | None = None,
    license_grade: str | None = None,
    license_bucket: str | None = None,
    commercial_only: bool = False,
    no_attribution: bool = False,
    web_distribution_only: bool = False,
    include_unverified: bool = True,
    format: str | None = None,
    max_triangles: int | None = None,
    min_texture_res: int | None = None,
    download_status: str | None = None,
    github_status: str | None = None,
    provider: str | None = None,
    tier: str | None = None,
    favorites_only: bool = False,
    collection_id: int | None = None,
    sort: str = "relevance",
    page: int = Query(1, ge=1),
    limit: int = Query(40, ge=1, le=200),
):
    with get_conn() as conn:
        return search_assets_db(
            conn,
            q=q,
            category=category,
            country=country,
            region=region,
            license_grade=license_grade,
            license_bucket=license_bucket,
            commercial_only=commercial_only,
            no_attribution=no_attribution,
            web_distribution_only=web_distribution_only,
            include_unverified=include_unverified,
            fmt=format,
            max_triangles=max_triangles,
            min_texture_res=min_texture_res,
            download_status=download_status,
            github_status=github_status,
            provider=provider,
            tier=tier,
            favorites_only=favorites_only,
            collection_id=collection_id,
            sort=sort,
            page=page,
            limit=limit,
        )


@app.get("/api/assets/search")
def search_assets_agent(
    q: str = Query(..., min_length=1),
    commercial_only: bool = True,
    include_restricted: bool = False,
    limit: int = Query(25, ge=1, le=100),
):
    """AI-agent natural-language search endpoint (excludes unknown/unverified licenses by default)."""
    with get_conn() as conn:
        res = search_assets_db(
            conn,
            q=q,
            commercial_only=commercial_only and not include_restricted,
            include_unverified=include_restricted,
            limit=limit,
        )
        # Attach variant paths for each returned asset so agents get ready-to-use local/GitHub paths
        for it in res["items"]:
            vrows = conn.execute(
                "SELECT tier, format, local_path, nas_path, file_size, triangles, draw_calls, texture_max_res, compression, github_url FROM asset_variants WHERE asset_id = ?",
                (it["asset_id"],),
            ).fetchall()
            it["variants"] = [dict(v) for v in vrows]
    return res


@app.get("/api/assets/{asset_id}")
def get_asset_detail(asset_id: str):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT a.*, EXISTS (SELECT 1 FROM favorites f WHERE f.asset_id = a.asset_id) AS is_favorite
            FROM assets a WHERE a.asset_id = ?
            """,
            (asset_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        d = dict(row)
        for jf in ("tags", "bounding_box"):
            if isinstance(d.get(jf), str):
                try:
                    d[jf] = json.loads(d[jf])
                except Exception:
                    pass
        d["is_favorite"] = bool(d.get("is_favorite"))
        vrows = conn.execute("SELECT * FROM asset_variants WHERE asset_id = ? ORDER BY tier", (asset_id,)).fetchall()
        d["variants"] = [dict(v) for v in vrows]
        crows = conn.execute(
            "SELECT c.collection_id, c.name FROM collections c JOIN collection_items ci ON c.collection_id = ci.collection_id WHERE ci.asset_id = ?",
            (asset_id,),
        ).fetchall()
        d["collections"] = [dict(c) for c in crows]
    return d


@app.get("/api/assets/{asset_id}/license")
def get_asset_license(asset_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        a = dict(row)
    return {
        "asset_id": a["asset_id"],
        "name": a["name"],
        "provider": a["provider"],
        "author": a["author"] or a["provider"],
        "source_url": a["source_url"],
        "license": a["license"],
        "license_bucket": a["license_bucket"],
        "license_grade": a["license_grade"],
        "license_url": a["license_url"],
        "verified_at": a["verified_at"],
        "attribution": a["attribution"],
        "rights": {
            "free_download": a["free_download"],
            "commercial_use": a["commercial_use"],
            "modification": a["modification"],
            "youtube_monetization": a["youtube_monetization"],
            "commercial_game": a["commercial_game"],
            "web_distribution": a["web_distribution"],
            "redistribution": a["redistribution"],
            "derived_redistribution": a["derived_redistribution"],
            "ai_training": a["ai_training"],
            "attribution_required": a["attribution_required"],
            "share_alike_required": a["share_alike_required"],
        },
        "license_markdown": generate_asset_license_md(a),
    }


@app.get("/api/assets/{asset_id}/variants")
def get_asset_variants(asset_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT asset_id, name, file_size, triangles FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        vrows = conn.execute("SELECT * FROM asset_variants WHERE asset_id = ? ORDER BY tier", (asset_id,)).fetchall()
        variants = []
        for v in vrows:
            vd = dict(v)
            vd["model_url"] = f"/api/assets/{asset_id}/model/{vd['tier']}"
            variants.append(vd)
    return {"asset_id": asset_id, "name": row["name"], "variants": variants}


@app.get("/api/assets/{asset_id}/preview")
def get_asset_preview(asset_id: str, type: str = "hero"):
    with get_conn() as conn:
        row = conn.execute("SELECT thumbnail_path, turntable_path FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        p = row["turntable_path"] if type == "turntable" else row["thumbnail_path"]
        if p and Path(p).exists():
            return FileResponse(p, media_type="image/png")
    raise HTTPException(status_code=404, detail="Preview image not available")


@app.get("/api/assets/{asset_id}/model/{tier}")
def stream_asset_model(asset_id: str, tier: str):
    tier_u = tier.upper()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT local_path, nas_path, format FROM asset_variants WHERE asset_id = ? AND UPPER(tier) = ?",
            (asset_id, tier_u),
        ).fetchone()
        if not row:
            # Fallback to WEB or VR
            row = conn.execute(
                "SELECT local_path, nas_path, format FROM asset_variants WHERE asset_id = ? AND tier IN ('WEB','DESKTOP','VR') ORDER BY CASE tier WHEN 'WEB' THEN 0 WHEN 'DESKTOP' THEN 1 ELSE 2 END LIMIT 1",
                (asset_id,),
            ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Model variant not found")
        for candidate in (row["local_path"], row["nas_path"]):
            if candidate and Path(candidate).exists():
                return FileResponse(candidate, media_type="model/gltf-binary", filename=Path(candidate).name)
    raise HTTPException(status_code=404, detail="Model binary file not present on local/NAS storage")


@app.post("/api/assets/{asset_id}/download")
def enqueue_download(asset_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT asset_id, download_status FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        ts = now_iso()
        cur = conn.execute(
            "INSERT INTO download_queue(asset_id, job_type, status, progress, retries, message, created_at, updated_at) VALUES (?, 'download', 'queued', 0.0, 0, 'Queued for download & verification', ?, ?)",
            (asset_id, ts, ts),
        )
        job_id = cur.lastrowid
    return {"job_id": job_id, "asset_id": asset_id, "job_type": "download", "status": "queued"}


@app.post("/api/assets/{asset_id}/optimize")
def enqueue_optimize(asset_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT asset_id FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Asset not found")
        ts = now_iso()
        cur = conn.execute(
            "INSERT INTO download_queue(asset_id, job_type, status, progress, retries, message, created_at, updated_at) VALUES (?, 'optimize', 'queued', 0.0, 0, 'Queued for multi-tier GLB optimization', ?, ?)",
            (asset_id, ts, ts),
        )
        job_id = cur.lastrowid
    return {"job_id": job_id, "asset_id": asset_id, "job_type": "optimize", "status": "queued"}


@app.get("/api/queue")
def list_queue(limit: int = 50):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT q.*, a.name, a.provider FROM download_queue q LEFT JOIN assets a ON q.asset_id = a.asset_id ORDER BY q.job_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@app.get("/api/favorites")
def list_favorites():
    with get_conn() as conn:
        rows = conn.execute("SELECT asset_id, created_at FROM favorites ORDER BY created_at DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/favorites/{asset_id}")
def add_favorite(asset_id: str):
    with get_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO favorites(asset_id, created_at) VALUES (?, ?)", (asset_id, now_iso()))
    return {"asset_id": asset_id, "favorite": True}


@app.delete("/api/favorites/{asset_id}")
def remove_favorite(asset_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM favorites WHERE asset_id = ?", (asset_id,))
    return {"asset_id": asset_id, "favorite": False}


@app.get("/api/collections")
def list_collections():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*, COUNT(ci.asset_id) AS item_count
            FROM collections c
            LEFT JOIN collection_items ci ON c.collection_id = ci.collection_id
            GROUP BY c.collection_id
            ORDER BY c.collection_id ASC
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/collections")
def create_collection(payload: CollectionCreate):
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO collections(name, description, created_at) VALUES (?, ?, ?)",
                (payload.name.strip(), payload.description.strip(), now_iso()),
            )
            cid = cur.lastrowid
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"collection_id": cid, "name": payload.name}


@app.post("/api/collections/{collection_id}/items")
def add_collection_item(collection_id: int, payload: CollectionItemAdd):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO collection_items(collection_id, asset_id, added_at) VALUES (?, ?, ?)",
            (collection_id, payload.asset_id, now_iso()),
        )
    return {"collection_id": collection_id, "asset_id": payload.asset_id, "added": True}


@app.delete("/api/collections/{collection_id}/items/{asset_id}")
def remove_collection_item(collection_id: int, asset_id: str):
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM collection_items WHERE collection_id = ? AND asset_id = ?",
            (collection_id, asset_id),
        )
    return {"collection_id": collection_id, "asset_id": asset_id, "removed": True}


@app.get("/api/credits", response_class=PlainTextResponse)
def generate_credits(asset_ids: str | None = None):
    with get_conn() as conn:
        if asset_ids:
            ids = [x.strip() for x in asset_ids.split(",") if x.strip()]
            placeholders = ",".join(["?"] * len(ids))
            rows = conn.execute(f"SELECT * FROM assets WHERE asset_id IN ({placeholders})", ids).fetchall()
        else:
            rows = conn.execute("SELECT * FROM assets WHERE download_status = 'verified' ORDER BY license_bucket, provider, name").fetchall()
    lines = [
        "# OpenWorld Asset Library — Auto-Generated CREDITS.txt",
        f"# Generated: {now_iso()}",
        f"# Total Credited Assets: {len(rows)}",
        "=" * 80,
        "",
    ]
    for r in rows:
        lines.append(f"[{r['asset_id']}] {r['name']} ({r['name_ko']})")
        lines.append(f"  Provider : {r['provider']} | License: {r['license']} ({r['license_url']})")
        lines.append(f"  Source   : {r['source_url']}")
        lines.append(f"  Credit   : {r['attribution']}")
        lines.append("")
    return "\n".join(lines)


@app.post("/api/scene/plan")
def plan_scene(payload: ScenePlanRequest):
    """Decompose a natural-language scene description into matched verified GLBs + missing gap assets + CREDITS.txt."""
    with get_conn() as conn:
        return plan_scene_from_prompt(
            conn,
            prompt=payload.prompt,
            commercial_only=payload.commercial_only,
            target=payload.target,
            max_assets=payload.max_assets,
        )


@app.get("/api/city-tiles")
def list_city_tiles(country: str | None = None):
    with get_conn() as conn:
        if country:
            rows = conn.execute("SELECT * FROM city_tiles WHERE UPPER(country) = UPPER(?)", (country,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM city_tiles ORDER BY country, city").fetchall()
    return {"total": len(rows), "items": [dict(r) for r in rows]}


# Mount static directories
three_dir = LOCAL_ROOT / "node_modules" / "three"
if three_dir.exists():
    app.mount("/three", StaticFiles(directory=str(three_dir)), name="three")

dashboard_dir = LOCAL_ROOT / "dashboard"
dashboard_dir.mkdir(parents=True, exist_ok=True)
app.mount("/dashboard", StaticFiles(directory=str(dashboard_dir), html=True), name="dashboard")

demos_dir = LOCAL_ROOT / "demos"
demos_dir.mkdir(parents=True, exist_ok=True)
app.mount("/demos", StaticFiles(directory=str(demos_dir), html=True), name="demos")

previews_dir = LOCAL_ROOT / "previews"
previews_dir.mkdir(parents=True, exist_ok=True)
app.mount("/previews", StaticFiles(directory=str(previews_dir)), name="previews")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=CFG["api"]["host"], port=CFG["api"]["port"])
