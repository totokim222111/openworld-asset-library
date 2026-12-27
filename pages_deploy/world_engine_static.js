/**
 * OpenWorld Asset Library — Static Cloudflare Pages Interactive Three.js Demo World Engine
 * Loads verified catalog from /data/assets.json and streams GLBs from GitHub Raw / /api/glb proxy.
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

function resolveGlbUrl(rawUrl) {
  if (!rawUrl) return '';
  if (rawUrl.startsWith('https://raw.githubusercontent.com/')) return rawUrl;
  if (rawUrl.startsWith('https://github.com/totokim222111/openworld-assets-')) {
    return `/api/glb?u=${encodeURIComponent(rawUrl)}`;
  }
  return rawUrl;
}

export function createProceduralSky(topHex, midHex, bottomHex) {
  const skyGeo = new THREE.SphereGeometry(420, 32, 20);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uTop: { value: new THREE.Color(topHex) },
      uMid: { value: new THREE.Color(midHex) },
      uBot: { value: new THREE.Color(bottomHex) },
    },
    vertexShader: `
      varying vec3 vPos;
      void main() {
        vPos = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uTop;
      uniform vec3 uMid;
      uniform vec3 uBot;
      varying vec3 vPos;
      void main() {
        float h = clamp(vPos.y, -0.2, 1.0);
        vec3 col = mix(uBot, uMid, smoothstep(-0.1, 0.14, h));
        col = mix(col, uTop, smoothstep(0.12, 0.85, h));
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  return new THREE.Mesh(skyGeo, skyMat);
}

export function createGroundTexture(baseHex, lineHex, grainAlpha = 0.08) {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.fillStyle = baseHex;
  ctx.fillRect(0, 0, 512, 512);
  ctx.strokeStyle = lineHex;
  ctx.lineWidth = 2;
  for (let i = 0; i <= 512; i += 64) {
    ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 512); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(512, i); ctx.stroke();
  }
  for (let i = 0; i < 4500; i++) {
    const x = Math.random() * 512;
    const y = Math.random() * 512;
    const v = Math.random() > 0.5 ? 255 : 0;
    ctx.fillStyle = `rgba(${v},${v},${v},${grainAlpha})`;
    ctx.fillRect(x, y, 2, 2);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.repeat.set(36, 36);
  return tex;
}

export class DemoWorldEngine {
  constructor(opts) {
    this.opts = opts;
    this.usedAssetIds = new Set();
    this.catalogMap = new Map();
    this.colliders = [];
    this.lods = [];
    this.keys = new Set();
    this.clock = new THREE.Clock();
    this.frozen = false;
    this.loadedCount = 0;

    this._initUI();
    this._initRenderer();
    this._initLoader();
    this._bindControls();
  }

  _initUI() {
    document.body.style.margin = '0';
    document.body.style.overflow = 'hidden';
    document.body.style.background = '#0C0D0F';
    document.body.style.fontFamily = '"Pretendard Variable", Pretendard, sans-serif';
    document.body.style.color = '#E7E7E4';

    const hud = document.createElement('div');
    hud.id = 'world-hud';
    hud.innerHTML = `
      <style>
        #world-hud { position: fixed; inset: 0; pointer-events: none; z-index: 10; }
        .wh-top { position: absolute; top: 12px; left: 12px; right: 12px; display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
        .wh-box { pointer-events: auto; background: rgba(12,13,15,0.88); border: 1px solid #383D46; padding: 10px 14px; max-width: 440px; }
        .wh-title { font-size: 16px; font-weight: 700; margin: 0 0 2px; }
        .wh-sub { font-size: 12px; color: #9BA1AE; margin: 0; }
        .wh-mono { font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 11px; font-variant-numeric: tabular-nums; }
        .wh-actions { display: flex; gap: 6px; pointer-events: auto; flex-wrap: wrap; }
        .wh-btn { background: #121417; color: #E7E7E4; border: 1px solid #5A5F67; padding: 6px 10px; font-size: 12px; font-weight: 600; cursor: pointer; text-decoration: none; }
        .wh-btn:hover { background: #1E242D; border-color: #56B4E9; }
        .wh-credits { position: absolute; right: 12px; bottom: 12px; width: min(390px, calc(100vw - 24px)); max-height: 28vh; overflow-y: auto; background: rgba(12,13,15,0.92); border: 1px solid #5A5F67; padding: 10px 12px; pointer-events: auto; font-size: 11px; }
        .wh-credits h4 { margin: 0 0 8px; font-size: 12px; color: #56B4E9; }
        .wh-cred-row { border-top: 1px solid #26292E; padding: 6px 0; }
        .wh-cred-row:first-of-type { border-top: 0; }
        .wh-bottom-left { position: absolute; left: 12px; bottom: 12px; background: rgba(12,13,15,0.86); border: 1px solid #383D46; padding: 8px 12px; font-size: 11px; color: #9BA1AE; pointer-events: auto; }
      </style>
      <div class="wh-top">
        <div class="wh-box">
          <div class="wh-mono" style="color:#56B4E9;margin-bottom:2px">OPENWORLD DEMO · ${this.opts.code}</div>
          <h1 class="wh-title">${this.opts.title}</h1>
          <p class="wh-sub">${this.opts.subtitle}</p>
        </div>
        <div class="wh-actions">
          <button type="button" class="wh-btn" id="btn-toggle-credits">사용 에셋·라이선스 보기</button>
          <button type="button" class="wh-btn" id="btn-reset-pos">시작 위치</button>
          <a href="/" class="wh-btn">대시보드로</a>
        </div>
      </div>
      <div class="wh-bottom-left wh-mono" id="wh-telemetry">
        WASD / 방향키 이동 · 마우스 드래그 시점 회전 · Shift 가속 · 로딩 중...
      </div>
      <aside class="wh-credits" id="wh-credits-panel">
        <h4>실사용 에셋 및 라이선스 자동 명세</h4>
        <div id="wh-credits-body">에셋 메타데이터 조회 중...</div>
      </aside>
    `;
    document.body.appendChild(hud);

    document.getElementById('btn-toggle-credits').addEventListener('click', () => {
      const p = document.getElementById('wh-credits-panel');
      p.hidden = !p.hidden;
    });
    document.getElementById('btn-reset-pos').addEventListener('click', () => {
      this.resetCamera();
    });
  }

  _initRenderer() {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = this.opts.exposure ?? 1.1;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    document.body.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(this.opts.fogColor ?? 0x161c24, this.opts.fogDensity ?? 0.012);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = this.opts.envIntensity ?? 0.7;

    this.camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 600);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.resetCamera();

    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });

    window.__qaHook = {
      freeze: (b) => { this.frozen = !!b; },
      step: (dt) => { this._tick(dt); this.renderer.render(this.scene, this.camera); },
      render: (dx = 0, dy = 0) => {
        this.camera.position.x += dx * 0.01;
        this.camera.position.y += dy * 0.01;
        this.renderer.render(this.scene, this.camera);
      },
      getStats: () => ({
        loaded: this.loadedCount,
        usedAssets: [...this.usedAssetIds],
        triangles: this.renderer.info.render.triangles,
        calls: this.renderer.info.render.calls,
      }),
    };
  }

  _initLoader() {
    this.loader = new GLTFLoader();
    this.loader.setCrossOrigin('anonymous');
    const draco = new DRACOLoader();
    draco.setDecoderPath('/three/examples/jsm/libs/draco/gltf/');
    this.loader.setDRACOLoader(draco);
    const ktx2 = new KTX2Loader();
    ktx2.setTranscoderPath('/three/examples/jsm/libs/basis/').detectSupport(this.renderer);
    this.loader.setKTX2Loader(ktx2);
    this.loader.setMeshoptDecoder(MeshoptDecoder);
    this.modelCache = new Map();
  }

  _bindControls() {
    window.addEventListener('keydown', (e) => this.keys.add(e.code));
    window.addEventListener('keyup', (e) => this.keys.delete(e.code));
  }

  resetCamera() {
    const sp = this.opts.startPos || [0, 5, 18];
    const st = this.opts.startTarget || [0, 2.5, 0];
    this.camera.position.set(sp[0], sp[1], sp[2]);
    this.controls.target.set(st[0], st[1], st[2]);
    this.controls.update();
  }

  async fetchVerifiedCatalog() {
    let all = [];
    const manifest = await fetch('/data/assets_manifest.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (manifest && Array.isArray(manifest.verified) && manifest.verified.length) {
      const parts = await Promise.all(manifest.verified.map((u) => fetch(u).then((r) => r.json())));
      all = parts.flat();
    } else {
      const r = await fetch('/data/assets.json');
      all = await r.json();
    }
    const verified = all.filter((a) => a.download_status === 'verified' && a.github_status === 'published');
    for (const a of verified) this.catalogMap.set(a.asset_id, a);
    return verified;
  }

  pickAsset(catalog, preferredIds, fallbackKeywords = []) {
    for (const pid of preferredIds) {
      const exact = catalog.find((a) => a.asset_id === pid);
      if (exact) return exact;
    }
    for (const kw of fallbackKeywords) {
      const m = catalog.find((a) =>
        (a.asset_id + ' ' + a.name + ' ' + a.category + ' ' + JSON.stringify(a.tags || [])).toLowerCase().includes(kw.toLowerCase())
      );
      if (m) return m;
    }
    return null;
  }

  _getTierUrl(asset, tier) {
    const vs = asset.variants || [];
    const hit = vs.find((v) => v.tier === tier && v.download_url);
    if (hit) return resolveGlbUrl(hit.download_url);
    const fallback = vs.find((v) => (v.tier === 'VR' || v.tier === 'WEB') && v.download_url);
    return fallback ? resolveGlbUrl(fallback.download_url) : '';
  }

  async _loadRawTier(asset, tier) {
    const key = `${asset.asset_id}:${tier}`;
    if (this.modelCache.has(key)) {
      return this.modelCache.get(key).clone(true);
    }
    const url = this._getTierUrl(asset, tier);
    if (!url) throw new Error(`No public GLB URL for ${asset.asset_id}`);
    const gltf = await this.loader.loadAsync(url);
    const root = gltf.scene || gltf.scenes[0];
    root.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.material) {
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          mats.forEach((m) => { m.side = THREE.DoubleSide; });
        }
      }
    });
    root.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(root);
    const c = new THREE.Vector3();
    box.getCenter(c);
    const wrapper = new THREE.Group();
    root.position.set(-c.x, -box.min.y, -c.z);
    wrapper.add(root);
    this.modelCache.set(key, wrapper);
    return wrapper.clone(true);
  }

  async placeAssetLOD(asset, { x = 0, y = 0, z = 0, rotY = 0, targetHeight = null, scale = 1, collide = true, lodDist = 36, singleTier = null, tintColor = null } = {}) {
    if (!asset) return null;
    try {
      const hiTier = singleTier || 'WEB';
      const hi = await this._loadRawTier(asset, hiTier);
      let lo = null;
      if (singleTier) {
        lo = hi.clone(true);
      } else {
        try {
          lo = await this._loadRawTier(asset, 'VR');
        } catch (_) {
          lo = hi.clone(true);
        }
      }
      if (tintColor !== null) {
        [hi, lo].forEach((grp) => {
          grp.traverse((o) => {
            if (o.isMesh && o.material) {
              o.material = o.material.clone();
              o.material.color = new THREE.Color(tintColor);
              o.material.roughness = 0.78;
            }
          });
        });
      }

      const b = new THREE.Box3().setFromObject(hi);
      const sz = new THREE.Vector3();
      b.getSize(sz);
      let s = scale;
      if (targetHeight && sz.y > 0.001) s = targetHeight / sz.y;

      const lod = new THREE.LOD();
      lod.addLevel(hi, 0);
      lod.addLevel(lo, lodDist);
      lod.position.set(x, y, z);
      lod.rotation.y = rotY;
      lod.scale.setScalar(s);
      this.scene.add(lod);
      this.lods.push(lod);

      if (collide) {
        lod.updateMatrixWorld(true);
        const wb = new THREE.Box3().setFromObject(hi);
        wb.expandByScalar(-0.15);
        this.colliders.push(wb);
      }

      this.usedAssetIds.add(asset.asset_id);
      this.loadedCount++;
      return lod;
    } catch (err) {
      console.warn('Failed to place asset', asset.asset_id, err);
      return null;
    }
  }

  async renderCreditsPanel() {
    const body = document.getElementById('wh-credits-body');
    const ids = [...this.usedAssetIds];
    if (!ids.length) {
      body.textContent = '배치된 에셋이 없습니다.';
      return;
    }
    const valid = ids.map((id) => this.catalogMap.get(id)).filter(Boolean);
    body.innerHTML = valid.map((a) => `
      <div class="wh-cred-row">
        <div><strong>${a.name}</strong> <span style="color:#9BA1AE">(${a.name_ko || ''})</span></div>
        <div class="wh-mono" style="color:#2DC653;margin:2px 0">${a.license} · ${a.provider} · ${Number(a.triangles || 0).toLocaleString()} tris</div>
        <div style="color:#9BA1AE">${a.attribution}</div>
      </div>
    `).join('');
  }

  _tick(dt) {
    const speed = (this.keys.has('ShiftLeft') || this.keys.has('ShiftRight')) ? 14 : 7;
    const forward = new THREE.Vector3();
    this.camera.getWorldDirection(forward);
    forward.y = 0;
    if (forward.lengthSq() > 1e-6) forward.normalize();
    const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();

    const move = new THREE.Vector3();
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) move.add(forward);
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) move.sub(forward);
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) move.add(right);
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) move.sub(right);

    if (move.lengthSq() > 0) {
      move.normalize().multiplyScalar(speed * dt);
      const nextPos = this.camera.position.clone().add(move);
      const playerBox = new THREE.Box3(
        new THREE.Vector3(nextPos.x - 0.6, nextPos.y - 1.5, nextPos.z - 0.6),
        new THREE.Vector3(nextPos.x + 0.6, nextPos.y + 0.5, nextPos.z + 0.6)
      );
      const blocked = this.colliders.some((c) => c.intersectsBox(playerBox));
      if (!blocked) {
        this.camera.position.add(move);
        this.controls.target.add(move);
      }
    }

    for (const lod of this.lods) lod.update(this.camera);
    this.controls.update();
    if (this.onFrame) this.onFrame(dt);
  }

  start(onFrame = null) {
    this.onFrame = onFrame;
    let frames = 0;
    let acc = 0;
    const telEl = document.getElementById('wh-telemetry');

    const loop = () => {
      requestAnimationFrame(loop);
      const dt = Math.min(0.05, this.clock.getDelta());
      if (!this.frozen) this._tick(dt);
      this.renderer.render(this.scene, this.camera);

      frames++;
      acc += dt;
      if (acc >= 0.5) {
        const fps = Math.round(frames / acc);
        const info = this.renderer.info.render;
        telEl.textContent = `WASD 이동 · 드래그 회전 · ${fps} FPS · ${info.triangles.toLocaleString()} tris · ${info.calls} drawcalls · LOD ${this.lods.length}개 · 충돌체 ${this.colliders.length}개`;
        frames = 0;
        acc = 0;
      }
    };
    loop();
  }
}
