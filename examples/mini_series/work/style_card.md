# G01 Style Card — demo-glucose-series-clean-v1 — LOCKED

This card is the single visual authority for every figure in the series. Content may differ; these tokens do not.

## Canvas

- 1600 × 1000 px, background `background` = #FFFFFF, outer margin 48 px.
- All figures use the same canvas, margins, typography, stroke grammar and icon container.

## Palette (semantic roles)

| role | base / strong | soft fill used on cards |
|---|---|---|
| `primary` | #2563EB | #E5ECFD |
| `secondary` | #0D9488 | #E2F2F1 |
| `accent` | #D97706 | #FAEFE1 |
| `positive` | #16A34A | #E3F4E9 |
| `negative` | #DC2626 | #FBE5E5 |
| `signal` | #7C3AED | #EFE7FD |
| `cyan` | #0891B2 | #E1F2F6 |
| `rose` | #E11D48 | #FBE4E9 |
| `indigo` | #4F46E5 | #EAE9FC |
| `slate` | #475569 | #E9EBED |

Neutral tokens: `background`=#FFFFFF, `surface`=#F8FAFC, `surface_alt`=#F1F5F9, `ink`=#0F172A, `text`=#1E293B, `muted`=#64748B, `line`=#64748B, `line_soft`=#CBD5E1.

Explicit custom roles override the automatic tints: `{"metabolite": {"base": "accent"}, "transporter": {"base": "primary"}, "receptor": {"base": "primary"}, "enzyme": {"base": "secondary"}, "energy": {"base": "positive"}, "signal": {"base": "signal"}, "ion": {"base": "cyan"}, "hormone": {"base": "signal"}, "vesicle": {"base": "rose"}, "compartment": {"base": "slate"}}`.

## Typography

- `sans`: Arial, Helvetica Neue, Noto Sans CJK SC, Microsoft YaHei, PingFang SC, DejaVu Sans, sans-serif
- `serif`: Georgia, Times New Roman, Noto Serif CJK SC, SimSun, DejaVu Serif, serif
- `mono`: Consolas, DejaVu Sans Mono, Liberation Mono, monospace
- Default family: `sans`; line height 1.26.
- Size scale: display=52px, title=40px, subtitle=26px, heading=30px, label=26px, body=24px, small=20px, tiny=16px, caption=18px.

## Stroke, shape and connector grammar

- Stroke widths: thin=1.8, default=3.0, emphasis=4.0, connector=3.0, icon=3.0; rounded caps and joins everywhere.
- Shape: card radius 20 px, panel radius 26 px, node padding 18 px, built-in icon grid 100×100 scaled into a shared container; soft fills are the role base lightened toward white.
- Connectors: width 3.0 px, default colour token `line`, rounded arrowhead size 16 px, inhibition is a perpendicular blunt bar, dashed pattern [10, 8], labels 21 px on a background-coloured halo.

## Stability rules for a new or replaced figure

1. Reuse the same `style_contract.json` (same contract_id and hash); do not fork per-figure colours or fonts.
2. Reuse registered asset IDs for every recurring object; never regenerate or restyle an existing canonical asset for one figure only.
3. New objects become new canonical assets once, rendered in the same two-tone/line style as the existing set, then registered and reused.
4. Keep the same semantic roles: the same class of entity always gets the same role colour across the series.
5. Keep labels as vector text in the contract font stack; do not let an image model paint important text when the vector composer can place it.
6. If a supplied asset's pixels intentionally differ from the palette, keep the supplied asset unchanged and lock all surrounding chrome/text/connectors instead.

## Image-model prompt suffix (only for generating a NEW pictorial asset when vector icons are insufficient)

```text
Create a single isolated scientific illustration asset on a pure white background, centered, generous margins, no text, no labels, no watermark, no border. Clean flat vector style with subtle two-tone shading, smooth rounded shapes, consistent line weight, palette anchored on ink #0F172A, muted #64748B, primary #2563EB, secondary #0D9488, accent #D97706, positive #16A34A, negative #DC2626, signal #7C3AED. Match the visual language of the reference asset(s) supplied for style; do not copy their composition. Output one object only.
```

Use the SAME suffix and style reference(s) for every new asset in this series. Register the result with `g01.py register-asset` and reuse it by id; do not call the model again for another figure.
