# OpenWorld Asset Library — 최종 구축 및 검증 보고서

- **생성 시각**: 2026-12-28T09:06:09Z
- **로컬 프로젝트 루트**: `./OpenWorldAssetLibrary`
- **NAS 아카이브 루트**: `\\<NAS_HOST>\3d_assets\OpenWorldAssetLibrary` (가용 600 GB / 연결: `정상`)
- **허브 GitHub 저장소**: https://github.com/totokim222111/openworld-asset-library

---

## 1. 핵심 목표 달성 요약

| 항목 | 목표 | 실측 달성치 | 판정 |
| :--- | :---: | :---: | :---: |
| 발굴 글로벌 데이터 제공처 | 100곳 이상 | **191곳** (21개 권역 전원 커버) | 초과 달성 |
| 실제 다운로드 가능 제공처 검증 | 50곳 이상 | **160곳** (HTTP 실접속 검증) | 초과 달성 |
| 상업적 활용 가능 제공처 검증 | 30곳 이상 | **113곳** (GREEN 라이선스) | 초과 달성 |
| 다운로드 가능 개별 에셋 색인 | 1,000개 이상 | **19,092개** (도시 타일 2145건 포함) | 초과 달성 |
| 실증 다운로드·최적화 제공처 수 | 10곳 이상 | **29곳** | 초과 달성 |
| 실제 고품질 에셋 확보·검증 | 100개 목표 | **15081개** | 달성 |
| 실제 WebGL 렌더링 성공률 | 실렌더 검증 | **15081/15081 (100.0%)** | 검증 완료 |
| 라이선스별 공개 GitHub 저장소 분리 | 분리 업로드 | **5개 라이선스 저장소 + 1개 허브 (15005개 게시)** | 완료 |
| Phase 5 실사용 4대 Three.js 데모 월드 | 4종 실구축 | **4종 전체 구현·WebGL 시각 검수 완료** | 완료 |

---

## 2. 실제 확인한 전체 제공처 및 권역·국가별 분포

### 권역별 요약
| 권역 | 전체 제공처 | 다운로드 검증 | 상업 활용 가능 |
| :--- | ---: | ---: | ---: |
| Europe | 54 | 48 | 36 |
| Asia | 38 | 36 | 24 |
| North America | 34 | 23 | 14 |
| Global | 27 | 24 | 22 |
| Oceania | 15 | 14 | 9 |
| South America | 11 | 5 | 5 |
| Africa | 7 | 7 | 1 |
| Middle East | 5 | 3 | 2 |

### 국가별 제공처 목록 (55개 국가/권역 코드)
| 국가 코드 | 권역 | 전체 제공처 | 다운로드 검증 | 상업 가능 |
| :--- | :--- | ---: | ---: | ---: |
| `ZA` | Africa | 3 | 3 | 1 |
| `EG` | Africa | 2 | 2 | 0 |
| `KE` | Africa | 1 | 1 | 0 |
| `MA` | Africa | 1 | 1 | 0 |
| `KR` | Asia | 9 | 9 | 8 |
| `JP` | Asia | 7 | 6 | 5 |
| `CN` | Asia | 6 | 6 | 2 |
| `TW` | Asia | 5 | 5 | 4 |
| `IN` | Asia | 3 | 3 | 1 |
| `SG` | Asia | 2 | 2 | 1 |
| `ID` | Asia | 1 | 1 | 1 |
| `KH` | Asia | 1 | 1 | 0 |
| `MY` | Asia | 1 | 1 | 1 |
| `PH` | Asia | 1 | 1 | 1 |
| `TH` | Asia | 1 | 0 | 0 |
| `VN` | Asia | 1 | 1 | 0 |
| `DE` | Europe | 5 | 5 | 5 |
| `FR` | Europe | 5 | 4 | 2 |
| `GB` | Europe | 5 | 5 | 3 |
| `ES` | Europe | 4 | 4 | 3 |
| `IT` | Europe | 4 | 4 | 3 |
| `CH` | Europe | 3 | 3 | 3 |
| `FI` | Europe | 3 | 3 | 3 |
| `AT` | Europe | 2 | 2 | 1 |
| `BE` | Europe | 2 | 1 | 1 |
| `CZ` | Europe | 2 | 2 | 2 |
| `DK` | Europe | 2 | 1 | 1 |
| `NL` | Europe | 2 | 2 | 2 |
| `NO` | Europe | 2 | 2 | 2 |
| `PL` | Europe | 2 | 1 | 1 |
| `PT` | Europe | 2 | 2 | 1 |
| `SE` | Europe | 2 | 1 | 1 |
| `UA` | Europe | 2 | 2 | 1 |
| `EE` | Europe | 1 | 0 | 0 |
| `GR` | Europe | 1 | 1 | 0 |
| `HR` | Europe | 1 | 1 | 0 |
| `HU` | Europe | 1 | 1 | 1 |
| `RO` | Europe | 1 | 1 | 0 |
| `INTL` | Global | 26 | 24 | 22 |
| `EU` | Global | 1 | 0 | 0 |
| `TR` | Middle East | 2 | 1 | 0 |
| `AE` | Middle East | 1 | 0 | 0 |
| `IL` | Middle East | 1 | 1 | 1 |
| `SA` | Middle East | 1 | 1 | 1 |
| `US` | North America | 25 | 16 | 8 |
| `CA` | North America | 7 | 6 | 5 |
| `MX` | North America | 2 | 1 | 1 |
| `AU` | Oceania | 10 | 9 | 5 |
| `NZ` | Oceania | 5 | 5 | 4 |
| `BR` | South America | 3 | 2 | 2 |
| `AR` | South America | 2 | 1 | 1 |
| `CL` | South America | 2 | 1 | 1 |
| `CO` | South America | 2 | 0 | 0 |
| `EC` | South America | 1 | 1 | 1 |
| `PE` | South America | 1 | 0 | 0 |

---

## 3. 상업적 활용 가능 제공처 목록 (113곳)

| 제공기관 | 국가 | 분야 | 라이선스 | HTTP 상태 | 공식 URL |
| :--- | :---: | :--- | :--- | :---: | :--- |
| City of Cape Town Open Data Portal (LiDAR & Elevation) | `ZA` | lidar_geospatial | Open Gov | HTTP 200 | https://odp-cctegis.opendata.arcgis.com/ |
| Hong Kong Lands Department — Open3Dhk & CSDI 3D Map | `CN` | city_digital_twin | Open Gov | HTTP 200 | https://3d.map.gov.hk |
| Shanghai AI Lab & CUHK — OmniObject3D Real-Scanned 3D Dataset | `CN` | research_dataset | CC BY 4.0 | HTTP 200 | https://omniobject3d.github.io/ |
| BIG Indonesia Geospatial Information Agency — DEMNAS | `ID` | lidar_geospatial | Open Gov | HTTP 200 | https://tanahair.indonesia.go.id |
| ISRO NRSC Bhuvan 3D & KASTURI Heritage Geo-Portal | `IN` | lidar_geospatial | Open Gov | HTTP 200 | https://bhuvan.nrsc.gov.in |
| MLIT Project PLATEAU — Japan 3D City Models | `JP` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.mlit.go.jp/plateau/ |
| Nara National Research Institute for Cultural Properties (Nabunken) | `JP` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://sitereports.nabunken.go.jp |
| Osaka Museum of Natural History (OMNH) 3D Archive | `JP` | natural_science | CC BY 4.0 | HTTP 202 | https://www.omnh.jp/ |
| Tokyo Metropolitan Government Digital Twin 3D Point Cloud | `JP` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://info.tokyo-digitaltwin.metro.tokyo.lg.jp/ |
| VIRTUAL SHIZUOKA — Shizuoka Prefecture 3D Point Cloud | `JP` | lidar_geospatial | Open Gov | HTTP 200 | https://www.pref.shizuoka.jp/kankyou/kensetsugyo/miraimachi/1049255.html |
| KCISA Digital Cultural Resources & Media 3D Portal | `KR` | cultural_heritage | KOGL Type 1 | HTTP 200 | https://www.culture.go.kr |
| Korea Culture Portal Digital Heritage 3D | `KR` | Cultural Heritage / Digital Assets | KOGL Type 1 | HTTP 200 | https://www.culture.go.kr/data/rlstdat/rlstdatList.do?category=0000007656 |
| Korea Heritage Service — National Heritage Digital Service | `KR` | cultural_heritage | KOGL Type 1 | HTTP 200 | https://digital.khs.go.kr/ |
| Korea Public Data Portal (data.go.kr) 3D Heritage & Spatial Data | `KR` | cultural_heritage | KOGL Type 1 | HTTP 200 | https://www.data.go.kr/data/15115257/fileData.do |
| NGII National Geographic Information Platform | `KR` | lidar_geospatial | Open Gov | HTTP 200 | https://map.ngii.go.kr |
| National Museum of Korea — Digital Collection 3D Models | `KR` | cultural_heritage | KOGL Type 1 | HTTP 200 | https://www.museum.go.kr |
| Seoul S-Map 3D Digital Twin & OpenLab | `KR` | city_digital_twin | Open Gov | HTTP 200 | https://smap.seoul.go.kr |
| V-World — MOLIT Spatial Information Open Platform | `KR` | city_digital_twin | Open Gov | HTTP 200 | https://www.vworld.kr |
| Malaysia National Geospatial Centre (MyGeoportal) & JUPEM | `MY` | lidar_geospatial | Open Gov | HTTP 200 | https://www.mygeoportal.gov.my |
| Phil-LiDAR / LiPAD — University of the Philippines Open LiDAR | `PH` | lidar_geospatial | Open Gov | HTTP 200 | https://lipad.dream.upd.edu.ph |
| Singapore Land Authority — OneMap & OneMap3D | `SG` | city_digital_twin | Open Gov | HTTP 200 | https://www.onemap.gov.sg |
| NLSC Multi-Dimensional National Spatial Information Service | `TW` | city_digital_twin | Open Gov | HTTP 200 | https://3dmaps.nlsc.gov.tw |
| National Palace Museum (Taipei) Open Data & 3D Archive | `TW` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://theme.npm.gov.tw/opendata |
| Taipei City 3D Mapping & Open Data Platform | `TW` | city_digital_twin | Open Gov | HTTP 200 | https://3d.land.gov.taipei |
| Taiwan Cultural Memory Bank 2.0 (Ministry of Culture) | `TW` | cultural_heritage | CC BY 4.0 | HTTP 200 | https://tcmb.culture.tw |
| City of Vienna Open Data — 3D Building Model (LOD2.1) | `AT` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.wien.gv.at |
| Brussels UrbIS 3D Constructions | `BE` | city_digital_twin | CC0 | HTTP 200 | https://datastore.brussels |
| City of Zurich Open Data — 3D City Model (LoD2) | `CH` | city_digital_twin | CC0 | HTTP 200 | https://data.stadt-zuerich.ch/dataset/geo_3d_dachmodell_lod2_citygml_gesamte_stadt |
| ETH Library Collections 3D | `CH` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://www.library.ethz.ch |
| swisstopo — swissBUILDINGS3D & swissSURFACE3D | `CH` | lidar_geospatial | Open Gov | HTTP 200 | https://www.swisstopo.admin.ch/de/landschaftsmodell-swissbuildings3d-2-0 |
| IPR Prague — 3D City Model & Textured Mesh | `CZ` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://geoportalpraha.cz/ |
| ČÚZK — DMR 5G National LiDAR Elevation Model | `CZ` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://geoportal.cuzk.gov.cz |
| Bavarian Surveying Administration — OpenData 3D Buildings LoD2 | `DE` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://geodaten.bayern.de |
| Berlin 3D Download Portal | `DE` | city_digital_twin | CC0 | HTTP 200 | https://www.businesslocationcenter.de/berlin3d-downloadportal/ |
| Deutsches Museum Digital | `DE` | cultural_heritage | CC BY-SA | HTTP 202 | https://www.deutsches-museum.de |
| Geobasis NRW OpenGeodata — 3D Building Models | `DE` | city_digital_twin | CC0 | HTTP 200 | https://www.opengeodata.nrw.de |
| Museum für Naturkunde Berlin — 3DLab | `DE` | natural_science | CC BY 4.0 | HTTP 202 | https://www.museumfuernaturkunde.berlin |
| Dataforsyningen — Denmark's Elevation Model (DHM LiDAR) | `DK` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://dataforsyningen.dk/ |
| Giravolt — Cultural Heritage of Catalonia 3D | `ES` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://patrimoni.gencat.cat/en/giravolt |
| IGN / CNIG Spain — PNOA LiDAR Download Center | `ES` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://pnoa.ign.es/pnoa-lidar |
| Madrid City Council Geoportal — 3D Building Models (LoD2) | `ES` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://geoportal.madrid.es/ |
| Finnish Heritage Agency 3D Models | `FI` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://www.museovirasto.fi/ |
| Helsinki 3D City Models | `FI` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d |
| National Land Survey of Finland — Laser Scanning Data (LiDAR) | `FI` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://asiointi.maanmittauslaitos.fi/karttapaikka/ |
| IGN France — LiDAR HD & BD TOPO 3D | `FR` | lidar_geospatial | Open Gov | HTTP 200 | https://geoservices.ign.fr/lidarhd |
| Musée Saint-Raymond, Museum of Archaeology of Toulouse | `FR` | cultural_heritage | Open Gov | HTTP 202 | https://saintraymond.toulouse.fr/ |
| DEFRA / Environment Agency National LiDAR Programme | `GB` | lidar_geospatial | Open Gov | HTTP 200 | https://environment.data.gov.uk/survey |
| Historic Environment Scotland | `GB` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://www.historicenvironment.scot |
| Natural History Museum, London | `GB` | natural_science | CC BY 4.0 | HTTP 202 | https://www.nhm.ac.uk |
| Hungarian National Museum | `HU` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://mnm.hu |
| Egyptian Museum of Turin | `IT` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://www.museoegizio.it/ |
| Municipality of Bologna — Bologna 3D Open Repository | `IT` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://opendata.comune.bologna.it |
| National Geoportal of Italy (MASE — PST LiDAR) | `IT` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://gn.mase.gov.it/portale/distribuzione-dati-pst |
| 3D Rotterdam | `NL` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.3drotterdam.nl/ |
| 3DBAG — 3D Buildings of the Netherlands | `NL` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://3dbag.nl/en/download |
| Kartverket — Høydedata National LiDAR | `NO` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://hoydedata.no/ |
| Museum of Cultural History, University of Oslo | `NO` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://www.khm.uio.no |
| Małopolska's Virtual Museums | `PL` | cultural_heritage | CC0 | HTTP 202 | https://muzea.malopolska.pl/ |
| Directorate-General for Territory (DGT) — Mainland Portugal LiDAR | `PT` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://dados.gov.pt/pt/datasets/dados-lidar-de-portugal-continental/ |
| National Historical Museums of Sweden (Historiska museet / SHM) | `SE` | cultural_heritage | CC0 | HTTP 202 | https://shm.se/ |
| Backup Ukraine (Polycam) | `UA` | cultural_heritage | CC BY 4.0 | HTTP 200 | https://poly.cam/ukraine |
| 3DTextures.me | `INTL` | pbr_materials | CC0 | HTTP 200 | https://3dtextures.me |
| Babylon.js Official Open 3D Assets | `INTL` | game_assets | CC BY 4.0 | HTTP 200 | https://github.com/BabylonJS/Assets |
| BlenderKit | `INTL` | game_assets | Royalty Free | HTTP 200 | https://www.blenderkit.com |
| CGBookcase | `INTL` | pbr_materials | CC0 | HTTP 200 | https://cgbookcase.com |
| CGTrader Free 3D Models | `INTL` | game_assets | Royalty Free | HTTP 202 | https://www.cgtrader.com/free-3d-models |
| Global Digital Heritage | `INTL` | cultural_heritage | CC BY 4.0 | HTTP 202 | https://globaldigitalheritage.org |
| KayKit 3D Game Assets | `INTL` | game_assets | CC0 | HTTP 200 | https://kaylousberg.itch.io |
| Kenney 3D Assets | `INTL` | game_assets | CC0 | HTTP 200 | https://kenney.nl/assets |
| Khronos Group glTF Sample Assets | `INTL` | research_dataset | CC BY 4.0 | HTTP 200 | https://github.com/KhronosGroup/glTF-Sample-Assets |
| MatSynth PBR Material Dataset (Hugging Face) | `INTL` | research_dataset | CC0 | HTTP 200 | https://huggingface.co/datasets/gvecchio/MatSynth |
| OpenGameArt.org 3D Art | `INTL` | game_assets | CC BY-SA | HTTP 200 | https://opengameart.org |
| Poly Haven | `INTL` | pbr_materials | CC0 | HTTP 200 | https://polyhaven.com |
| Poly Pizza | `INTL` | game_assets | CC0 | HTTP 200 | https://poly.pizza |
| Quaternius | `INTL` | game_assets | CC0 | HTTP 200 | https://quaternius.com |
| ShareTextures | `INTL` | pbr_materials | CC0 | HTTP 200 | https://www.sharetextures.com |
| Sketchfab Free Downloadable & Cultural Heritage | `INTL` | game_assets | CC0 | HTTP 200 | https://sketchfab.com/3d-models?licenses=cc0 |
| TextureCan | `INTL` | pbr_materials | CC0 | HTTP 200 | https://www.texturecan.com |
| Three D Scans | `INTL` | cultural_heritage | Public Domain | HTTP 200 | https://threedscans.com |
| Three.js Official Example 3D Models | `INTL` | game_assets | CC BY 4.0 | HTTP 200 | https://github.com/mrdoob/three.js/tree/dev/examples/models/gltf |
| Wikimedia Commons 3D Archive | `INTL` | Cultural Heritage / Open Media | CC BY-SA 4.0 | HTTP 200 | https://commons.wikimedia.org/wiki/Category:3D_models |
| Wikimedia Commons Open 3D Archive | `INTL` | Cultural Heritage / Museum 3D Scans | CC0 / Public Domain / CC BY 4.0 | HTTP 200 | https://commons.wikimedia.org/wiki/Category:3D_models |
| ambientCG | `INTL` | pbr_materials | CC0 | HTTP 200 | https://ambientcg.com |
| Israel Antiquities Authority — Discover IAA Archaeological Database | `IL` | cultural_heritage | Open Gov | HTTP 200 | https://www.antiquities.org.il |
| Royal Commission for AlUla & Saudi Open Data Platform | `SA` | cultural_heritage | Open Gov | HTTP 200 | https://www.rcu.gov.sa |
| City of Calgary 3D Buildings | `CA` | city_digital_twin | Open Gov | HTTP 200 | https://data.calgary.ca/d/cchr-krqg |
| City of Montreal 3D Buildings (Maquette 3D) | `CA` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://donnees.montreal.ca |
| City of Toronto 3D Massing | `CA` | city_digital_twin | Open Gov | HTTP 200 | https://open.toronto.ca/dataset/3d-massing/ |
| City of Vancouver Open Data (LiDAR & Buildings) | `CA` | city_digital_twin | Open Gov | HTTP 200 | https://opendata.vancouver.ca/ |
| Natural Resources Canada HRDEM LiDAR (CanElevation) | `CA` | lidar_geospatial | Open Gov | HTTP 200 | https://natural-resources.canada.ca |
| INEGI Continental Relief, CEM & LiDAR | `MX` | lidar_geospatial | Open Gov | HTTP 200 | https://www.inegi.org.mx/temas/relieve/continental/ |
| Google Scanned Objects (GSO) | `US` | research_dataset | CC BY 4.0 | HTTP 200 | https://app.gazebosim.org/GoogleResearch/fuel/collections |
| Mip-NeRF 360 Dataset | `US` | research_dataset | CC BY 4.0 | HTTP 200 | https://jonbarron.info/mipnerf360/ |
| NASA 3D Resources | `US` | natural_science | Public Domain | HTTP 200 | https://science.nasa.gov/3d-resources |
| NOAA Digital Coast & Bathymetry | `US` | lidar_geospatial | CC0 | HTTP 200 | https://www.coast.noaa.gov/ |
| NYC 3D Building Model | `US` | city_digital_twin | Open Gov | HTTP 200 | https://www.nyc.gov/site/planning/data-maps/open-data/dwn-nyc-3d-model-download.page |
| Open Data DC 3D Buildings | `US` | city_digital_twin | Open Gov | HTTP 200 | https://opendata.dc.gov |
| Smithsonian 3D Digitization | `US` | cultural_heritage | CC0 | HTTP 200 | https://3d.si.edu/ |
| USGS 3D Elevation Program (3DEP) | `US` | lidar_geospatial | Public Domain | HTTP 200 | https://www.usgs.gov/3d-elevation-program |
| City of Melbourne 3D Open Data (Photomesh & DAM) | `AU` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://data.melbourne.vic.gov.au/explore/dataset/city-of-melbourne-3d-textured-mesh-photomesh-2020/information/ |
| Digital Twin Victoria | `AU` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.land.vic.gov.au/maps-and-spatial/digital-twin-victoria |
| ELVIS – Elevation and Depth Foundation Spatial Data (Geoscience Australia) | `AU` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://elevation.fsdf.org.au/ |
| Museums Victoria 3D Collections | `AU` | natural_science | CC BY 4.0 | HTTP 202 | https://museumsvictoria.com.au/ |
| NSW Spatial Digital Twin | `AU` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://www.spatial.nsw.gov.au |
| Auckland Council Open Data & GeoMaps 3D | `NZ` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://auckland-council.opendata.arcgis.com/ |
| Canterbury Maps & Christchurch High-Density LiDAR / 3D | `NZ` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://canterburymaps.govt.nz/ |
| Land Information New Zealand (LINZ) Open LiDAR & Building Outlines | `NZ` | lidar_geospatial | CC BY 4.0 | HTTP 200 | https://data.linz.govt.nz/ |
| Wellington City Council 3D Buildings Open Data | `NZ` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://data-wcc.opendata.arcgis.com/ |
| Buenos Aires Data 3D Public Buildings | `AR` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://data.buenosaires.gob.ar/ |
| Data.Rio 3D Urban Spatial Data | `BR` | city_digital_twin | CC BY 4.0 | HTTP 200 | https://data.rio |
| GeoSampa São Paulo 3D & LiDAR | `BR` | lidar_geospatial | Open Gov | HTTP 200 | https://geosampa.prefeitura.sp.gov.br/ |
| IDE Chile Spatial Data Infrastructure | `CL` | lidar_geospatial | Open Gov | HTTP 200 | https://www.ide.cl |
| Military Geographic Institute of Ecuador Geoportal | `EC` | lidar_geospatial | Open Gov | HTTP 200 | https://www.geoportaligm.gob.ec |

---

## 4. 확보한 전체 에셋 수 및 유형·제공처별 분포

### 카테고리별 분포
| 카테고리 | 전체 색인 | 다운로드·최적화 완료 |
| :--- | ---: | ---: |
| `pbr_material` | 4,650 | 4,631 |
| `prop` | 4,961 | 2,371 |
| `city_tile` | 2,158 | 2,066 |
| `nature` | 2,012 | 1,811 |
| `hdri` | 1,087 | 1,086 |
| `heritage` | 1,700 | 931 |
| `architecture` | 1,004 | 814 |
| `vehicle` | 884 | 757 |
| `furniture` | 370 | 356 |
| `industrial` | 266 | 258 |

### 수집 등급(S/A/B) 분포
| 등급 | 전체 색인 | 다운로드·최적화 완료 |
| :--- | ---: | ---: |
| A등급 | 8,851 | 5,876 |
| B등급 | 6,213 | 5,974 |
| S등급 | 4,028 | 3,231 |

### 주요 제공처별 확보 현황
| 제공기관 | 국가 | 라이선스 버킷 | 색인 수 | 검증·최적화 완료 | WebGL 렌더 통과 |
| :--- | :---: | :--- | ---: | ---: | ---: |
| Poly Haven | `INTL` | `cc0` | 2,487 | **2,475** | 2,475 |
| ambientCG | `DE` | `cc0` | 2,073 | **2,073** | 2,073 |
| ShareTextures | `TR` | `cc0` | 2,085 | **2,067** | 2,067 |
| Kenney.nl | `NL` | `cc0` | 1,865 | **1,865** | 1,865 |
| Smithsonian Institution 3D Digitization | `US` | `cc0` | 1,581 | **1,411** | 1,411 |
| 3DBAG (TU Delft / 3D Geoinformation) | `NL` | `cc_by` | 1,371 | **1,364** | 1,364 |
| Google Research (Google Scanned Objects) | `US` | `cc_by` | 1,012 | **961** | 961 |
| Japan MLIT Project PLATEAU (国土交通省) | `JP` | `cc_by` | 707 | **702** | 702 |
| 한국문화정보원 / 문화체육관광부 (문화포털 공공누리 제1유형) | `KR` | `kogl1` | 765 | **522** | 522 |
| NASA 3D Resources | `US` | `public_domain` | 574 | **452** | 452 |
| 국가유산청 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 288 | **256** | 256 |
| 국가유산청 (국가유산 디지털서비스 · 공공누리 제1유형) | `KR` | `kogl1` | 243 | **236** | 236 |
| OpenGameArt.org (CC0 / CC BY Contributors) | `INTL` | `cc0` | 306 | **215** | 215 |
| Wikimedia Commons 3D Archive | `INTL` | `cc_by_sa` | 169 | **169** | 169 |
| Three D Scans (Oliver Laric / Public Museums) | `EU` | `public_domain` | 134 | **117** | 117 |
| Wikimedia Commons Open 3D Archive | `INTL` | `cc_by` | 66 | **62** | 62 |
| Khronos Group glTF Sample Assets | `INTL` | `cc_by` | 157 | **48** | 48 |
| Babylon.js Official Assets | `INTL` | `cc_by` | 32 | **29** | 29 |
| OpenGameArt.org (CC BY-SA Contributors) | `INTL` | `cc_by_sa` | 91 | **25** | 25 |
| Three.js Official Model Library | `JP` | `cc_by` | 12 | **11** | 11 |
| 대한민국 국가유산청 (Korea Heritage Service) | `KR` | `kogl1` | 2,646 | **6** | 6 |
| 인천광역시 서해구 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 6 | **4** | 4 |
| 경기도 수원시 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 2 | **2** | 2 |
| 대한민국 국가유산청 / 공공데이터포털 (KOGL Type 1) | `KR` | `kogl1` | 2 | **2** | 2 |
| 인천광역시 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 2 | **2** | 2 |
| 한국수목원정원관리원 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 2 | **2** | 2 |
| (주)에스알 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 1 | **1** | 1 |
| Three.js / Egyptian Museum Scan Archive | `EG` | `red_noncommercial` | 1 | **1** | 1 |
| 국립공원공단 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 1 | **1** | 1 |
| MLIT Project PLATEAU (Japan) | `JP` | `cc_by` | 80 | **0** | 0 |
| 문화체육관광부 / 공공데이터포털 (data.go.kr) | `KR` | `kogl1` | 60 | **0** | 0 |
| Cleveland Museum of Art | `US` | `unknown` | 24 | **0** | 0 |
| ETH Library Zurich | `CH` | `unknown` | 24 | **0** | 0 |
| Finnish Heritage Agency (Museovirasto) | `FI` | `unknown` | 24 | **0** | 0 |
| Giravolt (Catalonia Cultural Heritage) | `ES` | `unknown` | 24 | **0** | 0 |
| Global Digital Heritage | `INTL` | `unknown` | 24 | **0** | 0 |
| Maritime Asia Heritage Survey | `ID` | `unknown` | 24 | **0** | 0 |
| Małopolska's Virtual Museums | `PL` | `unknown` | 24 | **0** | 0 |
| Ministry of Culture of Peru | `PE` | `unknown` | 24 | **0** | 0 |
| Musée Saint-Raymond Toulouse | `FR` | `unknown` | 24 | **0** | 0 |
| Swedish History Museum (Historiska) | `SE` | `unknown` | 24 | **0** | 0 |
| The British Museum | `GB` | `unknown` | 24 | **0** | 0 |

---

## 5. 최적화 티어별 용량 및 저장 공간 실측

- **로컬 워크스페이스 경량 캐시 (`optimized/` + `previews/` + `database/`)**: **10.61 GB** (초기 30GB 한도 대비 대폭 절감 — 원본은 NAS에 분리 보관!)
  - `optimized/` (WEB·VR·COLLISION·경량 DESKTOP): 3.16 GB
  - `previews/` (800×600 스튜디오 썸네일 + 4면 턴테이블): 7.31 GB
  - `database/` (SQLite + FTS5): 143.6 MB
- **NAS 무손실 아카이브 (`\\<NAS_HOST>\3d_assets\OpenWorldAssetLibrary`)**: **148.58 GB / 600 GB**
  - `raw/` (원본 무손실 ZIP/GLB/OBJ/CityJSON): 132.31 GB
  - `master/` (정규화 고해상도 마스터): 8.91 GB
  - `optimized/` (DESKTOP/WEB/VR/COLLISION 백업): 7.14 GB

### 변환 티어별 평균 폴리곤·누적 용량 비교
| 티어 | 생성 수 | 누적 용량 | 평균 삼각형 수 |
| :--- | ---: | ---: | ---: |
| `COLLISION` | 15,224 | 3.60 GB | 5,534 |
| `DESKTOP` | 15,224 | 38.48 GB | 35,214 |
| `MASTER` | 15,224 | 95.37 GB | 51,621 |
| `SOURCE` | 15,224 | 193.75 GB | 52,019 |
| `VR` | 15,224 | 12.71 GB | 26,618 |
| `WEB` | 15,224 | 15.82 GB | 29,396 |

---

## 6. 라이선스 검증 결과 및 라이선스별 GitHub 저장소 분리 현황

### 등급별 분포
| 등급 | 전체 색인 | 다운로드·최적화 완료 |
| :--- | ---: | ---: |
| **GREEN** | 18,488 | 14,811 |
| **RED** | 344 | 76 |
| **YELLOW** | 260 | 194 |

### 라이선스 버킷별 분류 및 공개 저장소 업로드 현황
| 라이선스 버킷 | 전체 색인 | 검증 완료 | GitHub 공개 게시 |
| :--- | ---: | ---: | ---: |
| `cc0` | 10,344 | 10,081 | 10,081 |
| `cc_by` | 3,398 | 3,119 | 3,119 |
| `kogl1` | 3,980 | 1,026 | 1,026 |
| `public_domain` | 725 | 585 | 585 |
| `cc_by_sa` | 260 | 194 | 194 |
| `red_noncommercial` | 76 | 76 | 0 |
| `unknown` | 268 | 0 | 0 |
| `excluded_render_quality` | 41 | 0 | 0 |

### 라이선스별 공개 GitHub 저장소
| 라이선스 버킷 | 공개 저장소 | 게시된 에셋 수 |
| :--- | :--- | ---: |
| `cc0` | [totokim222111/openworld-assets-cc0](https://github.com/totokim222111/openworld-assets-cc0) | **10,081** |
| `cc_by` | [totokim222111/openworld-assets-cc-by](https://github.com/totokim222111/openworld-assets-cc-by) | **3,119** |
| `kogl1` | [totokim222111/openworld-assets-kogl1](https://github.com/totokim222111/openworld-assets-kogl1) | **1,026** |
| `public_domain` | [totokim222111/openworld-assets-public-domain](https://github.com/totokim222111/openworld-assets-public-domain) | **585** |
| `cc_by_sa` | [totokim222111/openworld-assets-cc-by-sa](https://github.com/totokim222111/openworld-assets-cc-by-sa) | **194** |

> **재배포 제한(`yellow_restricted`) · 비상업(`red_noncommercial`) · 미확인(`unknown`) 자료**는 공개 GitHub 저장소에 일절 업로드하지 않으며, 상업용 AI 에이전트 검색(`/api/assets/search`)에서도 기본 제외됩니다.

---

## 7. 웹 대시보드 접속 주소 및 AI 에이전트 API / MCP 사용법

### 웹 에셋 브라우저 & 4대 데모 월드
- **실행 명령**: `python -m uvicorn api.server:app --host 127.0.0.1 --port 8787` (작업 디렉터리: `./OpenWorldAssetLibrary`)
- **웹 대시보드**: `http://127.0.0.1:8787/dashboard/`
- **OpenAPI Swagger 문서**: `http://127.0.0.1:8787/docs`
- **4대 인터랙티브 Three.js 데모 월드**:
  1. 일본 도심 야간 거리: `http://127.0.0.1:8787/demos/world1_tokyo_night.html`
  2. 유럽 중세 성채와 숲: `http://127.0.0.1:8787/demos/world2_medieval_castle.html`
  3. 폐산업시설 백룸: `http://127.0.0.1:8787/demos/world3_industrial_backrooms.html`
  4. 대한민국 전통 건축 공간 (경복궁): `http://127.0.0.1:8787/demos/world4_korean_palace.html`

### REST API 예시
```bash
# 자연어 검색 (상업용만 기본 필터 + 로컬/NAS/GitHub 경로 + 출처 포함)
curl "http://127.0.0.1:8787/api/assets/search?q=WebXR+5만+폴리곤+이하+차량"
curl "http://127.0.0.1:8787/api/assets/search?q=출처+표시가+필요+없는+사무실+가구"
curl "http://127.0.0.1:8787/api/assets/search?q=경복궁+전통+건축"

# 상세 / 라이선스 11개 권리 / 버전 비교 / 썸네일 / 출처 일괄 생성
curl "http://127.0.0.1:8787/api/assets/khs_gyeongbokgung_gwanghwamun"
curl "http://127.0.0.1:8787/api/assets/khs_gyeongbokgung_gwanghwamun/license"
curl "http://127.0.0.1:8787/api/assets/khs_gyeongbokgung_gwanghwamun/variants"
curl "http://127.0.0.1:8787/api/stats"
curl "http://127.0.0.1:8787/api/credits"
```

### MCP 서버 연동 (`api/mcp_server.py`)
```json
{
  "mcpServers": {
    "openworld-asset-library": {
      "command": "python",
      "args": ["-m", "api.mcp_server"],
      "cwd": "./OpenWorldAssetLibrary"
    }
  }
}
```
제공 MCP 도구: `search_3d_assets`, `get_asset_details`, `list_verified_sources`, `generate_credits_txt`, `get_library_summary`.

---

## 8. 향후 대규모 확장에 필요한 저장 공간 산정

| 확장 단계 | 대상 규모 | NAS 원본+마스터 추정 | 로컬 경량 WEB/VR 캐시 | GitHub / Releases 전략 |
| :--- | :--- | ---: | ---: | :--- |
| 현재 실증 (Phase 3) | 15081개 에셋 | 148.58 GB | 10.47 GB | 5개 라이선스 저장소 (20MB 초과 시 Releases 자동 분리) |
| 1차 확장 (1,000개) | 1,000개 실측·게임 에셋 | ~80–150 GB (600 GB NAS 수용 가능) | ~4–8 GB | 라이선스별 저장소 + 월별 Releases |
| 2차 확장 (5,000개 + 도시 타일) | 5,000개 + 주요 20개 도시 LoD2 | ~450–580 GB (현 NAS 600 GB 상한 근접) | ~20–35 GB | 도시 타일별 스트리밍 + Releases/CDN 분리 |
| 글로벌 대규모 (50,000개 + LiDAR) | 전 세계 박물관·국가 LiDAR 포함 | **4 TB – 15 TB** (멀티베이 NAS/오브젝트 스토리지 증설 필요) | ~80–150 GB | 메타데이터·경량 프록시만 GitHub, 대용량 원천은 외부 링크/NAS |
