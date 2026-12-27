const BUCKET_META = {
  all: { ko: '전체', en: 'All', repo: 'openworld-asset-library', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json' },
  kogl1: { ko: '공공누리 1유형', en: 'KOGL Type 1', repo: 'openworld-assets-kogl1', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-kogl1/main/catalog.json' },
  cc0: { ko: 'CC0', en: 'CC0', repo: 'openworld-assets-cc0', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc0/main/catalog.json' },
  cc_by: { ko: 'CC BY', en: 'CC BY', repo: 'openworld-assets-cc-by', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by/main/catalog.json' },
  public_domain: { ko: 'Public Domain', en: 'Public Domain', repo: 'openworld-assets-public-domain', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-public-domain/main/catalog.json' },
  cc_by_sa: { ko: 'CC BY-SA', en: 'CC BY-SA', repo: 'openworld-assets-cc-by-sa', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by-sa/main/catalog.json' },
};

const CAT_I18N = {
  architecture: { ko: '건축물', en: 'Architecture' },
  city_tile: { ko: '도시 타일', en: '3D City Tiles' },
  heritage: { ko: '문화유산', en: 'Cultural Heritage' },
  industrial: { ko: '산업시설', en: 'Industrial' },
  vehicle: { ko: '차량·우주선', en: 'Vehicles & Space' },
  nature: { ko: '자연환경', en: 'Nature' },
  furniture: { ko: '가구·실내', en: 'Furniture' },
  prop: { ko: '환경 소품', en: 'Props' },
  pbr_material: { ko: 'PBR 재질', en: 'PBR Materials' },
  hdri: { ko: 'HDRI 환경광', en: 'HDRI' },
};

const I18N = {
  ko: {
    pageTitle: 'OpenWorld Asset Library — 3D 에셋 갤러리',
    totalCount: (n) => `${n.toLocaleString()}개 라이선스 검증 에셋`,
    btnScene: '✨ AI 월드 조립',
    btnAiGuide: 'AI 에이전트용 프롬프트 복사',
    linkGithub: 'GitHub 허브 ↗',
    linkViewer: '3D 뷰어',
    searchPh: '이름, 한글명, 기관, 국가, 태그 검색 (예: 경복궁, 어차, 도쿄, Apollo, NASA…)',
    allCats: '모든 카테고리',
    allCountries: '모든 국가',
    sortFeatured: '추천·대표작순',
    sortTrisDesc: '폴리곤 높은순',
    sortTrisAsc: '폴리곤 낮은순',
    sortName: '이름순',
    resultCount: (shown, total) => `${total.toLocaleString()}개 중 ${shown.toLocaleString()}개 표시`,
    loadMore: (rem) => `더 보기 (${rem.toLocaleString()}개 남음)`,
    repoSuffix: 'GitHub 저장소 ↗',
    srcChip: '원출처',
    dtProvider: '제공기관',
    dtAuthor: '저작자',
    dtLicense: '라이선스',
    dtSource: '원출처',
    dtAttr: '출처 표기',
    modalGithub: 'GitHub 폴더 ↗',
    btnCopyAssetAi: '이 에셋 AI 적용 프롬프트 복사',
    btnCopyCredit: '출처 표기 복사',
    toastAiGuide: 'AI 에이전트용 라이브러리 프롬프트를 복사했습니다',
    toastAssetAi: '선택 에셋 AI 적용 프롬프트를 복사했습니다',
    toastCredit: '출처 표기 문구를 복사했습니다',
    toastScenePrompt: '플레이 가능 월드 조립 AI 프롬프트를 복사했습니다',
    toastSceneJson: '씬 매니페스트 JSON을 복사했습니다',
    sceneTitle: '✨ AI 월드 조립 빌더 (자연어 → 3D 씬 매칭)',
    sceneSub: '장면을 자연어로 설명하면 검증 카탈로그에서 즉시 재사용할 GLB를 매칭하고, 없는 에셋만 생성 목록으로 분리합니다.',
    scenePh: '예: 1992년 서울 변두리의 폐쇄된 비디오 대여점. 비가 내리는 밤. 낡은 선풍기와 브라운관 TV, VHS 진열대를 배치하고 뒤쪽에는 끝없이 이어지는 복도를 만들어줘.',
    sceneRun: '씬 에셋 매칭',
    sceneMatchedH: '카탈로그 즉시 재사용 에셋 (생성 비용 0원)',
    sceneGapH: '카탈로그 미보유 — AI 3D 생성 권장 대상',
    sceneNoGap: '핵심 요소가 모두 카탈로그에서 매칭되었습니다! 추가 3D 생성 없이 바로 조립 가능합니다.',
    sceneCopyPrompt: '플레이 가능 월드 조립 AI 프롬프트 복사',
    sceneCopyJson: '씬 매니페스트 JSON 복사',
    statMatched: (n) => `카탈로그 재사용 ${n}종`,
    statGap: (n) => `추가 생성 필요 ${n}종`,
    statAtmos: (a) => `분위기: ${a}`,
  },
  en: {
    pageTitle: 'OpenWorld Asset Library — Global Open 3D Asset Gallery',
    totalCount: (n) => `${n.toLocaleString()} License-Verified Assets`,
    btnScene: '✨ AI World Builder',
    btnAiGuide: 'Copy AI Agent Prompt',
    linkGithub: 'GitHub Hub ↗',
    linkViewer: '3D Viewer',
    searchPh: 'Search English/Korean title, museum, country, tags (e.g. Palace, Apollo, Tokyo, Payphone…)',
    allCats: 'All Categories',
    allCountries: 'All Countries',
    sortFeatured: 'Featured Showcase',
    sortTrisDesc: 'Most Polygons',
    sortTrisAsc: 'Lowest Polygons',
    sortName: 'Name (A–Z)',
    resultCount: (shown, total) => `Showing ${shown.toLocaleString()} of ${total.toLocaleString()}`,
    loadMore: (rem) => `Load More (${rem.toLocaleString()} remaining)`,
    repoSuffix: 'GitHub Repo ↗',
    srcChip: 'Source',
    dtProvider: 'Provider',
    dtAuthor: 'Author',
    dtLicense: 'License',
    dtSource: 'Source URL',
    dtAttr: 'Attribution',
    modalGithub: 'GitHub Folder ↗',
    btnCopyAssetAi: 'Copy AI Prompt for This Asset',
    btnCopyCredit: 'Copy Attribution',
    toastAiGuide: 'Copied AI Agent library prompt to clipboard',
    toastAssetAi: 'Copied single-asset AI integration prompt',
    toastCredit: 'Copied attribution string',
    toastScenePrompt: 'Copied Playable World Assembly AI Prompt',
    toastSceneJson: 'Copied Scene Manifest JSON',
    sceneTitle: '✨ AI World Builder (Natural Language → 3D Scene Plan)',
    sceneSub: 'Describe any 3D world in plain language. Matches verified catalog GLBs first ($0 generation cost) and flags only missing gap assets.',
    scenePh: 'e.g. An abandoned 1992 Seoul suburban video rental shop on a rainy night, with a worn fan, CRT TV, VHS shelves, payphone outside, and an endless backrooms corridor behind.',
    sceneRun: 'Match Scene Assets',
    sceneMatchedH: 'Matched Verified Catalog Assets (Zero Generation Cost)',
    sceneGapH: 'Missing Gap Assets (Generate Only What Is Needed)',
    sceneNoGap: 'All major scene elements matched in the catalog — ready to assemble directly!',
    sceneCopyPrompt: 'Copy Playable World AI Prompt',
    sceneCopyJson: 'Copy Scene Manifest JSON',
    statMatched: (n) => `${n} Catalog Assets Matched`,
    statGap: (n) => `${n} Gap Assets to Generate`,
    statAtmos: (a) => `Atmosphere: ${a}`,
  },
};

const SCENE_PRESETS = [
  {
    koLabel: '1992 서울 비디오 대여점 & 백룸',
    enLabel: '1992 Seoul Video Shop & Backrooms',
    koPrompt: '1992년 서울 변두리의 폐쇄된 비디오 대여점. 비가 내리는 밤. 낡은 선풍기와 브라운관 TV, VHS 진열대, 공중전화기를 배치하고 뒤쪽에는 끝없이 이어지는 복도를 만들어줘.',
    enPrompt: 'An abandoned 1992 Seoul suburban video rental shop on a rainy night. Place a worn fan, CRT TV, VHS shelves, retro payphone outside, fluorescent lights, and an endless industrial backrooms corridor behind.',
  },
  {
    koLabel: '경복궁·사직단 달빛 궁궐 마당',
    enLabel: 'Moonlit Korean Royal Palace',
    koPrompt: '달빛이 비치는 밤의 조선 궁궐 마당. 경복궁 경회루와 창덕궁 인정전, 사직단 대문, 소나무 숲과 전통 석등을 배치해줘.',
    enPrompt: 'A moonlit Joseon royal palace courtyard at night featuring Changdeokgung Injeongjeon, Gyeongbokgung Gyeonghoeru, Sajikdan Gate, pine trees, and stone lanterns.',
  },
  {
    koLabel: '도쿄 신주쿠 비 내리는 밤거리',
    enLabel: 'Rainy Tokyo Shinjuku Night',
    koPrompt: '비가 내리는 도쿄 신주쿠 밤거리. 고층 빌딩 도시 타일과 젖은 아스팔트 바닥, 가로등, 공중전화기, 보안 카메라를 배치해줘.',
    enPrompt: 'Rainy night street in Tokyo Shinjuku with real PLATEAU skyscraper city tiles, wet asphalt PBR road, street lamps, payphone, and CCTV cameras.',
  },
  {
    koLabel: '중세 유럽 성채와 안개 낀 숲',
    enLabel: 'Foggy Medieval Castle & Forest',
    koPrompt: '안개가 깔린 유럽 중세 성채 마당. 대포와 성벽, 침엽수 소나무 숲, 바위와 고대 대리석 조각상을 배치해줘.',
    enPrompt: 'Foggy medieval European fortress courtyard with cannons, pine forest trees, mossy rocks, and classical marble museum statues.',
  },
];

const SCENE_CONCEPTS = [
  {
    id: 'korean_palace', zone: 'hero_architecture',
    ko: '한국 전통 궁궐·전각', en: 'Korean Royal Palace',
    triggers: ['경복궁', '창덕궁', '사직단', '궁궐', '한옥', '조선', '전통', 'palace', 'gyeongbokgung', 'changdeokgung', 'sajikdan', 'joseon', 'hanok'],
    kws: ['injeongjeon', 'gyeonghoeru', 'sajikdan', 'gwanghwamun', 'heunginjimun', 'gyullimdang'],
  },
  {
    id: 'tokyo_city', zone: 'environment_shell',
    ko: '도쿄·현대 도심 타일', en: 'Tokyo / Urban 3D City Tile',
    triggers: ['도쿄', '신주쿠', '시부야', '빌딩', '도심', '밤거리', '도시', 'tokyo', 'shinjuku', 'shibuya', 'skyscraper', 'plateau', 'city'],
    kws: ['jp_plateau_tokyo_533945', 'jp_plateau_tokyo_533935', 'jp_plateau_tokyo_533946', 'plateau'],
  },
  {
    id: 'medieval_castle', zone: 'hero_architecture',
    ko: '중세 성채·요새·대포', en: 'Medieval Fortress & Cannons',
    triggers: ['중세', '성채', '성벽', '요새', '대포', '유럽', 'medieval', 'castle', 'fortress', 'fort', 'cannon'],
    kws: ['pirate_fort', 'cannon_01', 'colonna_castle', 'alc_zar', 'castle'],
  },
  {
    id: 'backrooms_shell', zone: 'environment_shell',
    ko: '폐산업·백룸 복도 구조물', en: 'Backrooms / Industrial Shell',
    triggers: ['복도', '백룸', '폐쇄', '폐공장', '폐병원', '산업', '창고', 'corridor', 'backrooms', 'abandoned', 'factory', 'industrial', 'warehouse'],
    kws: ['modular_factory_facade', 'mounted_fluorescent_lights', 'wetfloorsign_01', 'rollershutter_door', 'security_camera_01'],
  },
  {
    id: 'retro_90s', zone: 'hero_prop',
    ko: '1990년대 공중전화·금전등록기·카세트', en: '1990s Payphone, Cash Register & Cassette',
    triggers: ['1992', '1990', '서울', '변두리', '비디오', '공중전화', '레트로', '카세트', '대여점', 'seoul', '90s', 'payphone', 'video', 'retro', 'cassette', 'shop'],
    kws: ['korean_public_payphone_01', 'cashregister_01', 'portable_cassette_player', 'cassette_player', 'boombox'],
  },
  {
    id: 'crt_tv', zone: 'interior_hero_prop',
    ko: '브라운관 TV (CRT)', en: 'Retro CRT Television',
    triggers: ['브라운관', 'tv', '티비', '텔레비전', 'crt', 'television'],
    kws: ['television_01', 'crt_tv', 'television'],
  },
  {
    id: 'vintage_fan', zone: 'interior_prop',
    ko: '낡은 선풍기 / 환기팬', en: 'Worn Electric Fan',
    triggers: ['선풍기', '환풍기', 'worn fan', 'electric fan', 'vintage fan'],
    kws: ['electric_fan', 'desk_fan', 'standing_fan'],
  },
  {
    id: 'shelves_racks', zone: 'interior_furniture',
    ko: '진열대 / 철제 선반 / 데스크', en: 'Display Shelves / Metal Rack / Counter',
    triggers: ['vhs', '진열대', '선반', '책장', '캐비닛', 'shelf', 'shelves', 'rack', 'cabinet', 'bookcase'],
    kws: ['steel_frame_shelves_03', 'worn_metal_rack', 'wooden_bookshelf_worn', 'drawer_cabinet', 'metal_office_desk'],
  },
  {
    id: 'street_lights', zone: 'lighting_prop',
    ko: '가로등 / 형광등 / 석등 조명', en: 'Street Lamps / Fluorescent / Lanterns',
    triggers: ['밤', '야간', '가로등', '조명', '형광등', '석등', '네온', 'night', 'lamp', 'fluorescent', 'lantern', 'light'],
    kws: ['street_lamp_01', 'mounted_fluorescent_lights', 'caged_hanging_light', 'lantern_01', 'industrial_wall_lamp'],
  },
  {
    id: 'nature_forest', zone: 'nature_dressing',
    ko: '소나무 숲·바위·식생', en: 'Pine Forest, Rocks & Foliage',
    triggers: ['숲', '소나무', '나무', '바위', '마당', 'forest', 'pine', 'tree', 'rock', 'boulder'],
    kws: ['pine_tree_01', 'pine_sapling_medium', 'boulder', 'rock'],
  },
  {
    id: 'statues', zone: 'hero_prop',
    ko: '박물관 대리석 조각상', en: 'Classical Marble Museum Statues',
    triggers: ['조각상', '대리석', '박물관', '동상', 'statue', 'bust', 'sculpture', 'marble'],
    kws: ['bust_of_augustus', 'venus_de_milo', 'sleeping_venus', 'george_washington'],
  },
  {
    id: 'pbr_surfaces', zone: 'pbr_material',
    ko: '젖은 아스팔트·백룸 카펫·균열 콘크리트 PBR', en: 'Wet Asphalt / Backrooms Carpet / Cracked Concrete PBR',
    triggers: ['비', '젖은', '아스팔트', '바닥', '벽돌', '콘크리트', '복도', '백룸', 'rain', 'wet', 'asphalt', 'brick', 'concrete', 'road', 'backrooms'],
    kws: ['acg_carpet016', 'ph_tex_cracked_concrete_wall', 'acg_asphalt031', 'acg_road012a', 'acg_bricks113a'],
  },
];

const BESPOKE_GAPS = [
  {
    triggers: ['vhs', '비디오 대여', '비디오테이프', 'video rental'],
    ko: '1990년대 한국어 VHS 비디오 테이프 박스 세트 & 대여 분류 라벨',
    en: '1990s Korean VHS cassette tape box set & rental shelf genre labels',
  },
  {
    triggers: ['비디오 대여점', 'video rental', '간판', '네온'],
    ko: '1992년 레트로 한글 비디오 대여점 네온·아크릴 간판',
    en: '1992 retro Korean neon / acrylic video rental shopfront sign',
  },
  {
    triggers: ['끝없이 이어지는 복도', 'endless', '백룸', 'backrooms'],
    ko: '절차적 무한 반복 복도 베이 모듈 (Three.js InstancedMesh + 깜빡이는 형광등 험)',
    en: 'Procedural repeating corridor bay module (Three.js InstancedMesh + flickering light hum)',
  },
];

const PAGE_SIZE = 48;
let allAssets = [];
let filtered = [];
let visibleCount = PAGE_SIZE;
let currentLicense = 'all';
let currentAsset = null;
let currentLang = 'ko';
let lastScenePlan = null;

const $ = (id) => document.getElementById(id);

function detectInitialLang() {
  const params = new URLSearchParams(location.search);
  const ql = (params.get('lang') || '').toLowerCase();
  if (ql === 'ko' || ql === 'en') return ql;
  try {
    const saved = localStorage.getItem('owal_lang');
    if (saved === 'ko' || saved === 'en') return saved;
  } catch {}
  return (navigator.language || '').toLowerCase().startsWith('ko') ? 'ko' : 'en';
}

function t(key, ...args) {
  const pack = I18N[currentLang] || I18N.en;
  const v = pack[key];
  return typeof v === 'function' ? v(...args) : (v ?? key);
}

function bucketLabel(bucket) {
  const m = BUCKET_META[bucket] || {};
  return m[currentLang] || m.en || bucket;
}

function catLabel(cat) {
  const m = CAT_I18N[cat];
  return m ? (m[currentLang] || m.en) : cat;
}

function localizeProvider(provider) {
  if (currentLang === 'ko' || !provider) return provider || '';
  const p = String(provider);
  if (p.includes('국가유산청') && p.includes('data.go.kr')) return 'Korea Heritage Service (data.go.kr)';
  if (p.includes('한국문화정보원') || p.includes('문화포털')) return 'Korea Culture Info Service (KOGL1)';
  if (p.includes('국가유산청')) return 'Korea Heritage Service (KOGL1)';
  if (p.includes('한국수목원정원관리원')) return 'Korea Arboreta & Gardens Institute';
  return p;
}

function localizeTitle(a) {
  if (currentLang === 'ko') return a.name_ko || a.name;
  let en = (a.name || a.name_ko || '').trim();
  en = en.replace(/^Korea Culture 3D(?: Asset)? \(\d+\)\s*-\s*/i, '');
  en = en.replace(/\s*\((\d{7,9})\)$/, '');
  return en || a.name_ko || a.asset_id;
}

function fmtTris(n) {
  if (!n) return '—';
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M tris`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}K tris`;
  return `${n} tris`;
}

function fmtBytes(b) {
  if (!b) return '';
  if (b >= 1048576) return `${(b / 1048576).toFixed(1)} MB`;
  return `${Math.round(b / 1024)} KB`;
}

function showToast(msg) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove('show'), 2200);
}

async function copyText(text, okMsg) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(okMsg);
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
    showToast(okMsg);
  }
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function applyLanguageUI() {
  document.documentElement.lang = currentLang;
  document.title = t('pageTitle');

  document.querySelectorAll('#langSwitch .lang-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lang === currentLang);
  });

  $('btnOpenSceneBuilder').textContent = t('btnScene');
  $('btnCopyAiGuide').textContent = t('btnAiGuide');
  $('linkGithubHub').textContent = t('linkGithub');
  $('linkViewer3d').textContent = t('linkViewer');
  $('searchInput').placeholder = t('searchPh');
  $('btnCopyAssetAi').textContent = t('btnCopyAssetAi');
  $('btnCopyCredit').textContent = t('btnCopyCredit');

  // Scene builder modal labels
  $('sceneModalTitle').textContent = t('sceneTitle');
  $('sceneModalSub').textContent = t('sceneSub');
  $('scenePromptInput').placeholder = t('scenePh');
  $('btnRunScenePlan').textContent = t('sceneRun');
  $('sceneMatchedHeading').textContent = t('sceneMatchedH');
  $('sceneGapHeading').textContent = t('sceneGapH');
  $('btnCopyScenePrompt').textContent = t('sceneCopyPrompt');
  $('btnCopySceneJson').textContent = t('sceneCopyJson');

  // License tab labels
  document.querySelectorAll('[data-tab-label]').forEach((el) => {
    el.textContent = bucketLabel(el.getAttribute('data-tab-label'));
  });

  if (allAssets.length) {
    $('totalCount').textContent = t('totalCount', allAssets.length);
    populateSelects(true);
    applyFilters(false);
    if (currentAsset) openModal(currentAsset.asset_id);
  }
  renderScenePresets();
  if (lastScenePlan && !$('sceneModal').hidden) {
    renderScenePlanResult(lastScenePlan);
  }
}

function populateSelects(preserveSelection = false) {
  const catSel = $('categorySelect');
  const ctySel = $('countrySelect');
  const sortSel = $('sortSelect');
  const prevCat = preserveSelection ? catSel.value : 'all';
  const prevCty = preserveSelection ? ctySel.value : 'all';
  const prevSort = preserveSelection ? sortSel.value : 'tier';

  const cats = [...new Set(allAssets.map((a) => a.category).filter(Boolean))].sort();
  const countries = [...new Set(allAssets.map((a) => a.country).filter(Boolean))].sort();

  catSel.innerHTML = `<option value="all">${esc(t('allCats'))}</option>` +
    cats.map((c) => `<option value="${esc(c)}">${esc(catLabel(c))}</option>`).join('');
  ctySel.innerHTML = `<option value="all">${esc(t('allCountries'))}</option>` +
    countries.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
  sortSel.innerHTML = `
    <option value="tier">${esc(t('sortFeatured'))}</option>
    <option value="tris_desc">${esc(t('sortTrisDesc'))}</option>
    <option value="tris_asc">${esc(t('sortTrisAsc'))}</option>
    <option value="name">${esc(t('sortName'))}</option>
  `;

  if (prevCat) catSel.value = prevCat;
  if (prevCty) ctySel.value = prevCty;
  if (prevSort) sortSel.value = prevSort;

  const counts = { all: allAssets.length, kogl1: 0, cc0: 0, cc_by: 0, public_domain: 0, cc_by_sa: 0 };
  for (const a of allAssets) {
    if (counts[a.license_bucket] !== undefined) counts[a.license_bucket]++;
  }
  document.querySelectorAll('[data-count]').forEach((el) => {
    const k = el.getAttribute('data-count');
    el.textContent = (counts[k] ?? 0).toLocaleString();
  });
  $('totalCount').textContent = t('totalCount', allAssets.length);
}

function updateQuickLinks() {
  const m = BUCKET_META[currentLicense] || BUCKET_META.all;
  const repoUrl = `https://github.com/totokim222111/${m.repo}`;
  $('repoQuicklinks').innerHTML = `
    <a href="${repoUrl}" target="_blank" rel="noopener">${esc(bucketLabel(currentLicense))} ${esc(t('repoSuffix'))}</a>
    <a href="${m.catalog}" target="_blank" rel="noopener">catalog.json ↗</a>
  `;
}

function featuredComparator(a, b) {
  // 1. Hand-curated showcase heroes (Row 1-3) always come first!
  const fa = a.featured_rank || 9999;
  const fb = b.featured_rank || 9999;
  if (fa !== fb) return fa - fb;

  // 2. Demote trivial ultra-low-poly primitives (<300 tris, non-PBR) below real models
  const lowA = (a.triangles || 0) < 300 && a.category !== 'pbr_material' ? 1 : 0;
  const lowB = (b.triangles || 0) < 300 && b.category !== 'pbr_material' ? 1 : 0;
  if (lowA !== lowB) return lowA - lowB;

  // 3. Tier S > A > B, then quality_score, then geometric richness
  const tierRank = { S: 0, A: 1, B: 2 };
  const ta = tierRank[a.asset_tier] ?? 9;
  const tb = tierRank[b.asset_tier] ?? 9;
  if (ta !== tb) return ta - tb;

  const qa = a.quality_score || 0;
  const qb = b.quality_score || 0;
  if (qb !== qa) return qb - qa;

  return (b.triangles || 0) - (a.triangles || 0);
}

function applyFilters(resetPage = true) {
  const q = $('searchInput').value.trim().toLowerCase();
  const cat = $('categorySelect').value;
  const country = $('countrySelect').value;
  const sort = $('sortSelect').value;

  filtered = allAssets.filter((a) => {
    if (currentLicense !== 'all' && a.license_bucket !== currentLicense) return false;
    if (cat !== 'all' && a.category !== cat) return false;
    if (country !== 'all' && a.country !== country) return false;
    if (q) {
      const hay = `${a.asset_id} ${a.name} ${a.name_ko} ${a.provider} ${a.country} ${a.category} ${(a.tags || []).join(' ')}`.toLowerCase();
      for (const tok of q.split(/\s+/)) {
        if (tok && !hay.includes(tok)) return false;
      }
    }
    return true;
  });

  if (sort === 'tris_desc') {
    filtered.sort((a, b) => (b.triangles || 0) - (a.triangles || 0));
  } else if (sort === 'tris_asc') {
    filtered.sort((a, b) => (a.triangles || 0) - (b.triangles || 0));
  } else if (sort === 'name') {
    filtered.sort((a, b) => localizeTitle(a).localeCompare(localizeTitle(b), currentLang));
  } else {
    filtered.sort(featuredComparator);
  }

  if (resetPage) visibleCount = PAGE_SIZE;
  renderGrid();
  updateQuickLinks();
}

function renderCard(a) {
  const badgeLabel = bucketLabel(a.license_bucket);
  const title = localizeTitle(a);
  const prov = localizeProvider(a.provider);
  const sizeStr = fmtBytes(a.web_size || a.vr_size);
  const specStr = `${fmtTris(a.triangles)}${sizeStr ? ' · ' + sizeStr : ''}`;
  const links = [];
  if (a.github_url) links.push(`<a class="link-chip" href="${esc(a.github_url)}" target="_blank" rel="noopener">GitHub ↗</a>`);
  if (a.web_glb_url) links.push(`<a class="link-chip dl" href="${esc(a.web_glb_url)}" target="_blank" rel="noopener">WEB GLB</a>`);
  if (a.source_url) links.push(`<a class="link-chip" href="${esc(a.source_url)}" target="_blank" rel="noopener">${esc(t('srcChip'))}</a>`);

  return `
    <article class="card" data-id="${esc(a.asset_id)}">
      <div class="card-thumb" data-open="${esc(a.asset_id)}">
        <img src="${esc(a.preview_url)}" alt="${esc(title)}" loading="lazy" decoding="async" />
        <span class="badge badge-${esc(a.license_bucket)}">${esc(badgeLabel)}</span>
      </div>
      <div class="card-body">
        <h3 class="card-title" data-open="${esc(a.asset_id)}" title="${esc(title)}">${esc(title)}</h3>
        <p class="card-sub">
          <span title="${esc(prov)}">${esc(prov)}</span>
          <span>${esc(specStr)}</span>
        </p>
        <div class="card-links">${links.join('')}</div>
      </div>
    </article>
  `;
}

function renderGrid() {
  const slice = filtered.slice(0, visibleCount);
  $('resultCount').textContent = t('resultCount', slice.length, filtered.length);
  $('assetGrid').innerHTML = slice.map(renderCard).join('');
  const wrap = $('loadMoreWrap');
  if (filtered.length > visibleCount) {
    wrap.hidden = false;
    $('btnLoadMore').textContent = t('loadMore', filtered.length - visibleCount);
  } else {
    wrap.hidden = true;
  }
}

function openModal(assetId) {
  const a = allAssets.find((x) => x.asset_id === assetId);
  if (!a) return;
  currentAsset = a;
  const title = localizeTitle(a);
  const altTitle = currentLang === 'ko' ? a.name : a.name_ko;
  $('modalTitle').textContent = title;
  $('modalSub').textContent = altTitle && altTitle !== title ? `${altTitle} · ${a.asset_id}` : a.asset_id;
  $('modalHero').src = a.preview_url;
  $('modalHero').alt = title;

  if (a.turntable_url) {
    $('turntableBox').hidden = false;
    $('modalTurntable').src = a.turntable_url;
  } else {
    $('turntableBox').hidden = true;
  }

  $('modalPills').innerHTML = [
    `<span class="pill">${esc(bucketLabel(a.license_bucket))}</span>`,
    `<span class="pill">${esc(catLabel(a.category))}</span>`,
    `<span class="pill">${esc(a.country || 'INTL')}</span>`,
    `<span class="pill">${esc(fmtTris(a.triangles))}</span>`,
  ].join('');

  $('modalMeta').innerHTML = `
    <dt>${esc(t('dtProvider'))}</dt><dd>${esc(localizeProvider(a.provider))}</dd>
    <dt>${esc(t('dtAuthor'))}</dt><dd>${esc(a.author || localizeProvider(a.provider))}</dd>
    <dt>${esc(t('dtLicense'))}</dt><dd><a href="${esc(a.license_url || '#')}" target="_blank" rel="noopener">${esc(a.license)} ↗</a></dd>
    <dt>${esc(t('dtSource'))}</dt><dd><a href="${esc(a.source_url || '#')}" target="_blank" rel="noopener">${esc(a.source_url)} ↗</a></dd>
    <dt>${esc(t('dtAttr'))}</dt><dd>${esc(a.attribution || '—')}</dd>
  `;

  const btns = [];
  if (a.github_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.github_url)}" target="_blank" rel="noopener">${esc(t('modalGithub'))}</a>`);
  if (a.web_glb_url) btns.push(`<a class="btn btn-primary" href="${esc(a.web_glb_url)}" target="_blank" rel="noopener">WEB GLB (${fmtBytes(a.web_size)})</a>`);
  if (a.vr_glb_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.vr_glb_url)}" target="_blank" rel="noopener">VR GLB (${fmtBytes(a.vr_size)})</a>`);
  if (a.license_md_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.license_md_url)}" target="_blank" rel="noopener">LICENSE.md ↗</a>`);
  $('modalLinks').innerHTML = btns.join('');

  $('assetModal').hidden = false;
  document.body.style.overflow = 'hidden';
}

function closeModal() {
  $('assetModal').hidden = true;
  if ($('sceneModal').hidden) document.body.style.overflow = '';
  currentAsset = null;
}

function buildAiGuidePrompt() {
  const m = BUCKET_META[currentLicense] || BUCKET_META.all;
  if (currentLang === 'en') {
    return `Use OpenWorld Asset Library as an external license-verified 3D asset library for my project.
- Catalog JSON: ${m.catalog}
- Visual Gallery & AI World Builder: https://openworld-assets.pages.dev/?lang=en
1. Search the JSON catalog first for verified assets matching my scene requirements (prefer CC0, Public Domain, KOGL Type 1, or CC BY for commercial builds).
2. Download each selected asset's web_glb_url (or vr_glb_url for WebXR/Quest 2) and assemble it in the scene; generate ONLY missing bespoke gap assets.
3. Automatically append every used asset's attribution, license, license_url, and source_url into CREDITS.txt.`;
  }
  return `OpenWorld Asset Library를 내 프로젝트의 3D 에셋 라이브러리로 사용해 줘.
- 카탈로그 JSON: ${m.catalog}
- 웹 갤러리 & AI 월드 조립 빌더: https://openworld-assets.pages.dev/
1. 내 프로젝트 조건에 맞는 에셋을 카탈로그에서 먼저 검색·재사용하고, 카탈로그에 없는 고유 소품만 생성 대상으로 분리해 줘.
2. 선택한 에셋의 web_glb_url(또는 WebXR/Quest용 vr_glb_url)을 내려받아 프로젝트 씬에 배치해 줘.
3. 사용한 모든 에셋의 attribution, license, license_url, source_url을 CREDITS.txt에 자동 기록해 줘.`;
}

function buildSingleAssetPrompt(a) {
  if (currentLang === 'en') {
    return `Integrate this license-verified 3D asset from OpenWorld Asset Library into my project:
- Asset ID: ${a.asset_id} (${localizeTitle(a)})
- WEB GLB: ${a.web_glb_url || a.github_url}
- VR GLB: ${a.vr_glb_url || a.web_glb_url || a.github_url}
- License: ${a.license} (${a.license_url})
- Attribution (required in CREDITS.txt): ${a.attribution} | Source: ${a.source_url}`;
  }
  return `OpenWorld Asset Library의 아래 검증 3D 에셋을 내 프로젝트에 다운로드해서 적용해 줘.
- Asset ID: ${a.asset_id} (${a.name_ko || a.name})
- WEB GLB: ${a.web_glb_url || a.github_url}
- VR GLB: ${a.vr_glb_url || a.web_glb_url || a.github_url}
- 라이선스: ${a.license} (${a.license_url})
- 출처 표기(CREDITS.txt 추가 필수): ${a.attribution} | Source: ${a.source_url}`;
}

/* ==================== Natural Language -> Playable 3D Scene Builder ==================== */
function renderScenePresets() {
  const el = $('scenePresets');
  if (!el) return;
  el.innerHTML = SCENE_PRESETS.map((p, idx) =>
    `<button type="button" class="preset-chip" data-preset="${idx}">${esc(currentLang === 'ko' ? p.koLabel : p.enLabel)}</button>`
  ).join('');
  el.querySelectorAll('.preset-chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      const p = SCENE_PRESETS[Number(btn.dataset.preset)];
      if (!p) return;
      $('scenePromptInput').value = currentLang === 'ko' ? p.koPrompt : p.enPrompt;
      runScenePlan();
    });
  });
}

function matchKeywordWordBoundary(asset, kw) {
  const kwn = kw.replace(/_/g, ' ').toLowerCase();
  const aid = (asset.asset_id || '').toLowerCase();
  if (aid.includes(kw.toLowerCase())) return true;
  const hay = `${asset.name} ${asset.name_ko} ${asset.category} ${(asset.tags || []).join(' ')}`.toLowerCase();
  if (/[가-힣]/.test(kwn)) return hay.includes(kwn);
  const norm = hay.replace(/[^a-z0-9]+/g, ' ');
  const re = new RegExp(`(?:^| )${kwn.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?: |$)`);
  return re.test(norm);
}

function planSceneClient(promptText, targetRuntime) {
  const ql = promptText.trim().toLowerCase();
  const isRain = ['비', '빗물', 'rain', 'wet'].some((k) => ql.includes(k));
  const isNight = ['밤', '야간', '달빛', '네온', 'night', 'moon', 'neon'].some((k) => ql.includes(k));
  const isFog = ['안개', '백룸', '폐쇄', 'fog', 'backrooms', 'abandoned'].some((k) => ql.includes(k));
  const atmosLabel = [
    isNight ? (currentLang === 'ko' ? '야간' : 'Night') : (currentLang === 'ko' ? '주간/황혼' : 'Day/Dusk'),
    isRain ? (currentLang === 'ko' ? '비·젖은 반사' : 'Rain & Wet Reflections') : null,
    isFog ? (currentLang === 'ko' ? '안개·리미널' : 'Fog / Liminal') : null,
  ].filter(Boolean).join(' · ');

  let triggered = SCENE_CONCEPTS.filter((c) => c.triggers.some((tr) => ql.includes(tr)));
  if (!triggered.length) {
    const toks = (ql.match(/[a-z0-9가-힣_-]{2,}/g) || []).slice(0, 6);
    triggered = [{ id: 'custom', zone: 'hero_prop', ko: '장면 키워드 매칭', en: 'Scene Keyword Match', kws: toks }];
  }

  const seen = new Set();
  const matched = [];
  const gaps = [];

  for (const concept of triggered) {
    const scored = [];
    for (const a of allAssets) {
      if (seen.has(a.asset_id)) continue;
      if ((a.triangles || 0) < 200 && a.category !== 'pbr_material') continue;
      let sc = 0;
      for (const kw of concept.kws) {
        if (matchKeywordWordBoundary(a, kw)) sc += 15;
      }
      if (sc > 0) {
        if ((a.featured_rank || 9999) < 100) sc += 8;
        if (a.asset_tier === 'S') sc += 4;
        scored.push({ a, sc });
      }
    }
    scored.sort((x, y) => y.sc - x.sc || featuredComparator(x.a, y.a));
    const picks = scored.slice(0, 2).map((x) => x.a);
    if (picks.length) {
      for (const a of picks) {
        if (matched.length >= 14) break;
        seen.add(a.asset_id);
        matched.push({ concept, asset: a });
      }
    } else {
      gaps.push({ ko: concept.ko, en: concept.en });
    }
  }

  const gapSet = new Set(gaps.map((g) => g.ko));
  for (const bg of BESPOKE_GAPS) {
    if (bg.triggers.some((tr) => ql.includes(tr)) && !gapSet.has(bg.ko)) {
      gaps.push({ ko: bg.ko, en: bg.en });
    }
  }

  return { prompt: promptText.trim(), target: targetRuntime, atmosLabel, matched, gaps };
}

function buildSceneAssemblyPrompt(plan) {
  const tier = plan.target === 'vr' ? 'VR' : 'WEB';
  const assetLines = plan.matched.map(({ concept, asset }) => {
    const url = tier === 'VR' ? (asset.vr_glb_url || asset.web_glb_url) : (asset.web_glb_url || asset.vr_glb_url);
    return `- [${concept.zone}] ${asset.asset_id} (${localizeTitle(asset)}) | ${asset.license} | ${tier} GLB: ${url} | Credit: ${asset.attribution}`;
  }).join('\n');
  const gapLines = plan.gaps.length
    ? plan.gaps.map((g) => `- ${currentLang === 'ko' ? g.ko : g.en}`).join('\n')
    : (currentLang === 'ko' ? '- 없음 (전량 카탈로그 재사용 가능)' : '- None (100% catalog reuse)');

  if (currentLang === 'en') {
    return `Build a playable Three.js${tier === 'VR' ? ' / WebXR (Quest 2)' : ''} 3D world from this scene brief using OpenWorld Asset Library first to avoid redundant 3D generation:

Scene Brief:
"${plan.prompt}"
Atmosphere & Lighting: ${plan.atmosLabel}

1. Reuse These Verified OpenWorld Catalog GLBs (Download & Place First):
${assetLines}

2. Missing Gap Assets (Generate ONLY these via Tripo / TRELLIS.2 or procedural Three.js geometry):
${gapLines}

3. Scene Assembly Requirements:
- Implement WASD / Orbit / WebXR locomotion, ground collision, shadows, ACESFilmicToneMapping, and matching fog/rain/lighting.
- Write all reused assets' attribution, license, and source_url into CREDITS.txt automatically.`;
  }
  return `아래 장면 설명을 바탕으로 OpenWorld Asset Library의 실측·검증 에셋을 우선 조립해 플레이 가능한 Three.js${tier === 'VR' ? ' / WebXR (Quest 2)' : ''} 월드를 만들어 줘.

장면 설명:
"${plan.prompt}"
분위기·조명 프리셋: ${plan.atmosLabel}

1. 카탈로그 즉시 재사용 에셋 (생성 비용 0원 — 아래 ${tier} GLB 다운로드 후 우선 배치):
${assetLines}

2. 카탈로그 미보유 에셋 (아래 항목만 Tripo / TRELLIS.2 또는 절차적 메시로 추가 생성):
${gapLines}

3. 월드 조립 요구사항:
- 브라우저에서 바로 이동 가능한 WASD/Orbit${tier === 'VR' ? '/WebXR' : ''} 컨트롤, 바닥 충돌, 그림자, 안개/비/조명 연출 적용.
- 사용한 모든 카탈로그 에셋의 attribution, license, source_url을 CREDITS.txt에 자동 기록.`;
}

function buildSceneManifestJson(plan) {
  const tier = plan.target === 'vr' ? 'VR' : 'WEB';
  return JSON.stringify({
    generator: 'OpenWorld Asset Library — AI World Builder',
    prompt: plan.prompt,
    target_runtime: tier === 'VR' ? 'Quest 2 WebXR (VR GLB)' : 'Three.js Web (WEB GLB)',
    atmosphere: plan.atmosLabel,
    matched_assets: plan.matched.map(({ concept, asset }) => ({
      zone: concept.zone,
      slot: concept.id,
      asset_id: asset.asset_id,
      name: asset.name,
      name_ko: asset.name_ko,
      license: asset.license,
      license_url: asset.license_url,
      attribution: asset.attribution,
      glb_url: tier === 'VR' ? (asset.vr_glb_url || asset.web_glb_url) : (asset.web_glb_url || asset.vr_glb_url),
      preview_url: asset.preview_url,
    })),
    gap_assets_to_generate: plan.gaps,
  }, null, 2);
}

function renderScenePlanResult(plan) {
  $('sceneResults').hidden = false;
  $('sceneSummaryBar').innerHTML = `
    <span class="scene-stat-pill ok">${esc(t('statMatched', plan.matched.length))}</span>
    <span class="scene-stat-pill gap">${esc(t('statGap', plan.gaps.length))}</span>
    <span class="scene-stat-pill">${esc(t('statAtmos', plan.atmosLabel))}</span>
  `;
  const tier = plan.target === 'vr' ? 'VR' : 'WEB';
  $('sceneMatchedGrid').innerHTML = plan.matched.map(({ concept, asset }) => `
    <div class="scene-mini-card" data-open="${esc(asset.asset_id)}">
      <img src="${esc(asset.preview_url)}" alt="${esc(localizeTitle(asset))}" loading="lazy" />
      <div class="scene-mini-body">
        <span class="scene-mini-slot">${esc(currentLang === 'ko' ? concept.ko : concept.en)}</span>
        <span class="scene-mini-title" title="${esc(localizeTitle(asset))}">${esc(localizeTitle(asset))}</span>
        <span class="scene-mini-meta">${esc(bucketLabel(asset.license_bucket))} · ${esc(fmtTris(asset.triangles))} · ${tier}</span>
      </div>
    </div>
  `).join('');

  $('sceneGapList').innerHTML = plan.gaps.length
    ? plan.gaps.map((g) => `<li>${esc(currentLang === 'ko' ? g.ko : g.en)}</li>`).join('')
    : `<li style="color:#6ee7b7">${esc(t('sceneNoGap'))}</li>`;
}

function runScenePlan() {
  const txt = $('scenePromptInput').value.trim();
  if (!txt) return;
  const target = $('sceneTargetSelect').value;
  lastScenePlan = planSceneClient(txt, target);
  renderScenePlanResult(lastScenePlan);
}

function openSceneModal() {
  $('sceneModal').hidden = false;
  document.body.style.overflow = 'hidden';
  if (!$('scenePromptInput').value.trim()) {
    const p = SCENE_PRESETS[0];
    $('scenePromptInput').value = currentLang === 'ko' ? p.koPrompt : p.enPrompt;
    runScenePlan();
  }
}

function closeSceneModal() {
  $('sceneModal').hidden = true;
  if ($('assetModal').hidden) document.body.style.overflow = '';
}

async function init() {
  currentLang = detectInitialLang();
  const params = new URLSearchParams(location.search);
  const qLic = params.get('license');
  if (qLic && BUCKET_META[qLic]) currentLicense = qLic;

  applyLanguageUI();

  const manifest = await fetch('/data/assets_manifest.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
  if (manifest && Array.isArray(manifest.gallery) && manifest.gallery.length) {
    const parts = await Promise.all(manifest.gallery.map((u) => fetch(u).then((r) => r.json())));
    allAssets = parts.flat();
  } else {
    const res = await fetch('/data/gallery.json');
    allAssets = await res.json();
  }
  populateSelects();

  // Sync active tab with ?license=
  document.querySelectorAll('#licenseTabs .tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.license === currentLicense);
  });
  const qSearch = params.get('q');
  if (qSearch) $('searchInput').value = qSearch;

  applyFilters(true);

  // Language switcher
  $('langSwitch').addEventListener('click', (e) => {
    const btn = e.target.closest('.lang-btn');
    if (!btn || btn.dataset.lang === currentLang) return;
    currentLang = btn.dataset.lang;
    try { localStorage.setItem('owal_lang', currentLang); } catch {}
    const u = new URL(location.href);
    u.searchParams.set('lang', currentLang);
    history.replaceState(null, '', u);
    applyLanguageUI();
  });

  // License tabs
  $('licenseTabs').addEventListener('click', (e) => {
    const btn = e.target.closest('.tab');
    if (!btn) return;
    currentLicense = btn.dataset.license;
    document.querySelectorAll('#licenseTabs .tab').forEach((b) => b.classList.toggle('active', b === btn));
    const u = new URL(location.href);
    if (currentLicense === 'all') u.searchParams.delete('license');
    else u.searchParams.set('license', currentLicense);
    history.replaceState(null, '', u);
    applyFilters(true);
  });

  // Search & selects
  let tmr;
  $('searchInput').addEventListener('input', () => {
    clearTimeout(tmr);
    tmr = setTimeout(() => applyFilters(true), 120);
  });
  $('categorySelect').addEventListener('change', () => applyFilters(true));
  $('countrySelect').addEventListener('change', () => applyFilters(true));
  $('sortSelect').addEventListener('change', () => applyFilters(true));

  $('btnLoadMore').addEventListener('click', () => {
    visibleCount += PAGE_SIZE;
    renderGrid();
  });

  // Card click -> asset modal (from main grid or scene matched grid)
  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-open]');
    if (!trigger) return;
    openModal(trigger.dataset.open);
  });

  // Asset modal events
  $('btnModalClose').addEventListener('click', closeModal);
  $('assetModal').addEventListener('click', (e) => { if (e.target === $('assetModal')) closeModal(); });

  // Scene builder modal events
  $('btnOpenSceneBuilder').addEventListener('click', openSceneModal);
  $('btnSceneClose').addEventListener('click', closeSceneModal);
  $('sceneModal').addEventListener('click', (e) => { if (e.target === $('sceneModal')) closeSceneModal(); });
  $('btnRunScenePlan').addEventListener('click', runScenePlan);
  $('sceneTargetSelect').addEventListener('change', () => { if (lastScenePlan) runScenePlan(); });
  $('btnCopyScenePrompt').addEventListener('click', () => {
    if (lastScenePlan) copyText(buildSceneAssemblyPrompt(lastScenePlan), t('toastScenePrompt'));
  });
  $('btnCopySceneJson').addEventListener('click', () => {
    if (lastScenePlan) copyText(buildSceneManifestJson(lastScenePlan), t('toastSceneJson'));
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (!$('assetModal').hidden) closeModal();
      else if (!$('sceneModal').hidden) closeSceneModal();
    }
  });

  // AI prompt & attribution copy
  $('btnCopyAiGuide').addEventListener('click', () => copyText(buildAiGuidePrompt(), t('toastAiGuide')));
  $('btnCopyAssetAi').addEventListener('click', () => {
    if (currentAsset) copyText(buildSingleAssetPrompt(currentAsset), t('toastAssetAi'));
  });
  $('btnCopyCredit').addEventListener('click', () => {
    if (currentAsset) copyText(currentAsset.attribution || currentAsset.name, t('toastCredit'));
  });
}

init().catch((err) => {
  console.error(err);
  $('totalCount').textContent = 'Catalog load error';
});
