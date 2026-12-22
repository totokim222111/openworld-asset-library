# OpenWorld Asset Library

> Global open 3D asset discovery, license verification, multi-tier WebGL/WebXR optimization, AI-agent REST/MCP API, Three.js Asset Browser, and **license-separated public GitHub 3D asset archive**.

## License-Separated Public Asset Repositories

To preserve legal clarity and strict compliance (including ShareAlike isolation and KOGL Type 1 attribution), redistributable 3D assets are automatically separated into dedicated public repositories by license:

| License Bucket | Public Repository | Published Assets | Policy Summary |
| :--- | :--- | ---: | :--- |
| `cc0` | [totokim222111/openworld-assets-cc0](https://github.com/totokim222111/openworld-assets-cc0) | **364** | CC0 1.0 Universal (No Rights Reserved). Commercial use, modification, WebXR/client delivery, and redistribution allowed. Individual provenance is preserved per asset. |
| `public_domain` | [totokim222111/openworld-assets-public-domain](https://github.com/totokim222111/openworld-assets-public-domain) | **132** | Public Domain / PDM 1.0 / US Federal Public Domain (NASA Media Guidelines). Credit original institution and do not imply institutional endorsement. |
| `cc_by` | [totokim222111/openworld-assets-cc-by](https://github.com/totokim222111/openworld-assets-cc-by) | **169** | CC BY 4.0 / CC BY 3.0 / Compatible Open Government Licenses (Attribution Required). Commercial use, modification, and redistribution permitted WITH mandatory attribution (`CREDITS.txt`). |
| `kogl1` | [totokim222111/openworld-assets-kogl1](https://github.com/totokim222111/openworld-assets-kogl1) | **378** | 대한민국 공공누리 제1유형 (KOGL Type 1: 출처표시). 출처표시·변형 사실 고지·비보증 준수 조건으로 상업적 이용, 가공, 웹·게임·VR 배포 및 재배포 가능. |
| `cc_by_sa` | [totokim222111/openworld-assets-cc-by-sa](https://github.com/totokim222111/openworld-assets-cc-by-sa) | **32** | CC BY-SA 4.0 / 3.0 (Attribution-ShareAlike). Derivatives MUST be distributed under the same CC BY-SA license with full attribution (`CREDITS.txt`). |

> **Non-Redistributable / Non-Commercial Assets (`YELLOW-restricted`, `RED / CC BY-NC`, `Unknown`)**: Indexed in local metadata with official source links only — **never uploaded to public GitHub repositories**, and excluded from commercial AI-agent search results by default.

## Key Metrics (Verified)

- **Global Data Providers Investigated**: **190** across 21 global regions
- **Download-Verified Providers**: **159** | **Commercially Usable Providers**: **112**
- **Total Indexed Individual Assets**: **4,329**
- **Downloaded, Multi-Tier Optimized & Verified Assets**: **1076**
- **Optimization Tiers**: `SOURCE` (lossless NAS archive) · `MASTER` · `DESKTOP` (up to 4K) · `WEB` (1K–2K Meshopt GLB) · `VR` (Quest 2 WebXR drawcall-joined GLB) · `COLLISION` (low-poly collider)

## Platform Components

1. **Global Source Discovery (`sources/`)**: 21-region native-language verified provider registry (`catalog/global_sources_verified.json`).
2. **Modular Collectors (`collectors/`)**: Poly Haven, ambientCG, NASA 3D Resources, Khronos glTF Samples, Korea Heritage Service (KOGL Type 1), Google Scanned Objects, Three D Scans, Kenney CC0 Kits, Netherlands 3DBAG, Japan MLIT PLATEAU, Smithsonian 3D, Three.js/Babylon.js Official Models, OpenGameArt CC BY-SA, Sketchfab Museum Indexer.
3. **Multi-Tier Optimizer & Headless WebGL Renderer (`converters/`)**: `glTF-Transform` + `Meshoptimizer` + `Sharp` + `trimesh` + isolated Playwright Three.js 800×600 hero & 4-angle turntable renderer.
4. **AI Agent REST API & MCP Server (`api/`)**: Bilingual Korean/English natural-language query parser (`GET /api/assets/search?q=...`) + Model Context Protocol server (`api/mcp_server.py`).
5. **Web Asset Browser (`dashboard/`)**: Studio-grade Three.js live 3D viewer (wireframe, environment lighting, variant comparison, 11-flag license matrix, collections, favorites, attribution copy).
6. **4 Interactive Three.js Demo Worlds (`demos/`)**:
   - `demos/world1_tokyo_night.html` — 일본 도심 야간 거리
   - `demos/world2_medieval_castle.html` — 유럽 중세 성채와 숲
   - `demos/world3_industrial_backrooms.html` — 폐산업시설 백룸
   - `demos/world4_korean_palace.html` — 대한민국 전통 건축 공간 (경복궁 공공누리 제1유형)

## Quick Start

```bash
npm install
pip install fastapi uvicorn trimesh pygltflib fast-simplification pillow requests httpx mcp playwright
python -m database.db
python -m uvicorn api.server:app --host 127.0.0.1 --port 8787
# Open http://127.0.0.1:8787/dashboard/
```

## License Separation Notice

Platform software code in this repository is licensed under the **MIT License** (`LICENSE`). All individual 3D assets belong to their original creators/institutions and are governed strictly by their individual licenses documented in each sibling repository's `LICENSE.md` and `CREDITS.txt`.

*Updated: 2026-12-22 08:23 UTC*
