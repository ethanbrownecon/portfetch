#!/usr/bin/env python3
"""Render a neofetch-style profile card (ASCII portrait + info panel) as SVG.

Usage:
    python generate.py --config neofetch.yml

Writes one SVG per theme (light and dark) to the paths set under `output:`
in the config. Embed them in a README with a <picture> tag so GitHub picks
the right one for the viewer's color scheme.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from PIL import Image, ImageEnhance, ImageOps

# --------------------------------------------------------------------------
# Defaults
# --------------------------------------------------------------------------

CHARSETS = {
    # light -> dense
    "detailed": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "letters": " .,:;i1tfLCG08@",
    "simple": " .:-=+*#%@",
    "binary": " #",
}

THEMES = {
    "light": {
        "background": "#f6f8fa",
        "border": "#d0d7de",
        "art": "#57606a",
        "header": "#24292f",
        "key": "#953800",
        "value": "#0a3069",
        "dots": "#8c959f",
        "section": "#24292f",
    },
    "dark": {
        "background": "#161b22",
        "border": "#30363d",
        "art": "#c9d1d9",
        "header": "#e6edf3",
        "key": "#ffa657",
        "value": "#a5d6ff",
        "dots": "#6e7681",
        "section": "#e6edf3",
    },
}

FONT_STACK = (
    "ui-monospace, SFMono-Regular, Menlo, Consolas, "
    "'Liberation Mono', 'DejaVu Sans Mono', monospace"
)
CHAR_ASPECT = 0.6  # width of one monospace glyph relative to font size
RULE = "─"  # box-drawing horizontal line; one cell wide in monospace fonts


# --------------------------------------------------------------------------
# ASCII art
# --------------------------------------------------------------------------

def image_to_ascii(cfg: dict, base: Path) -> list[str]:
    path = base / cfg["image"]
    cols = int(cfg.get("columns", 64))
    charset = cfg.get("charset", "detailed")
    ramp = CHARSETS.get(charset, charset)
    if len(ramp) < 2:
        sys.exit("ascii.charset needs at least two characters")

    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("RGBA")
    # Transparent areas (e.g. from a background remover) become white.
    canvas = Image.new("RGBA", img.size, (255, 255, 255, 255))
    canvas.alpha_composite(img)
    img = canvas.convert("L")

    crop = cfg.get("crop")  # [left, top, right, bottom] as fractions 0..1
    if crop:
        w, h = img.size
        l, t, r, b = crop
        img = img.crop((int(l * w), int(t * h), int(r * w), int(b * h)))

    if cfg.get("brightness", 1.0) != 1.0:
        img = ImageEnhance.Brightness(img).enhance(float(cfg["brightness"]))
    if cfg.get("contrast", 1.0) != 1.0:
        img = ImageEnhance.Contrast(img).enhance(float(cfg["contrast"]))

    # Glyphs are taller than they are wide; squash rows to keep proportions.
    w, h = img.size
    rows = max(1, round(cols * (h / w) * CHAR_ASPECT))
    img = img.resize((cols, rows), Image.LANCZOS)

    background = set()
    if cfg.get("remove_background"):
        background = flood_background(img, int(cfg.get("background_tolerance", 18)))

    if cfg.get("equalize"):
        # Spread the subject's own tones across the full ramp, ignoring the backdrop,
        # so skin and clothing get distinct characters instead of one flat block.
        values = sorted(img.getpixel((x, y)) for y in range(rows) for x in range(cols)
                        if (x, y) not in background)
        if values:
            n = len(values)
            cdf = {}
            for i, v in enumerate(values):
                cdf[v] = (i + 1) / n
            lut, last = [], 0.0
            for v in range(256):
                last = cdf.get(v, last)
                lut.append(round(last * 255))
            img = img.point(lut)

    invert = bool(cfg.get("invert", False))
    bg_cut = int(cfg.get("background_threshold", 245))
    top = len(ramp) - 1
    out = []
    for y in range(rows):
        line = []
        for x in range(cols):
            v = img.getpixel((x, y))
            if (x, y) in background or (not invert and v >= bg_cut):
                line.append(" ")
                continue
            density = (v / 255) if invert else (1 - v / 255)
            line.append(ramp[round(density * top)])
        out.append("".join(line))
    return trim_blank(out)


def flood_background(img: Image.Image, tolerance: int) -> set[tuple[int, int]]:
    """Flood-fill from the image edges to find a plain, roughly uniform backdrop.

    A cell joins the background when it is within `tolerance` of the neighbor
    it was reached from, so gentle gradients (studio lighting) are followed
    while the sharp edge of hair, skin or clothing stops the fill.
    """
    w, h = img.size
    px = img.load()
    seen: set[tuple[int, int]] = set()
    stack = [(x, y) for x in range(w) for y in (0, h - 1)]
    stack += [(x, y) for y in range(h) for x in (0, w - 1)]
    # Seed only from edge cells that look like the backdrop (brighter than the median edge).
    edge_vals = sorted(px[p] for p in stack)
    median = edge_vals[len(edge_vals) // 2]
    stack = [p for p in stack if abs(px[p] - median) <= tolerance * 2]
    seen.update(stack)
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen:
                if abs(px[nx, ny] - px[x, y]) <= tolerance and abs(px[nx, ny] - median) <= tolerance * 3:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
    return seen


def trim_blank(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def load_ascii(cfg: dict, base: Path) -> list[str]:
    if not cfg:
        return []
    if cfg.get("text"):
        raw = (base / cfg["text"]).read_text(encoding="utf-8").splitlines()
        lines = trim_blank([l.rstrip() for l in raw])
        width = max((len(l) for l in lines), default=0)
        return [l.ljust(width) for l in lines]
    if cfg.get("image"):
        return image_to_ascii(cfg, base)
    return []


# --------------------------------------------------------------------------
# Live values: GitHub stats and uptime
# --------------------------------------------------------------------------

def gh_get(url: str, token: str | None, accept: str = "application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "readme-neofetch"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def github_stats(user: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    api = "https://api.github.com"
    stats: dict[str, str] = {}
    try:
        profile = gh_get(f"{api}/users/{user}", token)
        stats["followers"] = str(profile.get("followers", 0))
        stats["following"] = str(profile.get("following", 0))

        repos, page = [], 1
        while True:
            batch = gh_get(f"{api}/users/{user}/repos?per_page=100&type=owner&page={page}", token)
            repos += batch
            if len(batch) < 100:
                break
            page += 1
        own = [r for r in repos if not r.get("fork")]
        stats["repos"] = str(len(own))
        stats["stars"] = str(sum(r.get("stargazers_count", 0) for r in own))
        stats["forks"] = str(sum(r.get("forks_count", 0) for r in own))

        langs: dict[str, int] = {}
        for r in own:
            if r.get("language"):
                langs[r["language"]] = langs.get(r["language"], 0) + 1
        stats["top_languages"] = ", ".join(sorted(langs, key=langs.get, reverse=True)[:3])

        search = gh_get(f"{api}/search/commits?q=author:{user}&per_page=1", token)
        stats["commits"] = str(search.get("total_count", 0))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"warning: GitHub stats unavailable ({exc})", file=sys.stderr)
    return stats


def uptime(since: str | dt.date) -> str:
    start = since if isinstance(since, dt.date) else dt.date.fromisoformat(str(since))
    today = dt.date.today()
    years = today.year - start.year
    months = today.month - start.month
    days = today.day - start.day
    if days < 0:
        months -= 1
        prev_month_end = today.replace(day=1) - dt.timedelta(days=1)
        days += prev_month_end.day
    if months < 0:
        years -= 1
        months += 12
    parts = []
    for n, unit in ((years, "year"), (months, "month"), (days, "day")):
        if n or (unit == "day" and not parts):
            parts.append(f"{n} {unit}{'s' if n != 1 else ''}")
    return ", ".join(parts)


def fill(text: str, values: dict) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), text)


# --------------------------------------------------------------------------
# Info panel
# --------------------------------------------------------------------------

def build_rows(cfg: dict, values: dict) -> list[list[tuple[str, str]]]:
    """Return info rows as lists of (role, text) spans, each exactly `width` chars."""
    width = int(cfg.get("width", 60))
    rows = []

    header = fill(cfg.get("header", "user@host"), values)
    rows.append([("header", header + " "), ("dots", RULE * max(3, width - len(header) - 1))])

    for item in cfg.get("lines", []):
        if item is None or item == "":
            rows.append([("dots", ".".ljust(width))])
        elif isinstance(item, dict) and "section" in item:
            title = fill(str(item["section"]), values)
            rows.append([("dots", "- "), ("section", title + " "),
                         ("dots", RULE * max(3, width - len(title) - 3))])
        elif isinstance(item, dict) and len(item) == 1:
            key, value = next(iter(item.items()))
            key = fill(str(key), values)
            value = fill("" if value is None else str(value), values)
            gap = width - len(key) - len(value) - 5  # ". " + ":" + " " ... " "
            if gap < 1:
                print(f"warning: line '{key}: {value}' is longer than width {width}", file=sys.stderr)
                gap = 1
            rows.append([("dots", ". "), ("key", key + ":"),
                         ("dots", " " + "." * gap + " "), ("value", value)])
        else:
            sys.exit(f"Can't read line {item!r}. Use 'Key: value', 'section: Title', or a blank '-'.")
    return rows


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------

def render_svg(art: list[str], rows, theme: dict, layout: dict) -> str:
    pad = layout["padding"]
    font = layout["font_size"]
    lh = layout["line_height"]
    gap = layout["gap"]
    width_chars = layout["width"]

    info_h = len(rows) * lh
    info_w = width_chars * font * CHAR_ASPECT

    art_cols = len(art[0]) if art else 0
    if art:
        art_font = layout.get("art_font_size") or min(font, info_h / len(art))
        art_lh = art_font  # tight leading; CHAR_ASPECT assumes line height == font size
        art_w = art_cols * art_font * CHAR_ASPECT
        art_h = len(art) * art_lh
    else:
        art_font = art_lh = art_w = art_h = 0

    body_h = max(info_h, art_h)
    total_w = pad * 2 + art_w + (gap if art else 0) + info_w
    total_h = pad * 2 + body_h

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w:.0f}" height="{total_h:.0f}" '
        f'viewBox="0 0 {total_w:.1f} {total_h:.1f}" font-family="{FONT_STACK}">',
        "<style>",
        f".art{{fill:{theme['art']};font-size:{art_font:.2f}px}}",
        f".info{{font-size:{font}px}}",
        *(f".{role}{{fill:{theme[role]}}}" for role in ("header", "key", "value", "dots", "section")),
        "text{white-space:pre}",
        "</style>",
        f'<rect x="0.5" y="0.5" width="{total_w - 1:.1f}" height="{total_h - 1:.1f}" rx="12" '
        f'fill="{theme["background"]}" stroke="{theme["border"]}"/>',
    ]

    if art:
        y0 = pad + (body_h - art_h) / 2
        for i, line in enumerate(art):
            y = y0 + (i + 0.8) * art_lh
            out.append(
                f'<text class="art" x="{pad}" y="{y:.2f}" xml:space="preserve" '
                f'textLength="{art_w:.2f}" lengthAdjust="spacing">{escape(line)}</text>'
            )

    x = pad + art_w + (gap if art else 0)
    y0 = pad + (body_h - info_h) / 2
    for i, spans in enumerate(rows):
        y = y0 + (i + 0.75) * lh
        text = "".join(f'<tspan class="{role}">{escape(s)}</tspan>' for role, s in spans)
        n = sum(len(s) for _, s in spans)
        out.append(
            f'<text class="info" x="{x:.2f}" y="{y:.2f}" xml:space="preserve" '
            f'textLength="{n * font * CHAR_ASPECT:.2f}" lengthAdjust="spacing">{text}</text>'
        )

    out.append("</svg>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="neofetch.yml", help="path to the YAML config")
    parser.add_argument("--offline", action="store_true", help="skip GitHub API calls")
    args = parser.parse_args()

    config_path = Path(args.config).resolve()
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    base = config_path.parent

    values: dict[str, str] = {}
    if cfg.get("github_user") and not args.offline:
        values.update(github_stats(cfg["github_user"]))
    if cfg.get("uptime_since"):
        values["uptime"] = uptime(cfg["uptime_since"])
    values["updated"] = dt.date.today().isoformat()

    art = load_ascii(cfg.get("ascii"), base)
    rows = build_rows(cfg, values)

    layout = {
        "width": int(cfg.get("width", 60)),
        "font_size": float(cfg.get("font_size", 14)),
        "line_height": float(cfg.get("line_height", 20)),
        "padding": float(cfg.get("padding", 28)),
        "gap": float(cfg.get("gap", 28)),
        "art_font_size": (cfg.get("ascii") or {}).get("font_size"),
    }

    outputs = cfg.get("output", {"light": "light_mode.svg", "dark": "dark_mode.svg"})
    custom = cfg.get("theme", {})
    for name, rel in outputs.items():
        theme = {**THEMES.get(name, THEMES["light"]), **(custom.get(name) or {})}
        dest = base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render_svg(art, rows, theme, layout), encoding="utf-8")
        print(f"wrote {dest.relative_to(base)}")


if __name__ == "__main__":
    main()
