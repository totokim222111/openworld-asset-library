"""License verification, 11-flag classification, GitHub repository routing, and credits generation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class LicenseProfile:
    canonical_name: str
    license_bucket: str          # cc0 | public_domain | cc_by | kogl1 | cc_by_sa | yellow_restricted | red_noncommercial | unknown
    license_grade: str           # GREEN | YELLOW | RED
    default_url: str
    github_eligible: bool
    github_repo_key: str | None  # key into config.json github.repos
    flags: dict[str, str]        # 11 independent flags: allowed | denied | unknown
    notes: str


LICENSE_PROFILES: dict[str, LicenseProfile] = {
    "CC0 1.0": LicenseProfile(
        canonical_name="CC0 1.0 Universal",
        license_bucket="cc0",
        license_grade="GREEN",
        default_url="https://creativecommons.org/publicdomain/zero/1.0/",
        github_eligible=True,
        github_repo_key="cc0",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "denied",  # denied = not required
            "share_alike_required": "denied",
        },
        notes="No rights reserved. Commercial use, modification, WebXR/client redistribution, and public GitHub archiving allowed.",
    ),
    "Public Domain": LicenseProfile(
        canonical_name="Public Domain / PDM 1.0",
        license_bucket="public_domain",
        license_grade="GREEN",
        default_url="https://creativecommons.org/publicdomain/mark/1.0/",
        github_eligible=True,
        github_repo_key="public_domain",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "denied",
            "share_alike_required": "denied",
        },
        notes="Public domain / no known copyright restrictions (includes US Federal Gov / NASA / Smithsonian Open Access / PDM 1.0).",
    ),
    "NASA Public Domain": LicenseProfile(
        canonical_name="NASA Public Domain (Media Usage Guidelines)",
        license_bucket="public_domain",
        license_grade="GREEN",
        default_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",
        github_eligible=True,
        github_repo_key="public_domain",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "allowed",  # NASA requests credit & no endorsement
            "share_alike_required": "denied",
        },
        notes="NASA materials are generally not copyrighted in the US. Credit NASA and avoid implying NASA endorsement.",
    ),
    "CC BY 4.0": LicenseProfile(
        canonical_name="CC BY 4.0",
        license_bucket="cc_by",
        license_grade="GREEN",
        default_url="https://creativecommons.org/licenses/by/4.0/",
        github_eligible=True,
        github_repo_key="cc_by",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="Commercial use, adaptation, and redistribution permitted with mandatory attribution, license link, and modification notice.",
    ),
    "CC BY 3.0": LicenseProfile(
        canonical_name="CC BY 3.0",
        license_bucket="cc_by",
        license_grade="GREEN",
        default_url="https://creativecommons.org/licenses/by/3.0/",
        github_eligible=True,
        github_repo_key="cc_by",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="CC BY 3.0 attribution required.",
    ),
    "Open Gov BY": LicenseProfile(
        canonical_name="Open Government License (Attribution / Commercial OK)",
        license_bucket="cc_by",
        license_grade="GREEN",
        default_url="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
        github_eligible=True,
        github_repo_key="cc_by",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="Government open data license compatible with CC BY (e.g., OGL-UK, DL-DE-BY-2.0, OGL-Canada, Etalab 2.0, swisstopo OGD).",
    ),
    "KOGL Type 1": LicenseProfile(
        canonical_name="공공누리 제1유형 (KOGL Type 1: 출처표시)",
        license_bucket="kogl1",
        license_grade="GREEN",
        default_url="https://www.kogl.or.kr/info/licenseType1.do",
        github_eligible=True,
        github_repo_key="kogl1",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "allowed",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="대한민국 공공누리 제1유형: 출처표시 조건으로 상업적 이용, 변형·2차적 저작물 작성 및 재배포 허용.",
    ),
    "CC BY-SA 4.0": LicenseProfile(
        canonical_name="CC BY-SA 4.0",
        license_bucket="cc_by_sa",
        license_grade="YELLOW",
        default_url="https://creativecommons.org/licenses/by-sa/4.0/",
        github_eligible=True,
        github_repo_key="cc_by_sa",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "unknown",
            "attribution_required": "allowed",
            "share_alike_required": "allowed",
        },
        notes="ShareAlike obligation: derivatives MUST be distributed under CC BY-SA 4.0. Isolated in dedicated GitHub repo.",
    ),
    "CC BY-SA 3.0": LicenseProfile(
        canonical_name="CC BY-SA 3.0",
        license_bucket="cc_by_sa",
        license_grade="YELLOW",
        default_url="https://creativecommons.org/licenses/by-sa/3.0/",
        github_eligible=True,
        github_repo_key="cc_by_sa",
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "allowed",
            "redistribution": "allowed",
            "derived_redistribution": "allowed",
            "ai_training": "unknown",
            "attribution_required": "allowed",
            "share_alike_required": "allowed",
        },
        notes="ShareAlike obligation: derivatives MUST be distributed under CC BY-SA 3.0 (or compatible). Isolated in dedicated GitHub repo.",
    ),
    "Royalty Free (No Redistribution)": LicenseProfile(
        canonical_name="Royalty Free / Store Standard (No Standalone Redistribution)",
        license_bucket="yellow_restricted",
        license_grade="YELLOW",
        default_url="https://www.fab.com/eula",
        github_eligible=False,
        github_repo_key=None,
        flags={
            "free_download": "allowed",
            "commercial_use": "allowed",
            "modification": "allowed",
            "youtube_monetization": "allowed",
            "commercial_game": "allowed",
            "web_distribution": "denied",
            "redistribution": "denied",
            "derived_redistribution": "denied",
            "ai_training": "denied",
            "attribution_required": "unknown",
            "share_alike_required": "denied",
        },
        notes="Commercial use in rendered video/compiled games may be allowed, but standalone asset redistribution and WebGL raw model delivery are restricted. NEVER upload to public GitHub.",
    ),
    "CC BY-NC": LicenseProfile(
        canonical_name="CC BY-NC 4.0 (Non-Commercial Only)",
        license_bucket="red_noncommercial",
        license_grade="RED",
        default_url="https://creativecommons.org/licenses/by-nc/4.0/",
        github_eligible=False,
        github_repo_key=None,
        flags={
            "free_download": "allowed",
            "commercial_use": "denied",
            "modification": "allowed",
            "youtube_monetization": "denied",
            "commercial_game": "denied",
            "web_distribution": "denied",
            "redistribution": "denied",
            "derived_redistribution": "denied",
            "ai_training": "denied",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="Non-commercial / research & education only. Excluded from commercial API results and public GitHub repos.",
    ),
    "Research / No-Derivs / Restricted": LicenseProfile(
        canonical_name="Research / Non-Commercial / No-Derivs",
        license_bucket="red_noncommercial",
        license_grade="RED",
        default_url="",
        github_eligible=False,
        github_repo_key=None,
        flags={
            "free_download": "allowed",
            "commercial_use": "denied",
            "modification": "denied",
            "youtube_monetization": "denied",
            "commercial_game": "denied",
            "web_distribution": "denied",
            "redistribution": "denied",
            "derived_redistribution": "denied",
            "ai_training": "denied",
            "attribution_required": "allowed",
            "share_alike_required": "denied",
        },
        notes="Research/education or no-derivatives only. Metadata indexed for reference; never uploaded publicly.",
    ),
    "Unknown": LicenseProfile(
        canonical_name="Unknown / Unverified License",
        license_bucket="unknown",
        license_grade="RED",
        default_url="",
        github_eligible=False,
        github_repo_key=None,
        flags={
            "free_download": "unknown",
            "commercial_use": "unknown",
            "modification": "unknown",
            "youtube_monetization": "unknown",
            "commercial_game": "unknown",
            "web_distribution": "unknown",
            "redistribution": "unknown",
            "derived_redistribution": "unknown",
            "ai_training": "unknown",
            "attribution_required": "unknown",
            "share_alike_required": "unknown",
        },
        notes="License not verified. Excluded from commercial API search by default and NEVER uploaded to public GitHub.",
    ),
}


def classify_license(raw_license: str) -> LicenseProfile:
    """Normalize any provider license string to an authoritative LicenseProfile."""
    s = (raw_license or "").strip().lower()
    if not s or "unknown" in s or "unverified" in s:
        return LICENSE_PROFILES["Unknown"]
    if "kogl" in s and ("1" in s or "제1유형" in s or "type 1" in s):
        return LICENSE_PROFILES["KOGL Type 1"]
    if "공공누리" in s and ("1" in s or "제1유형" in s):
        return LICENSE_PROFILES["KOGL Type 1"]
    if "공공누리" in s and ("2" in s or "3" in s or "4" in s):
        return LICENSE_PROFILES["CC BY-NC"]
    if "cc0" in s or "zero" in s:
        return LICENSE_PROFILES["CC0 1.0"]
    if "nasa" in s:
        return LICENSE_PROFILES["NASA Public Domain"]
    if "public domain" in s or "pdm" in s or "no copyright" in s or "unrestricted" in s:
        return LICENSE_PROFILES["Public Domain"]
    if "nc" in s or "non-commercial" in s or "noncommercial" in s or "academic" in s or "research" in s:
        return LICENSE_PROFILES["CC BY-NC"]
    if "nd" in s or "no-deriv" in s or "noderiv" in s:
        return LICENSE_PROFILES["Research / No-Derivs / Restricted"]
    if ("by-sa" in s or "sharealike" in s or "share-alike" in s) and "3.0" in s:
        return LICENSE_PROFILES["CC BY-SA 3.0"]
    if "by-sa" in s or "sharealike" in s or "share-alike" in s:
        return LICENSE_PROFILES["CC BY-SA 4.0"]
    if "cc by 3" in s or "cc-by-3" in s:
        return LICENSE_PROFILES["CC BY 3.0"]
    if "cc by" in s or "cc-by" in s or "attribution" in s or "by 4" in s or s == "by":
        return LICENSE_PROFILES["CC BY 4.0"]
    if any(k in s for k in ["ogl", "dl-de", "etalab", "open gov", "ogd", "swisstopo", "mit", "apache", "bsd"]):
        return LICENSE_PROFILES["Open Gov BY"]
    if any(k in s for k in ["royalty", "fab", "editorial", "standard", "turbsquid", "cgtrader", "sketchfab standard"]):
        return LICENSE_PROFILES["Royalty Free (No Redistribution)"]
    return LICENSE_PROFILES["Unknown"]


def build_attribution(
    name: str,
    author: str,
    provider: str,
    source_url: str,
    profile: LicenseProfile,
    license_url: str | None = None,
    modifications: str = "Converted to glTF/GLB and optimized for Desktop/Web/VR tiers.",
) -> str:
    lic_url = license_url or profile.default_url
    creator = author or provider
    if profile.license_bucket == "kogl1":
        return (
            f"본 저작물은 '{provider}'에서 작성하여 공공누리 제1유형으로 개방한 '{name}'({creator})을(를) 이용하였으며, "
            f"원본은 {source_url} 에서 무료로 다운받으실 수 있습니다. "
            f"({modifications} 원 제공기관의 후원 또는 보증을 의미하지 않습니다.)"
        )
    if profile.license_bucket == "cc0":
        return f"'{name}' by {creator} via {provider} ({source_url}) — {profile.canonical_name} ({lic_url}). No attribution required; credited for provenance."
    if profile.license_bucket == "public_domain":
        return f"'{name}' courtesy of {creator} / {provider} ({source_url}) — {profile.canonical_name} ({lic_url}). Does not imply endorsement."
    if profile.license_bucket == "cc_by_sa":
        return (
            f"'{name}' by {creator} ({provider}, {source_url}) is licensed under {profile.canonical_name} ({lic_url}). "
            f"Changes: {modifications} Derivative distributed under the same {profile.canonical_name} license."
        )
    return (
        f"'{name}' by {creator} ({provider}, {source_url}) is licensed under {profile.canonical_name} ({lic_url}). "
        f"Changes: {modifications}"
    )


def generate_asset_license_md(asset: dict[str, Any]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"""# License & Provenance Record

- **Asset ID**: `{asset.get('asset_id')}`
- **Asset Name**: {asset.get('name')} ({asset.get('name_ko') or ''})
- **Original Author / Creator**: {asset.get('author') or asset.get('provider')}
- **Provider / Institution**: {asset.get('provider')}
- **Original Source URL**: {asset.get('source_url')}
- **Original Download URL**: {asset.get('download_url')}
- **License**: {asset.get('license')} (`{asset.get('license_grade')}` / `{asset.get('license_bucket')}`)
- **License URL**: {asset.get('license_url')}
- **Copyright Notice**: {asset.get('copyright_notice') or asset.get('attribution')}
- **Verified Date**: {asset.get('verified_at') or now}
- **Downloaded Date**: {asset.get('downloaded_at') or now}
- **Original SHA-256 Checksum**: `{asset.get('checksum') or 'N/A'}`

## Usage Rights Matrix

| Right / Obligation | Status |
| :--- | :--- |
| Free Download | `{asset.get('free_download', 'unknown')}` |
| Commercial Use | `{asset.get('commercial_use', 'unknown')}` |
| Modification & Optimization | `{asset.get('modification', 'unknown')}` |
| YouTube Monetized Video | `{asset.get('youtube_monetization', 'unknown')}` |
| Commercial Game | `{asset.get('commercial_game', 'unknown')}` |
| Web / WebXR Client Distribution | `{asset.get('web_distribution', 'unknown')}` |
| Original Asset Redistribution | `{asset.get('redistribution', 'unknown')}` |
| Derived / Optimized Redistribution | `{asset.get('derived_redistribution', 'unknown')}` |
| AI Training | `{asset.get('ai_training', 'unknown')}` |
| Attribution Required | `{asset.get('attribution_required', 'unknown')}` |
| ShareAlike Required | `{asset.get('share_alike_required', 'unknown')}` |

## Required Attribution / Credits

> {asset.get('attribution')}

## Modifications & Optimization History

{asset.get('optimization_notes') or 'Original source verified; converted to normalized Y-up meter-scale GLB tiers (Desktop/Web/VR) with collision mesh and preview renders.'}
"""
