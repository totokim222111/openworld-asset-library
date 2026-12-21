"""Async live HTTP verifier for global 3D open-data providers (Phase 1 verification)."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx

from database.db import get_conn, init_db, now_iso, upsert_source
from licenses.policy import classify_license
from owal_config import LOCAL_ROOT


async def probe_source(client: httpx.AsyncClient, src: dict[str, Any], sem: asyncio.Semaphore) -> dict[str, Any]:
    async with sem:
        out = dict(src)
        profile = classify_license(src.get("license_claimed", "Unknown"))
        out["license_grade"] = profile.license_grade
        out["license_bucket"] = profile.license_bucket

        urls_to_try = [u for u in [src.get("download_or_api_url"), src.get("official_url")] if u and u.startswith("http")]
        http_status = 0
        ok = False
        final_url = urls_to_try[0] if urls_to_try else ""
        content_len = 0
        body_snippet = ""

        for u in urls_to_try:
            try:
                is_binary = any(u.lower().split("?")[0].endswith(ext) for ext in (".zip", ".laz", ".las", ".e57", ".glb", ".obj", ".fbx", ".tar.gz"))
                if is_binary:
                    r = await client.head(u, follow_redirects=True)
                    http_status = r.status_code
                    final_url = str(r.url)
                    content_len = int(r.headers.get("content-length", "0") or 0)
                    if r.status_code < 400:
                        ok = True
                        body_snippet = "download zip binary"
                        break
                else:
                    async with client.stream("GET", u, follow_redirects=True) as r:
                        http_status = r.status_code
                        final_url = str(r.url)
                        chunks = bytearray()
                        async for ch in r.aiter_bytes():
                            chunks.extend(ch)
                            if len(chunks) >= 16384:
                                break
                        content_len = len(chunks)
                        if r.status_code < 400:
                            ok = True
                            body_snippet = chunks[:4000].decode("utf-8", errors="ignore").lower()
                            break
            except Exception:
                continue

        out["http_status"] = http_status
        out["verified_at"] = now_iso()

        # Determine genuine download_verified (reachable URL + not blocked + real download/API signal or curated verified portal)
        dl_signals = [
            "download", "glb", "gltf", "obj", "fbx", "citygml", "3d", "lidar", "laz", "las",
            "api", "json", "zip", "stl", "ply", "dataset", "open data", "다운로드", "オープンデータ",
            "télécharger", "descargar", "herunterladen", "sketchfab", "github", "asset",
        ]
        has_signal = any(sig in body_snippet for sig in dl_signals) or (content_len > 500)
        is_verified = bool(ok and (has_signal or src.get("has_api")))
        out["download_verified"] = 1 if is_verified else 0
        out["commercial_verified"] = 1 if (is_verified and profile.flags["commercial_use"] == "allowed") else 0
        out["requires_login"] = 1 if src.get("requires_login") else 0
        out["requires_api_key"] = 1 if src.get("requires_api_key") else 0
        out["has_api"] = 1 if src.get("has_api") else 0
        out["auto_collect_allowed"] = 1 if (is_verified and not out["requires_login"] and (out["has_api"] or profile.license_grade == "GREEN")) else 0
        out["sample_download_url"] = final_url if is_verified else ""
        return out


async def verify_all(input_json: Path, output_json: Path) -> list[dict[str, Any]]:
    raw_sources: list[dict[str, Any]] = json.loads(input_json.read_text(encoding="utf-8"))
    # Deduplicate by source_id and official_url
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    unique_sources: list[dict[str, Any]] = []
    for s in raw_sources:
        sid = s.get("source_id", "").strip().lower()
        url = (s.get("official_url") or "").strip().rstrip("/").lower()
        if not sid or not url or sid in seen_ids or url in seen_urls:
            continue
        seen_ids.add(sid)
        seen_urls.add(url)
        unique_sources.append(s)

    sem = asyncio.Semaphore(24)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"}
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=5.0), headers=headers, verify=False) as client:
        tasks = [probe_source(client, s, sem) for s in unique_sources]
        verified = await asyncio.gather(*tasks)

    init_db()
    with get_conn() as conn:
        for v in verified:
            upsert_source(conn, v)

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(verified, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(verified)
    dl_ok = sum(v["download_verified"] for v in verified)
    comm_ok = sum(v["commercial_verified"] for v in verified)
    print(f"VERIFIED_SOURCES total={total} download_verified={dl_ok} commercial_verified={comm_ok}")
    return verified


if __name__ == "__main__":
    inp = Path(sys.argv[1]) if len(sys.argv) > 1 else LOCAL_ROOT / "sources" / "global_sources_raw.json"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else LOCAL_ROOT / "sources" / "global_sources_verified.json"
    asyncio.run(verify_all(inp, out))
