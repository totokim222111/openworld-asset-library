"""Headless NVIDIA RTX Hardware OpenGL 3.3 (ModernGL) Studio PBR Batch Renderer.

Zero-window, zero-browser, ultra-low-VRAM (~40 MiB) Cook-Torrance GGX PBR + ACES Filmic
studio renderer producing crisp 800x600 hero `preview.png` and 1280x240 4-angle
`turntable.png` sheets with 4x MSAA and soft ground contact shadow.
"""
from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import moderngl
import numpy as np
import trimesh
from PIL import Image

from owal_config import LOCAL_ROOT

STUDIO_BG_RGBA = (0.0784, 0.0902, 0.1098, 1.0)  # #14171c matching Blender AgX studio bg

VERT_SHADER = """
#version 330 core
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec4 in_col;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform mat3 u_normal_mat;

out vec3 v_world_pos;
out vec3 v_normal;
out vec2 v_uv;
out vec4 v_col;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_world_pos = wp.xyz;
    v_normal = normalize(u_normal_mat * in_norm);
    v_uv = in_uv;
    v_col = in_col;
    gl_Position = u_mvp * wp;
}
"""

FRAG_SHADER = """
#version 330 core
in vec3 v_world_pos;
in vec3 v_normal;
in vec2 v_uv;
in vec4 v_col;

uniform vec3 u_cam_pos;
uniform vec4 u_base_color;
uniform float u_metallic;
uniform float u_roughness;
uniform vec3 u_emissive;
uniform int u_has_base_tex;
uniform int u_has_mr_tex;
uniform int u_has_emissive_tex;
uniform int u_has_vcolor;
uniform int u_alpha_mode; // 0=OPAQUE, 1=MASK, 2=BLEND
uniform float u_alpha_cutoff;

uniform sampler2D u_base_tex;
uniform sampler2D u_mr_tex;
uniform sampler2D u_emissive_tex;

out vec4 f_color;

const float PI = 3.14159265359;

vec3 srgb_to_linear(vec3 c) {
    return pow(max(c, vec3(0.0)), vec3(2.2));
}

vec3 aces_filmic(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

float distribution_ggx(vec3 N, vec3 H, float rough) {
    float a = rough * rough;
    float a2 = a * a;
    float NdotH = max(dot(N, H), 0.0);
    float NdotH2 = NdotH * NdotH;
    float denom = (NdotH2 * (a2 - 1.0) + 1.0);
    return a2 / max(PI * denom * denom, 1e-5);
}

float geometry_schlick(float NdotV, float rough) {
    float r = rough + 1.0;
    float k = (r * r) / 8.0;
    return NdotV / max(NdotV * (1.0 - k) + k, 1e-5);
}

float geometry_smith(vec3 N, vec3 V, vec3 L, float rough) {
    return geometry_schlick(max(dot(N, V), 0.0), rough) *
           geometry_schlick(max(dot(N, L), 0.0), rough);
}

vec3 fresnel_schlick(float cosTheta, vec3 F0) {
    return F0 + (1.0 - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
}

vec3 eval_dir_light(vec3 L, vec3 radiance, vec3 N, vec3 V, vec3 albedo, float metallic, float rough, vec3 F0) {
    vec3 H = normalize(V + L);
    float NdotL = max(dot(N, L), 0.0);
    if (NdotL <= 0.0) return vec3(0.0);
    float NDF = distribution_ggx(N, H, rough);
    float G = geometry_smith(N, V, L, rough);
    vec3 F = fresnel_schlick(max(dot(H, V), 0.0), F0);
    vec3 spec = (NDF * G * F) / max(4.0 * max(dot(N, V), 0.0) * NdotL, 1e-4);
    vec3 kD = (vec3(1.0) - F) * (1.0 - metallic);
    return (kD * albedo / PI + spec) * radiance * NdotL;
}

vec3 sample_studio_env(vec3 R, float rough) {
    float y = clamp(R.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 sky = mix(vec3(0.14, 0.16, 0.20), vec3(0.55, 0.62, 0.72), smoothstep(0.35, 0.95, y));
    // Soft studio overhead softbox highlight
    float box1 = pow(max(dot(R, normalize(vec3(0.55, 0.72, 0.42))), 0.0), mix(24.0, 3.0, rough));
    float box2 = pow(max(dot(R, normalize(vec3(-0.62, 0.55, -0.55))), 0.0), mix(18.0, 3.0, rough));
    return sky + vec3(1.0, 0.96, 0.90) * box1 * 0.95 + vec3(0.65, 0.80, 1.0) * box2 * 0.55;
}

void main() {
    vec4 base = u_base_color;
    if (u_has_base_tex == 1) {
        vec4 tex = texture(u_base_tex, v_uv);
        base.rgb *= srgb_to_linear(tex.rgb);
        base.a *= tex.a;
    }
    if (u_has_vcolor == 1) {
        base.rgb *= srgb_to_linear(v_col.rgb);
        base.a *= v_col.a;
    }
    if (u_alpha_mode == 1 && base.a < u_alpha_cutoff) {
        discard;
    }

    float metallic = clamp(u_metallic, 0.0, 1.0);
    float rough = clamp(u_roughness, 0.06, 1.0);
    if (u_has_mr_tex == 1) {
        vec4 mr = texture(u_mr_tex, v_uv);
        rough = clamp(rough * mr.g, 0.06, 1.0);
        metallic = clamp(metallic * mr.b, 0.0, 1.0);
    }

    vec3 N = normalize(v_normal);
    if (!gl_FrontFacing) {
        N = -N;
    }
    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 F0 = mix(vec3(0.04), base.rgb, metallic);

    // 3-point Studio Lighting (Key, Rim, Fill)
    vec3 Lo = vec3(0.0);
    Lo += eval_dir_light(normalize(vec3(0.60, 0.72, 0.65)), vec3(2.45, 2.35, 2.20), N, V, base.rgb, metallic, rough, F0);
    Lo += eval_dir_light(normalize(vec3(-0.68, 0.48, -0.60)), vec3(0.95, 1.18, 1.48), N, V, base.rgb, metallic, rough, F0);
    Lo += eval_dir_light(normalize(vec3(-0.55, 0.35, 0.72)), vec3(0.75, 0.80, 0.88), N, V, base.rgb, metallic, rough, F0);

    // Hemisphere + Procedural Studio Environment IBL
    vec3 R = reflect(-V, N);
    vec3 F_env = F0 + (max(vec3(1.0 - rough), F0) - F0) * pow(clamp(1.0 - max(dot(N, V), 0.0), 0.0, 1.0), 5.0);
    vec3 kD_env = (vec3(1.0) - F_env) * (1.0 - metallic);
    float hemi = N.y * 0.5 + 0.5;
    vec3 irr = mix(vec3(0.18, 0.20, 0.24), vec3(0.56, 0.62, 0.70), hemi);
    vec3 env_spec = sample_studio_env(R, rough) * F_env * (1.0 - rough * 0.45);
    vec3 ambient = kD_env * base.rgb * irr * 0.68 + env_spec * 0.65;

    vec3 emissive = u_emissive;
    if (u_has_emissive_tex == 1) {
        emissive *= srgb_to_linear(texture(u_emissive_tex, v_uv).rgb);
    }

    vec3 color = (ambient + Lo + emissive) * 1.05;
    color = aces_filmic(color);
    color = pow(color, vec3(1.0 / 2.2));
    f_color = vec4(color, u_alpha_mode == 2 ? base.a : 1.0);
}
"""

FLOOR_VERT = """
#version 330 core
in vec3 in_pos;
in vec2 in_uv;
uniform mat4 u_mvp;
out vec2 v_uv;
void main() {
    v_uv = in_uv;
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""

FLOOR_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 f_color;
void main() {
    float r = length(v_uv * 2.0 - 1.0);
    float shadow = smoothstep(1.0, 0.08, r) * 0.42;
    f_color = vec4(0.02, 0.024, 0.032, shadow);
}
"""


def _perspective(fovy_rad: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(fovy_rad * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    f = target - eye
    fn = np.linalg.norm(f)
    if fn < 1e-8:
        f = np.array([0.0, 0.0, -1.0], dtype=np.float32)
    else:
        f = f / fn
    s = np.cross(f, up)
    sn = np.linalg.norm(s)
    if sn < 1e-8:
        s = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    else:
        s = s / sn
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -float(np.dot(s, eye))
    m[1, 3] = -float(np.dot(u, eye))
    m[2, 3] = float(np.dot(f, eye))
    return m


def _check_non_blank(img: Image.Image) -> tuple[bool, float]:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    bg = arr[:12, :12, :].mean(axis=(0, 1))
    diff = np.abs(arr - bg).sum(axis=2)
    non_bg_pct = float((diff > 24.0).mean() * 100.0)
    return non_bg_pct > 0.6, round(non_bg_pct, 2)


def _decompress_glb_for_trimesh(src_glb: Path, dst_glb: Path) -> Path:
    """Decode Draco, WebP, or Meshopt GLB into plain uncompressed GLB for trimesh + ModernGL."""
    decoder = LOCAL_ROOT / "converters" / "decode_b3dm_glb.mjs"
    if decoder.exists():
        proc = subprocess.run(
            ["node", str(decoder), str(src_glb), str(dst_glb)],
            cwd=str(LOCAL_ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
        if proc.returncode == 0 and dst_glb.exists() and dst_glb.stat().st_size > 100:
            return dst_glb
    cli = LOCAL_ROOT / "node_modules" / ".bin" / "gltf-transform.cmd"
    cmd = [str(cli) if cli.exists() else "npx", "copy", str(src_glb), str(dst_glb)]
    if not cli.exists():
        cmd = ["npx", "gltf-transform", "copy", str(src_glb), str(dst_glb)]
    subprocess.run(cmd, cwd=str(LOCAL_ROOT), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return dst_glb


def _needs_glb_decode(glb_path: Path) -> bool:
    try:
        with open(glb_path, "rb") as f:
            head = f.read(65536)
        return (
            b"KHR_draco_mesh_compression" in head
            or b"EXT_meshopt_compression" in head
            or b"EXT_texture_webp" in head
            or b"KHR_mesh_quantization" in head
        )
    except Exception:
        return False


def _upload_pil_texture(ctx: moderngl.Context, pil_img: Any, max_dim: int = 1024) -> moderngl.Texture | None:
    if pil_img is None:
        return None
    if not isinstance(pil_img, Image.Image):
        return None
    img = pil_img.convert("RGBA")
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.BILINEAR)
    # trimesh GLTF loader flips UV v -> 1-v for OpenGL bottom-left origin, so flip image vertically
    img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    tex = ctx.texture(img.size, 4, img.tobytes())
    tex.build_mipmaps()
    tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex.repeat_x = True
    tex.repeat_y = True
    return tex


def _to_vec4(val: Any, default: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    if val is None:
        return default
    arr = np.asarray(val, dtype=np.float32).flatten()
    if len(arr) >= 4:
        if arr.max() > 1.5:
            arr = arr / 255.0
        return (float(arr[0]), float(arr[1]), float(arr[2]), float(arr[3]))
    if len(arr) == 3:
        if arr.max() > 1.5:
            arr = arr / 255.0
        return (float(arr[0]), float(arr[1]), float(arr[2]), 1.0)
    return default


def _srgb_scalar_to_linear(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    return tuple(float(max(c, 0.0) ** 2.2) for c in rgb)  # type: ignore[return-value]


class StudioGLRenderer:
    """Persistent headless RTX OpenGL 3.3 studio renderer (reuses context & shaders)."""

    def __init__(self) -> None:
        self.ctx = moderngl.create_standalone_context()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.CULL_FACE)
        self.prog = self.ctx.program(vertex_shader=VERT_SHADER, fragment_shader=FRAG_SHADER)
        self.floor_prog = self.ctx.program(vertex_shader=FLOOR_VERT, fragment_shader=FLOOR_FRAG)

        # Reusable 4x MSAA + resolve FBOs for 800x600 hero and 320x240 turntable tiles
        self.hero_msaa = self.ctx.framebuffer(
            color_attachments=[self.ctx.renderbuffer((800, 600), 4, samples=4)],
            depth_attachment=self.ctx.depth_renderbuffer((800, 600), samples=4),
        )
        self.hero_res = self.ctx.framebuffer(
            color_attachments=[self.ctx.texture((800, 600), 4)],
            depth_attachment=self.ctx.depth_renderbuffer((800, 600)),
        )
        self.turn_msaa = self.ctx.framebuffer(
            color_attachments=[self.ctx.renderbuffer((320, 240), 4, samples=4)],
            depth_attachment=self.ctx.depth_renderbuffer((320, 240), samples=4),
        )
        self.turn_res = self.ctx.framebuffer(
            color_attachments=[self.ctx.texture((320, 240), 4)],
            depth_attachment=self.ctx.depth_renderbuffer((320, 240)),
        )

        # Unit XZ quad for subtle studio contact shadow beneath model
        quad = np.array([
            -1.0, 0.0, -1.0, 0.0, 0.0,
             1.0, 0.0, -1.0, 1.0, 0.0,
             1.0, 0.0,  1.0, 1.0, 1.0,
            -1.0, 0.0, -1.0, 0.0, 0.0,
             1.0, 0.0,  1.0, 1.0, 1.0,
            -1.0, 0.0,  1.0, 0.0, 1.0,
        ], dtype=np.float32)
        self.floor_vbo = self.ctx.buffer(quad.tobytes())
        self.floor_vao = self.ctx.vertex_array(
            self.floor_prog,
            [(self.floor_vbo, "3f 2f", "in_pos", "in_uv")],
        )

        # Dummy 1x1 white texture so unbound samplers are always valid
        self.dummy_tex = self.ctx.texture((1, 1), 4, b"\xff\xff\xff\xff")

    def close(self) -> None:
        try:
            self.hero_msaa.release()
            self.hero_res.release()
            self.turn_msaa.release()
            self.turn_res.release()
            self.floor_vao.release()
            self.floor_vbo.release()
            self.dummy_tex.release()
            self.prog.release()
            self.floor_prog.release()
            self.ctx.release()
        except Exception:
            pass

    def _prepare_drawables(self, glb_path: Path) -> tuple[list[dict[str, Any]], np.ndarray, np.ndarray, int]:
        if _needs_glb_decode(glb_path):
            with tempfile.TemporaryDirectory(prefix="owal_gl_") as td:
                dec = _decompress_glb_for_trimesh(glb_path, Path(td) / "dec.glb")
                scene = trimesh.load(str(dec), force="scene")
        else:
            try:
                scene = trimesh.load(str(glb_path), force="scene")
            except Exception:
                with tempfile.TemporaryDirectory(prefix="owal_gl_") as td:
                    dec = _decompress_glb_for_trimesh(glb_path, Path(td) / "dec.glb")
                    scene = trimesh.load(str(dec), force="scene")

        if isinstance(scene, trimesh.Trimesh):
            sc = trimesh.Scene()
            sc.add_geometry(scene)
            scene = sc

        drawables: list[dict[str, Any]] = []
        tex_cache: dict[int, moderngl.Texture] = {}
        mins = np.array([1e18, 1e18, 1e18], dtype=np.float64)
        maxs = np.array([-1e18, -1e18, -1e18], dtype=np.float64)
        total_tris = 0

        def get_tex(pil_img: Any) -> moderngl.Texture | None:
            if pil_img is None or not isinstance(pil_img, Image.Image):
                return None
            key = id(pil_img)
            if key not in tex_cache:
                t = _upload_pil_texture(self.ctx, pil_img)
                if t is not None:
                    tex_cache[key] = t
            return tex_cache.get(key)

        for node_name in scene.graph.nodes_geometry:
            mat4, geom_name = scene.graph[node_name]
            geom = scene.geometry.get(geom_name)
            if not isinstance(geom, trimesh.Trimesh) or len(geom.faces) == 0 or len(geom.vertices) == 0:
                continue

            verts = np.asarray(geom.vertices, dtype=np.float32)
            faces = np.asarray(geom.faces, dtype=np.int32)
            if not np.isfinite(verts).all():
                verts = np.nan_to_num(verts, nan=0.0, posinf=0.0, neginf=0.0)

            model_m = np.asarray(mat4, dtype=np.float64)
            # Compute tight world bounds from mesh corners (fast!) or vertices
            b_min = verts.min(axis=0)
            b_max = verts.max(axis=0)
            corners = np.array([
                [b_min[0], b_min[1], b_min[2], 1.0],
                [b_max[0], b_min[1], b_min[2], 1.0],
                [b_min[0], b_max[1], b_min[2], 1.0],
                [b_max[0], b_max[1], b_min[2], 1.0],
                [b_min[0], b_min[1], b_max[2], 1.0],
                [b_max[0], b_min[1], b_max[2], 1.0],
                [b_min[0], b_max[1], b_max[2], 1.0],
                [b_max[0], b_max[1], b_max[2], 1.0],
            ], dtype=np.float64)
            wc = (corners @ model_m.T)[:, :3]
            if np.isfinite(wc).all():
                mins = np.minimum(mins, wc.min(axis=0))
                maxs = np.maximum(maxs, wc.max(axis=0))

            n_verts = len(verts)
            try:
                norms = np.asarray(geom.vertex_normals, dtype=np.float32)
                if norms.shape != (n_verts, 3) or not np.isfinite(norms).all():
                    norms = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (n_verts, 1))
            except Exception:
                norms = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (n_verts, 1))

            vis = geom.visual
            uvs = np.zeros((n_verts, 2), dtype=np.float32)
            vcols = np.ones((n_verts, 4), dtype=np.float32)
            has_vcolor = 0

            base_color = (0.78, 0.78, 0.80, 1.0)
            metallic = 0.0
            roughness = 0.65
            emissive = (0.0, 0.0, 0.0)
            alpha_mode = 0
            alpha_cutoff = 0.5
            base_tex = None
            mr_tex = None
            em_tex = None

            if hasattr(vis, "uv") and vis.uv is not None and len(vis.uv) == n_verts:
                uvs = np.asarray(vis.uv, dtype=np.float32)
                if not np.isfinite(uvs).all():
                    uvs = np.nan_to_num(uvs, nan=0.0)

            mat = getattr(vis, "material", None)
            if mat is not None:
                # PBRMaterial or SimpleMaterial
                bcf = getattr(mat, "baseColorFactor", None)
                if bcf is not None:
                    c4 = _to_vec4(bcf, (0.85, 0.85, 0.85, 1.0))
                    # trimesh stores baseColorFactor in [0..255] or [0..1] linear-ish; convert gracefully
                    base_color = (c4[0], c4[1], c4[2], c4[3])
                elif getattr(mat, "diffuse", None) is not None:
                    c4 = _to_vec4(mat.diffuse, (0.82, 0.82, 0.82, 1.0))
                    lin = _srgb_scalar_to_linear(c4[:3])
                    base_color = (lin[0], lin[1], lin[2], c4[3])

                if getattr(mat, "metallicFactor", None) is not None:
                    metallic = float(mat.metallicFactor)
                if getattr(mat, "roughnessFactor", None) is not None:
                    roughness = float(mat.roughnessFactor)
                elif getattr(mat, "glossiness", None) is not None:
                    roughness = max(0.15, 1.0 - float(mat.glossiness) / 100.0)

                ef = getattr(mat, "emissiveFactor", None)
                if ef is not None:
                    e4 = _to_vec4(ef, (0.0, 0.0, 0.0, 1.0))
                    emissive = (e4[0], e4[1], e4[2])

                am = str(getattr(mat, "alphaMode", "OPAQUE") or "OPAQUE").upper()
                if am == "MASK":
                    alpha_mode = 1
                    alpha_cutoff = float(getattr(mat, "alphaCutoff", 0.5) or 0.5)
                elif am == "BLEND":
                    alpha_mode = 2

                bct = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
                base_tex = get_tex(bct)
                mr_tex = get_tex(getattr(mat, "metallicRoughnessTexture", None))
                em_tex = get_tex(getattr(mat, "emissiveTexture", None))
                if base_tex is not None and bcf is None and getattr(mat, "diffuse", None) is None:
                    base_color = (1.0, 1.0, 1.0, 1.0)

            elif getattr(vis, "kind", None) in ("vertex", "face"):
                try:
                    vc = np.asarray(vis.vertex_colors, dtype=np.float32)
                    if vc.shape[0] == n_verts:
                        if vc.max() > 1.5:
                            vc = vc / 255.0
                        if vc.shape[1] == 3:
                            vcols[:, :3] = vc
                        elif vc.shape[1] >= 4:
                            vcols = vc[:, :4]
                        has_vcolor = 1
                        base_color = (1.0, 1.0, 1.0, 1.0)
                except Exception:
                    pass

            # Avoid harsh pure white unshaded look on untextured default materials
            if base_tex is None and has_vcolor == 0 and base_color[:3] == (1.0, 1.0, 1.0) and roughness >= 0.99:
                roughness = 0.68

            vbuf = np.empty((n_verts, 12), dtype=np.float32)
            vbuf[:, 0:3] = verts
            vbuf[:, 3:6] = norms
            vbuf[:, 6:8] = uvs
            vbuf[:, 8:12] = vcols

            vbo = self.ctx.buffer(vbuf.tobytes())
            ibo = self.ctx.buffer(faces.astype(np.uint32).tobytes())
            vao = self.ctx.vertex_array(
                self.prog,
                [(vbo, "3f 3f 2f 4f", "in_pos", "in_norm", "in_uv", "in_col")],
                index_buffer=ibo,
            )

            model_f32 = model_m.astype(np.float32)
            try:
                norm_m = np.linalg.inv(model_f32[:3, :3]).T.astype(np.float32)
            except Exception:
                norm_m = np.eye(3, dtype=np.float32)

            drawables.append({
                "vao": vao, "vbo": vbo, "ibo": ibo,
                "model": model_f32, "norm_mat": norm_m,
                "base_color": base_color, "metallic": metallic, "roughness": roughness,
                "emissive": emissive, "alpha_mode": alpha_mode, "alpha_cutoff": alpha_cutoff,
                "base_tex": base_tex, "mr_tex": mr_tex, "em_tex": em_tex,
                "has_vcolor": has_vcolor,
            })
            total_tris += len(faces)

        if not drawables:
            raise RuntimeError("No valid triangle meshes in GLB")

        return drawables, mins, maxs, total_tris

    def _render_view(
        self,
        drawables: list[dict[str, Any]],
        center: np.ndarray,
        radius: float,
        min_y: float,
        is_flat_wide: bool,
        az_deg: float,
        el_deg: float,
        width: int,
        height: int,
    ) -> Image.Image:
        msaa_fbo, res_fbo = (self.hero_msaa, self.hero_res) if width == 800 else (self.turn_msaa, self.turn_res)
        msaa_fbo.use()
        self.ctx.viewport = (0, 0, width, height)
        self.ctx.clear(*STUDIO_BG_RGBA)

        fov_deg = 36.0
        fov_rad = math.radians(fov_deg)
        dist = (radius / math.sin(fov_rad * 0.5)) * (0.78 if is_flat_wide else 1.06)
        eff_el = max(el_deg, 36.0) if is_flat_wide else el_deg
        az = math.radians(az_deg)
        el = math.radians(eff_el)

        eye = np.array([
            center[0] + dist * math.cos(el) * math.sin(az),
            center[1] + dist * math.sin(el),
            center[2] + dist * math.cos(el) * math.cos(az),
        ], dtype=np.float32)
        target = center.astype(np.float32)
        up = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        proj = _perspective(fov_rad, width / height, max(0.002, radius * 0.01), max(100.0, radius * 60.0))
        view = _look_at(eye, target, up)
        vp = proj @ view

        # 1. Draw subtle ground contact shadow pad beneath model
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.ctx.depth_mask = False
        fl_s = radius * 1.45
        fl_model = np.array([
            [fl_s, 0.0, 0.0, center[0]],
            [0.0, 1.0, 0.0, min_y - radius * 0.004],
            [0.0, 0.0, fl_s, center[2]],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float32)
        self.floor_prog["u_mvp"].write((vp @ fl_model).T.tobytes())
        self.floor_vao.render(moderngl.TRIANGLES)
        self.ctx.depth_mask = True

        # 2. Draw opaque & masked meshes first, then alpha-blended meshes
        self.prog["u_cam_pos"].value = tuple(float(x) for x in eye)
        self.prog["u_base_tex"].value = 0
        self.prog["u_mr_tex"].value = 1
        self.prog["u_emissive_tex"].value = 2

        for pass_blend in (False, True):
            if pass_blend:
                self.ctx.enable(moderngl.BLEND)
                self.ctx.depth_mask = False
            else:
                self.ctx.disable(moderngl.BLEND)
                self.ctx.depth_mask = True

            for d in drawables:
                is_bl = d["alpha_mode"] == 2
                if is_bl != pass_blend:
                    continue
                self.prog["u_mvp"].write(vp.T.tobytes())
                self.prog["u_model"].write(d["model"].T.tobytes())
                self.prog["u_normal_mat"].write(d["norm_mat"].T.tobytes())
                self.prog["u_base_color"].value = d["base_color"]
                self.prog["u_metallic"].value = d["metallic"]
                self.prog["u_roughness"].value = d["roughness"]
                self.prog["u_emissive"].value = d["emissive"]
                self.prog["u_alpha_mode"].value = d["alpha_mode"]
                self.prog["u_alpha_cutoff"].value = d["alpha_cutoff"]
                self.prog["u_has_vcolor"].value = d["has_vcolor"]

                if d["base_tex"] is not None:
                    d["base_tex"].use(location=0)
                    self.prog["u_has_base_tex"].value = 1
                else:
                    self.dummy_tex.use(location=0)
                    self.prog["u_has_base_tex"].value = 0

                if d["mr_tex"] is not None:
                    d["mr_tex"].use(location=1)
                    self.prog["u_has_mr_tex"].value = 1
                else:
                    self.dummy_tex.use(location=1)
                    self.prog["u_has_mr_tex"].value = 0

                if d["em_tex"] is not None:
                    d["em_tex"].use(location=2)
                    self.prog["u_has_emissive_tex"].value = 1
                else:
                    self.dummy_tex.use(location=2)
                    self.prog["u_has_emissive_tex"].value = 0

                d["vao"].render(moderngl.TRIANGLES)

        self.ctx.depth_mask = True
        self.ctx.disable(moderngl.BLEND)

        # Resolve 4x MSAA to non-multisampled FBO and read RGB pixels
        self.ctx.copy_framebuffer(res_fbo, msaa_fbo)
        raw = res_fbo.read(components=3)
        img = Image.frombytes("RGB", (width, height), raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return img

    def render_asset(
        self,
        glb_path: Path,
        preview_out: Path,
        turntable_out: Path | None = None,
    ) -> dict[str, Any]:
        drawables, mins, maxs, total_tris = self._prepare_drawables(glb_path)
        textures_to_free: set[moderngl.Texture] = set()
        try:
            size = maxs - mins
            radius = max(float(np.linalg.norm(size)) * 0.5, 0.005)
            center = (mins + maxs) * 0.5
            is_flat_wide = float(size[1]) < 0.12 * max(float(size[0]), float(size[2]), 1e-4)

            hero_img = self._render_view(drawables, center, radius, float(mins[1]), is_flat_wide, 35.0, 22.0, 800, 600)
            ok_pixels, non_bg_pct = _check_non_blank(hero_img)
            preview_out.parent.mkdir(parents=True, exist_ok=True)
            hero_img.save(str(preview_out), format="PNG", compress_level=4)

            if turntable_out is not None:
                sheet = Image.new("RGB", (1280, 240), (20, 23, 28))
                sheet.paste(hero_img.resize((320, 240), Image.Resampling.LANCZOS), (0, 0))
                for k, (az, el) in enumerate([(125.0, 20.0), (215.0, 20.0), (305.0, 32.0)], start=1):
                    tile = self._render_view(drawables, center, radius, float(mins[1]), is_flat_wide, az, el, 320, 240)
                    sheet.paste(tile, (k * 320, 0))
                turntable_out.parent.mkdir(parents=True, exist_ok=True)
                sheet.save(str(turntable_out), format="PNG", compress_level=4)

            return {
                "ok": ok_pixels,
                "backend": "MODERNGL_RTX",
                "meshes": len(drawables),
                "tris": total_tris,
                "non_bg_pct": non_bg_pct,
                "preview_out": str(preview_out),
                "turntable_out": str(turntable_out) if turntable_out else "",
                "errors": [],
            }
        finally:
            for d in drawables:
                for t in (d["base_tex"], d["mr_tex"], d["em_tex"]):
                    if t is not None:
                        textures_to_free.add(t)
                try:
                    d["vao"].release()
                    d["vbo"].release()
                    d["ibo"].release()
                except Exception:
                    pass
            for t in textures_to_free:
                try:
                    t.release()
                except Exception:
                    pass
