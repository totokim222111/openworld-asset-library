"""Isolated Headless Three.js WebGL Batch Studio Renderer (Python Playwright + Windows Browser Isolation)."""
from __future__ import annotations

import base64
import http.server
import io
import json
import os
import shutil
import socketserver
import threading
import urllib.parse
from pathlib import Path
from typing import Any

from PIL import Image

from owal_config import LOCAL_ROOT, NAS_ROOT, nas_available

ISOLATION_PRELOAD = "<BROWSER_ISOLATION_PRELOAD>"
THREE_ROOT = LOCAL_ROOT / "node_modules" / "three"

STUDIO_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #14171c; }
  canvas { display: block; width: 100%; height: 100%; }
</style>
<script type="importmap">
{
  "imports": {
    "three": "/three/build/three.module.js",
    "three/addons/": "/three/examples/jsm/"
  }
}
</script>
</head>
<body>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setSize(800, 600);
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x14171c);

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const hemi = new THREE.HemisphereLight(0xe4ecf8, 0x262930, 0.9);
scene.add(hemi);

const key = new THREE.DirectionalLight(0xfff6ea, 2.3);
key.position.set(6, 10, 8);
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
scene.add(key);

const rim = new THREE.DirectionalLight(0x88b4e8, 0.95);
rim.position.set(-7, 5, -6);
scene.add(rim);

const grid = new THREE.GridHelper(20, 20, 0x323946, 0x1e232b);
grid.position.y = -0.002;
scene.add(grid);

const shadowPlane = new THREE.Mesh(
  new THREE.PlaneGeometry(60, 60),
  new THREE.ShadowMaterial({ opacity: 0.35 })
);
shadowPlane.rotation.x = -Math.PI / 2;
shadowPlane.position.y = -0.001;
shadowPlane.receiveShadow = true;
scene.add(shadowPlane);

const camera = new THREE.PerspectiveCamera(36, 800 / 600, 0.01, 5000);

const loader = new GLTFLoader();
const draco = new DRACOLoader();
draco.setDecoderPath('/three/examples/jsm/libs/draco/gltf/');
loader.setDRACOLoader(draco);
const ktx2 = new KTX2Loader();
ktx2.setTranscoderPath('/three/examples/jsm/libs/basis/').detectSupport(renderer);
loader.setKTX2Loader(ktx2);
loader.setMeshoptDecoder(MeshoptDecoder);

let currentGroup = null;
let currentCenter = new THREE.Vector3();
let currentRadius = 1.0;

window.__loadModel = async (url) => {
  if (currentGroup) {
    scene.remove(currentGroup);
    currentGroup.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach((m) => m.dispose());
      }
    });
    currentGroup = null;
  }

  const gltf = await loader.loadAsync(url);
  const root = gltf.scene || gltf.scenes[0];
  let meshes = 0;
  let tris = 0;
  root.traverse((o) => {
    if (o.isMesh) {
      meshes++;
      o.castShadow = true;
      o.receiveShadow = true;
      const g = o.geometry;
      if (g) {
        if (g.index) tris += Math.floor(g.index.count / 3);
        else if (g.attributes.position) tris += Math.floor(g.attributes.position.count / 3);
      }
      if (o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          m.side = THREE.DoubleSide;
          if (!m.map && m.color && m.color.r === 1 && m.color.g === 1 && m.color.b === 1 && m.roughness === 1) {
            m.roughness = 0.72;
          }
        }
      }
    }
  });

  root.updateMatrixWorld(true);
  let box = new THREE.Box3().setFromObject(root);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  const maxDim = Math.max(size.x, size.y, size.z);
  if (maxDim > 0 && (maxDim < 0.05 || maxDim > 200)) {
    root.scale.multiplyScalar(2.0 / maxDim);
    root.updateMatrixWorld(true);
    box = new THREE.Box3().setFromObject(root);
    box.getSize(size);
  }
  box.getCenter(center);

  root.position.x -= center.x;
  root.position.y -= box.min.y;
  root.position.z -= center.z;
  root.updateMatrixWorld(true);

  const normBox = new THREE.Box3().setFromObject(root);
  const sphere = new THREE.Sphere();
  normBox.getBoundingSphere(sphere);
  currentCenter.copy(sphere.center);
  currentRadius = Math.max(sphere.radius, 0.005);

  const gridScale = Math.max(0.25, currentRadius * 0.6);
  grid.scale.set(gridScale, 1, gridScale);
  shadowPlane.scale.set(gridScale, gridScale, 1);

  key.position.set(currentRadius * 2.2, currentRadius * 3.5, currentRadius * 2.6);
  const s = currentRadius * 2.2;
  key.shadow.camera.left = -s;
  key.shadow.camera.right = s;
  key.shadow.camera.top = s;
  key.shadow.camera.bottom = -s;
  key.shadow.camera.near = currentRadius * 0.1;
  key.shadow.camera.far = currentRadius * 12;
  key.shadow.camera.updateProjectionMatrix();

  scene.add(root);
  currentGroup = root;
  return { meshes, tris, radius: currentRadius, size: [size.x, size.y, size.z] };
};

window.__renderAngle = (azimDeg, elevDeg, width = 800, height = 600) => {
  renderer.setSize(width, height);
  camera.aspect = width / height;
  camera.near = Math.max(0.005, currentRadius * 0.01);
  camera.far = Math.max(100, currentRadius * 50);
  camera.updateProjectionMatrix();

  const fovRad = THREE.MathUtils.degToRad(camera.fov);
  const dist = (currentRadius / Math.sin(fovRad / 2)) * 1.12;
  const az = THREE.MathUtils.degToRad(azimDeg);
  const el = THREE.MathUtils.degToRad(elevDeg);

  camera.position.set(
    currentCenter.x + dist * Math.cos(el) * Math.sin(az),
    currentCenter.y + dist * Math.sin(el),
    currentCenter.z + dist * Math.cos(el) * Math.cos(az)
  );
  camera.lookAt(currentCenter);
  renderer.render(scene, camera);
  return renderer.domElement.toDataURL('image/png');
};

window.__studioReady = true;
</script>
</body>
</html>"""


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def _make_handler(file_map: dict[str, Path]):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            url_path = urllib.parse.unquote(self.path.split("?")[0])
            if url_path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if url_path in ("/", "/studio.html"):
                body = STUDIO_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if url_path.startswith("/three/"):
                rel = url_path[len("/three/"):]
                fp = (THREE_ROOT / rel).resolve()
                if fp.exists() and fp.is_file() and str(fp).startswith(str(THREE_ROOT.resolve())):
                    ext = fp.suffix.lower()
                    mime = "application/javascript" if ext in (".js", ".mjs") else ("application/wasm" if ext == ".wasm" else "application/octet-stream")
                    data = fp.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

            if url_path.startswith("/model/"):
                key = url_path[len("/model/"):]
                fp = file_map.get(key)
                if fp and fp.exists():
                    data = fp.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "model/gltf-binary")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

            self.send_response(404)
            self.end_headers()
    return Handler


def _check_non_blank(img: Image.Image) -> tuple[bool, float]:
    rgb = img.convert("RGB")
    pixels = list(rgb.getdata())
    non_bg = 0
    for r, g, b in pixels[::4]:
        if abs(r - 20) + abs(g - 23) + abs(b - 28) > 22:
            non_bg += 1
    pct = (non_bg / max(1, len(pixels) // 4)) * 100.0
    return pct > 1.2, round(pct, 2)


def render_batch(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Render hero preview (800x600) and 4-angle turntable sheet (1280x240) for a batch of GLBs
    in a single isolated headless Chromium session.
    """
    if not jobs:
        return []

    # Enforce Windows browser isolation preload before importing/starting Playwright driver
    if Path(ISOLATION_PRELOAD).exists():
        cur_opts = os.environ.get("NODE_OPTIONS", "")
        flag = f"--require={ISOLATION_PRELOAD}"
        if flag not in cur_opts:
            os.environ["NODE_OPTIONS"] = (cur_opts + " " + flag).strip()

    from playwright.sync_api import sync_playwright

    file_map = {f"{i}.glb": Path(j["glb_path"]).resolve() for i, j in enumerate(jobs)}
    server = _ThreadedHTTPServer(("127.0.0.1", 0), _make_handler(file_map))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    results: list[dict[str, Any]] = []
    use_nas = nas_available()

    try:
        # Auto-discover installed Chromium binary in D:/Cache/ms-playwright if version suffix differs
        exec_path = None
        pw_cache = Path("D:/Cache/ms-playwright")
        if pw_cache.exists():
            cands = sorted(pw_cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
            if cands:
                exec_path = str(cands[0])

        with sync_playwright() as p:
            launch_kwargs: dict[str, Any] = {
                "headless": True,
                "args": [
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                ],
            }
            if exec_path:
                launch_kwargs["executable_path"] = exec_path
            browser = p.chromium.launch(**launch_kwargs)
            context = browser.new_context(viewport={"width": 800, "height": 600})
            page = context.new_page()

            console_errors: list[str] = []
            page.on("pageerror", lambda exc: console_errors.append(str(exc)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            page.goto(f"http://127.0.0.1:{port}/studio.html", wait_until="networkidle")
            page.wait_for_function("() => window.__studioReady === true", timeout=30000)

            for idx, j in enumerate(jobs):
                asset_id = j["asset_id"]
                preview_out = Path(j["preview_out"])
                turntable_out = Path(j["turntable_out"]) if j.get("turntable_out") else None
                start_err_idx = len(console_errors)

                try:
                    info = page.evaluate("async (u) => await window.__loadModel(u)", f"/model/{idx}.glb")
                    hero_du = page.evaluate("() => window.__renderAngle(35, 22, 800, 600)")
                    hero_bytes = base64.b64decode(hero_du.split(",", 1)[1])
                    hero_img = Image.open(io.BytesIO(hero_bytes))
                    ok_pixels, non_bg_pct = _check_non_blank(hero_img)

                    preview_out.parent.mkdir(parents=True, exist_ok=True)
                    hero_img.save(str(preview_out), format="PNG", optimize=True)

                    if turntable_out:
                        sheet = Image.new("RGB", (1280, 240), (20, 23, 28))
                        for k, (az, el) in enumerate([(35, 20), (125, 20), (215, 20), (305, 32)]):
                            du = page.evaluate("([a, e]) => window.__renderAngle(a, e, 320, 240)", [az, el])
                            tile = Image.open(io.BytesIO(base64.b64decode(du.split(",", 1)[1]))).convert("RGB")
                            sheet.paste(tile, (k * 320, 0))
                        turntable_out.parent.mkdir(parents=True, exist_ok=True)
                        sheet.save(str(turntable_out), format="PNG", optimize=True)

                    if use_nas:
                        nas_prev_dir = NAS_ROOT / "previews" / asset_id
                        nas_prev_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(preview_out, nas_prev_dir / preview_out.name)
                        if turntable_out and turntable_out.exists():
                            shutil.copy2(turntable_out, nas_prev_dir / turntable_out.name)

                    new_errs = console_errors[start_err_idx:]
                    results.append({
                        "asset_id": asset_id,
                        "ok": ok_pixels and len(new_errs) == 0,
                        "meshes": info.get("meshes", 0),
                        "tris": info.get("tris", 0),
                        "non_bg_pct": non_bg_pct,
                        "preview_out": str(preview_out),
                        "turntable_out": str(turntable_out) if turntable_out else "",
                        "errors": new_errs,
                    })
                except Exception as exc:
                    results.append({
                        "asset_id": asset_id,
                        "ok": False,
                        "error": str(exc),
                    })

            browser.close()
    finally:
        server.shutdown()

    return results


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m converters.render_preview_py <manifest.json>")
        sys.exit(2)
    jobs_in = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = render_batch(jobs_in)
    print(json.dumps(out, ensure_ascii=False, indent=2))
