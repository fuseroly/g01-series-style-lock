# Figure spec reference (`g01.figure_spec.v1`)

A figure spec describes **what is drawn** (scientific content and layout). It never stores final hex colours, fonts, stroke weights or radii: those come from `work/style_contract.json`. Save specs as UTF-8 JSON under `work/figures/<figure_id>.figure.json`.

Author each spec only after reading the actual `case.json` / `task.md`. Every label, node, arrowhead type and asset id is a content claim; leave it out or mark it uncertain rather than invent it.

## Minimal skeleton

```json
{
  "schema": "g01.figure_spec.v1",
  "figure_id": "fig1",
  "series_role": "anchor | new | replacement",
  "description": "What this figure communicates (one sentence).",
  "title": "Optional in-figure title; omit if the source has no title.",
  "source_refs": ["case.json#/figures/0", "input/source_fig1.png"],
  "nodes": [
    {"id": "n1", "x": 130, "y": 190, "w": 300, "h": 110,
     "label": "Glucose", "sublabel": "extracellular",
     "asset": "glucose", "role": "metabolite"}
  ],
  "edges": [
    {"from": "n1", "to": "n2", "kind": "arrow", "route": "orthogonal", "label": "uptake"}
  ],
  "panels": [
    {"x": 70, "y": 118, "w": 1460, "h": 162, "label": "Extracellular fluid", "role": "compartment"}
  ],
  "annotations": [
    {"text": "Optional note or legend line", "x": 110, "y": 858, "size": 22, "color": "muted"}
  ]
}
```

All numeric geometry is in **contract canvas pixels** with origin at top-left. The default canvas is 1600 × 1000; change `canvas.width/height` in the contract once for the whole series if the case requires another size. Keep content at least `canvas.margin` px from edges. Leave roughly 120 px at the top when using a 40 px title; for example put content panels at y ≥ 118.

## Nodes

| field | required | meaning |
|---|---|---|
| `id` | yes | unique string within the figure; edges refer to it |
| `x`,`y`,`w`,`h` | yes* | top-left box and size in canvas pixels (*or supply a top-level `layout` grid, see below) |
| `shape` or `type` | no | `card`/`rounded` (default), `rect`, `pill`, `circle`, `ellipse`, `diamond`, `hexagon`, `icon`, `image`, `text`; `box`/`roundrect`/`oval` are aliases |
| `label`, `sublabel` | no | exact scientific text and optional secondary text; wrap automatically inside the shape |
| `asset` | no | canonical asset id from `asset_registry.json`. **Preferred** whenever the object is supplied or recurring. If present, it must exist and hash-match. |
| `icon` | no | built-in fallback icon name; use only for an object with no supplied/canonical asset. A registered asset id is more reusable across figures. |
| `role` | no | semantic role name: palette key (`primary`, `secondary`, `accent`, `positive`, `negative`, `signal`, `cyan`, `rose`, `indigo`, `slate`) or a custom role defined in `style_contract.roles` (e.g. `metabolite`, `enzyme`, `ion`). Default `primary`. |
| `style` | no | `soft` (tinted fill + role stroke, default), `solid`/`filled`, `outline`, `tint`/`flat` |
| `fill`,`stroke`,`text_color` | no | rare explicit overrides using palette tokens, `token:lighten:0.3` or `#RRGGBB`; they are still palette-audited. Prefer roles so the series stays coherent. |
| `font` | no | typography stack key (`sans`, `serif`, `mono`); default comes from contract |
| `font_size`, `sub_size` | no | logical px; default from contract label size (26) and ~0.76× for sublabel |
| `weight` | no | `regular`, `medium`, `semibold`, `bold`; default `semibold` |
| `icon_size` | no | maximum artwork box in px (default contract shape.icon_max=112) |
| `padding`, `rx`, `stroke_width`, `dash`/`dashed`, `opacity`, `z` | no | geometry/stack overrides resolved per node; prefer leaving them at contract defaults |
| `align` | no | text nodes / wide cards: `left` or `center` |

`label` and `sublabel` accept explicit `\n`. Greek letters, charges (Ca²⁺), arrows and CJK are plain Unicode text. Do not rasterise text into an image model when it can be placed as vector text.

### How artwork flows inside shapes

- **Wide card** (`w ≥ 2.05 h`): artwork sits in a square container on the left, label/sublabel stack to the right. This is the workhorse node for pathways and block diagrams.
- **Square/vertical card**: artwork above, caption stack below.
- **`circle`/`ellipse`/`diamond`/`hexagon`**: artwork in the upper part, caption centred below; without caption the artwork is centred.
- **`icon`**: transparent icon-only node (asset or builtin) with optional bottom caption. Its bounding box is entirely artwork (+ caption).
- **`image`**: artwork fills the box (aspect-fit). Use for a supplied picture that should not be wrapped in card chrome.
- **`text`**: only a text block; no background.
- A card with neither label nor artwork is still valid as a coloured shape/background; put z-order behind other nodes with `"z": -1`.

### Automatic grid layout

Explicit coordinates are strongly preferred when reproducing or replacing a known figure. For a brand-new figure, if all nodes omit `x/y/w/h`, add:

```json
"layout": {"mode": "grid", "cols": 3, "x": 120, "y": 220, "w": 320, "h": 120, "gap_x": 70, "gap_y": 90}
```

Modes: `grid`, `row`, `column`. Individual nodes may still carry explicit coordinates.

## Panels (compartments / containers / background groups)

Draw order: background → title/subtitle → panels → edges/arrowheads → nodes in stable `z`/input order → edge labels → annotations. Panels are rounded tinted regions behind nodes. Use them for extracellular/intracellular compartments, organs, layers, stages or labelled groups.

| field | meaning |
|---|---|
| `x`,`y`,`w`,`h` | region (required) |
| `label` | panel/chip caption, e.g. `"A"`, `"Mitochondrion"` |
| `role` | base colour role; default `slate`. A `transporter`/`primary` panel gives a soft blue compartment. |
| `fill`,`stroke`,`tint`,`stroke_width`,`rx` | optional overrides; `tint` is lighten amount toward white (default 0.94) |
| `dash` | `true` or list such as `[12, 8]` for dashed border |

Panel label chips are drawn at the top-left; keep nodes below y+58 or to the right of the chip so the chip does not cover content.

## Edges

| field | meaning |
|---|---|
| `from`,`to` | source and target node ids (required) |
| `kind` | `arrow` (default), `inhibition`/`inhibit`/`repression` (T-bar), `none` (plain line), `both`; alias `arrow` key may be used |
| `route` | `orthogonal` elbow (default), `straight`, `curved` (quadratic), or use explicit `via` |
| `label` | short edge label drawn on a background-coloured halo; omit for very short gaps to avoid crowding |
| `label_at` | 0..1 position along route (default 0.5) |
| `role` or `color` | palette token/role for the stroke; default `edges.color` (`line`) |
| `width`,`dashed`/`dash`,`arrow_size`,`arrow_half_width`,`curvature` | optional overrides; defaults from contract `edges` |
| `via` | list of `[x, y]` waypoints inserted between boundary-clipped endpoints |
| `id` | optional stable id for provenance/audit metadata |

Arrowheads and the inhibition bar are drawn just outside the target node border. If two connectors would enter and leave the same side of a node at the same point, route one `straight`/`curved`/`via` so arrowheads remain distinguishable (see `fig2_target_cell`).

## Annotations

Plain text notes, legend lines, axis-like labels or caveats:

```json
{"text": "ATP closes KATP channels", "x": 900, "y": 850, "size": 22, "color": "muted", "align": "left", "max_width": 500}
```

`align`: `left`/`start`, `center`/`middle`, `right`/`end`. `color` is a token, role or hex. Optional `box: true` draws a rounded surface box with `padding` (10), `box_fill` (`surface`), `box_stroke` (`line_soft`). `weight` may be `regular`/`semibold`/`bold`; `font` picks a stack.

## Built-in fallback icon names

`cell, nucleus, mitochondria, dna, rna, protein, antibody, bacterium, virus, neuron, brain, heart, lung, liver, kidney, flask, test_tube, petri_dish, syringe, pill, drop, molecule, atom, leaf, membrane, receptor, ion_channel, sun, bolt, gear, network, document, database, chart, check, warning, lightbulb, shield, target, thermometer, clock` (plus common aliases such as `mitochondrion`, `bacteria`, `gpcr`, `bar_chart`). Icons are drawn from one two-tone primitive definition in both SVG and PNG, so the same name is pixel-identical wherever used. **Fallback icons never replace a supplied canonical asset for a specified object.**

## What the renderer guarantees — and what you must guarantee

Guaranteed by the tool:

- Every vector fill/stroke resolves from the contract palette (tints included) and every text uses one contract font stack; audit checks this independently.
- Same canvas, shape grammar, icon definitions, arrow grammar, spacing defaults across all specs sharing the contract.
- SVG is standalone, text-editable, labels remain `<text>`; raster/SVG assets embedded as data URIs; PNG is rendered from the same scene description.
- Hash-check of registered files and hard failure on unregistered asset ids.

Your responsibility as the author:

- Scientific accuracy, completeness, node/edge counts, direction/inhibition semantics, exact labels/units, relative spatial layout and orientation come from the case. The renderer cannot infer them.
- Do not drop hard-to-draw content to make a cleaner figure. Add the node/edge/annotation or use a hybrid pictorial path; record genuine uncertainty.
- Do not edit rendered SVG/PNG by hand to add off-system styles: fix the contract or spec and re-render, then re-audit.
