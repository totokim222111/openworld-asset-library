const BUCKET_META = {
  all: { label: '전체', repo: 'openworld-asset-library', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json' },
  kogl1: { label: '공공누리 1유형', repo: 'openworld-assets-kogl1', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-kogl1/main/catalog.json' },
  cc0: { label: 'CC0', repo: 'openworld-assets-cc0', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc0/main/catalog.json' },
  cc_by: { label: 'CC BY', repo: 'openworld-assets-cc-by', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by/main/catalog.json' },
  public_domain: { label: 'Public Domain', repo: 'openworld-assets-public-domain', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-public-domain/main/catalog.json' },
  cc_by_sa: { label: 'CC BY-SA', repo: 'openworld-assets-cc-by-sa', catalog: 'https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by-sa/main/catalog.json' },
};

const PAGE_SIZE = 48;
let allAssets = [];
let filtered = [];
let visibleCount = PAGE_SIZE;
let currentLicense = 'all';
let currentAsset = null;

const $ = (id) => document.getElementById(id);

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

function populateSelects() {
  const cats = [...new Set(allAssets.map((a) => a.category).filter(Boolean))].sort();
  const countries = [...new Set(allAssets.map((a) => a.country).filter(Boolean))].sort();
  const catSel = $('categorySelect');
  const ctySel = $('countrySelect');
  for (const c of cats) {
    const o = document.createElement('option');
    o.value = c;
    o.textContent = c;
    catSel.appendChild(o);
  }
  for (const c of countries) {
    const o = document.createElement('option');
    o.value = c;
    o.textContent = c;
    ctySel.appendChild(o);
  }
  // Tab counts
  const counts = { all: allAssets.length, kogl1: 0, cc0: 0, cc_by: 0, public_domain: 0, cc_by_sa: 0 };
  for (const a of allAssets) {
    if (counts[a.license_bucket] !== undefined) counts[a.license_bucket]++;
  }
  document.querySelectorAll('[data-count]').forEach((el) => {
    const k = el.getAttribute('data-count');
    el.textContent = (counts[k] ?? 0).toLocaleString();
  });
  $('totalCount').textContent = `${allAssets.length.toLocaleString()}개 라이선스 검증 에셋`;
}

function updateQuickLinks() {
  const m = BUCKET_META[currentLicense] || BUCKET_META.all;
  const repoUrl = `https://github.com/totokim222111/${m.repo}`;
  $('repoQuicklinks').innerHTML = `
    <a href="${repoUrl}" target="_blank" rel="noopener">${m.label} GitHub 저장소 ↗</a>
    <a href="${m.catalog}" target="_blank" rel="noopener">catalog.json ↗</a>
  `;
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

  const tierRank = { S: 0, A: 1, B: 2 };
  if (sort === 'tris_desc') {
    filtered.sort((a, b) => (b.triangles || 0) - (a.triangles || 0));
  } else if (sort === 'tris_asc') {
    filtered.sort((a, b) => (a.triangles || 0) - (b.triangles || 0));
  } else if (sort === 'name') {
    filtered.sort((a, b) => (a.name_ko || a.name).localeCompare(b.name_ko || b.name, 'ko'));
  } else {
    filtered.sort((a, b) => (tierRank[a.asset_tier] ?? 9) - (tierRank[b.asset_tier] ?? 9) || (b.quality_score || 0) - (a.quality_score || 0));
  }

  if (resetPage) visibleCount = PAGE_SIZE;
  renderGrid();
  updateQuickLinks();
}

function renderCard(a) {
  const badgeLabel = (BUCKET_META[a.license_bucket] || {}).label || a.license_bucket;
  const title = a.name_ko || a.name;
  const sizeStr = fmtBytes(a.web_size || a.vr_size);
  const specStr = `${fmtTris(a.triangles)}${sizeStr ? ' · ' + sizeStr : ''}`;
  const links = [];
  if (a.github_url) links.push(`<a class="link-chip" href="${esc(a.github_url)}" target="_blank" rel="noopener">GitHub ↗</a>`);
  if (a.web_glb_url) links.push(`<a class="link-chip dl" href="${esc(a.web_glb_url)}" target="_blank" rel="noopener">WEB GLB</a>`);
  if (a.source_url) links.push(`<a class="link-chip" href="${esc(a.source_url)}" target="_blank" rel="noopener">원출처</a>`);

  return `
    <article class="card" data-id="${esc(a.asset_id)}">
      <div class="card-thumb" data-open="${esc(a.asset_id)}">
        <img src="${esc(a.preview_url)}" alt="${esc(title)}" loading="lazy" decoding="async" />
        <span class="badge badge-${esc(a.license_bucket)}">${esc(badgeLabel)}</span>
      </div>
      <div class="card-body">
        <h3 class="card-title" data-open="${esc(a.asset_id)}" title="${esc(title)}">${esc(title)}</h3>
        <p class="card-sub">
          <span title="${esc(a.provider)}">${esc(a.provider)}</span>
          <span>${esc(specStr)}</span>
        </p>
        <div class="card-links">${links.join('')}</div>
      </div>
    </article>
  `;
}

function renderGrid() {
  const slice = filtered.slice(0, visibleCount);
  $('resultCount').textContent = `${filtered.length.toLocaleString()}개 중 ${slice.length.toLocaleString()}개 표시`;
  $('assetGrid').innerHTML = slice.map(renderCard).join('');
  const wrap = $('loadMoreWrap');
  if (filtered.length > visibleCount) {
    wrap.hidden = false;
    $('btnLoadMore').textContent = `더 보기 (${(filtered.length - visibleCount).toLocaleString()}개 남음)`;
  } else {
    wrap.hidden = true;
  }
}

function openModal(assetId) {
  const a = allAssets.find((x) => x.asset_id === assetId);
  if (!a) return;
  currentAsset = a;
  $('modalTitle').textContent = a.name_ko || a.name;
  $('modalSub').textContent = a.name_ko && a.name !== a.name_ko ? `${a.name} · ${a.asset_id}` : a.asset_id;
  $('modalHero').src = a.preview_url;
  $('modalHero').alt = a.name_ko || a.name;

  if (a.turntable_url) {
    $('turntableBox').hidden = false;
    $('modalTurntable').src = a.turntable_url;
  } else {
    $('turntableBox').hidden = true;
  }

  const badgeLabel = (BUCKET_META[a.license_bucket] || {}).label || a.license_bucket;
  $('modalPills').innerHTML = [
    `<span class="pill">${esc(badgeLabel)}</span>`,
    `<span class="pill">${esc(a.category)}</span>`,
    `<span class="pill">${esc(a.country || 'INTL')}</span>`,
    `<span class="pill">${esc(fmtTris(a.triangles))}</span>`,
  ].join('');

  $('modalMeta').innerHTML = `
    <dt>제공기관</dt><dd>${esc(a.provider)}</dd>
    <dt>저작자</dt><dd>${esc(a.author || a.provider)}</dd>
    <dt>라이선스</dt><dd><a href="${esc(a.license_url || '#')}" target="_blank" rel="noopener">${esc(a.license)} ↗</a></dd>
    <dt>원출처</dt><dd><a href="${esc(a.source_url || '#')}" target="_blank" rel="noopener">${esc(a.source_url)} ↗</a></dd>
    <dt>출처 표기</dt><dd>${esc(a.attribution || '—')}</dd>
  `;

  const btns = [];
  if (a.github_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.github_url)}" target="_blank" rel="noopener">GitHub 폴더 ↗</a>`);
  if (a.web_glb_url) btns.push(`<a class="btn btn-primary" href="${esc(a.web_glb_url)}" target="_blank" rel="noopener">WEB GLB (${fmtBytes(a.web_size)})</a>`);
  if (a.vr_glb_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.vr_glb_url)}" target="_blank" rel="noopener">VR GLB (${fmtBytes(a.vr_size)})</a>`);
  if (a.license_md_url) btns.push(`<a class="btn btn-ghost" href="${esc(a.license_md_url)}" target="_blank" rel="noopener">LICENSE.md ↗</a>`);
  $('modalLinks').innerHTML = btns.join('');

  $('assetModal').hidden = false;
  document.body.style.overflow = 'hidden';
}

function closeModal() {
  $('assetModal').hidden = true;
  document.body.style.overflow = '';
  currentAsset = null;
}

function buildAiGuidePrompt() {
  const m = BUCKET_META[currentLicense] || BUCKET_META.all;
  return `OpenWorld Asset Library를 내 프로젝트의 3D 에셋 라이브러리로 사용해 줘.
- 카탈로그 JSON: ${m.catalog}
- 웹 갤러리: https://openworld-assets.pages.dev/
1. 내 프로젝트 조건에 맞는 에셋을 카탈로그에서 검색해 추천해 줘.
2. 선택한 에셋의 web_glb_url(또는 VR용 vr_glb_url)을 내려받아 프로젝트에 연결해 줘.
3. 사용한 모든 에셋의 attribution, license, license_url, source_url을 CREDITS.txt에 자동 기록해 줘.`;
}

function buildSingleAssetPrompt(a) {
  return `OpenWorld Asset Library의 아래 검증 3D 에셋을 내 프로젝트에 다운로드해서 적용해 줘.
- Asset ID: ${a.asset_id} (${a.name_ko || a.name})
- WEB GLB: ${a.web_glb_url || a.github_url}
- VR GLB: ${a.vr_glb_url || a.web_glb_url || a.github_url}
- 라이선스: ${a.license} (${a.license_url})
- 출처 표기(CREDITS.txt 추가 필수): ${a.attribution} | Source: ${a.source_url}`;
}

async function init() {
  const params = new URLSearchParams(location.search);
  const qLic = params.get('license');
  if (qLic && BUCKET_META[qLic]) currentLicense = qLic;

  const res = await fetch('/data/gallery.json');
  allAssets = await res.json();
  populateSelects();

  // Sync active tab with ?license=
  document.querySelectorAll('.tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.license === currentLicense);
    btn.addEventListener('click', () => {
      currentLicense = btn.dataset.license;
      document.querySelectorAll('.tab').forEach((b) => b.classList.toggle('active', b === btn));
      const u = new URL(location.href);
      if (currentLicense === 'all') u.searchParams.delete('license');
      else u.searchParams.set('license', currentLicense);
      history.replaceState(null, '', u);
      applyFilters(true);
    });
  });

  let debounceT;
  $('searchInput').addEventListener('input', () => {
    clearTimeout(debounceT);
    debounceT = setTimeout(() => applyFilters(true), 140);
  });
  $('categorySelect').addEventListener('change', () => applyFilters(true));
  $('countrySelect').addEventListener('change', () => applyFilters(true));
  $('sortSelect').addEventListener('change', () => applyFilters(true));
  $('btnLoadMore').addEventListener('click', () => {
    visibleCount += PAGE_SIZE;
    renderGrid();
  });

  $('assetGrid').addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-open]');
    if (trigger) openModal(trigger.getAttribute('data-open'));
  });

  $('btnModalClose').addEventListener('click', closeModal);
  $('assetModal').addEventListener('click', (e) => {
    if (e.target === $('assetModal')) closeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('assetModal').hidden) closeModal();
  });

  $('btnCopyAiGuide').addEventListener('click', () => copyText(buildAiGuidePrompt(), 'AI 에이전트 활용 프롬프트를 복사했습니다.'));
  $('btnCopyAssetAi').addEventListener('click', () => {
    if (currentAsset) copyText(buildSingleAssetPrompt(currentAsset), '선택 에셋 AI 적용 프롬프트를 복사했습니다.');
  });
  $('btnCopyCredit').addEventListener('click', () => {
    if (currentAsset) copyText(`${currentAsset.attribution} (${currentAsset.license}, ${currentAsset.source_url})`, '출처 표기 문구를 복사했습니다.');
  });

  applyFilters(true);
}

init().catch((err) => {
  $('totalCount').textContent = '데이터 로딩 오류';
  console.error(err);
});
