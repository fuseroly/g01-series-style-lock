# Fictional mini series — offline verification fixture (not official data)

This directory is an **author-written, fictional teaching example** used only to exercise the Skill end to end. It is not an official Playground case, not a model answer, and its `output_contract` is illustrative rather than a prediction of hidden evaluator schemas.

- `input/task.md`, `input/case.json` — synthetic request for two consistent glucose-homeostasis figures, with semantic asset declarations and explicit style rules.
- `work/style_contract.json` — a filled, frozen version of the default contract: white background, publication-clean sans typography, semantic roles (`metabolite` amber, `transporter`/`receptor` blue, `enzyme` teal, `energy` green, `signal`/`hormone` violet, `ion` cyan, `vesicle` rose, `compartment` slate), same stroke/shape/edge grammar for every figure.
- `work/asset_registry.json` — 12 canonical ids registered through `g01.py register-asset`; because this is a self-contained fixture with no supplied bitmaps, they are explicitly recorded as `builtin_icon` fallbacks. Real cases with supplied assets must register those files by path/SHA-256 instead.
- `work/figures/fig1_beta_cell.figure.json` — series anchor, 8 nodes / 7 edges / 2 compartment panels.
- `work/figures/fig2_target_cell.figure.json` — new figure added under the same contract, reusing `glucose` and `insulin` and reusing the same semantic roles.
- `work/style_card.md` — Style Card output generated from the frozen contract.
- `work/generation_ledger.json` — intentionally empty: no image-generation tool was called for this fixture.

`scripts/selftest.py` copies these inputs/templates to a temporary directory, renders them there, adds one synthetic raster asset to test real supplied-asset embedding/reuse, writes an illustrative result, audits it, runs negative tests, and removes the temporary artifacts. Nothing in this folder is a claim about official scores or hidden test content.
