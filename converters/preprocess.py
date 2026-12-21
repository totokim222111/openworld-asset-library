"""Python multi-format 3D preprocessor, quarantine validator, PBR/HDRI builder, and NAS archiver."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import trimesh

from owal_config import LOCAL_ROOT, NAS_ROOT, get_policy, nas_available

DANGEROUS_EXTS = {
    ".py", ".pyc", ".exe", ".dll", ".bat", ".cmd", ".ps1", ".vbs", ".sh", ".msi", ".scr", ".com", ".js", ".hta"
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> dict[str, Any]:
    """Quarantine-extract ZIP archive: blocks Zip Slip and skips any executable/script files."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []
    blocked: list[str] = []
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            raw_fname = info.filename
            if not (info.flag_bits & 0x800):
                try:
                    raw_fname = raw_fname.encode("cp437").decode("cp949")
                except Exception:
                    raw_fname = info.filename
            name = raw_fname.replace("\\", "/")
            if name.startswith("/") or ".." in Path(name).parts:
                blocked.append(f"traversal:{name}")
                continue
            ext = Path(name).suffix.lower()
            if ext in DANGEROUS_EXTS:
                blocked.append(f"script:{name}")
                continue
            target = (dest_dir / name).resolve()
            if not str(target).startswith(str(dest_resolved)):
                blocked.append(f"escape:{name}")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted.append(str(target))
    return {"extracted_count": len(extracted), "blocked": blocked, "files": extracted}


def cityjson_to_glb(cityjson_path: Path, out_glb: Path, max_buildings: int = 120) -> Path:
    """Convert CityJSON (e.g. Netherlands 3DBAG / Helsinki / Zurich) into a normalized GLB building tile."""
    with open(cityjson_path, "r", encoding="utf-8") as f:
        cj = json.load(f)
    verts_raw = np.array(cj.get("vertices", []), dtype=np.float64)
    transform = cj.get("transform")
    if transform and len(verts_raw) > 0:
        scale = np.array(transform.get("scale", [1.0, 1.0, 1.0]), dtype=np.float64)
        trans = np.array(transform.get("translate", [0.0, 0.0, 0.0]), dtype=np.float64)
        verts_raw = verts_raw * scale + trans

    if len(verts_raw) == 0:
        raise ValueError("CityJSON has no vertices")

    # Convert geospatial Z-up to Three.js Y-up, center around median
    origin = np.median(verts_raw, axis=0)
    verts_local = verts_raw - origin
    verts_yup = np.column_stack([verts_local[:, 0], verts_local[:, 2], -verts_local[:, 1]])

    faces: list[list[int]] = []

    def add_ring(ring: list[int]):
        if len(ring) < 3:
            return
        v0 = ring[0]
        for i in range(1, len(ring) - 1):
            faces.append([v0, ring[i], ring[i + 1]])

    def walk_boundaries(b):
        if not isinstance(b, list) or not b:
            return
        if isinstance(b[0], int):
            add_ring(b)
        elif isinstance(b[0], list) and b[0] and isinstance(b[0][0], int):
            # Polygon: outer ring is b[0]
            add_ring(b[0])
        else:
            for item in b:
                walk_boundaries(item)

    count = 0
    for obj_id, obj in cj.get("CityObjects", {}).items():
        if count >= max_buildings:
            break
        geoms = obj.get("geometry", [])
        if not geoms:
            continue
        # Prefer highest LOD geometry
        best = max(geoms, key=lambda g: float(str(g.get("lod", "0")).replace(".", "") or 0))
        walk_boundaries(best.get("boundaries", []))
        count += 1

    if not faces:
        raise ValueError("No triangulatable CityJSON faces found")

    mesh = trimesh.Trimesh(vertices=verts_yup, faces=np.array(faces, dtype=np.int64), process=True)
    # Give clean architectural limestone-gray PBR material
    mesh.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            baseColorFactor=[208, 206, 200, 255],
            metallicFactor=0.05,
            roughnessFactor=0.82,
        )
    )
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(out_glb))
    return out_glb


def create_pbr_preview_sphere_glb(
    albedo_path: Path,
    out_glb: Path,
    normal_path: Path | None = None,
    roughness_path: Path | None = None,
) -> Path:
    """Build a UV-mapped PBR material shaderball/sphere GLB so PBR texture sets preview in Three.js."""
    mesh = trimesh.creation.uv_sphere(radius=0.85, count=[48, 48])
    albedo_img = Image.open(albedo_path).convert("RGB")
    albedo_img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)

    normal_img = None
    if normal_path and normal_path.exists():
        normal_img = Image.open(normal_path).convert("RGB")
        normal_img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)

    mr_img = None
    if roughness_path and roughness_path.exists():
        r_gray = Image.open(roughness_path).convert("L")
        r_gray.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        # glTF metallicRoughnessTexture: G=roughness, B=metallic(0)
        z = Image.new("L", r_gray.size, 0)
        mr_img = Image.merge("RGB", (z, r_gray, z))

    mat = trimesh.visual.material.PBRMaterial(
        baseColorTexture=albedo_img,
        normalTexture=normal_img,
        metallicRoughnessTexture=mr_img,
        metallicFactor=0.0,
        roughnessFactor=1.0 if mr_img else 0.75,
    )
    # Compute spherical UVs cleanly
    v = mesh.vertices
    r = np.linalg.norm(v, axis=1) + 1e-8
    u = 0.5 + np.arctan2(v[:, 2], v[:, 0]) / (2 * np.pi)
    vt = 0.5 - np.arcsin(np.clip(v[:, 1] / r, -1.0, 1.0)) / np.pi
    uv = np.column_stack([u * 2.0, vt * 2.0])
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(out_glb))
    return out_glb


def fbx_to_glb(fbx_path: Path, out_glb: Path) -> Path:
    """Convert .fbx to .glb using installed node fbx2gltf binary wrapper."""
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    # Run via node helper invoking fbx2gltf
    js_code = (
        "import convert from 'fbx2gltf';"
        "const [inp, out] = process.argv.slice(1);"
        "convert(inp, out, ['--binary']).then(() => process.exit(0)).catch(e => { console.error(e); process.exit(1); });"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_code, str(fbx_path), str(out_glb)],
        cwd=str(LOCAL_ROOT),
        capture_output=True,
        text=True,
        timeout=240,
    )
    if proc.returncode != 0 or not out_glb.exists():
        raise RuntimeError(f"fbx2gltf failed on {fbx_path.name}: {proc.stderr[-500:]}")
    return out_glb


def ensure_glb_input(source_path: Path, work_dir: Path) -> Path:
    """Convert supported 3D input formats (GLB, GLTF, FBX, OBJ, DAE, PLY, STL, CityJSON, ZIP) to GLB for glTF-Transform."""
    ext = source_path.suffix.lower()
    if ext in (".glb", ".gltf"):
        return source_path

    if ext == ".fbx":
        return fbx_to_glb(source_path, work_dir / f"{source_path.stem}.glb")

    if ext == ".json" and ".city" in source_path.name.lower():
        return cityjson_to_glb(source_path, work_dir / f"{source_path.stem}.glb")

    if ext == ".zip":
        ex_dir = work_dir / "extracted"
        res = safe_extract_zip(source_path, ex_dir)
        files = [Path(p) for p in res["files"]]
        for preferred_ext in (".glb", ".gltf", ".fbx", ".obj", ".dae", ".ply", ".stl"):
            matches = [f for f in files if f.suffix.lower() == preferred_ext]
            if matches:
                best = max(matches, key=lambda p: p.stat().st_size)
                return ensure_glb_input(best, work_dir)
        city_matches = [f for f in files if f.name.lower().endswith(".city.json")]
        if city_matches:
            return cityjson_to_glb(city_matches[0], work_dir / f"{source_path.stem}.glb")
        raise ValueError(f"No supported 3D geometry found inside {source_path.name}")

    if ext in (".obj", ".dae", ".ply", ".stl", ".off"):
        loaded = trimesh.load(str(source_path), force="scene")
        out_glb = work_dir / f"{source_path.stem}.glb"
        out_glb.parent.mkdir(parents=True, exist_ok=True)
        loaded.export(str(out_glb))
        return out_glb

    raise ValueError(f"Unsupported direct mesh format: {ext} (original preserved in SOURCE)")


def optimize_glb_pipeline(
    asset_id: str,
    input_path: Path,
    category: str,
    license_bucket: str,
    provider_slug: str,
    real_world_scale: bool = False,
    archive_source_path: Path | None = None,
) -> dict[str, Any]:
    """
    Full optimization + NAS archival pipeline:
    1. Converts input (OBJ/PLY/STL/ZIP/CityJSON/GLTF/GLB) -> GLB
    2. Runs converters/convert_asset.mjs -> MASTER, DESKTOP, WEB, VR, COLLISION
    3. Archives lossless SOURCE + MASTER + DESKTOP + WEB + VR + COLLISION to NAS (if available)
    4. Keeps lightweight WEB + VR + COLLISION locally in ./OpenWorldAssetLibrary/optimized/
    """
    policy = get_policy(category)
    with tempfile.TemporaryDirectory(prefix=f"owal_{asset_id}_") as tmp:
        tmp_dir = Path(tmp)
        glb_in = ensure_glb_input(input_path, tmp_dir)
        out_dir = tmp_dir / "out"
        cmd = [
            "node",
            str(LOCAL_ROOT / "converters" / "convert_asset.mjs"),
            "--input", str(glb_in),
            "--out-dir", str(out_dir),
            "--asset-id", asset_id,
            "--category", category,
            "--policy-json", json.dumps(policy),
            "--real-world-scale", "true" if real_world_scale else "false",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"convert_asset.mjs failed for {asset_id}: {proc.stderr[-800:]}")
        # Parse last JSON line
        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        if not lines:
            raise RuntimeError(f"No JSON output from convert_asset.mjs: {proc.stdout[-400:]}")
        result = json.loads(lines[-1])

        # Copy outputs to local lean cache (WEB + VR + COLLISION) and full archive to NAS
        use_nas = nas_available()
        nas_bucket_dir = license_bucket if license_bucket in ("cc0", "public_domain", "cc_by", "kogl1", "cc_by_sa") else "restricted"

        src_to_archive = archive_source_path or input_path
        src_sha = sha256_file(src_to_archive)
        nas_source_path = ""
        if use_nas and src_to_archive.exists():
            dst = NAS_ROOT / "raw" / nas_bucket_dir / provider_slug / asset_id / src_to_archive.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists() or dst.stat().st_size != src_to_archive.stat().st_size:
                shutil.copy2(src_to_archive, dst)
            nas_source_path = str(dst)

        final_variants: dict[str, Any] = {
            "SOURCE": {
                "tier": "SOURCE",
                "format": src_to_archive.suffix.lstrip(".").upper() or "GLB",
                "local_path": "",
                "nas_path": nas_source_path,
                "file_size": src_to_archive.stat().st_size,
                "vertices": result["source_metrics"]["vertices"],
                "triangles": result["source_metrics"]["triangles"],
                "draw_calls": result["source_metrics"]["draw_calls"],
                "texture_max_res": result["source_metrics"]["texture_resolution"],
                "compression": "original",
                "checksum": src_sha,
            }
        }

        for tier, vinfo in result["variants"].items():
            tmp_file = Path(vinfo["path"])
            fname = tmp_file.name
            local_dst_str = ""
            nas_dst_str = ""

            if tier in ("WEB", "VR", "COLLISION"):
                sub = "web" if tier == "WEB" else "vr"
                local_dst = LOCAL_ROOT / "optimized" / sub / asset_id / fname
                local_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_file, local_dst)
                local_dst_str = str(local_dst)
            elif tier == "DESKTOP" and vinfo["file_size"] <= 25 * 1024 * 1024:
                # Keep small desktop GLBs locally too for instant high-res dashboard viewing
                local_dst = LOCAL_ROOT / "optimized" / "desktop" / asset_id / fname
                local_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_file, local_dst)
                local_dst_str = str(local_dst)

            if use_nas:
                nas_sub = {
                    "MASTER": Path("master") / nas_bucket_dir / asset_id,
                    "DESKTOP": Path("optimized") / "desktop" / nas_bucket_dir / asset_id,
                    "WEB": Path("optimized") / "web" / nas_bucket_dir / asset_id,
                    "VR": Path("optimized") / "vr" / nas_bucket_dir / asset_id,
                    "COLLISION": Path("optimized") / "vr" / nas_bucket_dir / asset_id,
                }[tier]
                nas_dst = NAS_ROOT / nas_sub / fname
                nas_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_file, nas_dst)
                nas_dst_str = str(nas_dst)

            final_variants[tier] = {
                "tier": tier,
                "format": "GLB",
                "local_path": local_dst_str,
                "nas_path": nas_dst_str,
                "file_size": vinfo["file_size"],
                "vertices": vinfo["vertices"],
                "triangles": vinfo["triangles"],
                "draw_calls": vinfo["draw_calls"],
                "texture_max_res": vinfo["texture_max_res"],
                "compression": vinfo["compression"],
                "checksum": vinfo["checksum"],
            }

        result["source_checksum"] = src_sha
        result["nas_source_path"] = nas_source_path
        result["final_variants"] = final_variants
        return result
