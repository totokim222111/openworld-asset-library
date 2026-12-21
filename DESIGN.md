---
name: "OpenWorld Asset Library Console (Technical Dark + Atlas Grid)"
preset: "technical"
palette: "okabe"
mode: "dark"
dials:
  density: "compact"
  motion: "still"
  surface: "flat-lines"
---

# Design System: OpenWorld Asset Library Web Browser

## 1. Visual Theme & Atmosphere
- **Visual Thesis**: A dark, precision 3D studio catalog grid (`#0C0D0F` canvas, `#121417` cells, sharp `1px` grid seams `#26292E`, Okabe-Ito colorblind-safe license indicators) engineered for rapid 3D asset scanning, Three.js viewport inspection, and license verification.
- **Design Dials**: `density=compact`, `motion=still` (instant color swaps, no hover elevation jumps), `surface=flat-lines` (`border-radius: 0`, zero box-shadows, zero gradients, zero glass/blur).
- **1 Focus / 1 Primary Action**: Asset thumbnail catalog + live Three.js viewport inspector; at most one primary solid action button per viewport context.

## 2. Color Palette & Roles
| Role | Token | Dark Value | Light Value | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Canvas | `--k-bg` | `#0C0D0F` | `#F6F5F0` | Primary viewport background |
| Surface | `--k-surface` | `#121417` | `#FFFFFF` | Asset cells, inspector, tables, inputs |
| Sunken | `--k-sunken` | `#090A0B` | `#EFEEE7` | 3D viewport backdrop, filter bar, status strip |
| Ink | `--k-ink` | `#E7E7E4` | `#171717` | Primary headings, labels, active contrast |
| Muted | `--k-muted` | `#9197A3` | `#5C5B54` | Metadata, polygon counts, provenance (contrast >= 4.7:1) |
| Line | `--k-line` | `#26292E` | `#DDDBD2` | 1px structural grid dividers |
| Strong Line | `--k-line-strong` | `#5A5F67` | `#171717` | Active borders, KPI strip dividers |
| Signal (<=5%) | `--k-accent` | `#56B4E9` | `#0072B2` | Active selection indicator, primary action, active tab |
| Status GREEN | `--st-green` | `#2DC653` | `#15803D` | CC0 / Public Domain / CC BY / KOGL1 verified |
| Status YELLOW | `--st-yellow` | `#E69F00` | `#B45309` | CC BY-SA / Conditional / Restricted redistribution |
| Status RED | `--st-red` | `#D55E00` | `#C4361C` | Non-commercial / Unknown / Excluded from commercial API |

## 3. Typography Rules
- **UI/Body**: `"Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, sans-serif`
- **Mono/Numbers/Codes**: `"JetBrains Mono", "Pretendard Variable", ui-monospace, monospace`
- **Korean**: `word-break: keep-all; overflow-wrap: anywhere;` (no positive letter-spacing or uppercase on Korean).
- **Numbers**: `font-variant-numeric: tabular-nums;` right-aligned in tables.

## 4. Hard Rules & QA Gate
- `border-radius: 0`, `box-shadow: none`, no gradients, no `backdrop-filter`, no emoji UI icons, no fake LIVE badges, no `01/02/03` decorative numbering.
- Must pass `audit_slop.mjs` (0 P0/P1 issues) and `visual-qa-loop` at `1440x900` and `390x844` with `scrollWidth === innerWidth`.
