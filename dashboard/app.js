import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const state = {
  view: 'catalog',
  page: 1,
  limit: 36,
  category: '',
  currentAsset: null,
  collections: [],
  activeCollectionId: null,
  wireframe: false,
  autoRotate: true,
  envPreset: 'studio',
};

const CAT_LABELS = {
  architecture: '건축물',
  city_tile: '도시 타일',
  heritage: '문화유산',
  industrial: '산업시설',
  vehicle: '차량·우주선',
  nature: '자연환경',
  furniture: '가구·실내',
  prop: '환경 소품',
  pbr_material: 'PBR 재질',
  hdri: 'HDRI 환경광',
};

const BUCKET_LABELS = {
  cc0: 'CC0 1.0',
  public_domain: 'Public Domain',
  cc_by: 'CC BY',
  kogl1: '공공누리 1유형',
  cc_by_sa: 'CC BY-SA',
  yellow_restricted: '재배포 제한',
  red_noncommercial: '비상업 전용',
  unknown: '미확인',
};

const RIGHT_LABELS = {
  free_download: '무료 다운로드',
  commercial_use: '상업적 이용',
  modification: '수정 및 가공',
  youtube_monetization: '유튜브 수익화',
  commercial_game: '상업용 게임',
  web_distribution: '웹·WebXR 배포',
  redistribution: '원본 재배포',
  derived_redistribution: '변환본 재배포',
  ai_training: 'AI 학습 이용',
  attribution_required: '출처 표시 의무',
  share_alike_required: '동일조건변경허락',
};

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function fmtBytes(n) {
  const v = Number(n || 0);
  if (!v) return '—';
  if (v >= 1024 * 1024 * 1024) return `${(v / 1073741824).toFixed(2)} GB`;
  if (v >= 1024 * 1024) return `${(v / 1048576).toFixed(2)} MB`;
  if (v >= 1024) return `${(v / 1024).toFixed(1)} KB`;
  return `${v} B`;
}

function fmtNum(n) {
  return Number(n || 0).toLocaleString('ko-KR');
}

let toastTimer = null;
function toast(msg) {
  const el = document.getElementById('toast-bar');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 3200);
}

async function apiGet(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/* ==================== Three.js Live 3D Viewer ==================== */
let viewer = null;

function initThreeViewer() {
  if (viewer) return viewer;
  const container = document.getElementById('three-container');
  const w = Math.max(container.clientWidth, 400);
  const h = Math.max(container.clientHeight, 300);

  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setSize(w, h);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  renderer.shadowMap.enabled = true;
  container.innerHTML = '';
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x14171c);

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const hemi = new THREE.HemisphereLight(0xdce6f5, 0x262930, 0.9);
  scene.add(hemi);
  const key = new THREE.DirectionalLight(0xfff6ea, 2.2);
  key.position.set(6, 10, 8);
  key.castShadow = true;
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x7caae6, 0.9);
  rim.position.set(-6, 4, -6);
  scene.add(rim);

  const grid = new THREE.GridHelper(20, 20, 0x323946, 0x1e232b);
  grid.position.y = -0.002;
  scene.add(grid);

  const camera = new THREE.PerspectiveCamera(40, w / h, 0.01, 5000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.autoRotate = state.autoRotate;
  controls.autoRotateSpeed = 1.4;

  const loader = new GLTFLoader();
  const draco = new DRACOLoader();
  draco.setDecoderPath('/three/examples/jsm/libs/draco/gltf/');
  loader.setDRACOLoader(draco);
  const ktx2 = new KTX2Loader();
  ktx2.setTranscoderPath('/three/examples/jsm/libs/basis/').detectSupport(renderer);
  loader.setKTX2Loader(ktx2);
  loader.setMeshoptDecoder(MeshoptDecoder);

  let currentRoot = null;
  let defaultCamPos = new THREE.Vector3(3, 2, 3);
  let defaultTarget = new THREE.Vector3(0, 0.5, 0);

  function animate() {
    requestAnimationFrame(animate);
    if (!document.getElementById('inspector-backdrop').hidden) {
      controls.update();
      renderer.render(scene, camera);
    }
  }
  animate();

  const ro = new ResizeObserver(() => {
    const nw = container.clientWidth;
    const nh = container.clientHeight;
    if (nw > 10 && nh > 10) {
      renderer.setSize(nw, nh);
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
    }
  });
  ro.observe(container);

  viewer = {
    scene, camera, controls, renderer, hemi, key, rim, grid, loader,
    setEnv(preset) {
      state.envPreset = preset;
      const presets = {
        studio: { bg: 0x14171c, hemi: [0xdce6f5, 0x262930, 0.9], key: [0xfff6ea, 2.2], rim: [0x7caae6, 0.9], exp: 1.1 },
        daylight: { bg: 0x2a3747, hemi: [0xe6f2ff, 0x565f68, 1.3], key: [0xfffdf5, 2.8], rim: [0x9bc4f2, 0.7], exp: 1.2 },
        night: { bg: 0x070a10, hemi: [0x334466, 0x12151f, 0.55], key: [0x7cb3ff, 1.4], rim: [0xff7a45, 1.4], exp: 1.0 },
        warm: { bg: 0x1c1714, hemi: [0xffdfba, 0x33241c, 0.95], key: [0xffb470, 2.5], rim: [0x6c8ebf, 0.7], exp: 1.15 },
      };
      const p = presets[preset] || presets.studio;
      scene.background = new THREE.Color(p.bg);
      hemi.color.setHex(p.hemi[0]); hemi.groundColor.setHex(p.hemi[1]); hemi.intensity = p.hemi[2];
      key.color.setHex(p.key[0]); key.intensity = p.key[1];
      rim.color.setHex(p.rim[0]); rim.intensity = p.rim[1];
      renderer.toneMappingExposure = p.exp;
    },
    setWireframe(flag) {
      state.wireframe = flag;
      if (currentRoot) {
        currentRoot.traverse((o) => {
          if (o.isMesh && o.material) {
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            mats.forEach((m) => { m.wireframe = flag; });
          }
        });
      }
    },
    resetCamera() {
      camera.position.copy(defaultCamPos);
      controls.target.copy(defaultTarget);
      controls.update();
    },
    async loadModel(url, tierLabel) {
      const hud = document.getElementById('viewer-hud');
      hud.textContent = `${tierLabel} 모델 로딩 중...`;
      if (currentRoot) {
        scene.remove(currentRoot);
        currentRoot.traverse((o) => {
          if (o.geometry) o.geometry.dispose();
          if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => m.dispose());
        });
        currentRoot = null;
      }
      try {
        const gltf = await loader.loadAsync(url);
        const root = gltf.scene || gltf.scenes[0];
        let tris = 0;
        let meshes = 0;
        root.traverse((o) => {
          if (o.isMesh) {
            meshes++;
            o.castShadow = true;
            o.receiveShadow = true;
            if (o.geometry) {
              tris += o.geometry.index ? Math.floor(o.geometry.index.count / 3) : Math.floor((o.geometry.attributes.position?.count || 0) / 3);
            }
            if (o.material) {
              const mats = Array.isArray(o.material) ? o.material : [o.material];
              mats.forEach((m) => { m.wireframe = state.wireframe; m.side = THREE.DoubleSide; });
            }
          }
        });
        root.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(root);
        const center = new THREE.Vector3();
        box.getCenter(center);
        root.position.x -= center.x;
        root.position.y -= box.min.y;
        root.position.z -= center.z;
        root.updateMatrixWorld(true);

        const nb = new THREE.Box3().setFromObject(root);
        const sphere = new THREE.Sphere();
        nb.getBoundingSphere(sphere);
        const r = Math.max(sphere.radius, 0.08);

        grid.scale.set(Math.max(0.25, r * 0.6), 1, Math.max(0.25, r * 0.6));
        camera.near = Math.max(0.005, r * 0.01);
        camera.far = Math.max(100, r * 60);
        camera.updateProjectionMatrix();

        const dist = (r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2))) * 1.25;
        defaultTarget.copy(sphere.center);
        defaultCamPos.set(sphere.center.x + dist * 0.65, sphere.center.y + dist * 0.42, sphere.center.z + dist * 0.72);
        this.resetCamera();

        scene.add(root);
        currentRoot = root;
        hud.textContent = `${tierLabel} · ${fmtNum(tris)} tris · ${meshes} meshes · 드래그 회전 / 휠 확대`;
      } catch (err) {
        hud.textContent = `3D 미리보기 없음 (다운로드 전 색인 항목 또는 외부 제공처 링크 이용)`;
      }
    },
  };
  return viewer;
}

/* ==================== Data Loading & Rendering ==================== */
async function loadStats() {
  const stats = await apiGet('/api/stats');
  document.getElementById('kpi-verified').textContent = fmtNum(stats.assets.downloaded_verified);
  document.getElementById('kpi-providers').textContent = `실증 제공처 ${stats.assets.distinct_downloaded_providers}곳`;
  document.getElementById('kpi-indexed').textContent = fmtNum(stats.assets.total_indexed);
  document.getElementById('kpi-tiles').textContent = `도시 타일 ${fmtNum(stats.assets.city_tiles_indexed)}건 색인`;
  document.getElementById('kpi-sources').textContent = fmtNum(stats.sources.total);
  document.getElementById('kpi-sources-sub').textContent = `다운로드 ${stats.sources.download_verified} · 상업 ${stats.sources.commercial_verified}`;
  document.getElementById('kpi-github').textContent = fmtNum(stats.assets.github_published);

  document.getElementById('nav-count-assets').textContent = fmtNum(stats.assets.total_indexed);
  document.getElementById('nav-count-verified').textContent = fmtNum(stats.assets.downloaded_verified);
  document.getElementById('nav-count-sources').textContent = fmtNum(stats.sources.total);

  const nasEl = document.getElementById('status-nas');
  nasEl.innerHTML = `<span class="dot ${stats.storage.nas_available ? 'green' : 'yellow'}"></span> NAS ${stats.storage.nas_available ? '연결됨 (600 GB)' : '오프라인'}`;
  const rate = stats.assets.downloaded_verified > 0 ? Math.round((stats.assets.render_verified / stats.assets.downloaded_verified) * 100) : 0;
  document.getElementById('status-render-rate').textContent = `WebGL 렌더 검증 ${stats.assets.render_verified}/${stats.assets.downloaded_verified} (${rate}%)`;

  // Category sidebar
  const catEl = document.getElementById('category-list');
  const allBtn = `<button type="button" class="cat-btn ${state.category === '' ? 'active' : ''}" data-cat=""><span>전체 카테고리</span><span class="mono-num">${fmtNum(stats.assets.total_indexed)}</span></button>`;
  catEl.innerHTML = allBtn + stats.assets.by_category.map((c) => `
    <button type="button" class="cat-btn ${state.category === c.category ? 'active' : ''}" data-cat="${esc(c.category)}">
      <span>${esc(CAT_LABELS[c.category] || c.category)}</span>
      <span class="mono-num">${fmtNum(c.total)}</span>
    </button>`).join('');
  catEl.querySelectorAll('.cat-btn').forEach((b) => {
    b.addEventListener('click', () => {
      state.category = b.dataset.cat;
      state.page = 1;
      catEl.querySelectorAll('.cat-btn').forEach((x) => x.classList.toggle('active', x.dataset.cat === state.category));
      switchView('catalog');
      loadAssets();
    });
  });

  // Country dropdown
  const countrySel = document.getElementById('f-country');
  const curVal = countrySel.value;
  countrySel.innerHTML = '<option value="">전체 국가</option>' + stats.assets.by_country.map((c) =>
    `<option value="${esc(c.country)}">${esc(c.country)} (${fmtNum(c.total)})</option>`
  ).join('');
  countrySel.value = curVal;

  // GitHub repos sidebar
  const ghEl = document.getElementById('github-repo-list');
  if (stats.github_repos.length) {
    ghEl.innerHTML = stats.github_repos.map((r) => `
      <a class="repo-link" href="https://github.com/${esc(r.github_repo)}" target="_blank" rel="noopener">
        <span>${esc(BUCKET_LABELS[r.license_bucket] || r.license_bucket)}</span>
        <span class="mono-num">${fmtNum(r.asset_count)}</span>
      </a>`).join('');
  } else {
    ghEl.innerHTML = '<span class="muted-text" style="font-size:11px">게시 대기 중</span>';
  }
}

function buildQueryParams() {
  const p = new URLSearchParams();
  const q = document.getElementById('search-input').value.trim();
  if (q) p.set('q', q);
  if (state.category) p.set('category', state.category);
  const country = document.getElementById('f-country').value;
  if (country) p.set('country', country);
  const lic = document.getElementById('f-license').value;
  if (lic) p.set('license_bucket', lic);
  const fmt = document.getElementById('f-format').value;
  if (fmt) p.set('format', fmt);
  const poly = document.getElementById('f-poly').value;
  if (poly) p.set('max_triangles', poly);
  const tex = document.getElementById('f-tex').value;
  if (tex) p.set('min_texture_res', tex);
  const st = state.view === 'verified' ? 'verified' : document.getElementById('f-status').value;
  if (st) p.set('download_status', st);
  if (document.getElementById('f-commercial').checked) p.set('commercial_only', 'true');
  p.set('sort', document.getElementById('f-sort').value);
  p.set('page', String(state.page));
  p.set('limit', String(state.limit));
  return p;
}

function renderAssetCards(items, containerEl) {
  if (!items.length) {
    containerEl.innerHTML = '<div style="grid-column:1/-1;padding:36px;text-align:center;background:var(--k-surface);color:var(--k-muted)">조건에 맞는 3D 에셋이 없습니다. 필터를 완화하거나 검색어를 변경해 보세요.</div>';
    return;
  }
  containerEl.innerHTML = items.map((a) => {
    const grade = (a.license_grade || 'RED').toLowerCase();
    const bucketLbl = BUCKET_LABELS[a.license_bucket] || a.license_bucket;
    const hasThumb = a.download_status === 'verified' && a.thumbnail_path;
    const thumbHtml = hasThumb
      ? `<img src="/api/assets/${encodeURIComponent(a.asset_id)}/preview" alt="${esc(a.name)}" loading="lazy" />`
      : `<div class="thumb-placeholder"><div>${esc(a.format || '3D')}</div><div style="margin-top:4px;opacity:0.75">${esc(a.provider)}</div></div>`;
    return `
      <article class="asset-card" data-id="${esc(a.asset_id)}" tabindex="0">
        <div class="card-thumb-wrap">
          ${thumbHtml}
          <div class="card-top-badges">
            <span class="tag-pill ${grade}"><span class="dot ${grade}"></span>${esc(bucketLbl)}</span>
            <span class="tag-pill">${esc(a.country || 'INTL')} · ${esc(a.asset_tier || 'A')}</span>
          </div>
        </div>
        <div class="card-body">
          <div class="card-title-row">
            <h3 class="card-title">${esc(a.name)}</h3>
            <button type="button" class="fav-mini ${a.is_favorite ? 'on' : ''}" data-fav-id="${esc(a.asset_id)}" aria-label="즐겨찾기 전환">${a.is_favorite ? '저장됨' : '저장'}</button>
          </div>
          <div class="card-ko">${esc(a.name_ko || a.provider)}</div>
          <div class="card-specs mono-num">
            <span>${a.triangles ? fmtNum(a.triangles) + ' tris' : esc(a.format)}</span>
            <span>${a.download_status === 'verified' ? (a.github_status === 'published' ? 'GH 공개' : '검증 완료') : '색인'}</span>
          </div>
        </div>
      </article>`;
  }).join('');

  containerEl.querySelectorAll('.asset-card').forEach((card) => {
    card.addEventListener('click', (e) => {
      if (e.target.closest('.fav-mini')) return;
      openInspector(card.dataset.id);
    });
    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') openInspector(card.dataset.id);
    });
  });

  containerEl.querySelectorAll('.fav-mini').forEach((btn) => {
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      const id = btn.dataset.favId;
      const isOn = btn.classList.contains('on');
      await fetch(`/api/favorites/${encodeURIComponent(id)}`, { method: isOn ? 'DELETE' : 'POST' });
      btn.classList.toggle('on', !isOn);
      btn.textContent = !isOn ? '저장됨' : '저장';
      loadFavoritesCount();
    });
  });
}

function renderPager(total, page, limit) {
  const pages = Math.max(1, Math.ceil(total / limit));
  const html = `
    <button type="button" class="btn-outline btn-xs" data-p="${page - 1}" ${page <= 1 ? 'disabled' : ''}>이전</button>
    <span class="mono-num">${page} / ${pages}</span>
    <button type="button" class="btn-outline btn-xs" data-p="${page + 1}" ${page >= pages ? 'disabled' : ''}>다음</button>
  `;
  for (const id of ['pager-top', 'pager-bottom']) {
    const el = document.getElementById(id);
    el.innerHTML = html;
    el.querySelectorAll('button[data-p]').forEach((b) => {
      b.addEventListener('click', () => {
        const np = Number(b.dataset.p);
        if (np >= 1 && np <= pages) {
          state.page = np;
          loadAssets();
        }
      });
    });
  }
}

async function loadAssets() {
  const params = buildQueryParams();
  const res = await apiGet(`/api/assets?${params.toString()}`);
  document.getElementById('result-summary').textContent = `검색 결과 ${fmtNum(res.total)}건 (페이지 ${res.page})`;

  const pb = document.getElementById('parsed-bar');
  const pc = res.parsed_constraints || {};
  const chips = [];
  if (pc.commercial_only) chips.push('상업적 이용 허용');
  if (pc.no_attribution) chips.push('출처 표시 불필요 (CC0/PD)');
  if (pc.web_distribution_only) chips.push('웹·WebXR 배포 허용');
  if (pc.max_triangles) chips.push(`≤ ${fmtNum(pc.max_triangles)} tris`);
  if (pc.min_texture_res) chips.push(`≥ ${pc.min_texture_res}px 텍스처`);
  if (pc.country) chips.push(`국가: ${pc.country}`);
  if (pc.region) chips.push(`권역: ${pc.region}`);
  if (chips.length) {
    pb.hidden = false;
    pb.innerHTML = `<strong>자연어 해석 조건:</strong> ${chips.map((c) => `<span class="tag-pill green">${esc(c)}</span>`).join('')}`;
  } else {
    pb.hidden = true;
  }

  renderAssetCards(res.items, document.getElementById('asset-grid'));
  renderPager(res.total, res.page, res.limit);
}

async function loadSources() {
  const p = new URLSearchParams();
  const reg = document.getElementById('sf-region').value;
  if (reg) p.set('region', reg);
  if (document.getElementById('sf-dl-only').checked) p.set('download_verified', 'true');
  if (document.getElementById('sf-comm-only').checked) p.set('commercial_verified', 'true');
  const res = await apiGet(`/api/sources?${p.toString()}`);
  const tbody = document.getElementById('sources-tbody');
  tbody.innerHTML = res.items.map((s) => {
    const grade = (s.license_grade || 'RED').toLowerCase();
    const fmts = Array.isArray(s.formats) ? s.formats.slice(0, 4).join(', ') : '';
    return `
      <tr>
        <td><strong>${esc(s.name)}</strong><div class="muted-text" style="font-size:11px">${esc(s.name_local || '')}</div></td>
        <td><span class="mono-num">${esc(s.country)}</span> · ${esc(s.region)}</td>
        <td>${esc(s.category)}</td>
        <td class="mono-num">${esc(fmts)}</td>
        <td><span class="tag-pill ${grade}"><span class="dot ${grade}"></span>${esc(s.license_claimed)}</span></td>
        <td class="num">${s.http_status || '—'}</td>
        <td>${s.download_verified ? '검증됨' : '미확인'} / ${s.auto_collect_allowed ? 'API 자동' : (s.requires_login ? '로그인 필요' : '수동')}</td>
        <td><a href="${esc(s.official_url)}" target="_blank" rel="noopener" class="btn-outline btn-xs">열기</a></td>
      </tr>`;
  }).join('');
}

async function loadFavoritesCount() {
  const fav = await apiGet('/api/favorites');
  document.getElementById('nav-count-fav').textContent = fmtNum(fav.items.length);
}

async function loadCollectionsView() {
  const res = await apiGet('/api/collections');
  state.collections = res.items;
  const bar = document.getElementById('collections-list');
  const favBtn = `<button type="button" class="col-tab ${state.activeCollectionId === null ? 'active' : ''}" data-cid="fav">즐겨찾기</button>`;
  bar.innerHTML = favBtn + res.items.map((c) => `
    <button type="button" class="col-tab ${state.activeCollectionId === c.collection_id ? 'active' : ''}" data-cid="${c.collection_id}">
      ${esc(c.name)} (${c.item_count})
    </button>`).join('');
  bar.querySelectorAll('.col-tab').forEach((b) => {
    b.addEventListener('click', () => {
      state.activeCollectionId = b.dataset.cid === 'fav' ? null : Number(b.dataset.cid);
      loadCollectionsView();
    });
  });

  const url = state.activeCollectionId === null
    ? '/api/assets?favorites_only=true&limit=60'
    : `/api/assets?collection_id=${state.activeCollectionId}&limit=60`;
  const assets = await apiGet(url);
  renderAssetCards(assets.items, document.getElementById('collection-asset-grid'));

  // Populate inspector collection dropdown
  const sel = document.getElementById('insp-col-select');
  sel.innerHTML = res.items.map((c) => `<option value="${c.collection_id}">${esc(c.name)}</option>`).join('');
}

async function loadQueueView() {
  const res = await apiGet('/api/queue?limit=60');
  document.getElementById('nav-count-queue').textContent = fmtNum(res.items.length);
  document.getElementById('queue-tbody').innerHTML = res.items.map((q) => `
    <tr>
      <td class="num">${q.job_id}</td>
      <td><strong>${esc(q.name || q.asset_id)}</strong><div class="muted-text" style="font-size:11px">${esc(q.provider || '')}</div></td>
      <td class="mono-num">${esc(q.job_type)}</td>
      <td><span class="tag-pill ${q.status === 'done' ? 'green' : (q.status === 'failed' ? 'red' : 'yellow')}">${esc(q.status)}</span></td>
      <td class="num">${Math.round(q.progress || 0)}%</td>
      <td>${esc(q.message)}</td>
      <td class="mono-num">${esc((q.updated_at || '').replace('T', ' ').slice(0, 19))}</td>
    </tr>`).join('');
}

/* ==================== Inspector Modal ==================== */
async function openInspector(assetId) {
  const a = await apiGet(`/api/assets/${encodeURIComponent(assetId)}`);
  state.currentAsset = a;

  const grade = (a.license_grade || 'RED').toLowerCase();
  document.getElementById('insp-badges').innerHTML = `
    <span class="tag-pill ${grade}"><span class="dot ${grade}"></span>${esc(a.license)} (${esc(a.license_grade)})</span>
    <span class="tag-pill">${esc(CAT_LABELS[a.category] || a.category)}</span>
    <span class="tag-pill">${esc(a.country)} · Tier ${esc(a.asset_tier)}</span>
    ${a.github_status === 'published' ? '<span class="tag-pill green">GitHub 공개됨</span>' : ''}
  `;
  document.getElementById('insp-title').textContent = a.name;
  document.getElementById('insp-subtitle').textContent = `${a.name_ko || ''} · ${a.provider}`;

  const favBtn = document.getElementById('insp-fav-btn');
  favBtn.textContent = a.is_favorite ? '즐겨찾기 해제' : '즐겨찾기';

  // KV geometry table
  const bbox = a.bounding_box && a.bounding_box.size ? `${a.bounding_box.size.join(' × ')} m` : '—';
  const kv = [
    ['Asset ID', a.asset_id],
    ['제공기관', a.provider],
    ['원저작자', a.author || a.provider],
    ['국가 / 위치', `${a.country} ${a.location ? '· ' + a.location : ''}`],
    ['원본 형식', a.format],
    ['삼각형 / 정점', `${fmtNum(a.triangles)} / ${fmtNum(a.vertices)}`],
    ['재질 / 텍스처', `${a.materials || 0}개 · ${a.texture_resolution ? a.texture_resolution + 'px' : '—'} ${a.has_pbr ? '(PBR)' : ''}`],
    ['바운딩 박스', bbox],
    ['품질 / 게임준비 점수', `${a.quality_score || 0} / ${a.game_ready_score || 0}`],
    ['SHA-256 체크섬', (a.checksum || '—').slice(0, 16) + (a.checksum ? '…' : '')],
  ];
  document.getElementById('insp-kv').innerHTML = kv.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd class="mono-num">${esc(v)}</dd></div>`).join('');

  // 11-flag license matrix
  const rightsEl = document.getElementById('insp-rights');
  rightsEl.innerHTML = Object.entries(RIGHT_LABELS).map(([k, label]) => {
    const val = a[k] || 'unknown';
    const isOblig = k === 'attribution_required' || k === 'share_alike_required';
    let cls = 'yellow';
    let txt = '미확인';
    if (isOblig) {
      cls = val === 'denied' ? 'green' : (val === 'allowed' ? 'yellow' : 'red');
      txt = val === 'denied' ? '불필요' : (val === 'allowed' ? '필수' : '미확인');
    } else {
      cls = val === 'allowed' ? 'green' : (val === 'denied' ? 'red' : 'yellow');
      txt = val === 'allowed' ? '허용' : (val === 'denied' ? '금지' : '미확인');
    }
    return `<div class="right-cell"><span>${esc(label)}</span><span class="tag-pill ${cls}"><span class="dot ${cls}"></span>${txt}</span></div>`;
  }).join('');

  // Attribution & links
  document.getElementById('insp-attribution').textContent = a.attribution || '출처 정보 없음';
  document.getElementById('insp-license-link').href = a.license_url || '#';
  document.getElementById('insp-source-link').href = a.source_url || '#';
  const ghLink = document.getElementById('insp-github-link');
  if (a.github_url) {
    ghLink.href = a.github_url;
    ghLink.hidden = false;
  } else {
    ghLink.hidden = true;
  }

  // Local & NAS paths
  document.getElementById('insp-paths').textContent =
    `LOCAL WEB : ${a.local_path || '미다운로드'}\nNAS ARCHIVE: ${a.nas_path || '미보관'}\nGITHUB REPO: ${a.github_repo || '미게시'}`;

  // Variants comparison table
  const vbody = document.getElementById('insp-variants-tbody');
  const srcBytes = (a.variants.find((v) => v.tier === 'SOURCE') || {}).file_size || a.file_size || 0;
  if (a.variants && a.variants.length) {
    vbody.innerHTML = a.variants.map((v) => {
      const pct = srcBytes > 0 && v.tier !== 'SOURCE' ? ` (${Math.round((v.file_size / srcBytes) * 100)}%)` : '';
      return `
        <tr>
          <td><strong>${esc(v.tier)}</strong></td>
          <td class="mono-num">${esc(v.format)}</td>
          <td class="num">${fmtBytes(v.file_size)}${pct}</td>
          <td class="num">${fmtNum(v.triangles)}</td>
          <td class="num">${fmtNum(v.draw_calls)}</td>
          <td class="num">${v.texture_max_res ? v.texture_max_res + 'px' : '—'}</td>
          <td class="mono-num">${esc(v.compression)}</td>
          <td>${v.tier !== 'SOURCE' ? `<a href="/api/assets/${encodeURIComponent(a.asset_id)}/model/${esc(v.tier)}" class="btn-outline btn-xs" download>받기</a>` : 'NAS 원본'}</td>
        </tr>`;
    }).join('');
  } else {
    vbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--k-muted)">아직 로컬 변환본이 없습니다. 다운로드 대기열에 등록하거나 원본 제공처에서 내려받으세요.</td></tr>';
  }

  // Open modal & activate 3D tab
  document.getElementById('inspector-backdrop').hidden = false;
  switchViewerTab('3d');
  const v = initThreeViewer();
  v.setEnv(state.envPreset);

  // Set default variant switcher to WEB
  document.querySelectorAll('#variant-switcher .seg-btn').forEach((b) => b.classList.toggle('active', b.dataset.tier === 'WEB'));
  if (a.download_status === 'verified') {
    v.loadModel(`/api/assets/${encodeURIComponent(a.asset_id)}/model/WEB`, 'WEB');
  } else {
    document.getElementById('viewer-hud').textContent = '메타데이터 색인 에셋 (다운로드 완료 후 실시간 3D 검사 가능)';
  }
}

function switchViewerTab(tab) {
  document.querySelectorAll('.vtab').forEach((b) => b.classList.toggle('active', b.dataset.vtab === tab));
  const threeEl = document.getElementById('three-container');
  const imgEl = document.getElementById('static-preview-img');
  const hud = document.getElementById('viewer-hud');
  const a = state.currentAsset;
  if (tab === '3d') {
    threeEl.hidden = false;
    imgEl.hidden = true;
    hud.hidden = false;
  } else if (a) {
    threeEl.hidden = true;
    imgEl.hidden = false;
    hud.hidden = true;
    imgEl.src = `/api/assets/${encodeURIComponent(a.asset_id)}/preview?type=${tab === 'turntable' ? 'turntable' : 'hero'}`;
  }
}

function closeInspector() {
  document.getElementById('inspector-backdrop').hidden = true;
}

/* ==================== Navigation & Events ==================== */
function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.view === viewName));
  const isCatalogLike = viewName === 'catalog' || viewName === 'verified';
  document.getElementById('catalog-toolbar').hidden = !isCatalogLike;
  document.getElementById('view-catalog').hidden = !isCatalogLike;
  document.getElementById('view-sources').hidden = viewName !== 'sources';
  document.getElementById('view-collections').hidden = viewName !== 'collections';
  document.getElementById('view-queue').hidden = viewName !== 'queue';
  document.getElementById('view-demos').hidden = viewName !== 'demos';

  if (isCatalogLike) { state.page = 1; loadAssets(); }
  else if (viewName === 'sources') loadSources();
  else if (viewName === 'collections') loadCollectionsView();
  else if (viewName === 'queue') loadQueueView();
}

function bindEvents() {
  document.querySelectorAll('.nav-item').forEach((b) => {
    b.addEventListener('click', () => switchView(b.dataset.view));
  });

  document.getElementById('search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    state.page = 1;
    loadAssets();
  });

  document.querySelectorAll('.chip-btn').forEach((b) => {
    b.addEventListener('click', () => {
      document.getElementById('search-input').value = b.dataset.q;
      state.page = 1;
      switchView('catalog');
    });
  });

  for (const id of ['f-country', 'f-license', 'f-format', 'f-poly', 'f-tex', 'f-status', 'f-sort', 'f-commercial']) {
    document.getElementById(id).addEventListener('change', () => { state.page = 1; loadAssets(); });
  }

  document.getElementById('btn-reset-filters').addEventListener('click', () => {
    document.getElementById('search-input').value = '';
    for (const id of ['f-country', 'f-license', 'f-format', 'f-poly', 'f-tex', 'f-status']) document.getElementById(id).value = '';
    document.getElementById('f-sort').value = 'relevance';
    document.getElementById('f-commercial').checked = false;
    state.category = '';
    state.page = 1;
    loadStats();
    loadAssets();
  });

  for (const id of ['sf-region', 'sf-dl-only', 'sf-comm-only']) {
    document.getElementById(id).addEventListener('change', loadSources);
  }

  document.getElementById('new-collection-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const inp = document.getElementById('new-col-name');
    if (!inp.value.trim()) return;
    await fetch('/api/collections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: inp.value.trim() }),
    });
    inp.value = '';
    toast('컬렉션을 생성했습니다.');
    loadCollectionsView();
  });

  document.getElementById('btn-refresh-queue').addEventListener('click', loadQueueView);

  // Theme toggle
  document.getElementById('btn-toggle-theme').addEventListener('click', () => {
    const html = document.documentElement;
    const next = html.dataset.mode === 'dark' ? 'light' : 'dark';
    html.dataset.mode = next;
    document.getElementById('btn-toggle-theme').textContent = next === 'dark' ? '밝은 화면' : '어두운 화면';
  });

  document.getElementById('btn-export-credits').addEventListener('click', async () => {
    const r = await fetch('/api/credits');
    const txt = await r.text();
    await navigator.clipboard.writeText(txt);
    toast('전체 검증 에셋 CREDITS.txt를 클립보드에 복사했습니다.');
  });

  // Inspector controls
  document.getElementById('insp-close-btn').addEventListener('click', closeInspector);
  document.getElementById('inspector-backdrop').addEventListener('click', (e) => {
    if (e.target.id === 'inspector-backdrop') closeInspector();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !document.getElementById('inspector-backdrop').hidden) closeInspector();
  });

  document.querySelectorAll('.vtab').forEach((b) => {
    b.addEventListener('click', () => switchViewerTab(b.dataset.vtab));
  });

  document.querySelectorAll('#variant-switcher .seg-btn').forEach((b) => {
    b.addEventListener('click', () => {
      if (!state.currentAsset) return;
      document.querySelectorAll('#variant-switcher .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
      switchViewerTab('3d');
      initThreeViewer().loadModel(`/api/assets/${encodeURIComponent(state.currentAsset.asset_id)}/model/${b.dataset.tier}`, b.dataset.tier);
    });
  });

  document.querySelectorAll('#env-switcher .seg-btn').forEach((b) => {
    b.addEventListener('click', () => {
      document.querySelectorAll('#env-switcher .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
      initThreeViewer().setEnv(b.dataset.env);
    });
  });

  document.getElementById('btn-wireframe').addEventListener('click', (e) => {
    initThreeViewer().setWireframe(!state.wireframe);
    e.currentTarget.textContent = state.wireframe ? '솔리드 보기' : '와이어프레임';
  });

  document.getElementById('btn-autorotate').addEventListener('click', (e) => {
    state.autoRotate = !state.autoRotate;
    if (viewer) viewer.controls.autoRotate = state.autoRotate;
    e.currentTarget.textContent = state.autoRotate ? '회전 정지' : '자동회전';
  });

  document.getElementById('btn-reset-cam').addEventListener('click', () => {
    if (viewer) viewer.resetCamera();
  });

  document.getElementById('btn-copy-attr').addEventListener('click', async () => {
    if (!state.currentAsset) return;
    await navigator.clipboard.writeText(state.currentAsset.attribution || '');
    toast('출처 표기 문구를 복사했습니다.');
  });

  document.getElementById('insp-fav-btn').addEventListener('click', async () => {
    if (!state.currentAsset) return;
    const isOn = state.currentAsset.is_favorite;
    await fetch(`/api/favorites/${encodeURIComponent(state.currentAsset.asset_id)}`, { method: isOn ? 'DELETE' : 'POST' });
    state.currentAsset.is_favorite = !isOn;
    document.getElementById('insp-fav-btn').textContent = state.currentAsset.is_favorite ? '즐겨찾기 해제' : '즐겨찾기';
    loadFavoritesCount();
    toast(state.currentAsset.is_favorite ? '즐겨찾기에 추가했습니다.' : '즐겨찾기에서 제거했습니다.');
  });

  document.getElementById('btn-add-col').addEventListener('click', async () => {
    if (!state.currentAsset) return;
    const cid = document.getElementById('insp-col-select').value;
    if (!cid) return;
    await fetch(`/api/collections/${cid}/items`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ asset_id: state.currentAsset.asset_id }),
    });
    toast('선택한 컬렉션에 에셋을 추가했습니다.');
  });

  document.getElementById('btn-queue-dl').addEventListener('click', async () => {
    if (!state.currentAsset) return;
    await fetch(`/api/assets/${encodeURIComponent(state.currentAsset.asset_id)}/download`, { method: 'POST' });
    toast('다운로드 대기열에 등록했습니다.');
    loadQueueView();
  });

  document.getElementById('btn-download-web').addEventListener('click', () => {
    if (!state.currentAsset) return;
    window.location.href = `/api/assets/${encodeURIComponent(state.currentAsset.asset_id)}/model/WEB`;
  });
}

async function boot() {
  bindEvents();
  await Promise.all([loadStats(), loadAssets(), loadFavoritesCount(), loadCollectionsView(), loadQueueView()]);
}

boot().catch((err) => {
  console.error(err);
  toast('API 서버 연결 오류: ' + err.message);
});
