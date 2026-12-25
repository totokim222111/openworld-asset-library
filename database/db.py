"""SQLite + FTS5 metadata database for OpenWorld Asset Library."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from owal_config import DB_PATH

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_local TEXT DEFAULT '',
    region TEXT NOT NULL,
    country TEXT NOT NULL,
    category TEXT NOT NULL,
    official_url TEXT NOT NULL,
    download_or_api_url TEXT DEFAULT '',
    formats TEXT DEFAULT '[]',
    license_claimed TEXT DEFAULT 'Unknown',
    license_grade TEXT DEFAULT 'RED',
    license_bucket TEXT DEFAULT 'unknown',
    commercial_verified INTEGER DEFAULT 0,
    download_verified INTEGER DEFAULT 0,
    http_status INTEGER DEFAULT 0,
    requires_login INTEGER DEFAULT 0,
    requires_api_key INTEGER DEFAULT 0,
    has_api INTEGER DEFAULT 0,
    auto_collect_allowed INTEGER DEFAULT 0,
    rate_limit_notes TEXT DEFAULT '',
    sample_download_url TEXT DEFAULT '',
    sample_file_size INTEGER DEFAULT 0,
    estimated_asset_count INTEGER DEFAULT 0,
    notes TEXT DEFAULT '',
    verified_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS assets (
    asset_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_ko TEXT DEFAULT '',
    description TEXT DEFAULT '',
    description_ko TEXT DEFAULT '',
    category TEXT NOT NULL,
    subcategory TEXT DEFAULT '',
    asset_tier TEXT DEFAULT 'A',
    country TEXT DEFAULT 'INTL',
    region TEXT DEFAULT 'Global',
    location TEXT DEFAULT '',
    provider TEXT NOT NULL,
    source_id TEXT DEFAULT '',
    author TEXT DEFAULT '',
    source_url TEXT NOT NULL,
    download_url TEXT DEFAULT '',
    license TEXT NOT NULL,
    license_bucket TEXT NOT NULL,
    license_grade TEXT NOT NULL,
    license_url TEXT DEFAULT '',
    copyright_notice TEXT DEFAULT '',
    attribution TEXT DEFAULT '',
    free_download TEXT DEFAULT 'unknown',
    commercial_use TEXT DEFAULT 'unknown',
    modification TEXT DEFAULT 'unknown',
    youtube_monetization TEXT DEFAULT 'unknown',
    commercial_game TEXT DEFAULT 'unknown',
    web_distribution TEXT DEFAULT 'unknown',
    redistribution TEXT DEFAULT 'unknown',
    derived_redistribution TEXT DEFAULT 'unknown',
    ai_training TEXT DEFAULT 'unknown',
    attribution_required TEXT DEFAULT 'unknown',
    share_alike_required TEXT DEFAULT 'unknown',
    format TEXT DEFAULT 'GLB',
    file_size INTEGER DEFAULT 0,
    vertices INTEGER DEFAULT 0,
    triangles INTEGER DEFAULT 0,
    materials INTEGER DEFAULT 0,
    texture_resolution INTEGER DEFAULT 0,
    has_texture INTEGER DEFAULT 0,
    has_pbr INTEGER DEFAULT 0,
    has_animation INTEGER DEFAULT 0,
    bounding_box TEXT DEFAULT '{}',
    real_world_scale INTEGER DEFAULT 0,
    quality_score REAL DEFAULT 0.0,
    game_ready_score REAL DEFAULT 0.0,
    optimization_status TEXT DEFAULT 'indexed',
    optimization_notes TEXT DEFAULT '',
    local_path TEXT DEFAULT '',
    nas_path TEXT DEFAULT '',
    thumbnail_path TEXT DEFAULT '',
    turntable_path TEXT DEFAULT '',
    download_status TEXT DEFAULT 'indexed',
    render_verified INTEGER DEFAULT 0,
    verified_at TEXT DEFAULT '',
    downloaded_at TEXT DEFAULT '',
    checksum TEXT DEFAULT '',
    tags TEXT DEFAULT '[]',
    github_repo TEXT DEFAULT '',
    github_path TEXT DEFAULT '',
    github_url TEXT DEFAULT '',
    github_release_url TEXT DEFAULT '',
    github_status TEXT DEFAULT 'pending',
    github_published_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS asset_variants (
    variant_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    tier TEXT NOT NULL, -- SOURCE | MASTER | DESKTOP | WEB | VR | COLLISION | LOD0 | LOD1 | LOD2 | LOD3
    format TEXT NOT NULL,
    local_path TEXT DEFAULT '',
    nas_path TEXT DEFAULT '',
    file_size INTEGER DEFAULT 0,
    vertices INTEGER DEFAULT 0,
    triangles INTEGER DEFAULT 0,
    draw_calls INTEGER DEFAULT 0,
    texture_max_res INTEGER DEFAULT 0,
    compression TEXT DEFAULT 'none',
    checksum TEXT DEFAULT '',
    github_url TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    UNIQUE(asset_id, tier)
);

CREATE TABLE IF NOT EXISTS city_tiles (
    tile_id TEXT PRIMARY KEY,
    asset_id TEXT REFERENCES assets(asset_id) ON DELETE SET NULL,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    provider TEXT NOT NULL,
    lod TEXT DEFAULT 'LOD2',
    format TEXT DEFAULT 'CityGML',
    bbox_west REAL DEFAULT 0,
    bbox_south REAL DEFAULT 0,
    bbox_east REAL DEFAULT 0,
    bbox_north REAL DEFAULT 0,
    tile_url TEXT DEFAULT '',
    nas_path TEXT DEFAULT '',
    file_size INTEGER DEFAULT 0,
    license TEXT DEFAULT '',
    verified_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS download_queue (
    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id TEXT NOT NULL,
    job_type TEXT NOT NULL, -- download | optimize | github_publish
    status TEXT NOT NULL DEFAULT 'queued', -- queued | running | done | failed | retrying
    progress REAL DEFAULT 0.0,
    retries INTEGER DEFAULT 0,
    message TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    updated_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS favorites (
    asset_id TEXT PRIMARY KEY REFERENCES assets(asset_id) ON DELETE CASCADE,
    created_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS collections (
    collection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    created_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS collection_items (
    collection_id INTEGER NOT NULL REFERENCES collections(collection_id) ON DELETE CASCADE,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    added_at TEXT DEFAULT '',
    PRIMARY KEY (collection_id, asset_id)
);

CREATE INDEX IF NOT EXISTS idx_assets_category ON assets(category);
CREATE INDEX IF NOT EXISTS idx_assets_country ON assets(country);
CREATE INDEX IF NOT EXISTS idx_assets_license_grade ON assets(license_grade);
CREATE INDEX IF NOT EXISTS idx_assets_license_bucket ON assets(license_bucket);
CREATE INDEX IF NOT EXISTS idx_assets_commercial ON assets(commercial_use);
CREATE INDEX IF NOT EXISTS idx_assets_download_status ON assets(download_status);
CREATE INDEX IF NOT EXISTS idx_assets_provider ON assets(provider);
CREATE INDEX IF NOT EXISTS idx_assets_checksum ON assets(checksum);
CREATE INDEX IF NOT EXISTS idx_sources_region ON sources(region);
CREATE INDEX IF NOT EXISTS idx_sources_country ON sources(country);

CREATE VIRTUAL TABLE IF NOT EXISTS assets_fts USING fts5(
    asset_id UNINDEXED,
    name,
    name_ko,
    description,
    description_ko,
    category,
    subcategory,
    country,
    location,
    provider,
    license,
    tags
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def init_db(db_path: Path | None = None) -> Path:
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(path), timeout=90.0) as conn:
        conn.execute("PRAGMA busy_timeout = 90000;")
        conn.executescript(SCHEMA_SQL)
        # Seed default collections
        for col_name, col_desc in [
            ("Demo 1: 일본 도심 야간 거리", "일본 도심 야간 거리 데모 월드용 실측/CC0 에셋"),
            ("Demo 2: 유럽 중세 성채와 숲", "유럽 중세 성채와 숲 데모 월드용 실측/자연 에셋"),
            ("Demo 3: 폐산업시설 백룸", "폐산업시설 백룸 데모 월드용 산업/구조/PBR 에셋"),
            ("Demo 4: 대한민국 전통 건축 공간", "대한민국 전통 궁궐 건축 데모 월드용 공공누리 제1유형 에셋"),
        ]:
            conn.execute(
                "INSERT OR IGNORE INTO collections(name, description, created_at) VALUES (?, ?, ?)",
                (col_name, col_desc, now_iso()),
            )
        conn.commit()
    return path


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path or DB_PATH)
    conn = sqlite3.connect(str(path), timeout=90.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 90000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_source(conn: sqlite3.Connection, src: dict[str, Any]) -> None:
    data = dict(src)
    if isinstance(data.get("formats"), (list, tuple)):
        data["formats"] = json.dumps(data["formats"], ensure_ascii=False)
    cols = [
        "source_id", "name", "name_local", "region", "country", "category",
        "official_url", "download_or_api_url", "formats", "license_claimed",
        "license_grade", "license_bucket", "commercial_verified", "download_verified",
        "http_status", "requires_login", "requires_api_key", "has_api",
        "auto_collect_allowed", "rate_limit_notes", "sample_download_url",
        "sample_file_size", "estimated_asset_count", "notes", "verified_at",
    ]
    present = [c for c in cols if c in data]
    placeholders = ", ".join(["?"] * len(present))
    updates = ", ".join([f"{c}=excluded.{c}" for c in present if c != "source_id"])
    sql = f"INSERT INTO sources ({', '.join(present)}) VALUES ({placeholders}) ON CONFLICT(source_id) DO UPDATE SET {updates}"
    conn.execute(sql, [data[c] for c in present])


def upsert_asset(conn: sqlite3.Connection, asset: dict[str, Any]) -> None:
    data = dict(asset)
    for jfield in ("tags", "bounding_box"):
        if jfield in data and not isinstance(data[jfield], str):
            data[jfield] = json.dumps(data[jfield], ensure_ascii=False)
    cols = [
        "asset_id", "name", "name_ko", "description", "description_ko",
        "category", "subcategory", "asset_tier", "country", "region", "location",
        "provider", "source_id", "author", "source_url", "download_url",
        "license", "license_bucket", "license_grade", "license_url",
        "copyright_notice", "attribution",
        "free_download", "commercial_use", "modification", "youtube_monetization",
        "commercial_game", "web_distribution", "redistribution", "derived_redistribution",
        "ai_training", "attribution_required", "share_alike_required",
        "format", "file_size", "vertices", "triangles", "materials",
        "texture_resolution", "has_texture", "has_pbr", "has_animation",
        "bounding_box", "real_world_scale", "quality_score", "game_ready_score",
        "optimization_status", "optimization_notes",
        "local_path", "nas_path", "thumbnail_path", "turntable_path",
        "download_status", "render_verified", "verified_at", "downloaded_at",
        "checksum", "tags",
        "github_repo", "github_path", "github_url", "github_release_url",
        "github_status", "github_published_at",
    ]
    present = [c for c in cols if c in data]
    placeholders = ", ".join(["?"] * len(present))
    updates = ", ".join([f"{c}=excluded.{c}" for c in present if c != "asset_id"])
    sql = f"INSERT INTO assets ({', '.join(present)}) VALUES ({placeholders}) ON CONFLICT(asset_id) DO UPDATE SET {updates}"
    conn.execute(sql, [data[c] for c in present])

    # Sync FTS5 row
    row = conn.execute(
        "SELECT asset_id, name, name_ko, description, description_ko, category, subcategory, country, location, provider, license, tags FROM assets WHERE asset_id = ?",
        (data["asset_id"],),
    ).fetchone()
    if row:
        conn.execute("DELETE FROM assets_fts WHERE asset_id = ?", (data["asset_id"],))
        tags_text = row["tags"]
        try:
            parsed = json.loads(tags_text)
            if isinstance(parsed, list):
                tags_text = " ".join(str(x) for x in parsed)
        except Exception:
            pass
        conn.execute(
            "INSERT INTO assets_fts (asset_id, name, name_ko, description, description_ko, category, subcategory, country, location, provider, license, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["asset_id"], row["name"], row["name_ko"], row["description"],
                row["description_ko"], row["category"], row["subcategory"],
                row["country"], row["location"], row["provider"], row["license"], tags_text,
            ),
        )


def upsert_variant(conn: sqlite3.Connection, variant: dict[str, Any]) -> None:
    cols = [
        "asset_id", "tier", "format", "local_path", "nas_path", "file_size",
        "vertices", "triangles", "draw_calls", "texture_max_res", "compression",
        "checksum", "github_url", "created_at",
    ]
    data = dict(variant)
    data.setdefault("created_at", now_iso())
    present = [c for c in cols if c in data]
    placeholders = ", ".join(["?"] * len(present))
    updates = ", ".join([f"{c}=excluded.{c}" for c in present if c not in ("asset_id", "tier")])
    sql = f"INSERT INTO asset_variants ({', '.join(present)}) VALUES ({placeholders}) ON CONFLICT(asset_id, tier) DO UPDATE SET {updates}"
    conn.execute(sql, [data[c] for c in present])


def rebuild_fts(conn: sqlite3.Connection) -> int:
    conn.execute("DELETE FROM assets_fts")
    rows = conn.execute(
        "SELECT asset_id, name, name_ko, description, description_ko, category, subcategory, country, location, provider, license, tags FROM assets"
    ).fetchall()
    for row in rows:
        tags_text = row["tags"]
        try:
            parsed = json.loads(tags_text)
            if isinstance(parsed, list):
                tags_text = " ".join(str(x) for x in parsed)
        except Exception:
            pass
        conn.execute(
            "INSERT INTO assets_fts (asset_id, name, name_ko, description, description_ko, category, subcategory, country, location, provider, license, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["asset_id"], row["name"], row["name_ko"], row["description"],
                row["description_ko"], row["category"], row["subcategory"],
                row["country"], row["location"], row["provider"], row["license"], tags_text,
            ),
        )
    return len(rows)


if __name__ == "__main__":
    p = init_db()
    print(f"Initialized database at {p}")
