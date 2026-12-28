"""Headless Blender 4.4 (bpy) Cycles RTX OPTIX/CPU Studio Batch Renderer.

Zero-browser, zero-desktop-input studio PBR renderer producing matching
800x600 hero `preview.png` and 1280x240 4-angle `turntable.png` sheets
with automatic NAS preview archival and non-blank pixel verification.
"""
from __future__ import annotations

import contextlib
import io
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

from owal_config import LOCAL_ROOT, NAS_ROOT, nas_available


def _check_non_blank(img: Image.Image) -> tuple[bool, float]:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    # Sample top-left corner as backdrop reference (matches #14171c studio bg)
    bg = arr[:12, :12, :].mean(axis=(0, 1))
    diff = np.abs(arr - bg).sum(axis=2)
    non_bg_pct = float((diff > 28.0).mean() * 100.0)
    return non_bg_pct > 0.6, round(non_bg_pct, 2)


def _gpu_free_vram_mib() -> int:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        ).strip()
        return int(out.splitlines()[0].strip())
    except Exception:
        return 0


def _configure_cycles_device(scene: Any) -> str:
    scene.render.engine = "CYCLES"
    forced = (os.environ.get("OWAL_CYCLES_DEVICE") or "AUTO").upper()
    if forced != "CPU":
        free_mib = _gpu_free_vram_mib() if forced == "AUTO" else 8192
        if free_mib >= 3200:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for backend in ("OPTIX", "CUDA"):
                try:
                    prefs.compute_device_type = backend
                    prefs.get_devices()
                    gpu_devs = [d for d in prefs.devices if d.type == backend]
                    if gpu_devs:
                        for d in prefs.devices:
                            d.use = (d.type == backend)
                        scene.cycles.device = "GPU"
                        return backend
                except Exception:
                    continue
    scene.cycles.device = "CPU"
    cpu_threads = int(os.environ.get("OWAL_CPU_THREADS") or 0)
    if cpu_threads > 0:
        scene.render.threads_mode = "FIXED"
        scene.render.threads = cpu_threads
    return "CPU"


def _decompress_meshopt_glb(src_glb: Path, dst_glb: Path) -> Path:
    """Decompress Meshopt/Draco GLB into plain glTF-Binary using local gltf-transform CLI."""
    cli = LOCAL_ROOT / "node_modules" / ".bin" / "gltf-transform.cmd"
    cmd = [str(cli) if cli.exists() else "npx", "copy", str(src_glb), str(dst_glb)]
    if not cli.exists():
        cmd = ["npx", "gltf-transform", "copy", str(src_glb), str(dst_glb)]
    subprocess.run(cmd, cwd=str(LOCAL_ROOT), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return dst_glb


def _setup_studio_world(scene: Any) -> None:
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    # Dark slate studio backdrop (~#14171c after AgX view transform)
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[0].default_value = (0.0085, 0.0105, 0.0155, 1.0)
    bg_cam.inputs[1].default_value = 1.0
    # Neutral studio environment fill for reflections & PBR metals
    bg_env = nt.nodes.new("ShaderNodeBackground")
    bg_env.inputs[0].default_value = (0.36, 0.40, 0.46, 1.0)
    bg_env.inputs[1].default_value = 0.85
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_env.outputs[0], mix.inputs[1])
    nt.links.new(bg_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out_n.inputs["Surface"])


def _silence_render(fn, *args, **kwargs):
    """Run noisy bpy ops while suppressing huge stdout/stderr spam."""
    buf_out, buf_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        return fn(*args, **kwargs)


def render_single_asset_bpy(
    glb_path: Path,
    preview_out: Path,
    turntable_out: Path | None = None,
    hero_samples: int = 8,
    turn_samples: int = 4,
) -> dict[str, Any]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    backend = _configure_cycles_device(scene)
    scene.render.use_persistent_data = True
    if backend == "OPTIX":
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPTIX"
    elif backend == "CUDA":
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    else:
        # Pure multi-core CPU Cycles without slow CPU neural OIDN (env-tunable for parallel shards)
        scene.cycles.use_denoising = False
        cpu_h = int(os.environ.get("OWAL_CPU_HERO_SAMPLES") or 16)
        cpu_t = int(os.environ.get("OWAL_CPU_TURN_SAMPLES") or 8)
        hero_samples = max(hero_samples, cpu_h) if os.environ.get("OWAL_CPU_HERO_SAMPLES") is None else cpu_h
        turn_samples = max(turn_samples, cpu_t) if os.environ.get("OWAL_CPU_TURN_SAMPLES") is None else cpu_t
    mb = int(os.environ.get("OWAL_CYCLES_MAX_BOUNCES") or 2)
    scene.cycles.max_bounces = mb
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 1 if mb >= 2 else 0
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.08 if backend == "CPU" else 0.06
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.22

    _setup_studio_world(scene)

    with tempfile.TemporaryDirectory(prefix="owal_bpy_") as td:
        td_p = Path(td)
        import_path = glb_path
        try:
            _silence_render(bpy.ops.import_scene.gltf, filepath=str(import_path))
        except Exception as exc:
            if "EXT_meshopt_compression" in str(exc) or "meshopt" in str(exc).lower():
                import_path = _decompress_meshopt_glb(glb_path, td_p / "decompressed.glb")
                _silence_render(bpy.ops.import_scene.gltf, filepath=str(import_path))
            else:
                raise

        bpy.context.view_layer.update()
        mesh_objs = [o for o in scene.objects if o.type == "MESH"]
        if not mesh_objs:
            raise RuntimeError("No mesh objects imported from GLB")

        mins = Vector((1e18, 1e18, 1e18))
        maxs = Vector((-1e18, -1e18, -1e18))
        tris = 0
        for o in mesh_objs:
            if o.data:
                tris += sum(max(len(p.vertices) - 2, 1) for p in o.data.polygons)
            for v in o.bound_box:
                w = o.matrix_world @ Vector(v)
                if not (math.isfinite(w.x) and math.isfinite(w.y) and math.isfinite(w.z)):
                    continue
                mins.x = min(mins.x, w.x); mins.y = min(mins.y, w.y); mins.z = min(mins.z, w.z)
                maxs.x = max(maxs.x, w.x); maxs.y = max(maxs.y, w.y); maxs.z = max(maxs.z, w.z)

        size = maxs - mins
        radius = max(size.length * 0.5, 0.02)
        center = (mins + maxs) * 0.5

        # Seamless shadow-catcher studio floor directly beneath model
        bpy.ops.mesh.primitive_plane_add(size=radius * 28.0, location=(center.x, center.y, mins.z - radius * 0.002))
        floor = bpy.context.active_object
        floor.is_shadow_catcher = True

        # 3-point studio lighting scaled quadratically to bounding radius
        def add_area(name: str, loc: Vector, energy: float, color: tuple[float, float, float], sz: float) -> None:
            ld = bpy.data.lights.new(name, type="AREA")
            ld.energy = energy
            ld.color = color
            ld.size = sz
            lo = bpy.data.objects.new(name, ld)
            scene.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()

        r2 = radius * radius
        add_area("Key", center + Vector((radius * 2.2, -radius * 2.2, radius * 2.6)), 95.0 * r2, (1.0, 0.96, 0.90), radius * 1.4)
        add_area("Rim", center + Vector((-radius * 2.4, radius * 2.0, radius * 1.8)), 48.0 * r2, (0.65, 0.80, 1.0), radius * 1.6)
        add_area("Fill", center + Vector((-radius * 1.8, -radius * 2.4, radius * 1.0)), 24.0 * r2, (0.88, 0.92, 1.0), radius * 2.0)

        cam_d = bpy.data.cameras.new("Cam")
        cam_d.lens = 50.0
        cam_d.clip_start = max(radius * 0.002, 0.0005)
        cam_d.clip_end = max(radius * 120.0, 100.0)
        cam = bpy.data.objects.new("Cam", cam_d)
        scene.collection.objects.link(cam)
        scene.camera = cam

        is_flat_wide = size.z < 0.12 * max(size.x, size.y, 1e-4)

        def aim_and_render(az_deg: float, el_deg: float, w: int, h: int, samples: int, dst: Path) -> None:
            dist = radius * (2.2 if is_flat_wide else 2.75)
            eff_el = max(el_deg, 34.0) if is_flat_wide else el_deg
            az = math.radians(az_deg - 90.0)
            el = math.radians(eff_el)
            cam.location = center + Vector((
                dist * math.cos(el) * math.cos(az),
                dist * math.cos(el) * math.sin(az),
                dist * math.sin(el),
            ))
            cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.resolution_x = w
            scene.render.resolution_y = h
            scene.cycles.samples = samples
            dst.parent.mkdir(parents=True, exist_ok=True)
            scene.render.filepath = str(dst)
            _silence_render(bpy.ops.render.render, write_still=True)

        # Hero 800x600 studio render
        aim_and_render(35.0, 22.0, 800, 600, hero_samples, preview_out)
        hero_img = Image.open(preview_out).convert("RGB")
        ok_pixels, non_bg_pct = _check_non_blank(hero_img)
        hero_img.save(str(preview_out), format="PNG", optimize=True)

        # 4-angle turntable sheet (1280x240): reuse hero view for tile 0 + render 3 additional views
        if turntable_out:
            sheet = Image.new("RGB", (1280, 240), (20, 23, 28))
            sheet.paste(hero_img.resize((320, 240), Image.Resampling.LANCZOS), (0, 0))
            for k, (az, el) in enumerate([(125.0, 20.0), (215.0, 20.0), (305.0, 32.0)], start=1):
                tmp_tile = td_p / f"turn_{k}.png"
                aim_and_render(az, el, 320, 240, turn_samples, tmp_tile)
                tile = Image.open(tmp_tile).convert("RGB")
                sheet.paste(tile, (k * 320, 0))
            turntable_out.parent.mkdir(parents=True, exist_ok=True)
            sheet.save(str(turntable_out), format="PNG", optimize=True)

    return {
        "ok": ok_pixels,
        "backend": backend,
        "meshes": len(mesh_objs),
        "tris": tris,
        "non_bg_pct": non_bg_pct,
        "preview_out": str(preview_out),
        "turntable_out": str(turntable_out) if turntable_out else "",
        "errors": [],
    }


def render_batch_bpy(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop-in replacement for render_batch() using headless Blender Cycles OPTIX/GPU."""
    results: list[dict[str, Any]] = []
    use_nas = nas_available()
    for j in jobs:
        aid = j["asset_id"]
        glb_path = Path(j["glb_path"])
        preview_out = Path(j["preview_out"])
        turntable_out = Path(j["turntable_out"]) if j.get("turntable_out") else None
        try:
            res = render_single_asset_bpy(glb_path, preview_out, turntable_out)
            res["asset_id"] = aid
            if use_nas and preview_out.exists():
                nas_prev_dir = NAS_ROOT / "previews" / aid
                nas_prev_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(preview_out, nas_prev_dir / preview_out.name)
                if turntable_out and turntable_out.exists():
                    shutil.copy2(turntable_out, nas_prev_dir / turntable_out.name)
            results.append(res)
        except Exception as exc:
            results.append({
                "asset_id": aid,
                "ok": False,
                "error": str(exc)[:240],
            })
    return results
