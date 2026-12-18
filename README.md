[简体中文](README.zh-CN.md) | English

# G01 Series-Style-Lock — reproducible asset reuse and visual consistency for scientific figure series

A text-only, reusable **Agent Skill** for the Agentic Science Playground challenge **`challenge-c6011c12` / G01「系列图的素材与风格统一」**. It turns supplied figures, canonical image assets and explicit style requirements into one coordinated series of scientific figures: the same objects keep the same artwork, the same semantic colours, the same typography and the same connector grammar, including in newly added or replaced figures.

This repository is the Skill package itself. It intentionally contains **no pre-made answers and no binary images**: actual figures and `result.json` are produced at evaluation time from the real `/input/case.json`.

## Why this design

Asking an image model to redraw every figure separately makes consistency a matter of luck. This Skill instead separates **scientific content**, **visual style** and **reusable artwork**:

| Layer | Artifact (created at runtime) | Responsibility |
|---|---|---|
| Style authority | `work/style_contract.json` | One frozen palette, role→colour mapping, font stacks, type scale, strokes, radii and arrow grammar for the whole series |
| Asset authority | `work/asset_registry.json` | Semantic object → canonical asset id → supplied file / generated file / built-in vector fallback → hash → figures that reuse it |
| Content | `work/figures/<figure_id>.figure.json` | Labels, asset ids, semantic roles, nodes, compartments, directed/inhibitory connections, annotations and layout |
| Materialised results | `output/figures/<figure_id>.svg` + `.png` | Editable vector figure and raster preview rendered from the **same scene description** |
| Reuse contract | copied `style_contract.json`, `asset_registry.json`, `result.json` | Machine-readable style configuration, object mapping and honest case-level status |

The deliberately small **content schema contains no final colours or fonts**. Both SVG and PNG backends resolve every visual token from the frozen style contract. That makes drift structurally difficult rather than relying on a prompt request to “be consistent”.

## Core capabilities

- **Read-only intake** of `/input/case.json`, `task.md` and all supplied files, with a field index, image/SVG dimensions, SHA-256 inventory and the raw `output_contract` echoed verbatim.
- **Frozen style contract** with a publication-clean default profile, semantic entity roles (`metabolite`, `enzyme`, `ion`, `hormone`, …), explicit evidence/provenance fields and generation of a human/LLM-readable Style Card plus a shared image-model prompt suffix.
- **Canonical asset registry**: registers provided assets with hash verification, resolves files relative to the work directory, supports once-generated new assets and explicit built-in fallbacks, and refuses unregistered references or silently changed bytes.
- **Dual-output deterministic renderer** (`scripts/g01_render.py`):
  - editable standalone **SVG** using only the Python standard library;
  - optional **PNG** from the same scene through Pillow, supersampled for crisp edges;
  - contract-aware raster typography: the Pillow backend loads the family named by the frozen contract when installed (for example Verdana, Arial, Times New Roman, Georgia, Calibri, Microsoft YaHei, Noto or DejaVu), with per-glyph fallback only when that face lacks a character (CJK, superscripts, symbols);
  - rounded cards, pills, circles, ellipses, diamonds, hexagons, icon-only/image/text nodes, compartment panels, annotations, wrapped vector labels;
  - orthogonal, straight, curved or waypoint connectors, activation arrowheads, inhibition T-bars, dashed edges and haloed edge labels;
  - 41 original two-tone built-in fallback icons drawn from one primitive definition for both backends;
  - an auto-layout grid for brand-new diagrams while explicit pixel boxes remain preferred for reproduced layouts.
- **Hybrid image-model protocol**: when a missing pictorial object genuinely needs generative art, the Skill prescribes one-object-at-a-time asset generation with the Style Card, registration, reuse by id and a truthful `generation_ledger.json`; important scientific labels and connectors stay deterministic vector content. No model call is fabricated.
- **Independent audit** (`scripts/g01_audit.py`): palette closure and font-stack checks on every SVG text/paint attribute, XML/viewBox/dimension checks, absence of scripts/external links, PNG format/dimension verification, registry reference and SHA-256 checks, `result.json` `case_id`/required-field/required-file checks against the actual contract hints, and a machine-readable report.
- **Reuse by construction**: adding a figure means adding a content spec that references the existing contract and asset ids. Replacing or restyling a series means changing one upstream contract/spec and re-rendering.

## Usage

The evaluator mounts this package at `/skills/weekly-skill` and provides `/input/case.json`, `/input/task.md`, `/app/work` and `/app/output`. The full operating protocol is in [`SKILL.md`](SKILL.md).

```bash
export SKILL_DIR=/skills/weekly-skill
mkdir -p /app/work /app/output

# 1. Read-only inventory + human-readable brief (raw case files always win)
python3 -B "$SKILL_DIR/scripts/g01.py" intake --input /input --work /app/work

# 2. Initialise work state, then edit style_contract.json from the ACTUAL case
python3 -B "$SKILL_DIR/scripts/g01.py" init --input /input --work /app/work
#    ... set case-specific tokens/roles, then "locked": true

# 3. Register each canonical supplied asset once (repeat per asset / figure as needed)
python3 -B "$SKILL_DIR/scripts/g01.py" register-asset --work /app/work \
  --id atp --file /input/assets/atp.png --kind provided --semantic-object "ATP"

# 4. Read references/FIGURE_SPEC.md and author work/figures/<figure_id>.figure.json
#    Optionally inspect the generated style card:
python3 -B "$SKILL_DIR/scripts/g01.py" stylecard --work /app/work

# 5. Render every required figure; then inspect the real PNGs
python3 -B "$SKILL_DIR/scripts/g01.py" render --work /app/work --input /input \
  --spec /app/work/figures/fig1.figure.json \
  --out-svg /app/output/figures/fig1.svg --out-png /app/output/figures/fig1.png

# 6. Copy style_contract.json / asset_registry.json to the contract-declared paths,
#    write truthful /app/output/result.json (see references/OUTPUT_AND_AUDIT.md), then:
python3 -B "$SKILL_DIR/scripts/g01.py" audit --work /app/work --output /app/output --input /input
```

`render` defaults to `/app/output/figures/<figure_id>.svg|.png` when `/app/work` is the work directory; explicit `--out-*` options override that when a case contract asks for another location.

Requirements: Python 3.10+ for the CLI (tested with Python 3.15 on Windows); Pillow is optional for SVG-only generation and required for local PNG rasterisation. No third-party Python packages are required for intake, asset registration, style cards, SVG rendering, audit or package checking.

### Try it locally without any official data

```bash
python -B scripts/selftest.py              # full regression suite
python -B scripts/g01.py check-package --dir .
```

The regression test uses only the clearly labelled, self-authored fictional fixture under `examples/mini_series/`. It renders two series figures into a temporary directory, additionally registers a synthetic supplied PNG by SHA-256 and reuses it in two nodes, writes an illustrative `result.json`, passes audit, then verifies that an injected off-palette colour and tampered asset bytes are both rejected.

## Repository map

```text
.
├── SKILL.md                       # runtime entry: complete protocol, hard rules, failure handling
├── SUBMISSION.md                  # required contest narrative: 好任务 / 好作品 / 好效果
├── README.md / README.zh-CN.md    # project documentation (English / 简体中文)
├── LICENSE                        # MIT
├── .gitignore
├── references/
│   ├── FIGURE_SPEC.md             # complete figure-spec schema, shapes, edges, icons
│   └── OUTPUT_AND_AUDIT.md        # output contract, result.json recipe, audit semantics
├── resources/
│   └── default_style_contract.json
├── scripts/
│   ├── g01.py                     # CLI: intake/init/register-asset/stylecard/render/audit/check-package
│   ├── g01_common.py              # shared JSON/colour/hash helpers
│   ├── g01_icons.py               # 41 original two-tone vector icon definitions
│   ├── g01_render.py              # SVG + Pillow renderer from one scene description
│   ├── g01_audit.py               # independent deterministic auditor
│   └── selftest.py                # offline regression harness
└── examples/mini_series/          # illustrative fictional two-figure series (input + work templates)
    ├── input/{case.json,task.md}
    └── work/{style_contract.json,asset_registry.json,style_card.md,generation_ledger.json,figures/*.json}
```

At runtime additional working files (`intake.json`, `case_brief.md`, `render_manifest.json`, `audit_report.json`) and the final `output/` directory are generated; they are not committed here.

## Compliance and honest scope

- **Text-only Skill payload**: every file sent to the platform is UTF-8 text with an allowed extension (or extension-less `LICENSE`); there are no PNG/JPEG/PDF/Office binaries, symlinks, caches or credentials. The Git repository additionally tracks `.gitignore` for hygiene, but VCS metadata is skipped by `check-package` and deliberately excluded from the clean upload directory (some strict validators reject extensionless files other than `LICENSE`). `check-package` enforces payload file-count (≤50), per-file (≤500 KB) and total (≤2 MB) limits and scans for credential patterns.
- **No fabricated results**: this repository makes no claim of an official Playground score. Local verification is explicitly limited to the self-authored fixtures; `/input/case.json` and its `output_contract` are always authoritative at evaluation time.
- **Truthful status**: `result.json` is written only from actual generated files and checks; missing assets, tools or uncertain content must be reported rather than invented.
- **Scientific fidelity first**: the Skill does not invent scientific content. It provides a composer and protocol; the executing agent must transcribe the case's objects, labels, counts/directions, compartments and style requirements faithfully and inspect every rendered figure.
- **Known boundaries**: the deterministic composer targets schematic/mechanism/flow/block/compartment figures built from icons, images, shapes and connectors. Highly painterly illustrations need the documented hybrid/raster path and actual runtime image tools; arbitrary SVG assets need an SVG rasteriser (for example CairoSVG) to appear in locally rasterised PNG previews, although the SVG output itself embeds them correctly. Details and failure modes are reported honestly by the audit and in `SUBMISSION.md`.
