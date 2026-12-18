#!/usr/bin/env python3
"""G01 series-style-lock command line tool.

Typical runtime:
  python -B scripts/g01.py intake --input /input --work /app/work
  python -B scripts/g01.py init --input /input --work /app/work
  # edit /app/work/style_contract.json, register assets, author figure specs
  python -B scripts/g01.py register-asset --work /app/work --id atp --file /input/assets/atp.png --semantic-object "ATP"
  python -B scripts/g01.py render --work /app/work --input /input --spec /app/work/figures/fig1.figure.json
  python -B scripts/g01.py audit --work /app/work --output /app/output --input /input
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from g01_common import (  # noqa: E402
    FIGURE_SCHEMA, REGISTRY_SCHEMA, REPORT_SCHEMA, STYLE_SCHEMA, TEXT_EXTENSIONS, VERSION,
    deep_find, display_path, is_hex, load_json, now_iso, print_json, save_json, sha256_file, slug,
)
from g01_render import RenderError, render_figure, role_paint, validate_contract  # noqa: E402
from g01_audit import audit_work, format_audit  # noqa: E402

SKILL_ROOT = HERE.parent


def _safe_text(value: Any) -> str:
    return str(value).replace("\r\n", "\n").replace("\r", "\n")


def _preview(value: Any, limit: int = 150) -> str:
    if isinstance(value, str):
        s = " ".join(value.split())
    elif isinstance(value, (int, float, bool)) or value is None:
        s = json.dumps(value, ensure_ascii=False)
    elif isinstance(value, dict):
        s = "{" + ", ".join(str(k) for k in list(value.keys())[:8]) + (" ..." if len(value) > 8 else "") + "}"
    elif isinstance(value, list):
        s = f"list[{len(value)}]"
    else:
        s = str(value)
    s = s.replace("|", "\\|")
    return s if len(s) <= limit else s[:limit - 1] + "…"


def _flatten_fields(obj: Any, path: str = "$", depth: int = 0) -> list[dict]:
    rows: list[dict] = []
    if depth > 8:
        return rows
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            rows.append({"pointer": p, "type": type(v).__name__, "preview": _preview(v)})
            if isinstance(v, (dict, list)) and len(rows) < 600:
                rows.extend(_flatten_fields(v, p, depth + 1))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if i >= 80:
                rows.append({"pointer": f"{path}[...]", "type": "truncated", "preview": f"{len(obj) - i} more items"})
                break
            p = f"{path}[{i}]"
            rows.append({"pointer": p, "type": type(v).__name__, "preview": _preview(v)})
            if isinstance(v, (dict, list)) and len(rows) < 600:
                rows.extend(_flatten_fields(v, p, depth + 1))
    return rows


def _image_info(path: Path) -> dict:
    ext = path.suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg", ".pdf"}:
        return {}
    info: dict[str, Any] = {}
    if ext == ".svg":
        try:
            import xml.etree.ElementTree as ET
            root = ET.parse(path).getroot()
            info["svg_viewBox"] = root.attrib.get("viewBox")
            info["svg_width"] = root.attrib.get("width")
            info["svg_height"] = root.attrib.get("height")
        except Exception as exc:
            info["svg_parse_error"] = str(exc)
        return info
    if ext == ".pdf":
        return info
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as im:
            info["size"] = list(im.size)
            info["mode"] = im.mode
            info["format"] = im.format
    except Exception:
        pass
    return info


def cmd_intake(args: argparse.Namespace) -> int:
    inp = Path(args.input).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    case_path = inp / "case.json"
    task_path = inp / "task.md"
    case = load_json(case_path) if case_path.exists() else {}
    task_text = _safe_text(task_path.read_text(encoding="utf-8-sig")) if task_path.exists() else ""
    files = []
    if inp.exists():
        for p in sorted(inp.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(inp).as_posix()
            rec: dict[str, Any] = {"path": rel, "abs": str(p), "bytes": p.stat().st_size, "ext": p.suffix.lower(), "sha256": sha256_file(p)}
            rec.update(_image_info(p))
            files.append(rec)
    case_id = case.get("case_id") or case.get("id") or case.get("task_id") or (case.get("meta") or {}).get("case_id") if isinstance(case, dict) else None
    report: dict[str, Any] = {
        "schema": "g01.intake.v1", "tool_version": VERSION,
        "input_dir": str(inp), "work_dir": str(work), "case_id": case_id,
        "case_json_found": case_path.exists(), "task_md_found": task_path.exists(),
        "case_top_level_keys": list(case.keys()) if isinstance(case, dict) else None,
        "files": files,
        "image_or_document_files": [f["path"] for f in files if f["ext"] in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg", ".pdf"}],
        "output_contract_hits": deep_find(case, ["output_contract"]) if isinstance(case, (dict, list)) else [],
        "candidate_keys": {k: deep_find(case, [k]) for k in ("figures", "figure", "assets", "materials", "references", "style", "style_rules", "style_guide", "requirements", "outputs", "deliverables", "result_schema", "input_files", "objects")} if isinstance(case, (dict, list)) else {},
    }
    save_json(work / "intake.json", report)

    lines = ["# G01 intake brief (generated from actual input; raw case.json wins)", ""]
    lines.append(f"- Input directory: `{inp}`")
    lines.append(f"- Case id detected: `{case_id}`")
    lines.append(f"- case.json present: **{case_path.exists()}**; task.md present: **{task_path.exists()}**")
    lines.append(f"- Files found: **{len(files)}**")
    lines += ["", "## Input files", "", "| path | bytes | ext | dimensions / notes | sha256 (short) |", "|---|---:|---|---|---|"]
    for f in files:
        note = ""
        if "size" in f:
            note = "x".join(str(x) for x in f["size"]) + f" {f.get('mode', '')}".strip()
        elif f.get("svg_viewBox"):
            note = f"viewBox={f['svg_viewBox']}"
        elif f.get("svg_parse_error"):
            note = "SVG parse error: " + f["svg_parse_error"]
        lines.append(f"| `{f['path']}` | {f['bytes']} | {f['ext'] or '(none)'} | {note.replace('|', '/')} | `{f['sha256'][:12]}` |")
    lines += ["", "## case.json field index", "", "| JSON pointer | type | preview |", "|---|---|---|"]
    for row in _flatten_fields(case):
        lines.append(f"| `{row['pointer']}` | {row['type']} | {row['preview']} |")
    lines += ["", "## output_contract (verbatim; authoritative)", ""]
    if report["output_contract_hits"]:
        for h in report["output_contract_hits"]:
            lines.append(f"Source pointer: `{h['pointer']}`")
            lines.append("```json")
            lines.append(json.dumps(h["value"], ensure_ascii=False, indent=2))
            lines.append("```")
    else:
        lines.append("No `output_contract` key was found by intake. **Read task.md and raw case.json directly; require the actual contract before finalising.**")
    lines += ["", "## task.md (verbatim)", "", task_text if task_text else "_(task.md not present in input; rely on case.json and conversation context)_", ""]
    (work / "case_brief.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"INTAKE: {len(files)} files, case_id={case_id!r}; wrote {work / 'intake.json'} and {work / 'case_brief.md'}")
    print("NEXT: read work/case_brief.md in full, then fill style_contract.json, register assets, and author figure specs. Do not style anything before reading the actual case.")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    (work / "figures").mkdir(exist_ok=True)
    (work / "generated").mkdir(exist_ok=True)
    case_id = args.case_id
    if not case_id and args.input:
        cp = Path(args.input).resolve() / "case.json"
        if cp.exists():
            case = load_json(cp)
            case_id = case.get("case_id") or case.get("id") or case.get("task_id")
    contract_path = work / "style_contract.json"
    if contract_path.exists() and not args.force:
        contract = load_json(contract_path)
        print(f"INIT: kept existing {contract_path} (locked={contract.get('locked')}); use --force only to discard local edits intentionally")
    else:
        base = load_json(SKILL_ROOT / "resources" / "default_style_contract.json")
        base["case_id"] = case_id
        base["locked"] = False
        base["provenance"] = dict(base.get("provenance", {}))
        base["provenance"]["initialized_from"] = "resources/default_style_contract.json"
        save_json(contract_path, base)
        print(f"INIT: wrote default {contract_path}; edit it to actual case/reference requirements and set locked=true before rendering")
    registry_path = work / "asset_registry.json"
    if not registry_path.exists() or args.force:
        save_json(registry_path, {"schema": REGISTRY_SCHEMA, "case_id": case_id, "updated_at": now_iso(), "policy": {"provided_assets_first": True, "never_silently_substitute": True, "note": "Every supplied asset that a figure specifies must be registered here and referenced by its id; built-in icons are fallback only for unspecified objects."}, "assets": {}})
        print(f"INIT: wrote empty registry {registry_path}")
    else:
        print(f"INIT: kept existing {registry_path}")
    if not (work / "generation_ledger.json").exists():
        save_json(work / "generation_ledger.json", {"schema": "g01.generation_ledger.v1", "case_id": case_id, "entries": [], "note": "If an image-generation/editing tool is used, append the real tool, prompt/style-card id, reference assets, output file and seed if exposed. Never invent calls."})
    return 0


def _registry_path(work: Path) -> Path:
    return work / "asset_registry.json"


def cmd_register_asset(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    reg_path = _registry_path(work)
    if reg_path.exists():
        reg = load_json(reg_path)
    else:
        reg = {"schema": REGISTRY_SCHEMA, "case_id": None, "assets": {}}
    assets = reg.setdefault("assets", {})
    fp = None
    if args.file:
        fp = Path(args.file)
        if not fp.is_absolute():
            fp = (Path.cwd() / fp).resolve()
        if not fp.exists() or not fp.is_file():
            print(f"ERROR: asset file not found: {args.file}", file=sys.stderr)
            return 2
    elif not args.builtin_icon:
        print("ERROR: --file is required unless --builtin-icon names a canonical fallback icon", file=sys.stderr)
        return 2
    aid = args.id or slug(fp.stem if fp else args.builtin_icon, "asset")
    if aid in assets and not args.force:
        print(f"ERROR: asset id {aid!r} already registered. Reuse it (do not fork a lookalike); pass --force only to correct metadata for the same canonical asset.", file=sys.stderr)
        return 2
    entry: dict[str, Any] = {
        "id": aid,
        "kind": args.kind if fp else "builtin",
        "semantic_object": args.semantic_object or args.id or (fp.stem if fp else args.builtin_icon),
        "aliases": [a for a in (args.aliases or "").split(",") if a.strip()],
        "source": args.source or ("builtin_icon" if not fp else ("provided" if args.kind == "provided" else "other")),
        "figures": [f.strip() for f in (args.figures or "").split(",") if f.strip()],
        "usage": args.usage or "", "notes": args.notes or "",
    }
    if fp is not None:
        try:
            rel = os.path.relpath(fp, reg_path.parent).replace("\\", "/")
        except Exception:
            rel = str(fp)
        entry.update({"file": rel, "sha256": sha256_file(fp), "bytes": fp.stat().st_size})
    if args.builtin_icon:
        entry["builtin_icon"] = args.builtin_icon
    if args.origin_ref:
        entry["origin_ref"] = args.origin_ref
    if args.no_hash:
        entry.pop("sha256", None)
    assets[aid] = entry
    reg["updated_at"] = now_iso()
    if reg.get("case_id") is None:
        try:
            sc = load_json(work / "style_contract.json")
            reg["case_id"] = sc.get("case_id")
        except Exception:
            pass
    save_json(reg_path, reg)
    target = entry.get("file") or ("builtin_icon:" + str(entry.get("builtin_icon")))
    print(f"REGISTERED asset {aid!r} -> {target} ({entry.get('bytes', 'builtin')} bytes); semantic_object={entry['semantic_object']!r}; source={entry['source']!r}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    contract_path = Path(args.contract).resolve() if args.contract else work / "style_contract.json"
    registry_path = Path(args.registry).resolve() if args.registry else work / "asset_registry.json"
    spec_path = Path(args.spec).resolve()
    if not spec_path.exists():
        print(f"ERROR: spec not found: {spec_path}", file=sys.stderr)
        return 2
    try:
        spec_preview = load_json(spec_path)
        fid = str(spec_preview.get("figure_id") or slug(spec_path.stem.replace(".figure", ""), "figure"))
    except Exception as exc:
        print(f"ERROR: cannot read spec: {exc}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir).resolve() if args.out_dir else (work.parent / "output")
    svg_path = Path(args.out_svg).resolve() if args.out_svg else out_dir / "figures" / f"{fid}.svg"
    png_path = None
    if not args.no_png:
        png_path = Path(args.out_png).resolve() if args.out_png else svg_path.with_suffix(".png")
    inp = Path(args.input).resolve() if args.input else None
    try:
        res = render_figure(spec_path, contract_path, registry_path if registry_path.exists() else None, svg_path, png_path, work_dir=work, input_dir=inp, scale=args.scale)
    except RenderError as exc:
        print(f"RENDER ERROR: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"RENDER FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    res["svg"] = str(svg_path)
    if png_path is not None:
        res["png"] = str(png_path)
    manifest_path = work / "render_manifest.json"
    manifest = load_json(manifest_path) if manifest_path.exists() else {"schema": "g01.render_manifest.v1", "renders": []}
    manifest["renders"] = [r for r in manifest.get("renders", []) if str(r.get("figure_id")) != fid]
    manifest["renders"].append(res)
    save_json(manifest_path, manifest)
    print_json({"status": "rendered", **res})
    if png_path is not None and res.get("png_status") != "ok":
        print(f"WARNING: PNG status is {res.get('png_status')!r}; see audit. SVG is written.", file=sys.stderr)
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    out = Path(args.output).resolve()
    inp = Path(args.input).resolve() if args.input else None
    report_path = Path(args.report).resolve() if args.report else work / "audit_report.json"
    rep = audit_work(work, out, inp, report_path, allow_missing_result=args.allow_missing_result, require_png=not args.no_require_png)
    print(format_audit(rep))
    if args.json:
        print_json(rep)
    return 0 if rep.get("ok") else 1


def cmd_stylecard(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    cp = Path(args.contract).resolve() if args.contract else work / "style_contract.json"
    c = load_json(cp)
    validate_contract(c)
    lines = [f"# G01 Style Card — {c.get('contract_id')} — {'LOCKED' if c.get('locked') else 'DRAFT (freeze before rendering)'}", ""]
    lines += ["This card is the single visual authority for every figure in the series. Content may differ; these tokens do not.", ""]
    lines += ["## Canvas", "", f"- {c['canvas']['width']} × {c['canvas']['height']} px, background `{c['canvas']['background']}` = {c['colors'].get(c['canvas']['background'], c['canvas']['background'])}, outer margin {c['canvas'].get('margin', 48)} px.", "- All figures use the same canvas, margins, typography, stroke grammar and icon container."]
    lines += ["", "## Palette (semantic roles)", "", "| role | base / strong | soft fill used on cards |", "|---|---|---|"]
    for k, v in c["colors"].items():
        if not is_hex(v):
            continue
        if k in ("background", "surface", "surface_alt", "ink", "text", "muted", "line", "line_soft"):
            continue
        p = role_paint(c, k, "soft")
        lines.append(f"| `{k}` | {p['base']} | {p['fill']} |")
    lines += ["", "Neutral tokens: " + ", ".join(f"`{k}`={v}" for k, v in c["colors"].items() if is_hex(v) and k in ("background", "surface", "surface_alt", "ink", "text", "muted", "line", "line_soft")) + "."]
    if c.get("roles"):
        lines += ["", "Explicit custom roles override the automatic tints: `" + json.dumps(c["roles"], ensure_ascii=False) + "`."]
    typo = c["typography"]
    lines += ["", "## Typography", ""]
    for key in ("sans", "serif", "mono"):
        if key in typo and isinstance(typo[key], list):
            lines.append(f"- `{key}`: {', '.join(typo[key])}")
    lines.append(f"- Default family: `{typo.get('default', 'sans')}`; line height {typo.get('line_height', 1.26)}.")
    lines.append("- Size scale: " + ", ".join(f"{k}={v}px" for k, v in typo.get("size", {}).items()) + ".")
    lines += ["", "## Stroke, shape and connector grammar", ""]
    lines.append("- Stroke widths: " + ", ".join(f"{k}={v}" for k, v in c["stroke"].items() if isinstance(v, (int, float))) + "; rounded caps and joins everywhere.")
    lines.append("- Shape: card radius " + str(c["shape"].get("radius_card")) + " px, panel radius " + str(c["shape"].get("radius_panel")) + " px, node padding " + str(c["shape"].get("node_padding")) + " px, built-in icon grid 100×100 scaled into a shared container; soft fills are the role base lightened toward white.")
    e = c["edges"]
    lines.append(f"- Connectors: width {e.get('width')} px, default colour token `{e.get('color')}`, rounded arrowhead size {e.get('arrow_size')} px, inhibition is a perpendicular blunt bar, dashed pattern {e.get('dash')}, labels {e.get('label_size')} px on a background-coloured halo.")
    lines += ["", "## Stability rules for a new or replaced figure", "", "1. Reuse the same `style_contract.json` (same contract_id and hash); do not fork per-figure colours or fonts.", "2. Reuse registered asset IDs for every recurring object; never regenerate or restyle an existing canonical asset for one figure only.", "3. New objects become new canonical assets once, rendered in the same two-tone/line style as the existing set, then registered and reused.", "4. Keep the same semantic roles: the same class of entity always gets the same role colour across the series.", "5. Keep labels as vector text in the contract font stack; do not let an image model paint important text when the vector composer can place it.", "6. If a supplied asset's pixels intentionally differ from the palette, keep the supplied asset unchanged and lock all surrounding chrome/text/connectors instead."]
    lines += ["", "## Image-model prompt suffix (only for generating a NEW pictorial asset when vector icons are insufficient)", "", "```text", "Create a single isolated scientific illustration asset on a pure white background, centered, generous margins, no text, no labels, no watermark, no border. Clean flat vector style with subtle two-tone shading, smooth rounded shapes, consistent line weight, palette anchored on " + ", ".join(f"{k} {v}" for k, v in c["colors"].items() if is_hex(v) and k in ("ink", "primary", "secondary", "accent", "positive", "negative", "signal", "muted")) + ". Match the visual language of the reference asset(s) supplied for style; do not copy their composition. Output one object only.", "```", "", "Use the SAME suffix and style reference(s) for every new asset in this series. Register the result with `g01.py register-asset` and reuse it by id; do not call the model again for another figure.", ""]
    text = "\n".join(lines)
    out = Path(args.out).resolve() if args.out else work / "style_card.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text if args.stdout else f"STYLECARD: wrote {out} ({len(text)} chars)")
    return 0


def cmd_check_package(args: argparse.Namespace) -> int:
    root = Path(args.dir).resolve()
    allowed_ext = set(TEXT_EXTENSIONS)
    # These files belong in the Git repository but are NOT part of the
    # platform payload: some strict challenge validators reject extensionless
    # files other than LICENSE. Keep the repo hygienic and submit a clean copy.
    repo_metadata = {".gitignore", ".gitattributes"}
    files: list[Path] = []
    problems: list[str] = []
    warnings: list[str] = []
    secret_patterns = [
        ("bearer token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{20,}")),
        ("asp token", re.compile(r"\basp_[A-Za-z0-9]{30,}\b")),
        ("api key-like", re.compile(r"\b(sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{24,}|AKIA[0-9A-Z]{16})\b")),
        ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", ".mypy_cache"}]
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            if name.lower() in repo_metadata:
                warnings.append(f"Git metadata {rel} is kept in the repository but is deliberately excluded from the platform payload; submit a clean copy without it")
                continue
            if p.is_symlink():
                problems.append(f"symlink not allowed: {rel}")
                continue
            files.append(p)
            ext = p.suffix.lower()
            base_ok = name in {"LICENSE", "LICENCE", ".editorconfig"}
            if ext not in allowed_ext and not base_ok:
                problems.append(f"forbidden/non-text file type: {rel}")
            size = p.stat().st_size
            if size > 500 * 1024:
                problems.append(f"file exceeds 500 KB: {rel} ({size} bytes)")
            raw = p.read_bytes()
            if b"\x00" in raw:
                problems.append(f"NUL byte / binary content: {rel}")
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                problems.append(f"not valid UTF-8: {rel} ({exc})")
                continue
            for label, rx in secret_patterns:
                if rx.search(text):
                    problems.append(f"possible credential ({label}) in {rel}")
            if rel == "GITHUB_URL.txt":
                first = text.strip().splitlines()[0] if text.strip() else ""
                if not re.match(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", first):
                    warnings.append("GITHUB_URL.txt first line is not yet a GitHub repository URL")
    total = sum(p.stat().st_size for p in files)
    if len(files) > 50:
        problems.append(f"more than 50 text files: {len(files)}")
    if total > 2 * 1024 * 1024:
        problems.append(f"total exceeds 2 MB: {total} bytes")
    required = ["SKILL.md", "SUBMISSION.md"]
    for r in required:
        if not (root / r).exists():
            problems.append(f"missing required root file: {r}")
    skill_md = root / "SKILL.md"
    if skill_md.exists():
        t = skill_md.read_text(encoding="utf-8-sig")
        if not t.startswith("---\n"):
            problems.append("SKILL.md missing YAML frontmatter opening ---")
        else:
            end = t.find("\n---", 4)
            fm = t[4:end] if end > 0 else ""
            if not re.search(r"(?m)^name:\s*\S+", fm):
                problems.append("SKILL.md frontmatter missing name")
            if not re.search(r"(?m)^description:\s*\S+", fm):
                problems.append("SKILL.md frontmatter missing description")
    result = {"ok": not problems, "root": str(root), "file_count": len(files), "total_bytes": total, "files": [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size} for p in files], "problems": problems, "warnings": warnings}
    if args.json:
        print_json(result)
    else:
        print(f"PAYLOAD CHECK: {'PASS' if result['ok'] else 'FAIL'} — {len(files)} text files, {total} bytes ({total / 1024:.1f} KB), limit 50 files / 500 KB each / 2 MB total")
        for w in warnings:
            print("  WARN " + w)
        for p in problems:
            print("  FAIL " + p)
        if result["ok"]:
            print("  OK: all files UTF-8 text of allowed types; no binary signatures, credential patterns, symlinks or skeleton omissions detected.")
    return 0 if result["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="g01.py", description="G01 series-style-lock: intake, register assets, render contract-locked SVG+PNG, audit, package check.")
    p.add_argument("--version", action="version", version=f"g01 series-style-lock {VERSION}")
    sub = p.add_subparsers(dest="command", required=True)

    q = sub.add_parser("intake", help="read-only inventory of /input + human-readable case brief")
    q.add_argument("--input", default="/input")
    q.add_argument("--work", default="/app/work")
    q.set_defaults(func=cmd_intake)

    q = sub.add_parser("init", help="create editable style contract, asset registry and figure workspace")
    q.add_argument("--work", default="/app/work")
    q.add_argument("--input", default=None)
    q.add_argument("--case-id", default=None)
    q.add_argument("--force", action="store_true")
    q.set_defaults(func=cmd_init)

    q = sub.add_parser("register-asset", help="register one canonical reusable asset by id (file hash recorded)")
    q.add_argument("--work", default="/app/work")
    q.add_argument("--id", default=None)
    q.add_argument("--file", default=None)
    q.add_argument("--kind", default="provided", help="provided | generated | derived | logo | icon | texture | other")
    q.add_argument("--semantic-object", default=None)
    q.add_argument("--source", default=None)
    q.add_argument("--aliases", default=None, help="comma separated alternative labels for the same object")
    q.add_argument("--figures", default=None, help="comma separated figure ids where this asset must appear")
    q.add_argument("--usage", default=None)
    q.add_argument("--notes", default=None)
    q.add_argument("--origin-ref", default=None)
    q.add_argument("--builtin-icon", default=None, help="register a built-in icon name as a canonical asset id (fallback objects only)")
    q.add_argument("--no-hash", action="store_true")
    q.add_argument("--force", action="store_true")
    q.set_defaults(func=cmd_register_asset)

    q = sub.add_parser("stylecard", help="write human/LLM-readable style card and image-model prompt suffix from contract")
    q.add_argument("--work", default="/app/work")
    q.add_argument("--contract", default=None)
    q.add_argument("--out", default=None)
    q.add_argument("--stdout", action="store_true")
    q.set_defaults(func=cmd_stylecard)

    q = sub.add_parser("render", help="materialise one figure spec as editable SVG and PNG preview")
    q.add_argument("--work", default="/app/work")
    q.add_argument("--spec", required=True)
    q.add_argument("--contract", default=None)
    q.add_argument("--registry", default=None)
    q.add_argument("--input", default=None)
    q.add_argument("--out-dir", default=None)
    q.add_argument("--out-svg", default=None)
    q.add_argument("--out-png", default=None)
    q.add_argument("--no-png", action="store_true")
    q.add_argument("--scale", type=int, default=2, help="Pillow supersampling factor (output is always contract canvas size)")
    q.set_defaults(func=cmd_render)

    q = sub.add_parser("audit", help="independently verify contract lock, SVG palette/fonts, PNGs, registry refs, result.json")
    q.add_argument("--work", default="/app/work")
    q.add_argument("--output", default="/app/output")
    q.add_argument("--input", default=None)
    q.add_argument("--report", default=None)
    q.add_argument("--allow-missing-result", action="store_true")
    q.add_argument("--no-require-png", action="store_true")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_audit)

    q = sub.add_parser("check-package", help="check skill package text-only/type/size/UTF-8/credential rules")
    q.add_argument("--dir", default=str(SKILL_ROOT))
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_check_package)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
