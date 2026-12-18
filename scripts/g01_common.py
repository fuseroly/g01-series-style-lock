"""Shared, dependency-free helpers for the G01 figure-series Skill.

Only the Python standard library is required here. Pillow is optional and is
needed only when a PNG preview has to be rasterised locally.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

VERSION = "1.0.0"
STYLE_SCHEMA = "g01.style_contract.v1"
REGISTRY_SCHEMA = "g01.asset_registry.v1"
FIGURE_SCHEMA = "g01.figure_spec.v1"
REPORT_SCHEMA = "g01.audit_report.v1"

TEXT_EXTENSIONS = {
    ".md", ".txt", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".csv", ".tsv",
    ".tex", ".py", ".sh", ".js", ".mjs", ".cjs", ".ts", ".html", ".htm", ".css",
    ".svg", ".xml", ".ini", ".cfg", ".conf", ".r", ".rmd", ".bib", ".dot", ".mmd",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: os.PathLike | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: os.PathLike | str) -> Any:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_json(path: os.PathLike | str, obj: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def slug(value: str, fallback: str = "item") -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value).strip()).strip("-._").lower()
    s = re.sub(r"-{2,}", "-", s)
    return s or fallback


def as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def deep_find(obj: Any, wanted_keys: Iterable[str], path: str = "$") -> list[dict]:
    """Return every JSON pointer whose object key is one of wanted_keys."""
    wanted = {k.lower() for k in wanted_keys}
    found: list[dict] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if str(k).lower() in wanted:
                found.append({"pointer": p, "key": k, "value": v})
            found.extend(deep_find(v, wanted_keys, p))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found.extend(deep_find(v, wanted_keys, f"{path}[{i}]"))
    return found


HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def is_hex(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX_RE.match(value.strip()))


def normalize_hex(value: str) -> str:
    v = value.strip()
    if not HEX_RE.match(v):
        raise ValueError(f"not a hex colour: {value!r}")
    v = v[1:]
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) == 8:
        v = v[:6]
    return "#" + v.upper()


def hex_to_rgb(value: str) -> tuple[float, float, float]:
    v = normalize_hex(value)[1:]
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_to_hex(rgb: Iterable[float]) -> str:
    vals = []
    for c in rgb:
        c = max(0.0, min(255.0, float(c)))
        vals.append(int(round(c)))
    return "#{:02X}{:02X}{:02X}".format(*vals)


def mix(c1: str, c2: str, t: float) -> str:
    """Linear sRGB interpolation; t=0 -> c1, t=1 -> c2."""
    t = max(0.0, min(1.0, float(t)))
    a = hex_to_rgb(c1)
    b = hex_to_rgb(c2)
    return rgb_to_hex(a[i] + (b[i] - a[i]) * t for i in range(3))


def lighten(c: str, t: float) -> str:
    return mix(c, "#FFFFFF", t)


def darken(c: str, t: float) -> str:
    return mix(c, "#000000", t)


def rel_luminance(c: str) -> float:
    vals = []
    for ch in hex_to_rgb(c):
        x = ch / 255.0
        vals.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def best_text_on(bg: str, colors: dict[str, str]) -> str:
    """Pick the contract's text token with the stronger WCAG contrast."""
    candidates = [colors.get("ink", "#0F172A"), colors.get("background", "#FFFFFF"), colors.get("text", "#1E293B")]
    scored = [(contrast_ratio(bg, c), c) for c in candidates if is_hex(c)]
    return max(scored)[1] if scored else "#0F172A"


def resolve_color(contract: dict, value: Any, default: str | None = None) -> str:
    """Resolve '#RRGGBB', a palette token, or 'token:lighten:0.2' to a hex colour."""
    colors = contract.get("colors", {})
    if value is None:
        if default is None:
            raise ValueError("colour is required")
        value = default
    if not isinstance(value, str):
        raise ValueError(f"colour must be a string, got {value!r}")
    v = value.strip()
    if is_hex(v):
        return normalize_hex(v)
    if v in colors:
        c = colors[v]
    elif ":" in v:
        parts = v.split(":")
        if len(parts) != 3 or parts[0] not in colors:
            raise ValueError(f"unknown derived colour token: {value!r}")
        c = colors[parts[0]]
        try:
            t = float(parts[2])
        except ValueError as exc:
            raise ValueError(f"bad tint amount in {value!r}") from exc
        c = lighten(c, t) if parts[1] in {"lighten", "tint", "mix-white"} else darken(c, t) if parts[1] in {"darken", "shade"} else None
        if c is None:
            raise ValueError(f"unknown colour operation: {parts[1]!r}")
    else:
        raise ValueError(f"unknown colour token {value!r}; allowed palette keys: {', '.join(colors)}")
    return normalize_hex(c)


def css_font_family(names: Iterable[str]) -> str:
    out = []
    for n in names:
        n = str(n).strip()
        if not n:
            continue
        if n.startswith("'") or n.startswith('"'):
            out.append(n)
        elif re.search(r"[\s,]", n) or not n.isascii():
            out.append("'" + n.replace("'", "") + "'")
        else:
            out.append(n)
    return ", ".join(out)


def pointer_get(obj: Any, pointer: str) -> Any:
    if pointer in ("$", ""):
        return obj
    cur = obj
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", pointer.replace("$", "", 1))
    for tok in tokens:
        if tok.startswith("["):
            cur = cur[int(tok[1:-1])]
        else:
            cur = cur[int(tok)] if isinstance(cur, list) else cur[tok]
    return cur


def display_path(path: os.PathLike | str) -> str:
    """Path suitable for manifests: relative to cwd when possible, forward slashes."""
    p = Path(path)
    try:
        return os.path.relpath(p.resolve(), Path.cwd().resolve()).replace("\\", "/")
    except Exception:
        return str(p).replace("\\", "/")


def print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def eprint(*args: Any) -> None:
    print(*args, file=sys.stderr)
