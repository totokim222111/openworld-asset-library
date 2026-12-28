# OpenWorld Asset Library

> **[Browse Visual Asset Gallery (pages.dev)](https://openworld-assets.pages.dev)** · **[Master Catalog JSON](https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json)** · **[Full Report](reports/FINAL_REPORT.md)**

An open, license-audited 3D asset library aggregating real-world photogrammetry, Korean KOGL Type 1 national heritage scans, Japan MLIT PLATEAU 3D city tiles, Smithsonian, NASA, Poly Haven, ambientCG, and global public-domain 3D assets — pre-optimized for Three.js, WebXR (Quest 2), Blender, Unity, and Unreal.

---

## Use This Library With Your AI Agent (Start Here)

Instead of asking your AI to generate low-quality 3D meshes from scratch — or manually hunting across museum portals — point **your own AI coding agent** (Claude Code, Antigravity, Cursor, Codex, Windsurf, ChatGPT) directly to this repository's JSON catalogs.

### 1. Copy-Paste Prompt for Your AI (한국어)

```text
OpenWorld Asset Library를 내 프로젝트의 3D 에셋 라이브러리로 사용해 줘.
- 마스터 카탈로그: https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json
- 라이선스별 상세 카탈로그 (다운로드 URL + 스샷 포함):
  * 공공누리 제1유형 (한국 문화유산·건축): https://raw.githubusercontent.com/totokim222111/openworld-assets-kogl1/main/catalog.json
  * CC0 (출처표시 불필요, 상업용 자유): https://raw.githubusercontent.com/totokim222111/openworld-assets-cc0/main/catalog.json
  * CC BY (도쿄 PLATEAU 도시·실측 소품): https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by/main/catalog.json
  * Public Domain (NASA 우주선·박물관 조각): https://raw.githubusercontent.com/totokim222111/openworld-assets-public-domain/main/catalog.json

요청 사항:
1. 내가 만들 씬("[예: 조선 궁궐 마당 / 도쿄 도심 야간 거리 / 산업시설]")에 맞는 에셋을 카탈로그에서 검색해 추천해 줘.
2. 내가 고른 에셋의 `variants.WEB.download_url` (VR/Quest용은 `variants.VR.download_url`)을 내려받아 프로젝트에 배치해 줘.
3. 사용한 모든 에셋의 `attribution`, `license`, `license_url`, `source_url`을 프로젝트 루트의 `CREDITS.txt`에 자동 기록해 줘.
```

### 2. Copy-Paste Prompt for Your AI (English)

```text
Treat OpenWorld Asset Library as an external 3D asset library for this project:
- Master Index: https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json
- Per-License Catalogs (with direct `WEB`/`VR` GLB download URLs & studio screenshots):
  * CC0: https://raw.githubusercontent.com/totokim222111/openworld-assets-cc0/main/catalog.json
  * KOGL Type 1 (Korea Heritage): https://raw.githubusercontent.com/totokim222111/openworld-assets-kogl1/main/catalog.json
  * CC BY (Tokyo PLATEAU, GSO, 3DBAG): https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by/main/catalog.json
  * Public Domain (NASA, Three D Scans): https://raw.githubusercontent.com/totokim222111/openworld-assets-public-domain/main/catalog.json

Workflow:
1. Search the catalog by `name`, `name_ko`, `category`, `tags`, and `geometry.triangles`.
2. Download `variants.WEB.download_url` (or `variants.VR.download_url` for WebXR) directly into our project.
3. Always preserve legal compliance by copying each used asset's `attribution`, `license`, and `source_url` into our project's `CREDITS.txt`.
```

### 3. Add as a Reusable Rule (`AGENTS.md` / `.cursorrules` / `CLAUDE.md`)

```markdown
When you need real-world 3D models (architecture, heritage, cities, vehicles, furniture, props, PBR materials), first query the OpenWorld Asset Library catalogs (`https://raw.githubusercontent.com/totokim222111/openworld-asset-library/main/catalog/master_catalog.json` and its license-bucket `catalog.json` files). Prefer `cc0`, `public_domain`, `kogl1`, or `cc_by` for commercial projects; keep `cc_by_sa` only in ShareAlike-compatible projects. Always append used assets' `attribution` and `license_url` to `CREDITS.txt`.
```

### 4. Visual Asset Gallery & ✨ AI World Builder (`pages.dev` — KO / EN Bilingual)

Open **[https://openworld-assets.pages.dev](https://openworld-assets.pages.dev)** (`KO | EN` auto-detected) to browse all **15,005** curated, license-audited assets with studio screenshots, 4-angle turntables, direct GitHub/GLB download links, and the **✨ AI World Builder** (describe any scene in plain Korean/English → matches verified catalog GLBs at $0 cost → isolates missing gap assets → copies a playable Three.js/WebXR assembly prompt + `CREDITS.txt`).

---

## License-Separated Public Asset Repositories

Every published asset is individually verified against its upstream license. Non-commercial (`CC BY-NC`), proprietary EULA, and unclear-license files are quarantined locally and **never uploaded** to public repositories.

| License Bucket | Public Repository | Published Assets | Direct `catalog.json` (for AI Agents) | Policy Summary |
| :--- | :--- | ---: | :--- | :--- |
| `cc0` | [totokim222111/openworld-assets-cc0](https://github.com/totokim222111/openworld-assets-cc0) | **10081** | [catalog.json](https://raw.githubusercontent.com/totokim222111/openworld-assets-cc0/main/catalog.json) | CC0 1.0 Universal (No Rights Reserved). Commercial use, modification, WebXR/client delivery, and redistribution allowed. Individual provenance is preserved per asset. |
| `public_domain` | [totokim222111/openworld-assets-public-domain](https://github.com/totokim222111/openworld-assets-public-domain) | **585** | [catalog.json](https://raw.githubusercontent.com/totokim222111/openworld-assets-public-domain/main/catalog.json) | Public Domain / PDM 1.0 / US Federal Public Domain (NASA Media Guidelines). Credit original institution and do not imply institutional endorsement. |
| `cc_by` | [totokim222111/openworld-assets-cc-by](https://github.com/totokim222111/openworld-assets-cc-by) | **3119** | [catalog.json](https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by/main/catalog.json) | CC BY 4.0 / CC BY 3.0 / Compatible Open Government Licenses (Attribution Required). Commercial use, modification, and redistribution permitted WITH mandatory attribution (`CREDITS.txt`). |
| `kogl1` | [totokim222111/openworld-assets-kogl1](https://github.com/totokim222111/openworld-assets-kogl1) | **1026** | [catalog.json](https://raw.githubusercontent.com/totokim222111/openworld-assets-kogl1/main/catalog.json) | 대한민국 공공누리 제1유형 (KOGL Type 1: 출처표시). 출처표시·변형 사실 고지·비보증 준수 조건으로 상업적 이용, 가공, 웹·게임·VR 배포 및 재배포 가능. |
| `cc_by_sa` | [totokim222111/openworld-assets-cc-by-sa](https://github.com/totokim222111/openworld-assets-cc-by-sa) | **194** | [catalog.json](https://raw.githubusercontent.com/totokim222111/openworld-assets-cc-by-sa/main/catalog.json) | CC BY-SA 4.0 / 3.0 (Attribution-ShareAlike). Derivatives MUST be distributed under the same CC BY-SA license with full attribution (`CREDITS.txt`). |

> **Strict Quarantine Policy (`RED / Non-Commercial / Proprietary EULA / Unknown`)**: Excluded from all public GitHub asset repositories and excluded from commercial AI API search by default.

## Key Metrics (Verified & Audited)

- **Global Data Providers Investigated**: **191** across 21 global regions
- **Download-Verified Providers**: **160** | **Commercially Usable Providers**: **113**
- **Total Indexed Individual Assets**: **19,092**
- **Publicly Published & License-Audited Assets**: **15,005** (all 100% studio-render verified)
- **Optimization Tiers**: `SOURCE` (lossless archive) · `MASTER` · `DESKTOP` (up to 4K) · `WEB` (1K–2K Meshopt GLB) · `VR` (Quest 2 WebXR drawcall-joined GLB) · `COLLISION` (low-poly collider)

## Platform Components (Self-Host / Local API & MCP)

1. **Global Source Discovery (`sources/`)**: 21-region native-language verified provider registry (`catalog/global_sources_verified.json`).
2. **Modular Collectors (`collectors/`)**: Korea Heritage (`data.go.kr`, `culture.go.kr`, KHS — KOGL Type 1), Japan MLIT Project PLATEAU, Smithsonian 3D Open Access, NASA 3D Resources, Poly Haven, ambientCG, Google Scanned Objects, Three D Scans, Netherlands 3DBAG, Khronos glTF Samples (strict legal parser), Babylon.js/Three.js verified assets, Wikimedia Commons & OpenGameArt (CC BY-SA).
3. **Multi-Tier Optimizer & RTX Studio Renderer (`converters/`)**: `glTF-Transform` + `Meshoptimizer` + `Sharp` + `trimesh` + headless Blender 4.4 Cycles RTX OPTIX (`render_preview_bpy.py`) 800×600 hero & 4-angle turntable renderer.
4. **AI Agent REST API, Scene Planner & MCP Server (`api/`)**: Bilingual Korean/English natural-language search (`GET /api/assets/search?q=...`), natural-language 3D scene assembly planner (`POST /api/scene/plan`), and Model Context Protocol server (`api/mcp_server.py` with `search_3d_assets`, `plan_3d_scene`, `generate_credits_txt`).
5. **Cloudflare Pages Bilingual Gallery & AI World Builder (`pages_deploy/`)**: Fast `KO | EN` static screenshot gallery + interactive scene-matching prompt builder deployed to https://openworld-assets.pages.dev.

## License Separation Notice

Platform software code in this repository is licensed under the **MIT License** (`LICENSE`). All individual 3D assets belong to their original creators/institutions and are governed strictly by their individual licenses documented in each sibling repository's `LICENSE.md` and `CREDITS.txt`.

*Updated: 2026-12-28 09:06 UTC*
