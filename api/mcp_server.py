"""MCP (Model Context Protocol) Server for AI Agents to search and retrieve OpenWorld 3D Assets."""
from __future__ import annotations

import json
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer

from api.nl_search import search_assets_db
from api.scene_planner import plan_scene_from_prompt
from database.db import get_conn, init_db, now_iso

init_db()
mcp = _MCPServer("openworld-asset-library")


@mcp.tool()
def search_3d_assets(
    query: str,
    commercial_only: bool = True,
    max_triangles: int | None = None,
    min_texture_res: int | None = None,
    country: str | None = None,
    category: str | None = None,
    limit: int = 15,
) -> str:
    """Search curated real-world 3D assets in Korean or English. Returns verified local/GitHub paths, polygon counts, file sizes, licenses, and attribution."""
    with get_conn() as conn:
        res = search_assets_db(
            conn,
            q=query,
            commercial_only=commercial_only,
            max_triangles=max_triangles,
            min_texture_res=min_texture_res,
            country=country,
            category=category,
            include_unverified=not commercial_only,
            limit=limit,
        )
        for it in res["items"]:
            vrows = conn.execute(
                "SELECT tier, format, local_path, nas_path, file_size, triangles, draw_calls, compression, github_url FROM asset_variants WHERE asset_id = ?",
                (it["asset_id"],),
            ).fetchall()
            it["variants"] = [dict(v) for v in vrows]
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
def get_asset_details(asset_id: str) -> str:
    """Get complete metadata, variants (SOURCE/MASTER/DESKTOP/WEB/VR/COLLISION), paths, and license matrix for a single asset."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if not row:
            return json.dumps({"error": f"Asset '{asset_id}' not found"})
        d = dict(row)
        vrows = conn.execute("SELECT * FROM asset_variants WHERE asset_id = ?", (asset_id,)).fetchall()
        d["variants"] = [dict(v) for v in vrows]
    return json.dumps(d, ensure_ascii=False, indent=2)


@mcp.tool()
def list_verified_sources(region: str | None = None, commercial_only: bool = False) -> str:
    """List verified global 3D open-data providers (government portals, museums, digital twins, asset libraries)."""
    with get_conn() as conn:
        where = ["1=1"]
        params: list[Any] = []
        if region:
            where.append("LOWER(region) = LOWER(?)")
            params.append(region)
        if commercial_only:
            where.append("commercial_verified = 1")
        rows = conn.execute(f"SELECT * FROM sources WHERE {' AND '.join(where)} ORDER BY download_verified DESC, name", params).fetchall()
    return json.dumps({"total": len(rows), "sources": [dict(r) for r in rows]}, ensure_ascii=False, indent=2)


@mcp.tool()
def generate_credits_txt(asset_ids: list[str]) -> str:
    """Generate a ready-to-use CREDITS.txt attribution block for a list of asset IDs used in a game, video, or WebXR scene."""
    with get_conn() as conn:
        if not asset_ids:
            return "No asset_ids supplied."
        ph = ",".join(["?"] * len(asset_ids))
        rows = conn.execute(f"SELECT * FROM assets WHERE asset_id IN ({ph})", asset_ids).fetchall()
    lines = [f"# CREDITS (Generated {now_iso()})", ""]
    for r in rows:
        lines.append(f"- {r['name']} ({r['asset_id']}): {r['attribution']} [{r['license']} | {r['license_url']}]")
    return "\n".join(lines)


@mcp.tool()
def plan_3d_scene(
    prompt: str,
    commercial_only: bool = True,
    target: str = "web",
    max_assets: int = 16,
) -> str:
    """Turn a natural-language 3D world description (Korean or English) into a playable scene assembly plan: matches verified catalog GLB assets first, identifies missing gap assets to generate, and produces auto CREDITS.txt."""
    with get_conn() as conn:
        plan = plan_scene_from_prompt(
            conn,
            prompt=prompt,
            commercial_only=commercial_only,
            target=target,
            max_assets=max_assets,
        )
    return json.dumps(plan, ensure_ascii=False, indent=2)


@mcp.tool()
def get_library_summary() -> str:
    """Return high-level counts of verified sources, indexed/downloaded assets, license breakdown, and public GitHub repositories."""
    with get_conn() as conn:
        summary = {
            "sources_total": conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
            "sources_download_verified": conn.execute("SELECT COUNT(*) FROM sources WHERE download_verified = 1").fetchone()[0],
            "sources_commercial_verified": conn.execute("SELECT COUNT(*) FROM sources WHERE commercial_verified = 1").fetchone()[0],
            "assets_indexed": conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0],
            "assets_downloaded_verified": conn.execute("SELECT COUNT(*) FROM assets WHERE download_status = 'verified'").fetchone()[0],
            "assets_github_published": conn.execute("SELECT COUNT(*) FROM assets WHERE github_status = 'published'").fetchone()[0],
            "github_repos": [
                dict(r) for r in conn.execute("SELECT github_repo, license_bucket, COUNT(*) AS count FROM assets WHERE github_status='published' GROUP BY github_repo").fetchall()
            ],
        }
    return json.dumps(summary, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
