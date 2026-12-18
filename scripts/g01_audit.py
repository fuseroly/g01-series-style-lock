"""Independent deterministic audit for G01 figure-series deliverables."""
from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from g01_common import (
    REPORT_SCHEMA, REGISTRY_SCHEMA, STYLE_SCHEMA, VERSION,
    css_font_family, deep_find, is_hex, lighten, load_json, mix, normalize_hex, save_json, sha256_file,
)
from g01_render import RenderError, registry_entries, validate_contract, validate_spec


def _check(checks: list, level: str, code: str, ok: bool, detail: str) -> None:
    checks.append({"level": level, "code": code, "ok": bool(ok), "detail": detail})


def _color_closure(contract: dict) -> set[str]:
    pal = [normalize_hex(v) for v in contract["colors"].values() if is_hex(v)]
    allowed = set(pal)
    for c in pal:
        for i in range(0, 101):
            allowed.add(lighten(c, i / 100.0))
            allowed.add(mix(c, "#000000", i / 100.0 * 0.3))
    allowed.update({"#000000", "#FFFFFF"})
    return allowed


def _hex_in_style(val: str) -> list[str]:
    if not val:
        return []
    return [m.group(0).upper() for m in re.finditer(r"#[0-9a-fA-F]{6}\b", val)]


def _inspect_svg(path: Path, contract: dict, allowed_colors: set[str], allowed_fonts: set[str]) -> tuple[dict, list[str]]:
    errors: list[str] = []
    info: dict[str, Any] = {"path": str(path), "exists": path.exists()}
    if not path.exists():
        return info, [f"SVG missing: {path}"]
    try:
        tree = ET.parse(path)
        root = tree.getroot()
    except Exception as exc:
        return info, [f"SVG XML parse failed: {exc}"]
    if not root.tag.endswith("svg"):
        errors.append(f"root element is not svg: {root.tag}")
    info["width"] = root.attrib.get("width")
    info["height"] = root.attrib.get("height")
    info["viewBox"] = root.attrib.get("viewBox")
    exp = f"{int(contract['canvas']['width'])} {int(contract['canvas']['height'])}"
    if info["viewBox"] != f"0 0 {exp}":
        errors.append(f"viewBox {info['viewBox']!r} != '0 0 {exp}'")
    if str(info["width"]) != str(int(contract["canvas"]["width"])) or str(info["height"]) != str(int(contract["canvas"]["height"])):
        errors.append("root width/height differ from contract canvas")
    colors: set[str] = set()
    fonts: set[str] = set()
    bad_colors: set[str] = set()
    bad_fonts: set[str] = set()
    tags: dict[str, int] = {}
    text_count = 0
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        tags[tag] = tags.get(tag, 0) + 1
        if tag in ("script", "foreignObject"):
            errors.append(f"active/unsafe element present: {tag}")
        for k, v in el.attrib.items():
            local = k.split("}")[-1].lower()
            if local.startswith("on"):
                errors.append(f"event attribute present: {local}")
            if local in ("href", "src") and v.lower().startswith(("http:", "https:", "javascript:")):
                errors.append(f"external/active href present: {v[:60]}")
            if local in ("fill", "stroke"):
                for c in _hex_in_style(v):
                    colors.add(c)
                    if c not in allowed_colors:
                        bad_colors.add(c)
            if local == "font-family":
                fonts.add(v)
                if v not in allowed_fonts:
                    bad_fonts.add(v)
            if local == "style":
                for c in _hex_in_style(v):
                    colors.add(c)
                    if c not in allowed_colors:
                        bad_colors.add(c)
        if tag == "text":
            text_count += 1
            if "font-family" not in el.attrib:
                errors.append("text element without explicit font-family")
    if bad_colors:
        errors.append("off-palette vector colours: " + ", ".join(sorted(bad_colors)))
    if bad_fonts:
        errors.append("off-contract font-family values: " + ", ".join(sorted(f[:80] for f in bad_fonts)))
    if text_count == 0:
        errors.append("SVG has no text elements; labels may have been flattened or lost")
    info.update({"colors": sorted(colors), "font_families": sorted(fonts), "tags": tags, "text_elements": text_count})
    return info, errors


def _inspect_png(path: Path, contract: dict) -> tuple[dict, list[str]]:
    info: dict[str, Any] = {"path": str(path), "exists": path.exists()}
    errors: list[str] = []
    if not path.exists():
        return info, [f"PNG missing: {path}"]
    info["bytes"] = path.stat().st_size
    if info["bytes"] < 1000:
        errors.append("PNG is suspiciously small")
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as im:
            info["format"] = im.format
            info["size"] = list(im.size)
            info["mode"] = im.mode
            im.verify()
        if info.get("format") != "PNG":
            errors.append(f"file is not PNG (format={info.get('format')})")
        if info.get("size") != [int(contract["canvas"]["width"]), int(contract["canvas"]["height"])]:
            errors.append(f"PNG size {info.get('size')} differs from contract canvas")
    except ImportError:
        # Signature check still works without Pillow.
        with open(path, "rb") as fh:
            sig = fh.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            errors.append("PNG signature invalid")
        info["pillow_checked"] = False
    except Exception as exc:
        errors.append(f"PNG verify failed: {exc}")
    return info, errors


def _candidate_paths(value: Any) -> list[tuple[str, bool]]:
    """Extract (path/glob, required) hints from heterogenous contract fields."""
    out: list[tuple[str, bool]] = []
    if isinstance(value, str):
        s = value.strip()
        if s and len(s) < 240 and ("/" in s or "\\" in s or "." in s or "*" in s or s.startswith("figures")):
            out.append((s, True))
    elif isinstance(value, list):
        for v in value:
            out.extend(_candidate_paths(v))
    elif isinstance(value, dict):
        required = value.get("required", True) is not False and value.get("optional", False) is not True
        descriptor_keys = {"path", "file", "filename", "name", "pattern", "glob", "relative_path"}
        if not (descriptor_keys & set(value.keys())):
            # Also accept a mapping of filename/path -> description.
            for k, v in value.items():
                ks = str(k).strip()
                is_optional = isinstance(v, dict) and (v.get("required") is False or v.get("optional") is True)
                if ks and len(ks) < 240 and any(ch in ks for ch in "./*\\") and not ks.startswith(("http:", "https:")):
                    out.append((ks, not is_optional))
            return out
        for k in ("path", "file", "filename", "name", "pattern", "glob", "relative_path"):
            if isinstance(value.get(k), str):
                out.append((value[k], required))
                break
    return out


def _normalize_output_candidate(s: str) -> str:
    s = s.strip().replace("\\", "/")
    for prefix in ("/app/output/", "app/output/", "output/", "./"):
        if s.startswith(prefix):
            s = s[len(prefix):]
    return s.lstrip("/")


def _check_contract_hints(case: dict, result: dict, output_dir: Path, checks: list) -> dict:
    summary: dict[str, Any] = {"output_contract_found": False}
    hits = deep_find(case, ["output_contract"])
    if not hits:
        _check(checks, "warning", "contract.present", False, "no output_contract key found in case.json; follow task.md and the raw input manually")
        return summary
    summary["output_contract_found"] = True
    oc = hits[0]["value"]
    summary["output_contract_type"] = type(oc).__name__
    summary["output_contract"] = oc
    required_fields: list[str] = []
    file_candidates: list[tuple[str, bool]] = []
    if isinstance(oc, dict):
        summary["top_level_keys"] = list(oc.keys())
        for k in ("required_fields", "result_required_fields", "required_result_fields", "mandatory_fields", "required_keys", "required"):
            if isinstance(oc.get(k), list):
                required_fields += [str(x) for x in oc[k] if isinstance(x, str)]
        # JSON-schema-like nested objects.
        for holder_name in ("result_json", "result", "result_schema", "schema", "properties"):
            holder = oc.get(holder_name)
            if isinstance(holder, dict):
                if isinstance(holder.get("required"), list):
                    required_fields += [str(x) for x in holder["required"] if isinstance(x, str)]
                if isinstance(holder.get("fields"), list):
                    for x in holder["fields"]:
                        if isinstance(x, str):
                            required_fields.append(x)
                        elif isinstance(x, dict) and x.get("required", True) is not False and isinstance(x.get("name"), str):
                            required_fields.append(x["name"])
                props = holder.get("properties")
                if isinstance(props, dict):
                    for pk, pv in props.items():
                        if isinstance(pv, dict) and pv.get("required") is True:
                            required_fields.append(str(pk))
        for k in ("required_outputs", "outputs", "deliverables", "artifacts", "files", "required_files"):
            if k in oc:
                file_candidates += _candidate_paths(oc[k])
        # A 'figures' declaration may itself name files.
        if isinstance(oc.get("figures"), (list, dict)):
            file_candidates += _candidate_paths(oc["figures"])
    elif isinstance(oc, list):
        file_candidates += _candidate_paths(oc)
    # Always mandatory under the challenge statement.
    if "case_id" not in required_fields:
        required_fields.insert(0, "case_id")
    summary["required_fields_detected"] = sorted(set(required_fields))
    missing_fields = [f for f in sorted(set(required_fields)) if f not in result]
    _check(checks, "error", "result.required_fields", not missing_fields, "all detected required result fields present: " + ", ".join(sorted(set(required_fields))) if not missing_fields else "result.json missing required fields: " + ", ".join(missing_fields))
    missing_files: list[str] = []
    checked_files: list[str] = []
    for raw, required in file_candidates:
        cand = _normalize_output_candidate(raw)
        # Skip prose-like values.
        if not cand or len(cand) > 200 or any(ch.isspace() for ch in cand) or cand.startswith(("http:", "https:")):
            continue
        if any(ch in cand for ch in "*?["):
            matches = list(output_dir.glob(cand))
            checked_files.append(cand)
            if required and not matches:
                missing_files.append(cand)
        else:
            target = output_dir / cand
            checked_files.append(cand)
            if required and not target.exists():
                missing_files.append(cand)
    summary["output_files_checked"] = sorted(set(checked_files))
    if checked_files:
        _check(checks, "error", "contract.required_files", not missing_files, "all detected declared output files exist" if not missing_files else "missing declared output files: " + ", ".join(sorted(set(missing_files))))
    else:
        _check(checks, "warning", "contract.files_inferred", True, "no explicit relative file paths detected in output_contract; verify raw contract manually")
    # If output_contract lists plain result keys, report (do not hard-fail on descriptors).
    if isinstance(oc, dict):
        plain = [k for k, v in oc.items() if not isinstance(v, (dict, list)) and k not in ("schema", "schema_version", "description", "notes", "note", "version")]
        missing_plain = [k for k in plain if k not in result]
        summary["plain_contract_keys_missing_from_result"] = missing_plain
        if missing_plain:
            _check(checks, "warning", "contract.plain_keys", False, "output_contract scalar keys not present in result.json: " + ", ".join(missing_plain))
        _check(checks, "info", "contract.raw", True, "raw output_contract is echoed in audit report; always read it directly")
    return summary


def audit_work(work_dir: os.PathLike | str, output_dir: os.PathLike | str, input_dir: os.PathLike | str | None = None, report_path: os.PathLike | str | None = None, allow_missing_result: bool = False, require_png: bool = True) -> dict:
    work = Path(work_dir).resolve()
    out = Path(output_dir).resolve()
    inp = Path(input_dir).resolve() if input_dir else None
    checks: list[dict] = []
    report: dict[str, Any] = {"schema": REPORT_SCHEMA, "tool_version": VERSION, "work_dir": str(work), "output_dir": str(out), "checks": checks}
    contract_path = work / "style_contract.json"
    registry_path = work / "asset_registry.json"
    if not contract_path.exists():
        _check(checks, "error", "style.exists", False, f"missing {contract_path}")
        report["ok"] = False
        report["errors"] = ["style contract missing"]
        if report_path:
            save_json(report_path, report)
        return report
    try:
        contract = load_json(contract_path)
        validate_contract(contract)
        _check(checks, "info", "style.schema", True, f"schema={contract.get('schema')} contract_id={contract.get('contract_id')}")
    except Exception as exc:
        _check(checks, "error", "style.valid", False, str(exc))
        report["ok"] = False
        report["errors"] = [str(exc)]
        if report_path:
            save_json(report_path, report)
        return report
    _check(checks, "error", "style.locked", contract.get("locked") is True, "style contract frozen (locked=true)" if contract.get("locked") is True else "style_contract.locked is not true; fill it from the case and freeze before rendering")
    if inp and (inp / "case.json").exists():
        case = load_json(inp / "case.json")
        exp_case = case.get("case_id") or case.get("id") or case.get("task_id") or (case.get("meta") or {}).get("case_id") if isinstance(case.get("meta"), dict) else case.get("case_id") or case.get("id") or case.get("task_id")
        if contract.get("case_id") in (None, ""):
            _check(checks, "warning", "style.case_id", False, "style_contract.case_id is empty")
        elif exp_case and str(contract.get("case_id")) != str(exp_case):
            _check(checks, "error", "style.case_id", False, f"style contract case_id {contract.get('case_id')!r} != case.json {exp_case!r}")
        else:
            _check(checks, "ok", "style.case_id", True, f"case_id={contract.get('case_id')}")
    # ---- registry ---------------------------------------------------------
    registry: dict = {"schema": REGISTRY_SCHEMA, "assets": {}}
    if registry_path.exists():
        try:
            registry = load_json(registry_path)
            entries = registry_entries(registry)
            _check(checks, "ok", "registry.load", True, f"{len(entries)} registered asset(s)")
            bad = []
            for aid, ent in entries.items():
                if ent.get("builtin_icon"):
                    continue
                raw = ent.get("file") or ent.get("path")
                if not raw:
                    bad.append(f"{aid}: no file")
                    continue
                fp = Path(str(raw))
                if not fp.is_absolute():
                    fp = (registry_path.parent / fp).resolve()
                if not fp.exists():
                    bad.append(f"{aid}: file missing ({raw})")
                    continue
                if ent.get("sha256") and str(ent["sha256"]).lower() != sha256_file(fp).lower():
                    bad.append(f"{aid}: sha256 mismatch")
            _check(checks, "error", "registry.assets", not bad, "all registered asset files resolve and hash-verify" if not bad else "; ".join(bad))
        except Exception as exc:
            _check(checks, "error", "registry.load", False, str(exc))
    else:
        _check(checks, "warning", "registry.exists", False, "no asset_registry.json; fine only if the case supplies no reusable assets and only built-in icons are used")
    # ---- figures ----------------------------------------------------------
    manifest_path = work / "render_manifest.json"
    manifest = load_json(manifest_path) if manifest_path.exists() else {}
    rendered_by_id = {}
    for rec in manifest.get("renders", []) if isinstance(manifest, dict) else []:
        if isinstance(rec, dict) and rec.get("figure_id"):
            rendered_by_id[str(rec["figure_id"])] = rec
    allowed_colors = _color_closure(contract)
    typo = contract.get("typography", {})
    allowed_fonts = {css_font_family(v) for v in typo.values() if isinstance(v, list)}
    fig_dir = work / "figures"
    specs = sorted(fig_dir.glob("*.figure.json")) + sorted(p for p in fig_dir.glob("*.json") if not p.name.endswith(".figure.json")) if fig_dir.exists() else []
    # De-duplicate if both patterns somehow hit same path.
    seen_paths = set()
    specs = [p for p in specs if not (p in seen_paths or seen_paths.add(p))]
    if not specs:
        _check(checks, "error", "figures.present", False, f"no figure specs in {fig_dir}")
    figure_reports = []
    all_fonts: set[str] = set()
    for sp in specs:
        try:
            spec = load_json(sp)
            validate_spec(spec)
        except Exception as exc:
            _check(checks, "error", f"spec.{sp.name}", False, str(exc))
            continue
        fid = str(spec["figure_id"])
        rec = rendered_by_id.get(fid, {})
        default_svg = out / "figures" / f"{fid}.svg"
        default_png = out / "figures" / f"{fid}.png"
        svg_path = Path(rec.get("svg", default_svg))
        png_path = Path(rec.get("png") or default_png)
        if not svg_path.is_absolute():
            svg_path = (work / svg_path).resolve() if not svg_path.exists() else svg_path.resolve()
        if not svg_path.exists() and default_svg.exists():
            svg_path = default_svg
        if not png_path.is_absolute():
            png_path = (work / png_path).resolve() if not png_path.exists() else png_path.resolve()
        if not png_path.exists() and default_png.exists():
            png_path = default_png
        sinfo, serr = _inspect_svg(svg_path, contract, allowed_colors, allowed_fonts)
        pinfo, perr = _inspect_png(png_path, contract)
        all_fonts.update(sinfo.get("font_families", []))
        errors = serr + perr
        _check(checks, "error", f"figure.{fid}", not errors, "SVG+PNG valid, palette/typography locked" if not errors else "; ".join(errors))
        if rec.get("png_status") == "ok_with_placeholders":
            _check(checks, "warning", f"figure.{fid}.raster_placeholder", False, "PNG preview contains placeholders for SVG-only assets (browser SVG is complete; install cairosvg or convert with runtime tool if PNG preview must show them)")
        figure_reports.append({"figure_id": fid, "spec": str(sp), "svg": sinfo, "png": pinfo, "errors": errors})
    report["figures"] = figure_reports
    report["font_families_used"] = sorted(all_fonts)
    if len(specs) > 1 and all_fonts:
        _check(checks, "ok", "series.typography", len(all_fonts) <= max(1, len(allowed_fonts)), f"series uses {len(all_fonts)} contract font stack(s) across {len(specs)} figure specs")
    # ---- result.json ------------------------------------------------------
    result_path = out / "result.json"
    result_summary: dict[str, Any] = {"path": str(result_path), "exists": result_path.exists()}
    if not result_path.exists():
        _check(checks, "warning" if allow_missing_result else "error", "result.exists", False, f"missing {result_path}")
    else:
        try:
            result = load_json(result_path)
            if not isinstance(result, dict):
                raise ValueError("result.json must be a JSON object")
            result_summary["keys"] = list(result.keys())
            expected_case = None
            case = None
            if inp and (inp / "case.json").exists():
                case = load_json(inp / "case.json")
                expected_case = case.get("case_id") or case.get("id") or case.get("task_id")
                meta = case.get("meta")
                if not expected_case and isinstance(meta, dict):
                    expected_case = meta.get("case_id")
            if "case_id" not in result or result.get("case_id") in (None, ""):
                _check(checks, "error", "result.case_id", False, "result.json missing non-empty case_id")
            elif expected_case and str(result["case_id"]) != str(expected_case):
                _check(checks, "error", "result.case_id", False, f"result.case_id {result['case_id']!r} != expected {expected_case!r}")
            else:
                _check(checks, "ok", "result.case_id", True, f"case_id={result.get('case_id')} expected={expected_case}")
            if case is not None:
                result_summary["contract"] = _check_contract_hints(case, result, out, checks)
        except Exception as exc:
            _check(checks, "error", "result.valid", False, f"result.json invalid: {exc}")
    report["result"] = result_summary
    # ---- required refs in specs ------------------------------------------
    referenced_assets: set[str] = set()
    for sp in specs:
        try:
            spec = load_json(sp)
        except Exception:
            continue
        for n in spec.get("nodes", []) or []:
            if isinstance(n, dict) and n.get("asset") not in (None, ""):
                referenced_assets.add(str(n["asset"]))
    entries = registry_entries(registry) if registry_path.exists() else {}
    missing_refs = sorted(a for a in referenced_assets if a not in entries)
    _check(checks, "error", "registry.references", not missing_refs, f"all {len(referenced_assets)} referenced asset id(s) registered" if not missing_refs else "spec references unregistered assets: " + ", ".join(missing_refs))
    report["referenced_assets"] = sorted(referenced_assets)
    errors = [c for c in checks if not c["ok"] and c["level"] == "error"]
    warnings = [c for c in checks if not c["ok"] and c["level"] == "warning"]
    report["error_count"] = len(errors)
    report["warning_count"] = len(warnings)
    report["ok"] = len(errors) == 0
    if report_path:
        save_json(report_path, report)
    return report


def format_audit(report: dict) -> str:
    lines = []
    lines.append(f"G01 audit: {'PASS' if report.get('ok') else 'FAIL'}  (errors={report.get('error_count', '?')}, warnings={report.get('warning_count', '?')})")
    for c in report.get("checks", []):
        mark = "PASS" if c["ok"] else ("FAIL" if c["level"] == "error" else "WARN" if c["level"] == "warning" else "INFO")
        lines.append(f"  [{mark}] {c['code']}: {c['detail']}")
    for f in report.get("figures", []):
        s, p = f.get("svg", {}), f.get("png", {})
        lines.append(f"  figure {f.get('figure_id')}: svg text={s.get('text_elements')} colors={len(s.get('colors', []))} png={p.get('size')} bytes={p.get('bytes')}")
    if report.get("font_families_used"):
        lines.append("  fonts used: " + " | ".join(report["font_families_used"])[:300])
    return "\n".join(lines)
