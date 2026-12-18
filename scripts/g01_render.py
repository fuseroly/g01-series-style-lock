"""Style-contract-locked vector/PNG renderer for G01 scientific figure series.

Content lives in a figure spec (nodes, edges, panels, annotations). Every
visual constant is resolved from one style_contract.json, so two figures with
different content still share the exact palette, typography, stroke scale,
icon set, corner radii and connector grammar.

SVG output needs only the standard library. PNG previews additionally need
Pillow (PIL); this is checked lazily so SVG generation still works without it.
"""
from __future__ import annotations

import base64
import html
import io
import math
import os
import re
from pathlib import Path
from typing import Any

from g01_common import (
    FIGURE_SCHEMA, REGISTRY_SCHEMA, STYLE_SCHEMA, VERSION,
    best_text_on, contrast_ratio, css_font_family, darken, hex_to_rgb, is_hex,
    lighten, load_json, mix, normalize_hex, resolve_color, save_json,
)
from g01_icons import ICONS, available_icons, canonical_icon_name


class RenderError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Fonts (optional Pillow rasterisation; metrics also help SVG text wrapping)
# ---------------------------------------------------------------------------

_SANS_REGULAR = ["arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf", "NotoSans-Regular.ttf", "NotoSansSC-Regular.otf", "msyh.ttc", "msyh.ttf", "simhei.ttf", "simsun.ttc", "PingFang.ttc", "segoeui.ttf", "seguisym.ttf"]
_SANS_BOLD = ["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "NotoSans-Bold.ttf", "NotoSansSC-Bold.otf", "msyhbd.ttc", "msyhbd.ttf", "simhei.ttf", "PingFang.ttc", "segoeuib.ttf", "seguisym.ttf"]
_CJK_REGULAR = ["msyh.ttc", "msyh.ttf", "msyhbd.ttc", "NotoSansCJK-Regular.ttc", "NotoSansCJKsc-Regular.otf", "NotoSansCJK-Regular.otf", "NotoSansSC-Regular.otf", "SourceHanSansSC-Regular.otf", "simhei.ttf", "simsun.ttc", "PingFang.ttc", "WenQuanYiMicroHei.ttf", "wqy-microhei.ttc", "segoeui.ttf", "seguisym.ttf"]
_CJK_BOLD = ["msyhbd.ttc", "msyhbd.ttf", "NotoSansCJK-Bold.ttc", "NotoSansCJKsc-Bold.otf", "NotoSansCJK-Bold.otf", "NotoSansSC-Bold.otf", "SourceHanSansSC-Bold.otf", "simhei.ttf", "PingFang.ttc", "msyh.ttc", "NotoSansCJK-Regular.ttc", "segoeuib.ttf", "seguisym.ttf"]
_SERIF_REGULAR = ["georgia.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf", "NotoSerif-Regular.ttf", "times.ttf", "simsun.ttc", "NotoSerifCJK-Regular.ttc"]
_SERIF_BOLD = ["georgiab.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf", "NotoSerif-Bold.ttf", "timesbd.ttf", "simsun.ttc", "NotoSerifCJK-Bold.ttc"]
_MONO_REGULAR = ["consola.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf", "cour.ttf"]
_MONO_BOLD = ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf", "courbd.ttf"]

# CSS family name -> installed filenames (regular, bold). Keys and values are
# lower-case because the font index is case-insensitive. When a case contract
# explicitly names a family we rasterise with that same family rather than a
# generic lookalike; the generic lists above remain the fallback.
_FAMILY_FONT_FILES = {
    "arial": ("arial.ttf", "arialbd.ttf"),
    "helvetica": ("arial.ttf", "arialbd.ttf"),
    "helvetica neue": ("arial.ttf", "arialbd.ttf"),
    "verdana": ("verdana.ttf", "verdanab.ttf"),
    "tahoma": ("tahoma.ttf", "tahomabd.ttf"),
    "georgia": ("georgia.ttf", "georgiab.ttf"),
    "times new roman": ("times.ttf", "timesbd.ttf"),
    "calibri": ("calibri.ttf", "calibrib.ttf"),
    "cambria": ("cambria.ttc", "cambriab.ttf"),
    "segoe ui": ("segoeui.ttf", "segoeuib.ttf"),
    "trebuchet ms": ("trebuc.ttf", "trebucbd.ttf"),
    "courier new": ("cour.ttf", "courbd.ttf"),
    "consolas": ("consola.ttf", "consolab.ttf"),
    "palatino linotype": ("pala.ttf", "palab.ttf"),
    "liberation sans": ("liberationsans-regular.ttf", "liberationsans-bold.ttf"),
    "liberation serif": ("liberationserif-regular.ttf", "liberationserif-bold.ttf"),
    "liberation mono": ("liberationmono-regular.ttf", "liberationmono-bold.ttf"),
    "dejavu sans": ("dejavusans.ttf", "dejavusans-bold.ttf"),
    "dejavu serif": ("dejavuserif.ttf", "dejavuserif-bold.ttf"),
    "dejavu sans mono": ("dejavusansmono.ttf", "dejavusansmono-bold.ttf"),
    "noto sans": ("notosans-regular.ttf", "notosans-bold.ttf"),
    "noto serif": ("notoserif-regular.ttf", "notoserif-bold.ttf"),
    "noto sans sc": ("notosanssc-regular.otf", "notosanssc-bold.otf"),
    "noto sans cjk sc": ("notosanscjk-regular.ttc", "notosanscjk-bold.ttc"),
    "source han sans sc": ("sourcehansanssc-regular.otf", "sourcehansanssc-bold.otf"),
    "microsoft yahei": ("msyh.ttc", "msyhbd.ttc"),
    "simhei": ("simhei.ttf", "simhei.ttf"),
    "simsun": ("simsun.ttc", "simsun.ttc"),
    "pingfang sc": ("pingfang.ttc", "pingfang.ttc"),
    "wenquanyi micro hei": ("wqy-microhei.ttc", "wqy-microhei.ttc"),
}


def _has_cjk(text: str) -> bool:
    return any(ord(ch) >= 0x2E80 for ch in str(text))


class FontBook:
    """Finds system fonts without third-party dependencies; raster uses Pillow."""

    def __init__(self, contract: dict):
        self.contract = contract
        self._pil = None
        self._disk: dict[str, str] | None = None
        self._cache: dict[tuple[str, int, int], Any] = {}
        self._glyph_fonts: dict[tuple[str, int], Any] = {}
        self._glyph_support: dict[tuple[str, str], bool] = {}
        try:
            from PIL import ImageFont  # type: ignore
            self._pil = ImageFont
        except Exception:
            self._pil = None

    def _index(self) -> dict[str, str]:
        if self._disk is not None:
            return self._disk
        idx: dict[str, str] = {}
        dirs = []
        windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
        if windir:
            dirs.append(os.path.join(windir, "Fonts"))
        home = os.path.expanduser("~")
        dirs += [
            "/usr/share/fonts", "/usr/local/share/fonts", "/usr/share/local/fonts",
            os.path.join(home, ".fonts"), os.path.join(home, ".local", "share", "fonts"),
            "/Library/Fonts", "/System/Library/Fonts", os.path.join(home, "Library", "Fonts"),
        ]
        for d in dirs:
            if not os.path.isdir(d):
                continue
            for root, _sub, files in os.walk(d):
                for f in files:
                    if f.lower().endswith((".ttf", ".otf", ".ttc")):
                        idx.setdefault(f.lower(), os.path.join(root, f))
            if idx:
                break
        self._disk = idx
        return idx

    def _preferred_from_contract(self, key: str, bold: bool) -> list[str]:
        typo = self.contract.get("typography", {})
        names = typo.get(key)
        if not isinstance(names, list):
            return []
        out: list[str] = []
        for raw in names:
            n = str(raw).strip().strip("'\"").lower()
            pair = _FAMILY_FONT_FILES.get(n)
            if pair:
                out.append(pair[1 if bold else 0])
            elif " " not in n and n not in {"sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif", "cursive", "fantasy"}:
                # A bare custom family name such as "Roboto": try its usual filenames.
                out.append(n + ("-bold.ttf" if bold else "-regular.ttf"))
                out.append(n + ("bd.ttf" if bold else ".ttf"))
        return out

    def _candidates(self, key: str, weight: str, text: str) -> tuple[list[str], bool]:
        bold = str(weight).lower() in {"bold", "semibold", "demibold", "600", "700", "800", "900"}
        cjk = _has_cjk(text)
        preferred = self._preferred_from_contract(key, bold)
        if cjk:
            generic = (_CJK_BOLD if bold else _CJK_REGULAR)
            if key == "mono":
                generic = (_MONO_BOLD if bold else _MONO_REGULAR) + generic
            return preferred + generic, True
        if key == "mono":
            return preferred + (_MONO_BOLD if bold else _MONO_REGULAR), False
        if key == "serif":
            return preferred + (_SERIF_BOLD if bold else _SERIF_REGULAR), False
        return preferred + (_SANS_BOLD if bold else _SANS_REGULAR), False

    def _supports(self, path: str, ch: str) -> bool:
        """True when Pillow's face has a real glyph for ch (not .notdef)."""
        if self._pil is None:
            return True
        ck = (path, ch)
        if ck in self._glyph_support:
            return self._glyph_support[ck]
        try:
            f = self._glyph_fonts.get((path, 32))
            if f is None:
                f = self._pil.truetype(path, 32)
                self._glyph_fonts[(path, 32)] = f
            a = f.getmask(ch)
            b = f.getmask("\uffff")
            ok = not (a.size == b.size and bytes(a) == bytes(b))
        except Exception:
            ok = True
        self._glyph_support[ck] = ok
        return ok

    def path_for(self, key: str, weight: str, text: str) -> str | None:
        cands, _ = self._candidates(key, weight, text)
        idx = self._index()
        existing = [idx[name.lower()] for name in cands if name.lower() in idx]
        if not existing:
            return None
        # ASCII and common Latin-1 are assumed covered by the first installed face.
        unusual = sorted({ch for ch in str(text) if ord(ch) >= 0x2000 and not ch.isspace()})
        if not unusual:
            return existing[0]
        for path in existing:
            if all(self._supports(path, ch) for ch in unusual):
                return path
        return existing[0]

    def get(self, key: str, weight: str, text: str, px: int):
        if self._pil is None:
            return None
        px = max(1, int(px))
        path = self.path_for(key, weight, text) or ""
        ck = (path, px)
        if ck in self._cache:
            return self._cache[ck]
        try:
            if path:
                font = self._pil.truetype(path, px)
            else:
                try:
                    font = self._pil.load_default(size=px)
                except TypeError:
                    font = self._pil.load_default()
        except Exception:
            try:
                font = self._pil.load_default(size=px)
            except Exception:
                font = self._pil.load_default()
        self._cache[ck] = font
        return font

    def measure(self, text: str, key: str, weight: str, size: float) -> float:
        if self._pil is not None:
            font = self.get(key, weight, text, max(1, int(round(size))))
            if font is not None:
                try:
                    return float(font.getlength(text)) * (size / max(1.0, float(int(round(size)))))
                except Exception:
                    pass
        # Conservative fallback for SVG-only environments.
        total = 0.0
        for ch in text:
            total += 1.0 if ord(ch) >= 0x2E80 else 0.56
        return total * size

    def wrap(self, text: Any, size: float, max_width: float | None, key: str, weight: str) -> list[str]:
        text = "" if text is None else str(text)
        out: list[str] = []
        for para in text.split("\n"):
            if not para:
                out.append("")
                continue
            if max_width is None or self.measure(para, key, weight, size) <= max_width:
                out.append(para)
                continue
            # Latin words stay together; CJK characters and punctuation are units.
            tokens = re.findall(r"[A-Za-z0-9_@#%&+\-./=:]+|\s+|.", para)
            cur = ""
            for tok in tokens:
                if not cur and tok.isspace():
                    continue
                trial = cur + tok
                if self.measure(trial.rstrip(), key, weight, size) <= max_width:
                    cur = trial
                    continue
                if cur.strip():
                    out.append(cur.rstrip())
                    cur = "" if tok.isspace() else tok
                else:
                    cur = tok
                # A single token longer than the box: hard break by characters.
                while self.measure(cur, key, weight, size) > max_width and len(cur) > 1:
                    cut = len(cur) - 1
                    while cut > 1 and self.measure(cur[:cut], key, weight, size) > max_width:
                        cut -= 1
                    out.append(cur[:cut])
                    cur = cur[cut:]
            if cur.strip():
                out.append(cur.rstrip())
        return out or [""]


# ---------------------------------------------------------------------------
# Painter: one scene description, two outputs
# ---------------------------------------------------------------------------

class Painter:
    def __init__(self, contract: dict, mode: str, scale: int = 2):
        if mode not in {"svg", "pil"}:
            raise ValueError(mode)
        self.contract = contract
        self.mode = mode
        self.scale = int(scale)
        self.width = int(contract["canvas"]["width"])
        self.height = int(contract["canvas"]["height"])
        self.fonts = FontBook(contract)
        self.parts: list[str] = []
        self._img_cache: dict[str, Any] = {}
        if mode == "svg":
            self.img = None
            self.draw = None
        else:
            from PIL import Image, ImageDraw  # type: ignore
            self._Image = Image
            self._ImageDraw = ImageDraw
            self.img = Image.new("RGB", (self.width * self.scale, self.height * self.scale), resolve_color(contract, contract["canvas"]["background"]))
            self.draw = ImageDraw.Draw(self.img)

    # ----- primitive shapes -------------------------------------------------
    def _svg_attrs(self, fill: str | None, stroke: str | None, sw: float, dash: list | None = None, extra: str = "") -> str:
        attrs = [f'fill="{fill if fill else "none"}"']
        if stroke:
            attrs.append(f'stroke="{stroke}" stroke-width="{sw:g}" stroke-linecap="round" stroke-linejoin="round"')
        else:
            attrs.append('stroke="none"')
        if dash:
            attrs.append('stroke-dasharray="' + " ".join(f"{float(v):g}" for v in dash) + '"')
        if extra:
            attrs.append(extra)
        return " ".join(attrs)

    def rect(self, x: float, y: float, w: float, h: float, fill: str | None, stroke: str | None = None, sw: float = 0.0, rx: float = 0.0, dash: list | None = None, extra: str = "") -> None:
        if self.mode == "svg":
            r = f' rx="{rx:g}" ry="{rx:g}"' if rx and rx > 0 else ""
            self.parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"{r} {self._svg_attrs(fill, stroke, sw, dash, extra)}/>')
            return
        S = self.scale
        box = [x * S, y * S, (x + w) * S, (y + h) * S]
        width = max(1, int(round(sw * S))) if stroke else 0
        if rx and rx > 0:
            self.draw.rounded_rectangle(box, radius=rx * S, fill=fill, outline=stroke if stroke else None, width=width)
        else:
            self.draw.rectangle(box, fill=fill, outline=stroke if stroke else None, width=width)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, fill: str | None, stroke: str | None = None, sw: float = 0.0, dash: list | None = None, extra: str = "") -> None:
        if self.mode == "svg":
            self.parts.append(f'<ellipse cx="{cx:g}" cy="{cy:g}" rx="{rx:g}" ry="{ry:g}" {self._svg_attrs(fill, stroke, sw, dash, extra)}/>')
            return
        S = self.scale
        box = [(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S]
        width = max(1, int(round(sw * S))) if stroke else 0
        self.draw.ellipse(box, fill=fill, outline=stroke if stroke else None, width=width)

    def polygon(self, pts: list[tuple[float, float]], fill: str | None, stroke: str | None = None, sw: float = 0.0, extra: str = "") -> None:
        if len(pts) < 3:
            return
        if self.mode == "svg":
            p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
            self.parts.append(f'<polygon points="{p}" {self._svg_attrs(fill, stroke, sw, None, extra)}/>')
            return
        S = self.scale
        sp = [(x * S, y * S) for x, y in pts]
        if fill:
            self.draw.polygon(sp, fill=fill)
        if stroke and sw > 0:
            self.draw.line(sp + [sp[0]], fill=stroke, width=max(1, int(round(sw * S))), joint="curve")

    def _dash_segments(self, pts: list[tuple[float, float]], pattern: list[float], closed: bool = False):
        seq = list(pts) + ([pts[0]] if closed else [])
        pi = 0
        remaining = float(pattern[0])
        drawing = True
        for a, b in zip(seq[:-1], seq[1:]):
            ax, ay = a
            bx, by = b
            seg_len = math.hypot(bx - ax, by - ay)
            if seg_len == 0:
                continue
            pos = 0.0
            while pos < seg_len - 1e-9:
                step = min(remaining, seg_len - pos)
                p0 = (ax + (bx - ax) * pos / seg_len, ay + (by - ay) * pos / seg_len)
                p1 = (ax + (bx - ax) * (pos + step) / seg_len, ay + (by - ay) * (pos + step) / seg_len)
                if drawing:
                    yield p0, p1
                pos += step
                remaining -= step
                if remaining <= 1e-9:
                    pi = (pi + 1) % len(pattern)
                    remaining = float(pattern[pi])
                    drawing = pi % 2 == 0

    def polyline(self, pts: list[tuple[float, float]], stroke: str, sw: float, closed: bool = False, fill: str | None = None, dash: list | None = None, extra: str = "") -> None:
        if len(pts) < 2:
            return
        if self.mode == "svg":
            p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
            tag = "polygon" if (closed or fill) else "polyline"
            self.parts.append(f'<{tag} points="{p}" {self._svg_attrs(fill, stroke, sw, dash, extra)}/>')
            return
        S = self.scale
        sp = [(x * S, y * S) for x, y in pts]
        width = max(1, int(round(sw * S)))
        if fill:
            self.draw.polygon(sp, fill=fill)
        if closed and not fill and not dash:
            sp = sp + [sp[0]]
        if dash:
            for a, b in self._dash_segments(pts, dash, closed=closed):
                self.draw.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=stroke, width=width)
        else:
            self.draw.line(sp, fill=stroke, width=width, joint="curve")

    def text_line(self, text: str, x: float, baseline: float, size: float, color: str, font_key: str = "sans", weight: str = "regular", anchor: str = "start", extra: str = "") -> None:
        if not text:
            return
        if self.mode == "svg":
            fam = css_font_family(self.contract["typography"].get(font_key, self.contract["typography"]["sans"]))
            w = self.contract["typography"].get("weights", {}).get(str(weight), weight if str(weight).isdigit() else 400)
            self.parts.append(
                f'<text x="{x:.2f}" y="{baseline:.2f}" font-family="{html.escape(fam, quote=True)}" font-size="{size:g}" font-weight="{w}" fill="{color}" text-anchor="{anchor}" {extra}>{html.escape(str(text))}</text>'
            )
            return
        S = self.scale
        font = self.fonts.get(font_key, weight, text, max(1, int(round(size * S))))
        anchor_map = {"start": "ls", "middle": "ms", "end": "rs", "left": "ls", "center": "ms", "right": "rs"}
        try:
            self.draw.text((x * S, baseline * S), str(text), font=font, fill=color, anchor=anchor_map.get(anchor, "ls"))
        except Exception:
            self.draw.text((x * S, baseline * S), str(text), font=font, fill=color)

    # ----- images -----------------------------------------------------------
    def image(self, x: float, y: float, w: float, h: float, mime: str, data: bytes, label: str = "") -> None:
        if w <= 0 or h <= 0:
            return
        if self.mode == "svg":
            b64 = base64.b64encode(data).decode("ascii")
            extra = f'data-g01-asset="{html.escape(label, quote=True)}"'
            self.parts.append(f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" preserveAspectRatio="xMidYMid meet" href="data:{mime};base64,{b64}" {extra}/>')
            return
        S = self.scale
        key = label + "|" + str(len(data))
        if key not in self._img_cache:
            if mime == "image/svg+xml":
                try:
                    import cairosvg  # type: ignore
                    png = cairosvg.svg2png(bytestring=data, output_width=max(32, int(w * S)))
                    self._img_cache[key] = self._Image.open(io.BytesIO(png)).convert("RGBA")
                except Exception:
                    self._img_cache[key] = None
            else:
                try:
                    self._img_cache[key] = self._Image.open(io.BytesIO(data)).convert("RGBA")
                except Exception:
                    self._img_cache[key] = None
        im = self._img_cache[key]
        if im is None:
            # Honest visible placeholder; audit reports that this happened.
            self.rect(x, y, w, h, lighten(self.contract["colors"].get("muted", "#64748B"), 0.88), self.contract["colors"].get("muted", "#64748B"), 1.5, 8)
            self.text_line("[asset]", x + w / 2, y + h / 2 + 5, max(10, min(20, h / 5)), self.contract["colors"].get("muted", "#64748B"), anchor="middle")
            self.raster_placeholders = getattr(self, "raster_placeholders", []) + [label or mime]
            return
        ratio = min((w * S) / im.width, (h * S) / im.height)
        nw, nh = max(1, int(round(im.width * ratio))), max(1, int(round(im.height * ratio)))
        resample = getattr(getattr(self._Image, "Resampling", self._Image), "LANCZOS", 1)
        im2 = im.resize((nw, nh), resample)
        px = int(round((x + (w - nw / S) / 2) * S))
        py = int(round((y + (h - nh / S) / 2) * S))
        self.img.paste(im2, (px, py), im2)

    # ----- output -----------------------------------------------------------
    def svg_text(self, title: str = "", desc: str = "") -> str:
        head = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}" role="img" aria-labelledby="g01-title g01-desc">',
            f'  <!-- Generated by G01 series-style-lock v{VERSION}; edit the contract/spec, not one-off styles. -->',
            f'  <title id="g01-title">{html.escape(title or "Scientific figure")}</title>',
            f'  <desc id="g01-desc">{html.escape(desc or "Style-locked scientific figure generated from the G01 style contract.")}</desc>',
        ]
        body = ["  " + p for p in self.parts]
        return "\n".join(head + body + ["</svg>", ""])

    def save_png(self, path: os.PathLike | str) -> None:
        if self.mode != "pil":
            raise ValueError("save_png requires pil mode")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        out = self.img
        if self.scale != 1:
            resample = getattr(getattr(self._Image, "Resampling", self._Image), "LANCZOS", 1)
            out = out.resize((self.width, self.height), resample)
        out.save(path, format="PNG", optimize=True)


# ---------------------------------------------------------------------------
# Style resolution
# ---------------------------------------------------------------------------

def role_paint(contract: dict, role: str = "primary", style: str = "soft") -> dict[str, str]:
    colors = {k: normalize_hex(v) for k, v in contract["colors"].items() if is_hex(v)}
    roles = contract.get("roles") or {}
    rc = roles.get(role) if isinstance(roles.get(role), dict) else None
    if rc:
        base_value = rc.get("base") or rc.get("stroke") or rc.get("fill") or role
        try:
            base = resolve_color(contract, base_value)
        except Exception:
            base = colors.get("primary", "#2563EB")
    else:
        base = colors.get(role, colors.get("primary", "#2563EB"))
    tint = float(contract.get("shape", {}).get("soft_fill_tint", 0.88))
    style = (style or "soft").lower()
    if style in {"solid", "filled", "strong"}:
        fill = resolve_color(contract, rc.get("fill", base) if rc else base)
        text = best_text_on(fill, colors)
        stroke = resolve_color(contract, rc.get("stroke", base) if rc else darken(base, 0.08))
    elif style in {"outline", "hollow", "line"}:
        fill = resolve_color(contract, rc.get("fill", "background") if rc else colors.get("background", "#FFFFFF"))
        stroke = resolve_color(contract, rc.get("stroke", base) if rc else base)
        text = resolve_color(contract, rc.get("text", "ink") if rc else colors.get("ink", "#0F172A"))
    elif style in {"tint", "flat"}:
        fill = resolve_color(contract, rc.get("fill", base) if rc else base)
        stroke = resolve_color(contract, rc.get("stroke", base) if rc else darken(base, 0.08))
        text = best_text_on(fill, colors)
    else:
        fill = resolve_color(contract, rc.get("fill", lighten(base, tint)) if rc else lighten(base, tint))
        stroke = resolve_color(contract, rc.get("stroke", base) if rc else base)
        text = resolve_color(contract, rc.get("text", "ink") if rc else colors.get("ink", "#0F172A"))
    return {"base": base, "fill": fill, "stroke": stroke, "text": text}


def _num(value: Any, what: str) -> float:
    try:
        v = float(value)
    except Exception as exc:
        raise RenderError(f"{what} must be a number, got {value!r}") from exc
    if not math.isfinite(v):
        raise RenderError(f"{what} must be finite")
    return v


def validate_contract(contract: dict) -> None:
    if not isinstance(contract, dict):
        raise RenderError("style contract must be a JSON object")
    if contract.get("schema") not in (None, STYLE_SCHEMA):
        raise RenderError(f"unexpected style contract schema: {contract.get('schema')!r}")
    for key in ("canvas", "colors", "typography", "stroke", "shape", "edges"):
        if key not in contract:
            raise RenderError(f"style contract missing section {key!r}")
    for k, v in contract["colors"].items():
        if not is_hex(v):
            raise RenderError(f"colour {k!r} must be #RRGGBB, got {v!r}")
    for k in ("width", "height"):
        if _num(contract["canvas"].get(k), f"canvas.{k}") <= 0:
            raise RenderError(f"canvas.{k} must be > 0")
    if contract["canvas"].get("background") not in contract["colors"] and not is_hex(contract["canvas"].get("background")):
        raise RenderError("canvas.background is not a palette token or hex colour")


# ---------------------------------------------------------------------------
# Icons and assets
# ---------------------------------------------------------------------------

def _icon_tokens(base: str, contract: dict) -> dict[str, str]:
    colors = contract["colors"]
    return {
        "accent": base,
        "light": lighten(base, 0.82),
        "mid": lighten(base, 0.42),
        "dark": resolve_color(contract, colors.get("ink", "#0F172A")),
        "white": resolve_color(contract, colors.get("background", "#FFFFFF")),
        "none": None,
    }


def draw_icon(p: Painter, name: str, x: float, y: float, w: float, h: float, base: str, contract: dict) -> None:
    key = canonical_icon_name(name)
    if key not in ICONS:
        raise RenderError(f"unknown built-in icon {name!r}; available: {', '.join(available_icons())}")
    side = min(w, h)
    scale = side / 100.0
    ox = x + (w - side) / 2.0
    oy = y + (h - side) / 2.0
    tok = _icon_tokens(base, contract)
    weight = float(contract.get("stroke", {}).get("icon", 3.0)) / 3.0
    for prim in ICONS[key]:
        kind = prim[0]
        if kind == "circle":
            _, cx, cy, r, fill, stroke, sw = prim
            p.ellipse(ox + cx * scale, oy + cy * scale, r * scale, r * scale, tok.get(fill, fill), tok.get(stroke, stroke), float(sw) * scale * weight)
        elif kind == "ellipse":
            _, cx, cy, rx, ry, fill, stroke, sw = prim
            p.ellipse(ox + cx * scale, oy + cy * scale, rx * scale, ry * scale, tok.get(fill, fill), tok.get(stroke, stroke), float(sw) * scale * weight)
        elif kind == "rect":
            _, rx0, ry0, rw, rh, rr, fill, stroke, sw = prim
            p.rect(ox + rx0 * scale, oy + ry0 * scale, rw * scale, rh * scale, tok.get(fill, fill), tok.get(stroke, stroke), float(sw) * scale * weight, rr * scale)
        elif kind == "line":
            _, x1, y1, x2, y2, stroke, sw = prim
            p.polyline([(ox + x1 * scale, oy + y1 * scale), (ox + x2 * scale, oy + y2 * scale)], tok.get(stroke, stroke), float(sw) * scale * weight)
        elif kind == "poly":
            _, pts, fill, stroke, sw, closed = prim
            tp = [(ox + px * scale, oy + py * scale) for px, py in pts]
            f = tok.get(fill, fill) if fill not in (None, "none") else None
            s = tok.get(stroke, stroke) if stroke not in (None, "none") else None
            if closed and f is not None:
                p.polygon(tp, f, s, float(sw) * scale * weight)
            else:
                p.polyline(tp, s, float(sw) * scale * weight, closed=bool(closed), fill=f)
        else:
            raise RenderError(f"unknown primitive {kind!r} in icon {key}")
_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml", ".bmp": "image/bmp"}


def registry_entries(registry: dict | None) -> dict:
    if not registry:
        return {}
    assets = registry.get("assets", registry)
    if isinstance(assets, list):
        return {str(e.get("id")): e for e in assets if isinstance(e, dict) and e.get("id")}
    if isinstance(assets, dict):
        out = {}
        for k, v in assets.items():
            if isinstance(v, str):
                out[k] = {"file": v}
            elif isinstance(v, dict):
                out[k] = v
        return out
    return {}


def _resolve_registry_file(entry: dict, registry_dir: Path, work_dir: Path | None, input_dir: Path | None) -> Path:
    raw = entry.get("file") or entry.get("path")
    if not raw:
        raise RenderError(f"asset {entry.get('id', '?')!r} has no file/path")
    p = Path(str(raw))
    candidates: list[Path] = []
    if p.is_absolute():
        candidates.append(p)
    else:
        candidates += [registry_dir / p, (work_dir or registry_dir) / p]
        if registry_dir.name == "work":
            candidates.append(registry_dir.parent / p)
        if input_dir:
            candidates.append(input_dir / p)
    for c in candidates:
        if c.exists() and c.is_file():
            return c.resolve()
    raise RenderError(f"asset file not found for {raw!r}; looked in: {', '.join(str(c) for c in candidates)}")


def draw_asset(p: Painter, node: dict, x: float, y: float, w: float, h: float, base: str, contract: dict, registry: dict, registry_dir: Path, work_dir: Path | None, input_dir: Path | None) -> bool:
    asset_id = node.get("asset")
    icon_name = node.get("icon")
    if asset_id not in (None, ""):
        entries = registry_entries(registry)
        if str(asset_id) not in entries:
            raise RenderError(f"node {node.get('id')!r} references unregistered asset {asset_id!r}. Register supplied assets first with 'g01.py register-asset' and never silently substitute one.")
        entry = entries[str(asset_id)]
        if entry.get("builtin_icon"):
            draw_icon(p, str(entry["builtin_icon"]), x, y, w, h, base, contract)
            return True
        fp = _resolve_registry_file(entry, registry_dir, work_dir, input_dir)
        data = fp.read_bytes()
        expected = entry.get("sha256")
        if expected:
            import hashlib
            actual = hashlib.sha256(data).hexdigest()
            if actual.lower() != str(expected).lower():
                raise RenderError(f"asset {asset_id!r} failed sha256 check ({fp}); the canonical asset changed on disk")
        mime = _MIME.get(fp.suffix.lower(), "application/octet-stream")
        p.image(x, y, w, h, mime, data, label=str(asset_id))
        return True
    if icon_name not in (None, ""):
        draw_icon(p, str(icon_name), x, y, w, h, base, contract)
        return True
    return False


# ---------------------------------------------------------------------------
# Text stacks
# ---------------------------------------------------------------------------

def _prepared_stack(p: Painter, items: list[dict], max_width: float) -> tuple[list[dict], float]:
    typo = p.contract["typography"]
    lh = float(typo.get("line_height", 1.26))
    prepared: list[dict] = []
    total = 0.0
    for item in items:
        text = item.get("text", "")
        if text is None or str(text) == "":
            continue
        size = float(item.get("size", typo["size"]["body"]))
        key = item.get("font", typo.get("default", "sans"))
        weight = item.get("weight", "regular")
        color = item["color"]
        lines = p.fonts.wrap(str(text), size, max_width, key, weight)
        for line in lines:
            prepared.append({"text": line, "size": size, "font": key, "weight": weight, "color": color, "advance": size * lh})
            total += size * lh
    return prepared, total


def draw_stack(p: Painter, items: list[dict], box: tuple[float, float, float, float], align: str = "center", valign: str = "middle", shrink: bool = True) -> float:
    """Wrap and draw weighted text items in a box; shrink uniformly when needed."""
    bx, by, bw, bh = box
    factors = [1.0, 0.96, 0.92, 0.88, 0.84, 0.80, 0.76, 0.72, 0.68, 0.64, 0.60] if shrink else [1.0]
    chosen: list[dict] = []
    total = 0.0
    for factor in factors:
        scaled = []
        for it in items:
            it2 = dict(it)
            if factor != 1.0:
                it2["size"] = max(11.0, float(it.get("size", 20)) * factor)
            scaled.append(it2)
        chosen, total = _prepared_stack(p, scaled, max(10.0, bw))
        if total <= bh + 0.5:
            break
    if valign == "middle":
        cur = by + (bh - total) / 2.0
    elif valign == "bottom":
        cur = by + bh - total
    else:
        cur = by
    for line in chosen:
        baseline = cur + line["size"] * 0.80
        if align in ("left", "start"):
            tx, anchor = bx, "start"
        elif align in ("right", "end"):
            tx, anchor = bx + bw, "end"
        else:
            tx, anchor = bx + bw / 2.0, "middle"
        p.text_line(line["text"], tx, baseline, line["size"], line["color"], line["font"], line["weight"], anchor)
        cur += line["advance"]
    return total


# ---------------------------------------------------------------------------
# Scene layout and drawing
# ---------------------------------------------------------------------------

_KIND_SHAPES = {
    "card": "card", "rounded": "rounded", "roundrect": "rounded", "rect": "rect", "box": "rounded",
    "pill": "pill", "circle": "circle", "ellipse": "ellipse", "oval": "ellipse",
    "diamond": "diamond", "hexagon": "hexagon", "icon": "icon", "image": "image", "text": "text", "label": "text",
}


def apply_auto_layout(spec: dict, contract: dict) -> dict:
    nodes = spec.get("nodes") or []
    if not isinstance(nodes, list):
        raise RenderError("spec.nodes must be a list")
    missing = [n for n in nodes if any(n.get(k) is None for k in ("x", "y", "w", "h"))]
    if not missing:
        return {str(n["id"]): n for n in nodes if "id" in n}
    layout = spec.get("layout")
    if not isinstance(layout, dict):
        raise RenderError("nodes " + ", ".join(str(n.get("id")) for n in missing) + " lack x/y/w/h and spec.layout is absent. Give explicit pixel boxes (preferred for reproduced layouts) or a grid/row/column layout block.")
    mode = str(layout.get("mode", "grid")).lower()
    n = len(nodes)
    cols = n if mode == "row" else 1 if mode == "column" else int(layout.get("cols", math.ceil(math.sqrt(max(1, n)))))
    cols = max(1, cols)
    w = _num(layout.get("w", 280), "layout.w")
    h = _num(layout.get("h", 120), "layout.h")
    x0 = _num(layout.get("x", contract["canvas"].get("margin", 48)), "layout.x")
    y0 = _num(layout.get("y", 180), "layout.y")
    gx = _num(layout.get("gap_x", layout.get("gap", 60)), "layout.gap_x")
    gy = _num(layout.get("gap_y", layout.get("gap", 80)), "layout.gap_y")
    for i, node in enumerate(nodes):
        r, c = divmod(i, cols)
        node.setdefault("x", x0 + c * (w + gx))
        node.setdefault("y", y0 + r * (h + gy))
        node.setdefault("w", w)
        node.setdefault("h", h)
        for k in ("x", "y", "w", "h"):
            if node.get(k) is None:
                raise RenderError(f"node {node.get('id')!r} still missing {k}")
    return {str(n["id"]): n for n in nodes if "id" in n}


def _bbox(node: dict) -> dict[str, float]:
    return {
        "x": _num(node.get("x"), f"node {node.get('id')}.x"), "y": _num(node.get("y"), f"node {node.get('id')}.y"),
        "w": _num(node.get("w"), f"node {node.get('id')}.w"), "h": _num(node.get("h"), f"node {node.get('id')}.h"),
    }


def _shape_of(node: dict) -> str:
    s = node.get("shape") or node.get("type") or "card"
    s = str(s).lower()
    if s not in _KIND_SHAPES:
        raise RenderError(f"node {node.get('id')!r} has unsupported shape/type {s!r}; supported: {', '.join(sorted(_KIND_SHAPES))}")
    return _KIND_SHAPES[s]


def _draw_panel(p: Painter, panel: dict, contract: dict) -> None:
    x, y, w, h = (_num(panel.get(k, d), f"panel {k}") for k, d in (("x", 0), ("y", 0), ("w", 0), ("h", 0)))
    role = panel.get("role", "slate")
    paint = role_paint(contract, role, "soft")
    tint = float(panel.get("tint", contract["shape"].get("panel_fill_tint", 0.94)))
    fill = resolve_color(contract, panel["fill"]) if panel.get("fill") else lighten(paint["base"], tint)
    stroke = resolve_color(contract, panel["stroke"]) if panel.get("stroke") else lighten(paint["base"], 0.48)
    rx = float(panel.get("rx", contract["shape"].get("radius_panel", 26)))
    sw = float(panel.get("stroke_width", contract["stroke"].get("thin", 1.8)))
    dash = panel.get("dash") or panel.get("dashed")
    if dash is True:
        dash = contract["edges"].get("dash", [10, 8])
    p.rect(x, y, w, h, fill, stroke, sw, rx, dash if isinstance(dash, list) else None, f'data-g01-panel="{html.escape(str(panel.get("id", "")))}"')
    label = panel.get("label")
    if label not in (None, ""):
        size = float(panel.get("label_size", contract["typography"]["size"].get("small", 20) + 2))
        weight = panel.get("weight", "bold")
        text_color = best_text_on(paint["base"], contract["colors"])
        font = panel.get("font", contract["typography"].get("default", "sans"))
        max_chip_w = max(40.0, w - 32)
        tw = p.fonts.measure(str(label), font, weight, size)
        px, py = 10.0, 5.0
        if tw + 2 * px > max_chip_w:
            # Long panel title: plain coloured text, no pill.
            p.text_line(str(label), x + 18, y + 16 + size * 0.8, size, paint["base"], font, weight, "start")
        else:
            cw, ch = tw + 2 * px, size * 1.42
            p.rect(x + 16, y + 14, cw, ch, paint["base"], None, 0, float(contract["shape"].get("radius_chip", 10)), None, f'data-g01-panel-label="{html.escape(str(panel.get("id", "")))}"')
            p.text_line(str(label), x + 16 + cw / 2, y + 14 + ch * 0.5 + size * 0.34, size, text_color, font, weight, "middle")


def _draw_node_content(p: Painter, node: dict, shape: str, b: dict, paint: dict, contract: dict, registry: dict, registry_dir: Path, work_dir: Path | None, input_dir: Path | None) -> None:
    x, y, w, h = b["x"], b["y"], b["w"], b["h"]
    typo = contract["typography"]
    colors = contract["colors"]
    font_key = node.get("font", typo.get("default", "sans"))
    label = node.get("label", node.get("text", ""))
    sub = node.get("sublabel", node.get("sub", ""))
    base_size = float(node.get("font_size", typo["size"].get("label", 26)))
    sub_size = float(node.get("sub_size", max(14.0, round(base_size * 0.76))))
    weight = node.get("weight", "semibold")
    pad = float(node.get("padding", contract["shape"].get("node_padding", 18)))
    text_color = resolve_color(contract, node["text_color"]) if node.get("text_color") else paint["text"]
    sub_color = resolve_color(contract, node["sub_color"]) if node.get("sub_color") else resolve_color(contract, colors.get("muted", "#64748B"))
    items = [{"text": label, "size": base_size, "weight": weight, "color": text_color, "font": font_key}]
    if sub not in (None, ""):
        items.append({"text": sub, "size": sub_size, "weight": "regular", "color": sub_color, "font": font_key})
    has_text = bool(str(label) != "" or str(sub) != "")
    has_art = node.get("asset") not in (None, "") or node.get("icon") not in (None, "")
    icon_max = float(node.get("icon_size", contract["shape"].get("icon_max", 112)))

    if shape == "image":
        if not draw_asset(p, node, x, y, w, h, paint["base"], contract, registry, registry_dir, work_dir, input_dir):
            raise RenderError(f"image node {node.get('id')!r} needs asset or icon")
        return
    if shape == "icon":
        if not has_art:
            raise RenderError(f"icon node {node.get('id')!r} needs icon or asset")
        if has_text:
            # Reserve caption area at the bottom.
            lines = p.fonts.wrap(str(label), base_size, max(20.0, w), font_key, weight)
            sub_lines = p.fonts.wrap(str(sub), sub_size, max(20.0, w), font_key, "regular") if sub not in (None, "") else []
            cap_h = len(lines) * base_size * float(typo.get("line_height", 1.26)) + len(sub_lines) * sub_size * float(typo.get("line_height", 1.26))
            side = min(w, max(16.0, h - cap_h - 4.0))
            draw_asset(p, node, x + (w - side) / 2, y, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
            cur = y + side + 4
            lh = float(typo.get("line_height", 1.26))
            for it in lines:
                p.text_line(it, x + w / 2, cur + base_size * 0.80, base_size, text_color, font_key, weight, "middle")
                cur += base_size * lh
            for it in sub_lines:
                p.text_line(it, x + w / 2, cur + sub_size * 0.80, sub_size, sub_color, font_key, "regular", "middle")
                cur += sub_size * lh
        else:
            side = min(w, h)
            draw_asset(p, node, x + (w - side) / 2, y + (h - side) / 2, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        return

    if shape == "text":
        draw_stack(p, items, (x, y, w, h), align=node.get("align", "left"), valign=node.get("valign", "top"), shrink=False)
        return

    if not has_art:
        if has_text:
            align = node.get("align", "center")
            draw_stack(p, items, (x + pad, y + pad * 0.7, w - 2 * pad, h - pad * 1.4), align=align, valign="middle", shrink=True)
        return

    # Shapes with artwork and optional caption.
    if shape in ("circle", "ellipse"):
        if has_text:
            side = min(w, h) * 0.42
            ix, iy = x + (w - side) / 2, y + h * 0.115
            draw_asset(p, node, ix, iy, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
            top = iy + side + 2
            draw_stack(p, items, (x + w * 0.1, top, w * 0.8, max(10.0, y + h * 0.90 - top)), align="center", valign="middle", shrink=True)
        else:
            side = min(w, h) * 0.62
            draw_asset(p, node, x + (w - side) / 2, y + (h - side) / 2, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        return

    if shape in ("diamond", "hexagon"):
        if has_text:
            side = min(w, h) * 0.33
            ix, iy = x + (w - side) / 2, y + h * 0.135
            draw_asset(p, node, ix, iy, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
            top = iy + side
            draw_stack(p, items, (x + w * 0.16, top, w * 0.68, max(10.0, y + h * 0.88 - top)), align="center", valign="middle", shrink=True)
        else:
            side = min(w, h) * 0.52
            draw_asset(p, node, x + (w - side) / 2, y + (h - side) / 2, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        return

    # Rectangular / pill cards.
    if not has_text:
        side = min(icon_max, min(w, h) - 2 * max(4.0, pad * 0.4))
        draw_asset(p, node, x + (w - side) / 2, y + (h - side) / 2, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        return
    if w >= 2.05 * h and w >= 170:
        # Horizontal: icon left, text right.
        side = min(float(node.get("icon_size", icon_max)), h - 2 * pad * 0.72, w * 0.42)
        side = max(28.0, side)
        ix = x + pad
        iy = y + (h - side) / 2
        draw_asset(p, node, ix, iy, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        tx = ix + side + pad * 0.85
        tw = x + w - pad - tx
        if tw < 30:
            tx = x + pad
            tw = w - 2 * pad
            draw_stack(p, items, (tx, y + pad * 0.5, tw, h - pad), align="center", valign="middle", shrink=True)
        else:
            draw_stack(p, items, (tx, y + pad * 0.45, tw, h - pad * 0.9), align=node.get("align", "left"), valign="middle", shrink=True)
    else:
        # Vertical: icon above, caption below.
        side = min(float(node.get("icon_size", icon_max)), w - 2 * pad, h * 0.46)
        side = max(24.0, side)
        ix = x + (w - side) / 2
        iy = y + max(6.0, pad * 0.55)
        draw_asset(p, node, ix, iy, side, side, paint["base"], contract, registry, registry_dir, work_dir, input_dir)
        top = iy + side + max(2.0, pad * 0.25)
        bottom = y + h - max(4.0, pad * 0.35)
        draw_stack(p, items, (x + pad * 0.7, top, w - 1.4 * pad, max(8.0, bottom - top)), align="center", valign="middle", shrink=True)


def _draw_node(p: Painter, node: dict, contract: dict, registry: dict, registry_dir: Path, work_dir: Path | None, input_dir: Path | None) -> None:
    shape = _shape_of(node)
    b = _bbox(node)
    x, y, w, h = b["x"], b["y"], b["w"], b["h"]
    if w <= 0 or h <= 0:
        raise RenderError(f"node {node.get('id')!r} must have positive width/height")
    paint = role_paint(contract, node.get("role", "primary"), node.get("style", "soft"))
    fill = resolve_color(contract, node["fill"]) if node.get("fill") is not None else None
    stroke = resolve_color(contract, node["stroke"]) if node.get("stroke") is not None else None
    if fill is None and node.get("fill") is not None:
        fill = None
    text_color = resolve_color(contract, node["text_color"]) if node.get("text_color") else paint["text"]
    # Explicit fill/stroke override role paint while keeping palette lock.
    if node.get("fill") is not None:
        paint = dict(paint)
        paint["fill"] = fill if fill is not None else paint["fill"]
        paint["text"] = best_text_on(paint["fill"], contract["colors"])
    if node.get("stroke") is not None:
        paint = dict(paint)
        paint["stroke"] = stroke
    stroke_w = float(node.get("stroke_width", contract["stroke"].get("default", 3.0)))
    dash_raw = node.get("dash")
    dash = dash_raw if isinstance(dash_raw, list) else (contract["edges"].get("dash", [10, 8]) if node.get("dashed") is True else None)
    opacity = node.get("opacity")
    extra = f'data-g01-node="{html.escape(str(node.get("id", "")))}" data-g01-shape="{shape}"'
    if opacity is not None:
        extra += f' opacity="{_num(opacity, "opacity"):g}"'
    colors = contract["colors"]
    shape_for_chrome = shape
    if shape == "icon":
        if node.get("background", node.get("style")) in ("soft", "solid", "outline", "tint", "flat"):
            # Optional chip behind an icon node: only when explicitly requested.
            pass
    if shape not in ("icon", "image", "text"):
        if shape in ("card", "rounded", "rect", "pill"):
            rx = float(node.get("rx", contract["shape"].get("radius_card", 20) if shape != "pill" else h / 2.0))
            if shape == "pill":
                rx = h / 2.0
            p.rect(x, y, w, h, paint["fill"], paint["stroke"], stroke_w, rx, dash, extra)
        elif shape in ("circle", "ellipse"):
            p.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, paint["fill"], paint["stroke"], stroke_w, dash, extra)
        elif shape == "diamond":
            pts = [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)]
            p.polygon(pts, paint["fill"], paint["stroke"], stroke_w, extra)
        elif shape == "hexagon":
            inset = min(w * 0.18, h * 0.5)
            pts = [(x + inset, y), (x + w - inset, y), (x + w, y + h / 2), (x + w - inset, y + h), (x + inset, y + h), (x, y + h / 2)]
            p.polygon(pts, paint["fill"], paint["stroke"], stroke_w, extra)
    content_paint = dict(paint)
    style_name = node.get("style", "soft").lower()
    if style_name in {"solid", "filled", "strong", "tint", "flat"} or node.get("fill") is not None:
        # On a filled badge the artwork must contrast with the fill, not reuse it.
        content_paint["base"] = paint["text"]
    _draw_node_content(p, node, shape, b, content_paint, contract, registry, registry_dir, work_dir, input_dir)


# ----- edges ---------------------------------------------------------------

def _center(b: dict) -> tuple[float, float]:
    return b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0


def _boundary(node: dict, toward: tuple[float, float]) -> tuple[float, float]:
    b = _bbox(node)
    cx, cy = _center(b)
    dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    rx, ry = b["w"] / 2.0, b["h"] / 2.0
    shape = _shape_of(node)
    if shape in ("circle", "ellipse"):
        lam = 1.0 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    elif shape == "diamond":
        lam = 1.0 / (abs(dx) / rx + abs(dy) / ry)
    elif shape == "hexagon":
        lam = 1.0 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    else:
        lam = min(rx / abs(dx) if abs(dx) > 1e-9 else float("inf"), ry / abs(dy) if abs(dy) > 1e-9 else float("inf"))
    return cx + dx * lam, cy + dy * lam


def _quadratic_points(p0: tuple[float, float], ctrl: tuple[float, float], p1: tuple[float, float], n: int = 20) -> list[tuple[float, float]]:
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        c = t ** 2
        out.append((a * p0[0] + b * ctrl[0] + c * p1[0], a * p0[1] + b * ctrl[1] + c * p1[1]))
    return out


def _route_points(edge: dict, nodes: dict[str, dict], contract: dict) -> list[tuple[float, float]]:
    a_id, b_id = str(edge.get("from")), str(edge.get("to"))
    if a_id not in nodes:
        raise RenderError(f"edge {edge.get('id', '?')!r} references unknown source node {a_id!r}")
    if b_id not in nodes:
        raise RenderError(f"edge {edge.get('id', '?')!r} references unknown target node {b_id!r}")
    src, dst = nodes[a_id], nodes[b_id]
    route = str(edge.get("route", edge.get("style", "orthogonal"))).lower()
    if route in ("dashed", "dotted", "solid"):
        route = "straight" if route == "solid" else "orthogonal"
    via = edge.get("via")
    if src is dst or a_id == b_id:
        b = _bbox(src)
        right, top = b["x"] + b["w"], b["y"]
        cx, cy = _center(b)
        return [(right, cy), (right + 46, cy), (right + 46, top - 46), (cx + 10, top - 46), (cx + 10, top)]
    c1, c2 = _center(_bbox(src)), _center(_bbox(dst))
    if isinstance(via, list) and via:
        pts_v = [(float(p[0]), float(p[1])) for p in via]
        return [_boundary(src, pts_v[0])] + pts_v + [_boundary(dst, pts_v[-1])]
    if route in ("curved", "curve", "bezier"):
        s = _boundary(src, c2)
        e = _boundary(dst, c1)
        dx, dy = e[0] - s[0], e[1] - s[1]
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return [s, e]
        curv = float(edge.get("curvature", contract["edges"].get("curvature", 0.16)))
        mx, my = (s[0] + e[0]) / 2.0, (s[1] + e[1]) / 2.0
        ctrl = (mx - dy / length * curv * length, my + dx / length * curv * length)
        pts = _quadratic_points(s, ctrl, e, 22)
        # Keep endpoints exactly on the node boundaries.
        pts[0], pts[-1] = s, e
        return pts
    if route in ("straight", "direct", "line"):
        return [_boundary(src, c2), _boundary(dst, c1)]
    # Orthogonal elbow (default).
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    bs, bd = _bbox(src), _bbox(dst)
    if abs(dx) >= abs(dy):
        if dx >= 0:
            s = (bs["x"] + bs["w"], c1[1]); e = (bd["x"], c2[1])
        else:
            s = (bs["x"], c1[1]); e = (bd["x"] + bd["w"], c2[1])
        if abs(s[1] - e[1]) < 0.5:
            return [s, e]
        mx = (s[0] + e[0]) / 2.0
        return [s, (mx, s[1]), (mx, e[1]), e]
    if dy >= 0:
        s = (c1[0], bs["y"] + bs["h"]); e = (c2[0], bd["y"])
    else:
        s = (c1[0], bs["y"]); e = (c2[0], bd["y"] + bd["h"])
    if abs(s[0] - e[0]) < 0.5:
        return [s, e]
    my = (s[1] + e[1]) / 2.0
    return [s, (s[0], my), (e[0], my), e]


def _arrow_tip(p: Painter, tip: tuple[float, float], prev: tuple[float, float], color: str, size: float, half: float) -> None:
    dx, dy = tip[0] - prev[0], tip[1] - prev[1]
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        return
    ux, uy = dx / ln, dy / ln
    px, py = -uy, ux
    bx, by = tip[0] - ux * size, tip[1] - uy * size
    p.polygon([tip, (bx + px * half, by + py * half), (bx - px * half, by - py * half)], color, None, 0.0, 'data-g01-mark="arrow"')


def _inhibit_tip(p: Painter, tip: tuple[float, float], prev: tuple[float, float], color: str, half: float, sw: float) -> None:
    dx, dy = tip[0] - prev[0], tip[1] - prev[1]
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        return
    ux, uy = dx / ln, dy / ln
    px, py = -uy, ux
    # Sit just outside the node border so the node's own stroke cannot hide the bar.
    off = sw * 1.15 + 3.0
    cx, cy = tip[0] - ux * off, tip[1] - uy * off
    p.polyline([(cx + px * half, cy + py * half), (cx - px * half, cy - py * half)], color, sw + 0.8)


def _point_at_fraction(pts: list[tuple[float, float]], frac: float) -> tuple[float, float]:
    segs = []
    total = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        segs.append((a, b, d))
        total += d
    if total <= 1e-9:
        return pts[0]
    target = total * frac
    acc = 0.0
    for a, b, d in segs:
        if acc + d >= target and d > 0:
            t = (target - acc) / d
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        acc += d
    return pts[-1]


def _draw_edges(p: Painter, edges: list[dict], nodes: dict[str, dict], contract: dict) -> list[dict]:
    cfg = contract["edges"]
    labels_pending: list[dict] = []
    for edge in edges:
        if not isinstance(edge, dict):
            raise RenderError("each edge must be an object")
        pts = _route_points(edge, nodes, contract)
        if len(pts) < 2:
            continue
        role = edge.get("role", edge.get("color", cfg.get("color", "line")))
        try:
            color = resolve_color(contract, role)
        except Exception:
            color = role_paint(contract, str(role), "soft")["base"]
        sw = float(edge.get("width", cfg.get("width", 3.0)))
        kind_raw = str(edge.get("arrow", edge.get("kind", "arrow"))).lower()
        dashed = bool(edge.get("dashed"))
        if kind_raw in ("dashed", "dash"):
            dashed = True; kind_raw = "arrow"
        elif kind_raw == "dotted":
            dashed = True; kind_raw = "arrow"; dotted = True
        else:
            dotted = False
        if kind_raw in ("inhibit", "inhibition", "blunt", "bar", "repression", "⊣"):
            kind = "inhibition"
        elif kind_raw in ("none", "line", "undirected", "no"):
            kind = "none"
        elif kind_raw in ("both", "bidirectional", "double"):
            kind = "both"
        else:
            kind = "arrow"
        dash = None
        if dashed:
            dash = list(edge.get("dash") or ([2.0, max(4.0, sw * 2.2)] if dotted else cfg.get("dash", [10, 8])))
        p.polyline(pts, color, sw, dash=dash, extra=f'data-g01-edge="{html.escape(str(edge.get("id", "")))}"')
        size = float(edge.get("arrow_size", cfg.get("arrow_size", 16)))
        half = float(edge.get("arrow_half_width", cfg.get("arrow_half_width", 8)))
        if kind in ("arrow", "both"):
            _arrow_tip(p, pts[-1], pts[-2], color, size, half)
        elif kind == "inhibition":
            _inhibit_tip(p, pts[-1], pts[-2], color, float(cfg.get("inhibit_half_width", 12)), sw)
        if kind == "both":
            _arrow_tip(p, pts[0], pts[1], color, size, half)
        label = edge.get("label")
        if label not in (None, ""):
            at = float(edge.get("label_at", 0.5))
            lx, ly = _point_at_fraction(pts, at)
            labels_pending.append({"text": str(label), "x": lx, "y": ly, "color": resolve_color(contract, edge.get("label_color", "ink")), "role": role})
    return labels_pending


def _draw_edge_labels(p: Painter, labels: list[dict], contract: dict) -> None:
    cfg = contract["edges"]
    typo = contract["typography"]
    size = float(cfg.get("label_size", 21))
    weight = "semibold"
    font = typo.get("default", "sans")
    lh = float(typo.get("line_height", 1.26))
    for lab in labels:
        lines = p.fonts.wrap(lab["text"], size, None, font, weight)
        tw = max(p.fonts.measure(line, font, weight, size) for line in lines)
        padx, pady = float(cfg.get("label_padding_x", 10)), float(cfg.get("label_padding_y", 5))
        w, h = tw + 2 * padx, len(lines) * size * lh + 2 * pady
        x, y = lab["x"] - w / 2, lab["y"] - h / 2
        p.rect(x, y, w, h, resolve_color(contract, contract["canvas"]["background"]), None, 0, 9, None, 'data-g01-layer="edge-label-bg"')
        cur = y + pady
        for line in lines:
            p.text_line(line, lab["x"], cur + size * 0.80, size, lab["color"], font, weight, "middle")
            cur += size * lh


def _draw_annotations(p: Painter, annotations: list[dict], contract: dict) -> None:
    typo = contract["typography"]
    colors = contract["colors"]
    for ann in annotations:
        if not isinstance(ann, dict):
            continue
        x, y = _num(ann.get("x", 0), "annotation.x"), _num(ann.get("y", 0), "annotation.y")
        size = float(ann.get("size", ann.get("font_size", typo["size"].get("body", 24))))
        weight = ann.get("weight", "regular")
        font = ann.get("font", typo.get("default", "sans"))
        color_val = ann.get("color", ann.get("role", "text"))
        try:
            color = resolve_color(contract, color_val)
        except Exception:
            color = role_paint(contract, str(color_val), "soft")["base"]
        align = ann.get("align", "left")
        max_width = ann.get("max_width")
        lines = p.fonts.wrap(ann.get("text", ""), size, float(max_width) if max_width is not None else None, font, weight)
        if not lines:
            continue
        lh = float(typo.get("line_height", 1.26))
        tw = max(p.fonts.measure(line, font, weight, size) for line in lines)
        th = len(lines) * size * lh
        pad = float(ann.get("padding", 10)) if ann.get("box") else 0.0
        if ann.get("box"):
            bw = (float(max_width) if max_width is not None else tw) + 2 * pad
            box_x = x - (0 if align in ("left", "start") else bw / 2 if align == "center" else bw)
            fill = resolve_color(contract, ann.get("box_fill", "surface"))
            stroke = resolve_color(contract, ann.get("box_stroke", "line_soft"))
            p.rect(box_x, y, bw, th + 2 * pad, fill, stroke, float(contract["stroke"].get("thin", 1.8)), 12)
            if align in ("left", "start"):
                x = box_x + pad
            y = y + pad
        cur = y
        for line in lines:
            if align in ("center", "middle"):
                p.text_line(line, x, cur + size * 0.8, size, color, font, weight, "middle")
            elif align in ("right", "end"):
                p.text_line(line, x, cur + size * 0.8, size, color, font, weight, "end")
            else:
                p.text_line(line, x, cur + size * 0.8, size, color, font, weight, "start")
            cur += size * lh


def paint_scene(p: Painter, spec: dict, contract: dict, registry: dict | None, registry_dir: Path, work_dir: Path | None = None, input_dir: Path | None = None) -> dict:
    nodes = apply_auto_layout(spec, contract)
    for n in spec.get("nodes", []):
        nid = n.get("id")
        if nid is None or str(nid) == "":
            raise RenderError("every node needs a non-empty string id")
        if str(nid) in nodes and nodes[str(nid)] is not n:
            raise RenderError(f"duplicate node id {nid!r}")
    # Normalize ids to strings for edge lookup.
    node_map = {str(k): v for k, v in nodes.items()}
    # Background.
    bg = resolve_color(contract, contract["canvas"]["background"])
    p.parts.append(f'<rect x="0" y="0" width="{p.width}" height="{p.height}" fill="{bg}" data-g01-layer="background"/>') if p.mode == "svg" else p.rect(0, 0, p.width, p.height, bg)
    # Optional in-figure title / subtitle.
    typo = contract["typography"]
    margin = float(contract["canvas"].get("margin", 48))
    if spec.get("title"):
        size = float(spec.get("title_size", typo["size"].get("title", 40)))
        align = spec.get("title_align", "center")
        tx = p.width / 2 if align == "center" else margin
        p.text_line(str(spec["title"]), tx, margin * 0.75 + size * 0.82, size, resolve_color(contract, spec.get("title_color", "ink")), typo.get("default", "sans"), "bold", "middle" if align == "center" else "start", 'data-g01-layer="title"')
    if spec.get("subtitle"):
        size = float(spec.get("subtitle_size", typo["size"].get("subtitle", 26)))
        ty = margin * 0.75 + float(spec.get("title_size", typo["size"].get("title", 40))) * 1.42
        p.text_line(str(spec["subtitle"]), p.width / 2, ty + size * 0.8, size, resolve_color(contract, spec.get("subtitle_color", "muted")), typo.get("default", "sans"), "regular", "middle", 'data-g01-layer="subtitle"')
    for panel in spec.get("panels", []) or []:
        _draw_panel(p, panel, contract)
    pending_labels = _draw_edges(p, spec.get("edges", []) or [], node_map, contract)
    # Stable z-order: explicit z ascending, input order otherwise.
    ordered = sorted(enumerate(spec.get("nodes", [])), key=lambda pair: (float(pair[1].get("z", 0)), pair[0]))
    for _idx, node in ordered:
        _draw_node(p, node, contract, registry or {}, registry_dir, work_dir, input_dir)
    _draw_edge_labels(p, pending_labels, contract)
    _draw_annotations(p, spec.get("annotations", []) or [], contract)
    return {"nodes": len(spec.get("nodes", [])), "edges": len(spec.get("edges", []) or []), "panels": len(spec.get("panels", []) or []), "annotations": len(spec.get("annotations", []) or []), "raster_placeholders": list(getattr(p, "raster_placeholders", []))}


def validate_spec(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise RenderError("figure spec must be a JSON object")
    if spec.get("schema") not in (None, FIGURE_SCHEMA):
        raise RenderError(f"unexpected figure spec schema: {spec.get('schema')!r}; expected {FIGURE_SCHEMA}")
    if "nodes" not in spec or not isinstance(spec["nodes"], list):
        raise RenderError("figure spec must contain a nodes list")
    if not spec.get("nodes"):
        raise RenderError("figure spec has no nodes; refusing to emit an empty figure")
    if not spec.get("figure_id"):
        raise RenderError("figure spec must contain figure_id")


def render_figure(spec_path: os.PathLike | str, contract_path: os.PathLike | str, registry_path: os.PathLike | str | None, svg_path: os.PathLike | str, png_path: os.PathLike | str | None = None, work_dir: os.PathLike | str | None = None, input_dir: os.PathLike | str | None = None, scale: int = 2) -> dict:
    spec = load_json(spec_path)
    contract = load_json(contract_path)
    validate_contract(contract)
    validate_spec(spec)
    registry = load_json(registry_path) if registry_path and Path(registry_path).exists() else {"schema": REGISTRY_SCHEMA, "assets": {}}
    reg_dir = Path(registry_path).resolve().parent if registry_path else Path.cwd()
    work = Path(work_dir).resolve() if work_dir else Path(contract_path).resolve().parent
    inp = Path(input_dir).resolve() if input_dir else None
    # Work on a shallow copy of nodes because auto layout may fill boxes.
    import copy
    spec2 = copy.deepcopy(spec)
    svg_path = Path(svg_path)
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    ps = Painter(contract, "svg")
    stats = paint_scene(ps, spec2, contract, registry, reg_dir, work, inp)
    title = str(spec.get("title") or spec.get("figure_id"))
    desc = str(spec.get("description") or spec.get("caption") or f"Figure {spec.get('figure_id')} rendered under style contract {contract.get('contract_id')}")
    svg_path.write_text(ps.svg_text(title, desc), encoding="utf-8", newline="\n")
    result = {"figure_id": spec.get("figure_id"), "svg": str(svg_path), "png": None, "png_status": "not_requested", **stats}
    if png_path:
        png_path = Path(png_path)
        png_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            pp = Painter(contract, "pil", scale=int(scale))
        except Exception as exc:
            result["png_status"] = f"unavailable: {type(exc).__name__}: {exc}"
            return result
        pstats = paint_scene(pp, spec2, contract, registry, reg_dir, work, inp)
        pp.save_png(png_path)
        result["png"] = str(png_path)
        result["png_status"] = "ok" if not pstats.get("raster_placeholders") else "ok_with_placeholders"
        result["raster_placeholders"] = pstats.get("raster_placeholders", [])
        result["png_size"] = [pp.width, pp.height]
    return result
