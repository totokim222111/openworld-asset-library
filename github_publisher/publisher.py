"""License-Separated Public GitHub Auto-Archiver for OpenWorld Asset Library.

Publishes ONLY verified redistributable assets into license-segregated public GitHub repositories:
  - openworld-assets-cc0            (CC0 1.0 Universal)
  - openworld-assets-public-domain  (Public Domain / PDM 1.0 / NASA PD)
  - openworld-assets-cc-by          (CC BY 4.0 / CC BY 3.0 / Open Gov BY)
  - openworld-assets-kogl1          (공공누리 제1유형 / KOGL Type 1)
  - openworld-assets-cc-by-sa       (CC BY-SA 4.0 ShareAlike — strictly isolated)
  - openworld-asset-library         (Master Hub: Platform Code [MIT] + Verified Sources + Master Catalog)

Never uploads YELLOW-non-redistributable, RED/NC, or Unknown license assets.
Scrubs all local paths, private NAS IPs, and sensitive strings before committing.
Splits large files (> 20 MB) into GitHub Releases automatically.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from database.db import get_conn, now_iso
from licenses.policy import generate_asset_license_md
from owal_config import CFG, LOCAL_ROOT

GH_OWNER = CFG["github"]["owner"]
DPAPI_WRAPPER = CFG["github"]["dpapi_wrapper"]
GIT_MAX_BYTES = 10 * 1024 * 1024  # Keep Git repos lean (<=10 MB inline); >10 MB goes to GitHub Releases
REPOS_MAP = CFG["github"]["repos"]
PUBLISH_STAGING_ROOT = LOCAL_ROOT / "github_publisher" / "repos"

SENSITIVE_PATTERNS = [
    re.compile(r"10\.100\.32\.231"),
    re.compile(r"[A-Za-z]:\\Users\\Administrator", re.IGNORECASE),
    re.compile(r"E:\\github_world_asset", re.IGNORECASE),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
]

REPO_META: dict[str, dict[str, str]] = {
    "cc0": {
        "name": REPOS_MAP["cc0"],
        "title": "OpenWorld 3D Assets — CC0 1.0 Universal",
        "description": "Curated, verified, WebGL/WebXR-optimized public 3D assets under CC0 1.0 Universal with studio previews, provenance, and AI-agent catalog.",
        "license_summary": "CC0 1.0 Universal (No Rights Reserved). Commercial use, modification, WebXR/client delivery, and redistribution allowed. Individual provenance is preserved per asset.",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "repo_notice": "Each asset in `assets/` is independently verified as CC0 1.0 Universal. Repository scripts/catalog templates are MIT licensed. See each asset's `LICENSE.md` for full provenance.",
    },
    "public_domain": {
        "name": REPOS_MAP["public_domain"],
        "title": "OpenWorld 3D Assets — Public Domain",
        "description": "Curated, verified, WebGL/WebXR-optimized Public Domain 3D assets (NASA, US Gov, Museums PDM 1.0, Three D Scans) with studio previews & catalog.",
        "license_summary": "Public Domain / PDM 1.0 / US Federal Public Domain (NASA Media Guidelines). Credit original institution and do not imply institutional endorsement.",
        "license_url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "repo_notice": "Each asset in `assets/` is independently verified as Public Domain / PDM 1.0 / US Government work. Individual provenance & non-endorsement terms are stored in each asset's `LICENSE.md`.",
    },
    "cc_by": {
        "name": REPOS_MAP["cc_by"],
        "title": "OpenWorld 3D Assets — CC BY / Open Gov Attribution",
        "description": "Curated, verified, WebGL/WebXR-optimized 3D assets under CC BY 4.0 / CC BY 3.0 / Open Government Attribution licenses with mandatory CREDITS.txt & previews.",
        "license_summary": "CC BY 4.0 / CC BY 3.0 / Compatible Open Government Licenses (Attribution Required). Commercial use, modification, and redistribution permitted WITH mandatory attribution (`CREDITS.txt`).",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "repo_notice": "Each asset retains its original author's CC BY / Open Gov license as recorded in `assets/<category>/<id>/LICENSE.md` and aggregated in `CREDITS.txt`. Do NOT strip attribution.",
    },
    "kogl1": {
        "name": REPOS_MAP["kogl1"],
        "title": "OpenWorld 3D Assets — 공공누리 제1유형 (KOGL Type 1)",
        "description": "대한민국 국가유산청·공공데이터포털 등 공공누리 제1유형(출처표시) 3D 실측 에셋 경량화(Web/VR GLB) 및 프리뷰 공개 아카이브.",
        "license_summary": "대한민국 공공누리 제1유형 (KOGL Type 1: 출처표시). 출처표시·변형 사실 고지·비보증 준수 조건으로 상업적 이용, 가공, 웹·게임·VR 배포 및 재배포 가능.",
        "license_url": "https://www.kogl.or.kr/info/licenseType1.do",
        "repo_notice": "모든 개별 에셋은 대한민국 공공누리 제1유형(출처표시) 조건을 따르며 각 폴더의 `LICENSE.md`와 루트 `CREDITS.txt`에 원 제공기관·원문 URL·변형 내역이 기록되어 있습니다.",
    },
    "cc_by_sa": {
        "name": REPOS_MAP["cc_by_sa"],
        "title": "OpenWorld 3D Assets — CC BY-SA (ShareAlike)",
        "description": "Strictly isolated ShareAlike (CC BY-SA 4.0 / 3.0) verified 3D assets with WebGL/VR optimized GLBs, studio previews, and mandatory ShareAlike attribution.",
        "license_summary": "CC BY-SA 4.0 / 3.0 (Attribution-ShareAlike). Derivatives MUST be distributed under the same CC BY-SA license with full attribution (`CREDITS.txt`).",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "repo_notice": "SHAREALIKE ISOLATION: Every asset in this repository is licensed under CC BY-SA. Any derivative work distributed from these assets must keep the same ShareAlike license and credit original authors.",
    },
}


def run_gh(args: list[str], cwd: Path | None = None, check: bool = True, retries: int = 3) -> subprocess.CompletedProcess:
    cmd = ["python", DPAPI_WRAPPER, "--run", "--"] + args
    last_proc = None
    for attempt in range(retries):
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, encoding="utf-8", errors="replace")
        last_proc = proc
        if proc.returncode == 0:
            return proc
        err_lo = (proc.stderr or "").lower()
        if any(k in err_lo for k in ("rate limit", "secondary rate", "rpc failed", "http 500", "http 502", "http 503", "connection reset", "timed out", "unexpected eof", "unable to access")):
            time.sleep(5 * (attempt + 1))
            continue
        break
    if check and last_proc and last_proc.returncode != 0:
        raise RuntimeError(f"Command failed ({args}): {last_proc.stderr[-800:]}")
    return last_proc  # type: ignore[return-value]


def scrub_sensitive_check(repo_dir: Path) -> list[str]:
    """Fail-closed scanner ensuring zero local paths, private NAS IPs, or tokens leak into public GitHub."""
    violations: list[str] = []
    for p in repo_dir.rglob("*"):
        if ".git" in p.parts or not p.is_file():
            continue
        if p.suffix.lower() not in (".md", ".json", ".txt", ".py", ".js", ".mjs", ".html", ".css", ".yml", ".yaml"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for pat in SENSITIVE_PATTERNS:
            if pat.search(txt):
                violations.append(f"{p.relative_to(repo_dir)} matched {pat.pattern}")
    return violations


def ensure_github_repo(repo_name: str, description: str) -> Path:
    """Create public GitHub repo if it does not exist yet, and prepare local git working copy."""
    local_dir = PUBLISH_STAGING_ROOT / repo_name
    local_dir.mkdir(parents=True, exist_ok=True)

    # Check if repo already exists remotely
    check = run_gh(["gh", "repo", "view", f"{GH_OWNER}/{repo_name}", "--json", "name"], check=False)
    if check.returncode != 0:
        run_gh([
            "gh", "repo", "create", f"{GH_OWNER}/{repo_name}",
            "--public",
            "--description", description[:300],
        ], check=True)

    if not (local_dir / ".git").exists():
        run_gh(["git", "init", "-b", "main"], cwd=local_dir)
        run_gh(["git", "remote", "add", "origin", f"https://github.com/{GH_OWNER}/{repo_name}.git"], cwd=local_dir)
        # Pull if remote already has commits
        pull = run_gh(["git", "pull", "origin", "main", "--rebase"], cwd=local_dir, check=False)
        _ = pull
    else:
        run_gh(["git", "remote", "set-url", "origin", f"https://github.com/{GH_OWNER}/{repo_name}.git"], cwd=local_dir, check=False)

    return local_dir


def _get_existing_release_assets(repo_name: str, tag: str, title: str) -> dict[str, int]:
    """Fetch ALL existing release asset filenames & sizes (handles >100 assets via pagination)."""
    rel = run_gh(["gh", "api", f"repos/{GH_OWNER}/{repo_name}/releases/tags/{tag}"], check=False)
    if rel.returncode != 0:
        run_gh([
            "gh", "release", "create", tag,
            "--repo", f"{GH_OWNER}/{repo_name}",
            "--title", title,
            "--notes", f"Automated high-resolution 3D asset release archive ({tag}) for OpenWorld Asset Library.",
        ], check=True)
        return {}
    try:
        rel_obj = json.loads(rel.stdout)
        rel_id = rel_obj.get("id")
        if not rel_id:
            return {}
        pag = run_gh(["gh", "api", "--paginate", f"repos/{GH_OWNER}/{repo_name}/releases/{rel_id}/assets?per_page=100"], check=False)
        existing: dict[str, int] = {}
        if pag.returncode == 0 and pag.stdout.strip():
            # --paginate concatenates JSON arrays when >1 page; parse safely
            raw = pag.stdout.strip()
            chunks = re.split(r"\]\s*\[", raw)
            for idx, ch in enumerate(chunks):
                if len(chunks) > 1:
                    if idx == 0:
                        ch = ch + "]"
                    elif idx == len(chunks) - 1:
                        ch = "[" + ch
                    else:
                        ch = "[" + ch + "]"
                for a in json.loads(ch):
                    existing[str(a.get("name") or "")] = int(a.get("size") or 0)
        return existing
    except Exception:
        return {}


def upload_release_asset(repo_name: str, tag: str, file_path: Path, title: str, existing_cache: dict[str, int] | None = None) -> tuple[str, bool]:
    """Upload a large (>10 MB) asset tier to GitHub Releases; returns (url, uploaded_now)."""
    sz = file_path.stat().st_size
    if existing_cache is not None and existing_cache.get(file_path.name) == sz:
        return f"https://github.com/{GH_OWNER}/{repo_name}/releases/download/{tag}/{file_path.name}", False
    run_gh([
        "gh", "release", "upload", tag, str(file_path),
        "--repo", f"{GH_OWNER}/{repo_name}",
        "--clobber",
    ], check=True)
    if existing_cache is not None:
        existing_cache[file_path.name] = sz
    return f"https://github.com/{GH_OWNER}/{repo_name}/releases/download/{tag}/{file_path.name}", True


def _fmt_bytes(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.2f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} B"


def _sanitize_asset_record_for_public(asset: dict[str, Any], variants: list[dict[str, Any]], repo_name: str, rel_folder: str, release_urls: dict[str, str], asset_dir: Path | None = None) -> dict[str, Any]:
    """Build clean public metadata JSON with ZERO local disk or NAS private paths."""
    pub_variants = {}
    for v in variants:
        tier = v["tier"]
        entry = {
            "format": v["format"],
            "file_size": v["file_size"],
            "vertices": v["vertices"],
            "triangles": v["triangles"],
            "draw_calls": v["draw_calls"],
            "texture_max_res": v["texture_max_res"],
            "compression": v["compression"],
            "checksum": v["checksum"],
        }
        if tier in release_urls:
            entry["download_url"] = release_urls[tier]
        elif tier in ("WEB", "VR", "COLLISION") and (v.get("local_path") or v.get("nas_path")):
            fname = Path(v.get("local_path") or v.get("nas_path")).name
            repo_f = (asset_dir / fname) if asset_dir else None
            if repo_f and repo_f.exists() and repo_f.stat().st_size <= GIT_MAX_BYTES:
                entry["repo_file"] = f"{rel_folder}/{fname}"
                entry["download_url"] = f"https://raw.githubusercontent.com/{GH_OWNER}/{repo_name}/main/{rel_folder}/{fname}"
            elif v.get("local_path") and Path(v["local_path"]).exists() and Path(v["local_path"]).stat().st_size <= GIT_MAX_BYTES:
                entry["repo_file"] = f"{rel_folder}/{fname}"
                entry["download_url"] = f"https://raw.githubusercontent.com/{GH_OWNER}/{repo_name}/main/{rel_folder}/{fname}"
        pub_variants[tier] = entry

    tags = asset.get("tags", "[]")
    if isinstance(tags, str):
        try:
            tags = json.loads(tags)
        except Exception:
            tags = []
    bbox = asset.get("bounding_box", "{}")
    if isinstance(bbox, str):
        try:
            bbox = json.loads(bbox)
        except Exception:
            bbox = {}

    return {
        "asset_id": asset["asset_id"],
        "name": asset["name"],
        "name_ko": asset.get("name_ko", ""),
        "description": asset.get("description", ""),
        "description_ko": asset.get("description_ko", ""),
        "category": asset["category"],
        "subcategory": asset.get("subcategory", ""),
        "asset_tier": asset.get("asset_tier", "A"),
        "country": asset.get("country", "INTL"),
        "region": asset.get("region", "Global"),
        "location": asset.get("location", ""),
        "provider": asset["provider"],
        "author": asset.get("author") or asset["provider"],
        "source_url": asset["source_url"],
        "original_download_url": asset.get("download_url", ""),
        "license": asset["license"],
        "license_bucket": asset["license_bucket"],
        "license_grade": asset["license_grade"],
        "license_url": asset.get("license_url", ""),
        "copyright_notice": asset.get("copyright_notice", ""),
        "attribution": asset.get("attribution", ""),
        "rights": {
            "free_download": asset.get("free_download", "unknown"),
            "commercial_use": asset.get("commercial_use", "unknown"),
            "modification": asset.get("modification", "unknown"),
            "youtube_monetization": asset.get("youtube_monetization", "unknown"),
            "commercial_game": asset.get("commercial_game", "unknown"),
            "web_distribution": asset.get("web_distribution", "unknown"),
            "redistribution": asset.get("redistribution", "unknown"),
            "derived_redistribution": asset.get("derived_redistribution", "unknown"),
            "ai_training": asset.get("ai_training", "unknown"),
            "attribution_required": asset.get("attribution_required", "unknown"),
            "share_alike_required": asset.get("share_alike_required", "unknown"),
        },
        "geometry": {
            "format": asset.get("format", "GLB"),
            "vertices": asset.get("vertices", 0),
            "triangles": asset.get("triangles", 0),
            "materials": asset.get("materials", 0),
            "texture_resolution": asset.get("texture_resolution", 0),
            "has_texture": bool(asset.get("has_texture")),
            "has_pbr": bool(asset.get("has_pbr")),
            "has_animation": bool(asset.get("has_animation")),
            "bounding_box": bbox,
            "real_world_scale": bool(asset.get("real_world_scale")),
            "quality_score": asset.get("quality_score", 0),
            "game_ready_score": asset.get("game_ready_score", 0),
        },
        "optimization_notes": asset.get("optimization_notes", ""),
        "original_checksum_sha256": asset.get("checksum", ""),
        "downloaded_at": asset.get("downloaded_at", ""),
        "verified_at": asset.get("verified_at", ""),
        "tags": tags,
        "preview_image": f"{rel_folder}/preview.png",
        "turntable_image": f"{rel_folder}/turntable.png",
        "variants": pub_variants,
    }


def publish_bucket(bucket: str) -> dict[str, Any]:
    """Publish all verified, downloaded, redistributable assets of a single license bucket to its dedicated public GitHub repo."""
    if bucket not in REPO_META:
        raise ValueError(f"Bucket {bucket} is NOT eligible for public GitHub upload!")

    meta = REPO_META[bucket]
    repo_name = meta["name"]
    repo_dir = ensure_github_repo(repo_name, meta["description"])

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM assets
            WHERE license_bucket = ?
              AND download_status = 'verified'
              AND redistribution = 'allowed'
              AND derived_redistribution = 'allowed'
            ORDER BY asset_tier ASC, quality_score DESC, asset_id ASC
            """,
            (bucket,),
        ).fetchall()
        assets = [dict(r) for r in rows]

        if not assets:
            return {"bucket": bucket, "repo": repo_name, "published": 0, "status": "empty"}

        catalog_items: list[dict[str, Any]] = []
        credits_lines: list[str] = [
            f"# CREDITS — {meta['title']}",
            f"# Generated: {now_iso()}",
            f"# License Policy: {meta['license_summary']}",
            "# Include the entries below when using these assets in games, videos, or WebXR worlds.",
            "=" * 88,
            "",
        ]
        readme_rows: list[str] = []
        published_count = 0

        pending_releases: list[tuple[str, str, Path, str, str]] = []  # (aid, tier, src_p, rel_folder, release_tag)
        asset_records_mem: list[tuple[dict[str, Any], list[dict[str, Any]], str, dict[str, str]]] = []
        active_rel_folders: set[str] = set()

        for asset in assets:
            aid = asset["asset_id"]
            cat = re.sub(r"[^a-z0-9_-]", "_", (asset.get("category") or "misc").lower())
            rel_folder = f"assets/{cat}/{aid}"
            active_rel_folders.add(rel_folder)
            asset_dir = repo_dir / rel_folder
            asset_dir.mkdir(parents=True, exist_ok=True)

            vrows = conn.execute("SELECT * FROM asset_variants WHERE asset_id = ?", (aid,)).fetchall()
            variants = [dict(v) for v in vrows]

            # Copy previews (skip redundant copy if already identical size in repo)
            for pfield, dst_name in (("thumbnail_path", "preview.png"), ("turntable_path", "turntable.png")):
                dst_p = asset_dir / dst_name
                pstr = asset.get(pfield) or ""
                p_src = Path(pstr) if pstr else None
                if not (p_src and p_src.exists()):
                    if dst_p.exists() and dst_p.stat().st_size > 512:
                        continue
                    from owal_config import NAS_ROOT
                    nas_p = NAS_ROOT / "previews" / aid / dst_name
                    p_src = nas_p if nas_p.exists() else None
                if p_src and p_src.exists():
                    if not (dst_p.exists() and dst_p.stat().st_size == p_src.stat().st_size):
                        shutil.copy2(p_src, dst_p)

            # Copy lightweight optimized GLBs into Git (<= 10 MB); defer >10 MB Releases until main branch is pushed
            release_urls: dict[str, str] = {}
            release_tag = f"assets-{bucket}-v1"
            for v in variants:
                tier = v["tier"]
                if tier not in ("WEB", "VR", "COLLISION", "DESKTOP"):
                    continue
                fname = Path(v.get("local_path") or v.get("nas_path") or f"{aid}_{tier.lower()}.glb").name
                dst_f = asset_dir / fname
                db_sz = int(v.get("file_size") or 0)
                if tier in ("WEB", "VR", "COLLISION") and dst_f.exists() and dst_f.stat().st_size <= GIT_MAX_BYTES:
                    if db_sz == 0 or dst_f.stat().st_size == db_sz:
                        continue
                cand_local = Path(v["local_path"]) if v.get("local_path") else None
                cand_nas = Path(v["nas_path"]) if v.get("nas_path") else None
                src_p = cand_local if (cand_local and cand_local.exists()) else (cand_nas if (cand_nas and cand_nas.exists()) else None)
                if not src_p:
                    if tier in ("WEB", "VR") and db_sz > GIT_MAX_BYTES:
                        release_urls[tier] = f"https://github.com/{GH_OWNER}/{repo_name}/releases/download/{release_tag}/{fname}"
                    continue
                sz = src_p.stat().st_size
                if tier in ("WEB", "VR", "COLLISION") and sz <= GIT_MAX_BYTES:
                    if not (dst_f.exists() and dst_f.stat().st_size == sz):
                        shutil.copy2(src_p, dst_f)
                elif tier in ("WEB", "VR") and sz > GIT_MAX_BYTES:
                    pending_releases.append((aid, tier, src_p, rel_folder, release_tag))
                    release_urls[tier] = f"https://github.com/{GH_OWNER}/{repo_name}/releases/download/{release_tag}/{src_p.name}"

            # Write LICENSE.md & metadata.json
            (asset_dir / "LICENSE.md").write_text(generate_asset_license_md(asset), encoding="utf-8")
            pub_rec = _sanitize_asset_record_for_public(asset, variants, repo_name, rel_folder, release_urls, asset_dir=asset_dir)
            (asset_dir / "metadata.json").write_text(json.dumps(pub_rec, ensure_ascii=False, indent=2), encoding="utf-8")
            catalog_items.append(pub_rec)
            asset_records_mem.append((asset, variants, rel_folder, release_urls))

            # Credits entry
            credits_lines.append(f"[{aid}] {asset['name']} ({asset.get('name_ko', '')})")
            credits_lines.append(f"  Provider : {asset['provider']} | Author: {asset.get('author') or asset['provider']}")
            credits_lines.append(f"  License  : {asset['license']} ({asset.get('license_url', '')})")
            credits_lines.append(f"  Source   : {asset['source_url']}")
            credits_lines.append(f"  Credit   : {asset.get('attribution', '')}")
            credits_lines.append("")

            # README gallery row
            web_v = pub_rec["variants"].get("WEB") or pub_rec["variants"].get("VR") or {}
            vr_v = pub_rec["variants"].get("VR") or {}
            dl_links = []
            if web_v.get("download_url"):
                dl_links.append(f"[WEB GLB ({_fmt_bytes(web_v.get('file_size', 0))})]({web_v['download_url']})")
            if vr_v.get("download_url"):
                dl_links.append(f"[VR GLB ({_fmt_bytes(vr_v.get('file_size', 0))})]({vr_v['download_url']})")
            if release_urls.get("DESKTOP"):
                dl_links.append(f"[DESKTOP Release]({release_urls['DESKTOP']})")
            dl_str = " · ".join(dl_links) if dl_links else f"[Source]({asset['source_url']})"

            thumb_md = f'<img src="{rel_folder}/preview.png" width="160" alt="{asset["name"]}" />' if (asset_dir / "preview.png").exists() else "—"
            name_cell = f"**{asset['name']}**<br>{asset.get('name_ko', '')}<br>`{aid}`"
            spec_cell = f"{asset.get('triangles', 0):,} tris<br>{asset.get('texture_resolution', 0)}px · {asset.get('country', 'INTL')}"
            prov_cell = f"[{asset['provider']}]({asset['source_url']})<br>[LICENSE.md]({rel_folder}/LICENSE.md)"
            readme_rows.append(f"| {thumb_md} | {name_cell} | `{asset['category']}` | {spec_cell} | {dl_str} | {prov_cell} |")

            # Update DB github columns
            gh_folder_url = f"https://github.com/{GH_OWNER}/{repo_name}/tree/main/{rel_folder}"
            rel_main = release_urls.get("DESKTOP") or release_urls.get("WEB") or ""
            conn.execute(
                """
                UPDATE assets
                SET github_repo = ?, github_path = ?, github_url = ?, github_release_url = ?,
                    github_status = 'published', github_published_at = ?
                WHERE asset_id = ?
                """,
                (f"{GH_OWNER}/{repo_name}", rel_folder, gh_folder_url, rel_main, now_iso(), aid),
            )
            published_count += 1

    # Prune any stale/reclassified/excluded asset folders so removed assets never remain on GitHub!
    assets_root = repo_dir / "assets"
    pruned_count = 0
    if assets_root.exists():
        for cat_dir in list(assets_root.iterdir()):
            if not cat_dir.is_dir():
                continue
            for item_dir in list(cat_dir.iterdir()):
                if not item_dir.is_dir():
                    continue
                rel_posix = f"assets/{cat_dir.name}/{item_dir.name}"
                if rel_posix not in active_rel_folders:
                    shutil.rmtree(item_dir, ignore_errors=True)
                    pruned_count += 1
                    print(f"[GitHub Prune] Removed stale/reclassified asset {rel_posix} from {repo_name}", flush=True)
            if not any(cat_dir.iterdir()):
                cat_dir.rmdir()

    # Write repo root files (README.md, catalog.json, CREDITS.txt, LICENSE_POLICY.md, .gitignore)
    raw_catalog_url = f"https://raw.githubusercontent.com/{GH_OWNER}/{repo_name}/main/catalog.json"
    raw_credits_url = f"https://raw.githubusercontent.com/{GH_OWNER}/{repo_name}/main/CREDITS.txt"
    gallery_url = f"https://openworld-assets.pages.dev/?license={bucket}"

    catalog_doc = {
        "repository": f"{GH_OWNER}/{repo_name}",
        "license_bucket": bucket,
        "license_summary": meta["license_summary"],
        "license_url": meta["license_url"],
        "generated_at": now_iso(),
        "total_assets": len(catalog_items),
        "assets": catalog_items,
    }
    (repo_dir / "catalog.json").write_text(json.dumps(catalog_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    (repo_dir / "CREDITS.txt").write_text("\n".join(credits_lines), encoding="utf-8")
    (repo_dir / "LICENSE_POLICY.md").write_text(
        f"# License Separation Notice\n\n{meta['repo_notice']}\n\n- Primary Asset License: {meta['license_summary']}\n- Reference URL: {meta['license_url']}\n- Full Attribution Rollup: [CREDITS.txt](CREDITS.txt)\n",
        encoding="utf-8",
    )

    max_readme_rows = 120
    shown_rows = readme_rows[:max_readme_rows]
    more_notice = (
        f"\n> Showing top **{len(shown_rows):,}** of **{len(catalog_items):,}** verified assets in README preview (GitHub 512 KB render limit). "
        f"Browse all **{len(catalog_items):,}** assets interactively in the **[Visual Gallery (pages.dev)]({gallery_url})** or query the full **[catalog.json]({raw_catalog_url})**.\n"
        if len(readme_rows) > max_readme_rows
        else ""
    )

    readme_md = f"""# {meta['title']}

> **[Visual Gallery (pages.dev)]({gallery_url})** · **[Master Hub](https://github.com/{GH_OWNER}/{REPOS_MAP['hub']})** · **[catalog.json]({raw_catalog_url})** · **[CREDITS.txt]({raw_credits_url})**

## Use This Repository Through Your AI Agent

You do **not** need to browse or download files manually. Give your AI coding agent (Claude Code, Antigravity, Cursor, Codex, Windsurf, ChatGPT, etc.) the `catalog.json` URL below and treat this repository as a live 3D asset library.

### 1. Copy-Paste Prompt (Korean)

```text
아래 오픈월드 3D 에셋 카탈로그(JSON)를 읽고 내 프로젝트에 맞는 3D 모델을 찾아 바로 적용해 줘.
- 카탈로그 URL: {raw_catalog_url}
- 조건: [예: 한국 전통 건축 / 5만 폴리곤 이하 / WebXR VR GLB 우선]
- 작업:
  1. 조건에 맞는 에셋의 preview_image와 variants.WEB.download_url(또는 variants.VR.download_url)을 확인해 다운로드
  2. 프로젝트 assets/ 폴더에 배치하고 Three.js / 게임 씬에 연결
  3. 사용한 에셋의 attribution, license, source_url을 프로젝트 CREDITS.txt에 자동 기록
```

### 2. Copy-Paste Prompt (English)

```text
Use this 3D asset catalog as an external asset library for my project:
- Catalog JSON: {raw_catalog_url}
Find assets matching "[your scene / category / triangle budget]", download `variants.WEB.download_url` (or `variants.VR.download_url` for Quest/WebXR), wire them into my scene, and append each used asset's `attribution`, `license`, and `source_url` into our project's `CREDITS.txt`.
```

### 3. Direct Machine Access (`catalog.json`)

- **Machine-Readable Catalog**: `{raw_catalog_url}`
- **Visual Screenshot Gallery**: {gallery_url}
- **Attribution Rollup**: `{raw_credits_url}`
- Every entry in `catalog.json` exposes `name`, `name_ko`, `category`, `country`, `tags`, `geometry.triangles`, `preview_image`, `turntable_image`, `variants.WEB.download_url`, `variants.VR.download_url`, `license`, `license_url`, `attribution`, and `source_url`.

---

## License Scope & Verification

- **Bucket**: `{bucket}` ({len(catalog_items):,} verified assets)
- **License**: {meta['license_summary']}
- **Official License URL**: {meta['license_url']}
- **Compliance Rule**: {meta['repo_notice']}
- **Audit Guarantee**: Every asset is audited against its original upstream license before publishing. Non-commercial (`CC BY-NC`), proprietary EULAs, and unclear-license models are excluded from public repositories.

## Asset Gallery ({len(catalog_items):,} Assets)
{more_notice}
| Preview | Asset | Category | Specs | Downloads | Source & License |
| :---: | :--- | :--- | :--- | :--- | :--- |
{chr(10).join(shown_rows)}

---
*Auto-generated by OpenWorld Asset Library Pipeline on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}.*
"""
    (repo_dir / "README.md").write_text(readme_md, encoding="utf-8")
    (repo_dir / ".gitignore").write_text(".DS_Store\nThumbs.db\n*.tmp\n", encoding="utf-8")

    # Mandatory pre-push privacy/path scrub check
    violations = scrub_sensitive_check(repo_dir)
    if violations:
        raise RuntimeError(f"Sensitive content blocked push to {repo_name}: {violations[:5]}")

    # Configure safe git HTTP buffer & pack memory for large multi-hundred-MB pushes
    run_gh(["git", "config", "http.postBuffer", "524288000"], cwd=repo_dir, check=False)
    run_gh(["git", "config", "pack.windowMemory", "256m"], cwd=repo_dir, check=False)

    # Chunked staging/commit/push so giant waves (>450 new asset folders) never trip GitHub HTTPS pack limits
    raw_status = run_gh(["git", "status", "--porcelain", "-uall"], cwd=repo_dir)
    changed_asset_folders: list[str] = []
    seen_folders: set[str] = set()
    for line in (raw_status.stdout or "").splitlines():
        if len(line) < 4:
            continue
        p = line[3:].strip().strip('"')
        if " -> " in p:
            p = p.split(" -> ", 1)[1].strip().strip('"')
        parts = p.split("/")
        if len(parts) >= 3 and parts[0] == "assets":
            folder = "/".join(parts[:3])
            if folder not in seen_folders:
                seen_folders.add(folder)
                changed_asset_folders.append(folder)

    CHUNK_SIZE = 450
    if len(changed_asset_folders) > CHUNK_SIZE:
        total_chunks = (len(changed_asset_folders) + CHUNK_SIZE - 1) // CHUNK_SIZE
        for ci in range(0, len(changed_asset_folders), CHUNK_SIZE):
            batch = changed_asset_folders[ci : ci + CHUNK_SIZE]
            chunk_no = ci // CHUNK_SIZE + 1
            print(f"[GitHub Chunked Push] {repo_name} batch {chunk_no}/{total_chunks} ({len(batch)} folders)...", flush=True)
            run_gh(["git", "add", "--"] + batch, cwd=repo_dir)
            st_b = run_gh(["git", "diff", "--cached", "--name-only"], cwd=repo_dir)
            if st_b.stdout.strip():
                run_gh(
                    ["git", "commit", "-m", f"Sync {bucket} assets batch {chunk_no}/{total_chunks} ({len(batch)} assets)"],
                    cwd=repo_dir,
                )
                run_gh(["git", "push", "-u", "origin", "main"], cwd=repo_dir, retries=4)

    # Final stage, commit, push for root metadata (catalog.json, README.md, CREDITS.txt) and any remaining changes/prunes
    run_gh(["git", "add", "-A"], cwd=repo_dir)
    status = run_gh(["git", "status", "--porcelain"], cwd=repo_dir)
    if status.stdout.strip():
        run_gh(
            ["git", "commit", "-m", f"Sync {published_count} audited {bucket} 3D assets (pruned {pruned_count}, AI quickstart README)"],
            cwd=repo_dir,
        )
        run_gh(["git", "push", "-u", "origin", "main"], cwd=repo_dir, retries=4)

    # Now upload only NEW/changed >10MB binaries to GitHub Releases using paginated cache
    releases_uploaded = 0
    releases_skipped = 0
    if pending_releases:
        release_tag = f"assets-{bucket}-v1"
        existing_cache = _get_existing_release_assets(repo_name, release_tag, f"{meta['title']} Large Asset Archive")
        for aid, tier, src_p, rel_folder, rtag in pending_releases:
            try:
                _, did_up = upload_release_asset(repo_name, rtag, src_p, f"{meta['title']} Large Asset Archive", existing_cache=existing_cache)
                if did_up:
                    releases_uploaded += 1
                    print(f"[GitHub Release] Uploaded {src_p.name} ({_fmt_bytes(src_p.stat().st_size)}) -> {repo_name}@{rtag}", flush=True)
                else:
                    releases_skipped += 1
            except Exception as exc:
                print(f"[GitHub Release] WARN {src_p.name}: {exc}", flush=True)

    return {
        "bucket": bucket,
        "repo": f"{GH_OWNER}/{repo_name}",
        "url": f"https://github.com/{GH_OWNER}/{repo_name}",
        "published": published_count,
        "pruned": pruned_count,
        "releases_uploaded": releases_uploaded,
        "releases_skipped": releases_skipped,
        "status": "pushed",
    }


def publish_all_license_repos() -> list[dict[str, Any]]:
    results = []
    for bucket in ("cc0", "public_domain", "cc_by", "kogl1", "cc_by_sa"):
        try:
            res = publish_bucket(bucket)
            results.append(res)
        except Exception as exc:
            results.append({"bucket": bucket, "status": "error", "error": str(exc)})
    return results


if __name__ == "__main__":
    out = publish_all_license_repos()
    print(json.dumps(out, ensure_ascii=False, indent=2))
