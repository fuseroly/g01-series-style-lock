#!/usr/bin/env python3
"""Offline, self-contained regression test for the G01 Skill package.

It uses ONLY the fictional mini_series fixture in examples/ (never official
answers), renders in a temporary directory, and exercises:
  * contract-locked SVG + Pillow PNG generation for two figures;
  * an actual supplied raster asset registered by SHA-256, embedded in SVG and
    reused by id in two nodes;
  * auto-generated result.json satisfying the illustrative output_contract;
  * passing audit, negative palette tamper detection, negative asset hash test;
  * text-only package compliance via g01.py check-package.

Run from anywhere:  python -B scripts/selftest.py
Exit 0 means every executed check passed; unavailable Pillow is reported as a
skipped raster check, never silently claimed as passed.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
G01 = HERE / "g01.py"
EX = ROOT / "examples" / "mini_series"


def run(args: list[str], expect: int | None = 0, contains: str | None = None) -> subprocess.CompletedProcess:
    cp = subprocess.run([sys.executable, "-B", str(G01)] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if expect is not None and cp.returncode != expect:
        raise AssertionError(f"command returned {cp.returncode}, expected {expect}: {' '.join(args)}\nSTDOUT:\n{cp.stdout}\nSTDERR:\n{cp.stderr}")
    if contains is not None and contains not in (cp.stdout + cp.stderr):
        raise AssertionError(f"expected text {contains!r} not found in output of {' '.join(args)}\n{cp.stdout}\n{cp.stderr}")
    return cp


def main() -> int:
    checks: list[str] = []
    tmp = Path(tempfile.mkdtemp(prefix="g01-selftest-"))
    try:
        inp = tmp / "input"
        work = tmp / "work"
        out = tmp / "output"
        shutil.copytree(EX / "input", inp)
        shutil.copytree(EX / "work", work)
        for junk in ("render_manifest.json", "audit_report.json", "style_card.md"):
            try:
                (work / junk).unlink()
            except FileNotFoundError:
                pass
        out.mkdir()

        # 0. Read-only intake and contract/registry validation.
        run(["intake", "--input", str(inp), "--work", str(work)])
        assert (work / "case_brief.md").exists() and "demo-glucose-series" in (work / "case_brief.md").read_text(encoding="utf-8")
        checks.append("intake reads actual case.json/task.md and emits field index + verbatim output_contract")

        # 1. Render the two fictional series figures.
        for fid in ("fig1_beta_cell", "fig2_target_cell"):
            cp = run(["render", "--work", str(work), "--input", str(inp), "--spec", str(work / "figures" / f"{fid}.figure.json"), "--out-dir", str(out)])
            assert '"png_status": "ok"' in cp.stdout
            assert (out / "figures" / f"{fid}.svg").exists() and (out / "figures" / f"{fid}.png").exists()
        checks.append("two series figures rendered from one locked contract as editable SVG + 1600x1000 PNG")

        # 2. Supplied raster asset: create once, register once, reuse twice.
        try:
            from PIL import Image, ImageDraw
            has_pil = True
        except Exception:
            has_pil = False
        if has_pil:
            assets = inp / "assets"
            assets.mkdir(exist_ok=True)
            asset_path = assets / "provided_gold_hex.png"
            im = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([10, 10, 182, 182], radius=36, fill="#FDE68A", outline="#B45309", width=8)
            d.ellipse([66, 62, 126, 122], fill="#F59E0B", outline="#92400E", width=6)
            d.line([(96, 44), (96, 148)], fill="#92400E", width=7)
            d.ellipse([90, 38, 102, 50], fill="#92400E")
            im.save(asset_path)
            run(["register-asset", "--work", str(work), "--id", "supplied_gold_hex", "--file", str(asset_path), "--kind", "provided", "--semantic-object", "Supplied fictional ligand (self-test only)", "--figures", "fig3_asset_reuse_probe"])
            spec = {
                "schema": "g01.figure_spec.v1", "figure_id": "fig3_asset_reuse_probe",
                "title": "Self-test: supplied bitmap reused by id inside the locked vector system",
                "description": "Synthetic verification figure; not part of the illustrative series.",
                "nodes": [
                    {"id": "ligand_a", "x": 140, "y": 230, "w": 380, "h": 130, "label": "Supplied ligand", "sublabel": "exact provided pixels", "asset": "supplied_gold_hex", "role": "accent"},
                    {"id": "glucose", "x": 610, "y": 230, "w": 340, "h": 130, "label": "Glucose", "sublabel": "reused canonical id", "asset": "glucose", "role": "metabolite"},
                    {"id": "ligand_b", "x": 140, "y": 540, "w": 380, "h": 130, "label": "Supplied ligand", "sublabel": "same asset id, no regeneration", "asset": "supplied_gold_hex", "role": "accent"},
                    {"id": "insulin", "x": 610, "y": 540, "w": 340, "h": 130, "label": "Insulin", "sublabel": "shared hormone asset", "asset": "insulin", "role": "hormone"},
                    {"id": "note", "x": 1000, "y": 230, "w": 420, "h": 130, "type": "text", "text": "One registry\n→ identical asset in every figure", "role": "signal", "font_size": 26, "align": "left"}
                ],
                "edges": [
                    {"from": "ligand_a", "to": "glucose", "kind": "arrow", "route": "straight"},
                    {"from": "glucose", "to": "ligand_b", "kind": "arrow", "route": "curved", "label": "reuse"}
                ],
                "annotations": [{"text": "Synthetic verification fixture — not an official case and not a claimed benchmark result.", "x": 120, "y": 830, "size": 22, "color": "muted"}]
            }
            (work / "figures" / "fig3_asset_reuse_probe.figure.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            cp = run(["render", "--work", str(work), "--input", str(inp), "--spec", str(work / "figures" / "fig3_asset_reuse_probe.figure.json"), "--out-dir", str(out)])
            assert '"png_status": "ok"' in cp.stdout and '"raster_placeholders": []' in cp.stdout
            svg3 = (out / "figures" / "fig3_asset_reuse_probe.svg").read_text(encoding="utf-8")
            assert svg3.count('data-g01-asset="supplied_gold_hex"') == 2
            assert "data:image/png;base64," in svg3
            reg = json.loads((work / "asset_registry.json").read_text(encoding="utf-8"))
            ent = reg["assets"]["supplied_gold_hex"]
            assert ent["sha256"] == hashlib.sha256(asset_path.read_bytes()).hexdigest()
            assert ent["file"] == "../input/assets/provided_gold_hex.png"
            checks.append("provided raster registered once with SHA-256, embedded as data URI and reused verbatim in two nodes")
        else:
            checks.append("SKIPPED supplied-raster check because Pillow is unavailable in the current Python")

        # 3. result.json for the illustrative contract — values are real local facts.
        renders = json.loads((work / "render_manifest.json").read_text(encoding="utf-8"))["renders"]
        result = {
            "case_id": "demo-glucose-series",
            "status": "success",
            "summary": "Self-test of the fictional mini_series fixture only; not an official case result or a benchmark score.",
            "style_config": "style_contract.json",
            "asset_registry": "asset_registry.json",
            "figures": [{"figure_id": r["figure_id"], "svg": f"figures/{r['figure_id']}.svg", "png": f"figures/{r['figure_id']}.png", "nodes": r["nodes"], "edges": r["edges"]} for r in renders],
        }
        (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for cfg in ("style_contract.json", "asset_registry.json"):
            shutil.copy2(work / cfg, out / cfg)
        run(["audit", "--work", str(work), "--output", str(out), "--input", str(inp)])
        rep = json.loads((work / "audit_report.json").read_text(encoding="utf-8"))
        assert rep["ok"] is True and rep["error_count"] == 0
        assert len(rep["figures"]) == 3
        checks.append("independent audit passes after reading result.json and the illustrative output_contract (3 figures)")

        # 4. Negative: off-palette colour injected into one SVG must be caught.
        svg1 = out / "figures" / "fig1_beta_cell.svg"
        original = svg1.read_text(encoding="utf-8")
        tampered = original.replace('fill="#FFFFFF"', 'fill="#FF00FF"', 1)
        assert tampered != original
        svg1.write_text(tampered, encoding="utf-8")
        cp = run(["audit", "--work", str(work), "--output", str(out), "--input", str(inp)], expect=1)
        assert "off-palette vector colours" in cp.stdout and "#FF00FF" in cp.stdout
        svg1.write_text(original, encoding="utf-8")
        checks.append("negative test: injected #FF00FF off-palette vector fill is rejected by audit")

        if has_pil:
            # 5. Negative: changing an immutable provided asset invalidates its hash.
            original_bytes = asset_path.read_bytes()
            asset_path.write_bytes(original_bytes + b"tamper")
            cp = run(["render", "--work", str(work), "--input", str(inp), "--spec", str(work / "figures" / "fig3_asset_reuse_probe.figure.json"), "--out-dir", str(out)], expect=3)
            assert "failed sha256 check" in cp.stderr
            asset_path.write_bytes(original_bytes)
            # restore a clean manifest record/output by re-rendering
            run(["render", "--work", str(work), "--input", str(inp), "--spec", str(work / "figures" / "fig3_asset_reuse_probe.figure.json"), "--out-dir", str(out)])
            checks.append("negative test: changed provided bytes are rejected by the SHA-256 guard at render time")
        run(["audit", "--work", str(work), "--output", str(out), "--input", str(inp)])
        checks.append("audit returns to PASS after restoring the original asset and SVG")

        # 6. Text-only package compliance (final docs are checked when present).
        cp = run(["check-package", "--dir", str(ROOT)], expect=None)
        if cp.returncode == 0:
            checks.append("package check: text-only allowed extensions, UTF-8, size/count limits, no credential patterns")
        else:
            checks.append("package check currently reports: " + (cp.stdout.strip().splitlines()[-1] if cp.stdout.strip() else cp.stderr.strip()))
        print("G01 SELFTEST SUMMARY")
        for i, c in enumerate(checks, 1):
            print(f"  {i:2d}. {c}")
        print(f"RESULT: {'PASS' if cp.returncode == 0 else 'PARTIAL'} ({len(checks)} checks executed; temporary artifacts removed)")
        return 0 if cp.returncode == 0 else 4
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
