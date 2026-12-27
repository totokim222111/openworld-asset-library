"""Poly Haven Official CC0 360° HDRI Environment Collector (All 1,087 CC0 HDRIs).

Downloads official 1K Radiance .hdr files (~1.3 MB each) from Poly Haven CDN (CC0 1.0),
archives the lossless .hdr file to NAS (`raw/cc0/polyhaven_hdri/`), and generates a clean
ACES-tonemapped 360° equirectangular preview orb GLB so every HDRI renders cleanly in
Blender Cycles, Three.js 3D Viewer, and WebXR skyboxes.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image
import trimesh

from collectors.common import SESSION, download_file, finalize_downloaded_asset, register_indexed_asset, slugify
from database.db import get_conn, init_db

PROVIDER = "Poly Haven"
SOURCE_ID = "poly_haven"


def _tonemap_hdr_to_jpg(hdr_path: Path, jpg_out: Path) -> bool:
    """Read Radiance .hdr float32 image and apply clean ACES filmic tonemapping to 1024x512 sRGB JPG."""
    bgr = cv2.imread(str(hdr_path), cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        return False
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    rgb = np.maximum(rgb, 0.0)
    # Auto-expose based on median luminance so dark night HDRIs and bright sun HDRIs both look crisp
    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    med = float(np.percentile(lum, 65))
    exposure = 0.36 / max(med, 0.015)
    exposure = min(max(exposure, 0.08), 8.0)
    x = rgb * exposure
    # ACES Narkowicz filmic curve
    mapped = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    mapped = np.clip(mapped, 0.0, 1.0)
    srgb = np.power(mapped, 1.0 / 2.2)
    u8 = (np.clip(srgb * 255.0, 0, 255)).astype(np.uint8)
    im = Image.fromarray(u8, mode="RGB").resize((1024, 512), Image.Resampling.LANCZOS)
    im.save(jpg_out, format="JPEG", quality=88, optimize=True)
    return True


def _create_hdri_orb_glb(equirect_jpg: Path, glb_out: Path) -> None:
    """Create a smooth UV-mapped 360-degree environment preview orb GLB for studio & WebGL rendering."""
    sphere = trimesh.creation.uv_sphere(radius=0.85, count=[36, 64])
    # Compute clean spherical equirectangular UVs from unit normals
    v = sphere.vertices
    n = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)
    u = 0.5 + np.arctan2(n[:, 0], n[:, 2]) / (2.0 * np.pi)
    vt = 0.5 + np.arcsin(np.clip(n[:, 1], -1.0, 1.0)) / np.pi
    uv = np.column_stack([u, vt]).astype(np.float32)
    im = Image.open(equirect_jpg).convert("RGB")
    mat = trimesh.visual.material.PBRMaterial(
        baseColorTexture=im,
        metallicFactor=0.05,
        roughnessFactor=0.22,
    )
    sphere.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    sphere.apply_translation([0.0, 0.85, 0.0])
    sphere.export(str(glb_out))


def collect_polyhaven_hdris(target_new: int = 1100) -> dict[str, Any]:
    init_db()
    r = SESSION.get("https://api.polyhaven.com/assets?t=hdris", timeout=30)
    r.raise_for_status()
    catalog: dict[str, Any] = r.json()
    print(f"[PolyHaven HDRI] Official CC0 catalog size: {len(catalog)}", flush=True)

    # Sort by download_count descending so the most popular skies/studios/cities come first
    items = sorted(catalog.items(), key=lambda kv: int(kv[1].get("download_count") or 0), reverse=True)

    indexed = 0
    downloaded = 0
    for slug, info in items:
        if downloaded >= target_new:
            break
        aid = f"ph_hdri_{slugify(slug, 40)}"
        name = info.get("name") or slug.replace("_", " ").title()
        cats = [str(c).lower() for c in (info.get("categories") or [])]
        tags = [str(t).lower() for t in (info.get("tags") or [])]
        authors = ", ".join((info.get("authors") or {}).keys()) or "Poly Haven"

        with get_conn() as conn:
            cur = conn.execute("SELECT download_status FROM assets WHERE asset_id = ?", (aid,)).fetchone()
            if cur and cur["download_status"] in ("verified", "excluded_render_quality", "excluded_duplicate"):
                continue

        # Direct canonical Poly Haven CDN 1K HDR URL (fast, zero extra API round-trip!)
        hdr_url = f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/{slug}_1k.hdr"
        rec = register_indexed_asset(
            asset_id=aid,
            name=f"{name} 360° HDRI Environment",
            name_ko=f"{name} 360° HDRI 환경광 (CC0)",
            description=f"Official Poly Haven CC0 360-degree HDRI environment map ({', '.join(cats[:4])}). Includes lossless 1K .hdr on NAS + ACES sky-orb GLB for Three.js/WebXR.",
            description_ko=f"Poly Haven 공식 CC0 360도 HDRI 환경광 ({name}, {', '.join(cats[:4])}). 무손실 .hdr 및 Three.js용 360° 프리뷰 GLB 포함.",
            category="hdri",
            subcategory=cats[0] if cats else "environment",
            asset_tier="B",
            country="INTL",
            region="Global",
            provider=PROVIDER,
            source_id=SOURCE_ID,
            author=authors,
            source_url=f"https://polyhaven.com/a/{slug}",
            download_url=hdr_url,
            raw_license="CC0 1.0",
            license_url="https://polyhaven.com/license",
            fmt="HDR/GLB",
            texture_resolution=1024,
            has_texture=True,
            has_pbr=True,
            real_world_scale=False,
            quality_score=92.0,
            game_ready_score=95.0,
            tags=list(set(cats + tags + ["polyhaven", "cc0", "hdri", "skybox", "environment", "lighting", "환경광", "스카이박스"])),
        )
        indexed += 1

        try:
            with tempfile.TemporaryDirectory(prefix=f"{aid}_") as td:
                td_p = Path(td)
                hdr_p = download_file(hdr_url, td_p / f"{slug}_1k.hdr")
                jpg_p = td_p / f"{slug}_equirect.jpg"
                if not _tonemap_hdr_to_jpg(hdr_p, jpg_p):
                    continue
                glb_p = td_p / f"{aid}.glb"
                _create_hdri_orb_glb(jpg_p, glb_p)
                res = finalize_downloaded_asset(rec, glb_p, "polyhaven_hdri", archive_source_path=hdr_p)
                if res.get("status") == "verified":
                    downloaded += 1
                    if downloaded % 25 == 0 or downloaded <= 5:
                        print(f"[PolyHaven HDRI CC0] OK ({downloaded}/{target_new}) {aid}: web={res.get('web_bytes')}B", flush=True)
        except RuntimeError as e:
            if "NAS_QUOTA_GUARD" in str(e):
                print(f"[PolyHaven HDRI] HALTED BY NAS GUARD: {e}", flush=True)
                return {"indexed": indexed, "new_downloaded": downloaded, "halted_nas_guard": True}
            print(f"[PolyHaven HDRI] SKIP {aid}: {str(e)[:90]}", flush=True)
        except Exception as exc:
            print(f"[PolyHaven HDRI] SKIP {aid}: {str(exc)[:90]}", flush=True)

    return {"indexed": indexed, "new_downloaded": downloaded}


if __name__ == "__main__":
    print(collect_polyhaven_hdris(1100))
