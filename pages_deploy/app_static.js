import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const LS_FAV_KEY = 'owal_favorites_v1';
const LS_COL_KEY = 'owal_collections_v1';

const state = {
  view: 'catalog',
  page: 1,
  limit: 36,
  category: '',
  currentAsset: null,
  assets: [],
  assetMap: new Map(),
  sources: [],
  stats: null,
  queue: [],
  creditsText: '',
  favorites: new Set(),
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

const KO_EN_SYNONYMS = {
  '일본': ['japan', 'japanese', 'jp', 'tokyo', 'kyoto', 'plateau', 'shibuya'],
  '한국': ['korea', 'korean', 'kr', 'gyeongbokgung', 'changdeokgung', 'deoksugung', 'jongmyo', 'sajikdan', 'joseon', 'hanok', 'palace', '경복궁', '창덕궁', '덕수궁', '전통', 'kogl1'],
  '대한민국': ['korea', 'korean', 'kr', 'gyeongbokgung', 'changdeokgung', '경복궁', '창덕궁', 'kogl1'],
  '공공누리': ['kogl1', 'korea', '공공누리', '국가유산청', '문화포털'],
  '경복궁': ['gyeongbokgung', '경복궁', 'gwanghwamun', 'gyeonghoeru', 'sajeongjeon'],
  '창덕궁': ['changdeokgung', '창덕궁', 'injeongjeon', 'donhwamun'],
  '덕수궁': ['deoksugung', '덕수궁', 'seokjojeon', 'jeonggwanheon'],
  '전통': ['traditional', 'heritage', 'historical', 'ancient', 'palace', 'temple', '전통'],
  '가옥': ['house', 'building', 'architecture', 'home', 'hanok', 'machiya', '가옥'],
  '건축': ['architecture', 'building', 'palace', 'castle', 'temple', 'monument', '건조물', '실측모델링'],
  '궁궐': ['palace', 'gyeongbokgung', 'changdeokgung', 'deoksugung', 'royal', '궁궐', '경복궁', '창덕궁'],
  '성채': ['castle', 'fortress', 'citadel', 'medieval', 'tower', 'wall', 'fort', '성채'],
  '중세': ['medieval', 'gothic', 'castle', 'armor', 'knight', 'fortress', 'fort', '중세'],
  '유럽': ['europe', 'european', 'medieval', 'denmark', 'uk', 'germany', 'france', 'italy', 'spain', 'finland', 'netherlands'],
  '포토그래메트리': ['photogrammetry', 'scan', 'scanned', 'reality', 'heritage', '실측'],
  '실측': ['photogrammetry', 'scan', 'scanned', 'lidar', 'heritage', '실측'],
  '백룸': ['backrooms', 'abandoned', 'industrial', 'corridor', 'concrete', 'fluorescent', 'rust', 'derelict', 'factory'],
  '폐병원': ['abandoned', 'hospital', 'industrial', 'interior', 'corridor', 'derelict', 'concrete'],
  '폐공장': ['abandoned', 'factory', 'industrial', 'machinery', 'rust', 'pipe', 'warehouse'],
  '산업시설': ['industrial', 'factory', 'machinery', 'warehouse', 'barrel', 'pipe', 'metal', 'equipment'],
  '기계': ['machinery', 'industrial', 'equipment', 'mechanical', 'engine', 'robot', 'device'],
  '차량': ['vehicle', 'car', 'truck', 'van', 'sedan', 'taxi', 'bus', 'automobile', 'tank', '어차', '전차', '기관차'],
  '자동차': ['car', 'vehicle', 'sedan', 'taxi', 'truck', 'automobile', '어차'],
  '우주선': ['spacecraft', 'spaceship', 'apollo', 'rover', 'satellite', 'nasa', 'shuttle', 'iss', 'lunar'],
  '선박': ['ship', 'boat', 'vessel', 'maritime', 'shipwreck', 'naval'],
  '사무실': ['office', 'desk', 'chair', 'monitor', 'cabinet', 'shelf', 'furniture', 'lamp'],
  '가구': ['furniture', 'chair', 'table', 'sofa', 'desk', 'cabinet', 'shelf', 'stool', 'bench'],
  '나무': ['tree', 'pine', 'oak', 'foliage', 'plant', 'forest', 'nature', 'wood'],
  '숲': ['forest', 'tree', 'nature', 'foliage', 'rock', 'boulder', 'moss'],
  '바위': ['rock', 'boulder', 'stone', 'cliff', 'nature', 'terrain'],
  '유물': ['artifact', 'statue', 'sculpture', 'relic', 'antique', 'museum', 'heritage'],
  '조각상': ['statue', 'sculpture', 'bust', 'marble', 'bronze', 'heritage'],
  '텍스처': ['pbr', 'texture', 'material', 'surface', 'concrete', 'stone', 'wood', 'brick', 'metal'],
  '재질': ['pbr', 'texture', 'material', 'surface'],
  '도시': ['city', 'urban', 'building', 'street', 'plateau', '3dbag', 'tile'],
};

const COUNTRY_HINTS = {
  '한국': 'KR', '대한민국': 'KR', 'korea': 'KR', 'korean': 'KR',
  '일본': 'JP', 'japan': 'JP', 'japanese': 'JP',
  '미국': 'US', 'usa': 'US', 'american': 'US', 'nasa': 'US',
  '영국': 'GB', 'uk': 'GB', 'british': 'GB',
  '독일': 'DE', 'germany': 'DE', 'german': 'DE',
  '네덜란드': 'NL', 'netherlands': 'NL', 'dutch': 'NL',
  '프랑스': 'FR', 'france': 'FR', 'french': 'FR',
  '이탈리아': 'IT', 'italy': 'IT', 'italian': 'IT',
  '스페인': 'ES', 'spain': 'ES', 'spanish': 'ES',
};

const STOP_WORDS = new Set([
  '상업적으로', '사용', '가능한', '할', '수', '있는', '기반', '영상에', '사용할',
  '웹에서', '이하', '이상', '필요', '없는', '출처', '표시가', '실제', '데이터',
  '텍스처가', '폴리곤', '만', 'webxr에서', '에서', '와', '과', '의', '을', '를',
  'for', 'with', 'under', 'below', 'over', 'free', 'commercial', 'use', 'without', 'attribution', 'and', 'the', 'a', 'in',
]);

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function fmtBytes(n) {
  const v = Number(n || 0);
  if (!v) return '—';
  if (v >= 1073741824) return `${(v / 1073741824).toFixed(2)} GB`;
  if (v >= 1048576) return `${(v / 1048576).toFixed(2)} MB`;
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

function resolveViewerGlbUrl(rawUrl) {
  if (!rawUrl) return '';
  if (rawUrl.startsWith('https://raw.githubusercontent.com/')) {
    return rawUrl;
  }
  if (rawUrl.startsWith('https://github.com/totokim222111/openworld-assets-')) {
    return `/api/glb?u=${encodeURIComponent(rawUrl)}`;
  }
  return rawUrl;
}

function loadLocalCollections() {
  try {
    const savedFavs = JSON.parse(localStorage.getItem(LS_FAV_KEY) || '[]');
    state.favorites = new Set(Array.isArray(savedFavs) ? savedFavs : []);
  } catch (_) {
    state.favorites = new Set();
  }
  try {
    const savedCols = JSON.parse(localStorage.getItem(LS_COL_KEY) || 'null');
    if (Array.isArray(savedCols) && savedCols.length) {
      state.collections = savedCols;
      return;
    }
  } catch (_) {}
  state.collections = [
    { collection_id: 1, name: 'Demo 1: 일본 도심 야간 거리', items: ['threejs_littlest_tokyo', 'ph_model_street_lamp_01', 'khronos_carconcept'] },
    { collection_id: 2, name: 'Demo 2: 유럽 중세 성채와 숲', items: ['babylon_pirate_fort', 'ph_model_cannon_01', 'ph_model_searsia_lucida'] },
    { collection_id: 3, name: 'Demo 3: 폐산업시설 백룸', items: ['ph_model_modular_chainlink_fence', 'ph_model_WetFloorSign_01', 'ph_model_metal_office_desk'] },
    { collection_id: 4, name: 'Demo 4: 대한민국 전통 궁궐', items: ['khs_gyeongbokgung_gwanghwamun_woldae', 'khs_gyeongbokgung_gyeonghoeru', 'kr_dgk_heunginjimun_15114594', 'kr_dgk_changdeokgung_injeongjeon_jeongj_15114624'] },
  ];
}

function saveLocalCollections() {
  try {
    localStorage.setItem(LS_FAV_KEY, JSON.stringify([...state.favorites]));
    localStorage.setItem(LS_COL_KEY, JSON.stringify(state.collections));
  } catch (_) {}
}

/* ==================== Client-Side Natural Language Query Parser ==================== */
function parseNlQuery(raw) {
  const q = (raw || '').trim();
  const ql = q.toLowerCase();
  const c = {
    raw_query: q,
    commercial_only: false,
    no_attribution: false,
    web_distribution_only: false,
    max_triangles: null,
    min_texture_res: null,
    country: null,
    region: null,
    keywords: [],
  };

  if (['상업', 'commercial', '수익', 'monetiz', 'cc0', '무료 상업'].some((k) => ql.includes(k))) {
    c.commercial_only = true;
  }
  if (['출처 표시가 필요 없', '출처표시 없', '출처 없', 'no attribution', 'cc0', 'attribution free'].some((k) => ql.includes(k))) {
    c.no_attribution = true;
    c.commercial_only = true;
  }
  if (['webxr', 'quest', 'vr', '웹게임', 'three.js', '브라우저'].some((k) => ql.includes(k))) {
    c.web_distribution_only = true;
  }

  const mKo = ql.match(/(\d+(?:\.\d+)?)\s*만\s*(?:폴리곤|삼각형|트라이)/);
  if (mKo) {
    c.max_triangles = Math.round(parseFloat(mKo[1]) * 10000);
  } else {
    const mEnK = ql.match(/(?:under|below|max|<=?)\s*(\d+(?:\.\d+)?)\s*k\s*(?:poly|tri)/);
    const mEnN = ql.match(/(?:under|below|max|<=?)\s*(\d{3,7})\s*(?:poly|tri)/);
    if (mEnK) c.max_triangles = Math.round(parseFloat(mEnK[1]) * 1000);
    else if (mEnN) c.max_triangles = parseInt(mEnN[1], 10);
  }

  if (/8k|8192/.test(ql)) c.min_texture_res = 8192;
  else if (/4k|4096/.test(ql)) c.min_texture_res = 4096;
  else if (/2k|2048/.test(ql)) c.min_texture_res = 2048;

  if (ql.includes('유럽') || ql.includes('europe')) c.region = 'Europe';
  for (const [tok, cc] of Object.entries(COUNTRY_HINTS)) {
    if (ql.includes(tok)) { c.country = cc; break; }
  }

  const rawTokens = ql.match(/[a-z0-9가-힣_-]+/g) || [];
  const expanded = [];
  for (const t of rawTokens) {
    if (t.length < 2 || STOP_WORDS.has(t) || /^\d+k?$/.test(t)) continue;
    expanded.push(t);
    for (const [koKey, syns] of Object.entries(KO_EN_SYNONYMS)) {
      if (t.includes(koKey)) expanded.push(...syns);
    }
  }
  c.keywords = [...new Set(expanded)];
  return c;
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
  loader.setCrossOrigin('anonymous');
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
      if (!url) {
        hud.textContent = `${tierLabel} 파일이 공개 GitHub에 없거나 원본 전용 티어입니다.`;
        return;
      }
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
        const fetchUrl = resolveViewerGlbUrl(url);
        const gltf = await loader.loadAsync(fetchUrl);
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
        console.warn('3D viewer load error:', err);
        hud.textContent = `3D 미리보기 로딩 실패 — 스튜디오 썸네일/4면 턴테이블 탭 또는 GitHub 다운로드를 이용하세요.`;
      }
    },
  };
  return viewer;
}

/* ==================== Static Rendering ==================== */
function renderStats() {
  const stats = state.stats;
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
  const isEn = state.lang === 'en';
  nasEl.innerHTML = isEn
    ? `<span class="dot green"></span> Cloudflare Pages Live`
    : `<span class="dot green"></span> Cloudflare Pages 라이브 공개`;
  const rate = stats.assets.downloaded_verified > 0
    ? Math.min(100, Math.round((stats.assets.render_verified / stats.assets.downloaded_verified) * 100))
    : 0;
  document.getElementById('status-render-rate').textContent = isEn
    ? `Studio Render Verified ${stats.assets.render_verified}/${stats.assets.downloaded_verified} (${rate}%)`
    : `스튜디오 렌더 검증 ${stats.assets.render_verified}/${stats.assets.downloaded_verified} (${rate}%)`;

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
  ghEl.innerHTML = stats.github_repos.map((r) => `
    <a class="repo-link" href="https://github.com/${esc(r.github_repo)}" target="_blank" rel="noopener">
      <span>${esc(BUCKET_LABELS[r.license_bucket] || r.license_bucket)}</span>
      <span class="mono-num">${fmtNum(r.asset_count)}</span>
    </a>`).join('');
}

function filterAndRankAssets() {
  const q = document.getElementById('search-input').value.trim();
  const parsed = parseNlQuery(q);
  const fCountry = document.getElementById('f-country').value || parsed.country || '';
  const fLicense = document.getElementById('f-license').value;
  const fFmt = document.getElementById('f-format').value.toLowerCase();
  const fPoly = Number(document.getElementById('f-poly').value || parsed.max_triangles || 0);
  const fTex = Number(document.getElementById('f-tex').value || parsed.min_texture_res || 0);
  const fStatus = state.view === 'verified' ? 'verified' : document.getElementById('f-status').value;
  const fComm = document.getElementById('f-commercial').checked || parsed.commercial_only;
  const sort = document.getElementById('f-sort').value;

  const scored = [];
  for (const a of state.assets) {
    if (state.category && a.category !== state.category) continue;
    if (fCountry && a.country !== fCountry) continue;
    if (parsed.region && !fCountry && a.region !== parsed.region) continue;
    if (fLicense && a.license_bucket !== fLicense) continue;
    if (fFmt && !(a.format || '').toLowerCase().includes(fFmt)) continue;
    if (fPoly > 0 && a.triangles > 0 && a.triangles > fPoly) continue;
    if (fTex > 0 && (a.texture_resolution || 0) < fTex) continue;
    if (fStatus && a.download_status !== fStatus) continue;
    if (fComm && a.commercial_use !== 'allowed') continue;
    if (parsed.no_attribution && a.attribution_required !== 'denied') continue;
    if (parsed.web_distribution_only && a.web_distribution !== 'allowed') continue;
    if (!fLicense && a.license_bucket === 'red_noncommercial' && q) continue;

    let kwScore = 0;
    if (parsed.keywords.length) {
      const hay = a._hay;
      for (const kw of parsed.keywords) {
        if (hay.includes(kw)) kwScore += 10;
      }
      if (kwScore === 0) continue;
    }

    const featBoost = (a.featured_rank && a.featured_rank < 100) ? (5000 - a.featured_rank * 50) : 0;
    const lowPolyPenalty = (a.triangles > 0 && a.triangles < 300 && a.category !== 'pbr_material') ? -300 : 0;
    const base = featBoost + lowPolyPenalty + (a.download_status === 'verified' ? 1000 : 0) + (a.github_status === 'published' ? 200 : 0) + (a.quality_score || 0) + kwScore;
    scored.push({ a, score: base });
  }

  if (sort === 'quality') {
    scored.sort((x, y) => (y.a.quality_score || 0) - (x.a.quality_score || 0));
  } else if (sort === 'triangles_asc') {
    scored.sort((x, y) => (x.a.triangles || 9e9) - (y.a.triangles || 9e9));
  } else if (sort === 'triangles_desc') {
    scored.sort((x, y) => (y.a.triangles || 0) - (x.a.triangles || 0));
  } else if (sort === 'name') {
    scored.sort((x, y) => (x.a.name || '').localeCompare(y.a.name || ''));
  } else {
    scored.sort((x, y) => y.score - x.score);
  }

  return { parsed, items: scored.map((x) => x.a) };
}

function renderAssetCards(items, containerEl) {
  if (!items.length) {
    containerEl.innerHTML = '<div style="grid-column:1/-1;padding:36px;text-align:center;background:var(--k-surface);color:var(--k-muted)">조건에 맞는 3D 에셋이 없습니다. 필터를 완화하거나 검색어를 변경해 보세요.</div>';
    return;
  }
  containerEl.innerHTML = items.map((a) => {
    const grade = (a.license_grade || 'RED').toLowerCase();
    const bucketLbl = BUCKET_LABELS[a.license_bucket] || a.license_bucket;
    const isFav = state.favorites.has(a.asset_id);
    const thumbHtml = a.preview_url
      ? `<img src="${esc(a.preview_url)}" alt="${esc(a.name)}" loading="lazy" />`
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
            <button type="button" class="fav-mini ${isFav ? 'on' : ''}" data-fav-id="${esc(a.asset_id)}" aria-label="즐겨찾기 전환">${isFav ? '저장됨' : '저장'}</button>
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
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const id = btn.dataset.favId;
      if (state.favorites.has(id)) state.favorites.delete(id);
      else state.favorites.add(id);
      saveLocalCollections();
      const on = state.favorites.has(id);
      btn.classList.toggle('on', on);
      btn.textContent = on ? '저장됨' : '저장';
      updateFavoritesCount();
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
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
      });
    });
  }
}

function loadAssets() {
  const { parsed, items } = filterAndRankAssets();
  const total = items.length;
  const start = (state.page - 1) * state.limit;
  const slice = items.slice(start, start + state.limit);

  document.getElementById('result-summary').textContent = `검색 결과 ${fmtNum(total)}건 (페이지 ${state.page})`;

  const pb = document.getElementById('parsed-bar');
  const chips = [];
  if (parsed.commercial_only) chips.push('상업적 이용 허용');
  if (parsed.no_attribution) chips.push('출처 표시 불필요 (CC0/PD)');
  if (parsed.web_distribution_only) chips.push('웹·WebXR 배포 허용');
  if (parsed.max_triangles) chips.push(`≤ ${fmtNum(parsed.max_triangles)} tris`);
  if (parsed.min_texture_res) chips.push(`≥ ${parsed.min_texture_res}px 텍스처`);
  if (parsed.country) chips.push(`국가: ${parsed.country}`);
  if (parsed.region) chips.push(`권역: ${parsed.region}`);
  if (chips.length) {
    pb.hidden = false;
    pb.innerHTML = `<strong>자연어 해석 조건:</strong> ${chips.map((c) => `<span class="tag-pill green">${esc(c)}</span>`).join('')}`;
  } else {
    pb.hidden = true;
  }

  renderAssetCards(slice, document.getElementById('asset-grid'));
  renderPager(total, state.page, state.limit);
}

function loadSources() {
  const reg = document.getElementById('sf-region').value;
  const dlOnly = document.getElementById('sf-dl-only').checked;
  const commOnly = document.getElementById('sf-comm-only').checked;

  const list = state.sources.filter((s) => {
    if (reg && s.region !== reg) return false;
    if (dlOnly && !s.download_verified) return false;
    if (commOnly && !s.commercial_verified) return false;
    return true;
  });

  const tbody = document.getElementById('sources-tbody');
  tbody.innerHTML = list.map((s) => {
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

function updateFavoritesCount() {
  document.getElementById('nav-count-fav').textContent = fmtNum(state.favorites.size);
}

function loadCollectionsView() {
  const bar = document.getElementById('collections-list');
  const favBtn = `<button type="button" class="col-tab ${state.activeCollectionId === null ? 'active' : ''}" data-cid="fav">즐겨찾기 (${state.favorites.size})</button>`;
  bar.innerHTML = favBtn + state.collections.map((c) => `
    <button type="button" class="col-tab ${state.activeCollectionId === c.collection_id ? 'active' : ''}" data-cid="${c.collection_id}">
      ${esc(c.name)} (${c.items.length})
    </button>`).join('');
  bar.querySelectorAll('.col-tab').forEach((b) => {
    b.addEventListener('click', () => {
      state.activeCollectionId = b.dataset.cid === 'fav' ? null : Number(b.dataset.cid);
      loadCollectionsView();
    });
  });

  let ids = [];
  if (state.activeCollectionId === null) {
    ids = [...state.favorites];
  } else {
    const col = state.collections.find((c) => c.collection_id === state.activeCollectionId);
    ids = col ? col.items : [];
  }
  const list = ids.map((id) => state.assetMap.get(id)).filter(Boolean);
  renderAssetCards(list, document.getElementById('collection-asset-grid'));

  const sel = document.getElementById('insp-col-select');
  sel.innerHTML = state.collections.map((c) => `<option value="${c.collection_id}">${esc(c.name)}</option>`).join('');
}

function loadQueueView() {
  document.getElementById('nav-count-queue').textContent = fmtNum(state.queue.length);
  document.getElementById('queue-tbody').innerHTML = state.queue.map((q) => `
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
function getVariantUrl(asset, tier) {
  const vs = asset.variants || [];
  const hit = vs.find((v) => v.tier === tier && v.download_url);
  if (hit) return hit.download_url;
  if (tier === 'DESKTOP') {
    const web = vs.find((v) => v.tier === 'WEB' && v.download_url);
    if (web) return web.download_url;
  }
  return '';
}

function openInspector(assetId) {
  const a = state.assetMap.get(assetId);
  if (!a) return;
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
  favBtn.textContent = state.favorites.has(a.asset_id) ? '즐겨찾기 해제' : '즐겨찾기';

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

  document.getElementById('insp-paths').textContent =
    `GITHUB REPO : ${a.github_repo || '미게시 (색인 전용)'}\nGITHUB PATH : ${a.github_path || '—'}\nSOURCE URL  : ${a.source_url || '—'}`;

  const vbody = document.getElementById('insp-variants-tbody');
  const variants = a.variants || [];
  const srcBytes = (variants.find((v) => v.tier === 'SOURCE') || {}).file_size || a.file_size || 0;
  if (variants.length) {
    vbody.innerHTML = variants.map((v) => {
      const pct = srcBytes > 0 && v.tier !== 'SOURCE' ? ` (${Math.round((v.file_size / srcBytes) * 100)}%)` : '';
      const dlHtml = v.download_url
        ? `<a href="${esc(v.download_url)}" class="btn-outline btn-xs" target="_blank" rel="noopener">받기</a>`
        : (v.tier === 'SOURCE' ? `<a href="${esc(a.source_url)}" class="btn-outline btn-xs" target="_blank" rel="noopener">원출처</a>` : '아카이브');
      return `
        <tr>
          <td><strong>${esc(v.tier)}</strong></td>
          <td class="mono-num">${esc(v.format)}</td>
          <td class="num">${fmtBytes(v.file_size)}${pct}</td>
          <td class="num">${fmtNum(v.triangles)}</td>
          <td class="num">${fmtNum(v.draw_calls)}</td>
          <td class="num">${v.texture_max_res ? v.texture_max_res + 'px' : '—'}</td>
          <td class="mono-num">${esc(v.compression)}</td>
          <td>${dlHtml}</td>
        </tr>`;
    }).join('');
  } else {
    vbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--k-muted)">메타데이터 색인 에셋입니다. 원본 제공처 링크에서 직접 내려받을 수 있습니다.</td></tr>';
  }

  document.getElementById('inspector-backdrop').hidden = false;
  switchViewerTab('3d');
  const v = initThreeViewer();
  v.setEnv(state.envPreset);

  document.querySelectorAll('#variant-switcher .seg-btn').forEach((b) => b.classList.toggle('active', b.dataset.tier === 'WEB'));
  const webUrl = getVariantUrl(a, 'WEB') || getVariantUrl(a, 'VR');
  if (a.download_status === 'verified' && webUrl) {
    v.loadModel(webUrl, 'WEB');
  } else {
    document.getElementById('viewer-hud').textContent = '메타데이터 색인 에셋 (원본 제공처 링크 참고)';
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
    imgEl.src = tab === 'turntable' ? (a.turntable_url || a.preview_url || '') : (a.preview_url || '');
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
    renderStats();
    loadAssets();
  });

  for (const id of ['sf-region', 'sf-dl-only', 'sf-comm-only']) {
    document.getElementById(id).addEventListener('change', loadSources);
  }

  document.getElementById('new-collection-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const inp = document.getElementById('new-col-name');
    const name = inp.value.trim();
    if (!name) return;
    const nextId = Math.max(0, ...state.collections.map((c) => c.collection_id)) + 1;
    state.collections.push({ collection_id: nextId, name, items: [] });
    saveLocalCollections();
    inp.value = '';
    toast('컬렉션을 생성했습니다 (브라우저 저장).');
    loadCollectionsView();
  });

  document.getElementById('btn-refresh-queue').addEventListener('click', loadQueueView);

  document.getElementById('btn-toggle-theme').addEventListener('click', () => {
    const html = document.documentElement;
    const next = html.dataset.mode === 'dark' ? 'light' : 'dark';
    html.dataset.mode = next;
    document.getElementById('btn-toggle-theme').textContent = next === 'dark' ? '밝은 화면' : '어두운 화면';
  });

  document.getElementById('btn-export-credits').addEventListener('click', async () => {
    await navigator.clipboard.writeText(state.creditsText || '');
    toast('전체 검증 에셋 CREDITS.txt를 클립보드에 복사했습니다.');
  });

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
      const u = getVariantUrl(state.currentAsset, b.dataset.tier);
      initThreeViewer().loadModel(u, b.dataset.tier);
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

  document.getElementById('insp-fav-btn').addEventListener('click', () => {
    if (!state.currentAsset) return;
    const id = state.currentAsset.asset_id;
    if (state.favorites.has(id)) state.favorites.delete(id);
    else state.favorites.add(id);
    saveLocalCollections();
    const on = state.favorites.has(id);
    document.getElementById('insp-fav-btn').textContent = on ? '즐겨찾기 해제' : '즐겨찾기';
    updateFavoritesCount();
    toast(on ? '즐겨찾기에 추가했습니다.' : '즐겨찾기에서 제거했습니다.');
  });

  document.getElementById('btn-add-col').addEventListener('click', () => {
    if (!state.currentAsset) return;
    const cid = Number(document.getElementById('insp-col-select').value);
    const col = state.collections.find((c) => c.collection_id === cid);
    if (!col) return;
    if (!col.items.includes(state.currentAsset.asset_id)) {
      col.items.push(state.currentAsset.asset_id);
      saveLocalCollections();
    }
    toast('선택한 컬렉션에 에셋을 추가했습니다.');
    loadCollectionsView();
  });

  document.getElementById('btn-queue-dl').addEventListener('click', () => {
    if (!state.currentAsset) return;
    window.open(state.currentAsset.github_url || state.currentAsset.source_url, '_blank', 'noopener');
  });

  document.getElementById('btn-download-web').addEventListener('click', () => {
    if (!state.currentAsset) return;
    const u = getVariantUrl(state.currentAsset, 'WEB') || getVariantUrl(state.currentAsset, 'VR') || state.currentAsset.source_url;
    if (u) window.open(u, '_blank', 'noopener');
  });

  const langBtn = document.getElementById('btn-lang-toggle');
  if (langBtn) {
    langBtn.addEventListener('click', () => {
      state.lang = state.lang === 'en' ? 'ko' : 'en';
      try { localStorage.setItem('owal_lang', state.lang); } catch (_) {}
      applyDashboardLang();
      renderStats();
      loadAssets();
    });
  }
}

function applyDashboardLang() {
  const isEn = state.lang === 'en';
  document.documentElement.lang = state.lang;
  const langBtn = document.getElementById('btn-lang-toggle');
  if (langBtn) langBtn.textContent = isEn ? 'KO 한국어' : 'EN English';
  const navMap = {
    catalog: isEn ? 'Asset Catalog' : '에셋 카탈로그',
    verified: isEn ? 'Verified & Optimized' : '검증·최적화 완료',
    sources: isEn ? 'Global Providers' : '글로벌 제공처',
    collections: isEn ? 'Favorites & Collections' : '즐겨찾기·컬렉션',
    queue: isEn ? 'Pipeline Log' : '수집·변환 대기열',
    demos: isEn ? 'Demo Worlds' : '실증 데모 월드',
  };
  document.querySelectorAll('.rail-nav .nav-item').forEach((btn) => {
    const span = btn.querySelector('span:first-child');
    if (span && navMap[btn.dataset.view]) span.textContent = navMap[btn.dataset.view];
  });
  const si = document.getElementById('search-input');
  if (si) {
    si.placeholder = isEn
      ? 'Natural language search: commercial Japanese traditional house, WebXR vehicle under 50K polys, attribution-free furniture...'
      : '자연어 검색 예: 상업적으로 사용 가능한 일본 전통 가옥, WebXR 5만 폴리곤 이하 차량, 출처 표시 없는 가구...';
  }
  const galLink = document.querySelector('[data-i18n="nav_gallery"]');
  if (galLink) galLink.textContent = isEn ? 'Gallery' : '스샷 갤러리';
  const crBtn = document.getElementById('btn-export-credits');
  if (crBtn) crBtn.textContent = isEn ? 'Copy Credits' : '출처 일괄 복사';
}

async function boot() {
  const pLang = new URLSearchParams(location.search).get('lang');
  let savedLang = null;
  try { savedLang = localStorage.getItem('owal_lang'); } catch (_) {}
  state.lang = (pLang === 'en' || pLang === 'ko')
    ? pLang
    : ((savedLang === 'en' || savedLang === 'ko') ? savedLang : ((navigator.language || '').toLowerCase().startsWith('ko') ? 'ko' : 'en'));
  loadLocalCollections();
  bindEvents();
  applyDashboardLang();

  async function loadSharded(urls, fallbackUrl) {
    if (Array.isArray(urls) && urls.length) {
      const parts = await Promise.all(urls.map((u) => fetch(u).then((r) => (r.ok ? r.json() : []))));
      return parts.flat();
    }
    return fetch(fallbackUrl).then((r) => (r.ok ? r.json() : [])).catch(() => []);
  }

  const manifest = await fetch('/data/assets_manifest.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const [stats, verifiedAssets, indexedAssets, sources, queue, creditsText] = await Promise.all([
    fetch('/data/stats.json').then((r) => r.json()),
    loadSharded(manifest?.verified, '/data/assets.json'),
    loadSharded(manifest?.indexed, '/data/assets_indexed.json'),
    fetch('/data/sources.json').then((r) => r.json()),
    fetch('/data/queue.json').then((r) => r.json()),
    fetch('/data/credits.txt').then((r) => r.text()),
  ]);
  const assets = [...verifiedAssets, ...indexedAssets];

  state.stats = stats;
  state.assets = assets.map((a) => {
    a._hay = [
      a.asset_id, a.name, a.name_ko, a.description, a.description_ko,
      a.category, a.subcategory, a.country, a.region, a.location,
      a.provider, a.license, a.license_bucket, (a.tags || []).join(' '),
    ].join(' ').toLowerCase();
    return a;
  });
  state.assetMap = new Map(state.assets.map((a) => [a.asset_id, a]));
  state.sources = sources;
  state.queue = queue;
  state.creditsText = creditsText;

  renderStats();
  updateFavoritesCount();
  loadAssets();
  loadCollectionsView();
  loadQueueView();
}

boot().catch((err) => {
  console.error(err);
  toast('카탈로그 로딩 오류: ' + err.message);
});
