"""Render the card as an SVG with optional CSS animation.

GitHub shows README images through <img>, which allows CSS animations but no
scripts and no web fonts. Two rules keep the card robust under those limits:

* Every element is fully visible in its resting style. Animations only hide
  things while they run (fill-mode `both` with a hidden first keyframe), so
  a viewer with `prefers-reduced-motion` sees the finished card.
* Every line gets a fixed `textLength`, so columns stay aligned in whatever
  monospace font the viewer has.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from portfetch.art import CHAR_ASPECT
from portfetch.panel import Span

FONT_STACK = (
    "ui-monospace, SFMono-Regular, Menlo, Consolas, "
    "'Liberation Mono', 'DejaVu Sans Mono', monospace"
)

ANIMATIONS = {
    "none": "a still card",
    "fade": "the portrait fades in, then the info lines rise in one after another",
    "boot": "the portrait draws row by row, then the info prints line by line, like a boot log",
    "typewriter": "the portrait fades in while every info line types itself out",
    "scan": "a scanline sweeps down and reveals the portrait, then the info fades in",
    "decode": "the portrait flickers through random characters before it resolves",
}

WINDOWS = {
    "card": "rounded card with a thin border (default)",
    "macos": "terminal window with traffic lights and a title bar",
    "none": "no frame or background, for a transparent look",
}

TITLEBAR = 30
SCRAMBLE = "!<>-_\\/[]{}=+*^?#%&$@01"


@dataclass
class Layout:
    width: int = 60
    font_size: float = 14
    line_height: float = 20
    padding: float = 28
    gap: float = 28
    art_font_size: float | None = None
    window: str = "card"
    title: str = ""


@dataclass
class Animation:
    style: str = "none"
    duration: float = 2.5
    delay: float = 0.2
    cursor: bool = False
    prompt: str = "~ $"
    seed: int = 7

    @classmethod
    def from_config(cls, spec) -> "Animation":
        if spec is None or spec is False:
            return cls()
        if isinstance(spec, str):
            spec = {"style": spec}
        anim = cls(**{k: v for k, v in spec.items() if k in cls.__dataclass_fields__})
        if anim.style not in ANIMATIONS:
            raise ValueError(f"unknown animation '{anim.style}'. Choose from: {', '.join(ANIMATIONS)}")
        return anim


@dataclass
class _Doc:
    css: list[str] = field(default_factory=list)
    body: list[str] = field(default_factory=list)


def render(art: list[str], rows: list[list[Span]], theme: dict, layout: Layout,
           anim: Animation | None = None, header: str = "") -> str:
    anim = anim or Animation()
    font, lh, pad = layout.font_size, layout.line_height, layout.padding
    cw = font * CHAR_ASPECT

    n_rows = len(rows) + (2 if anim.cursor else 0)  # blank spacer + prompt line
    info_h = n_rows * lh
    info_w = layout.width * cw

    if art:
        art_font = layout.art_font_size or min(font, info_h / len(art))
        art_w = len(art[0]) * art_font * CHAR_ASPECT
        art_h = len(art) * art_font
    else:
        art_font = art_w = art_h = 0.0

    top = TITLEBAR if layout.window == "macos" else 0
    body_h = max(info_h, art_h)
    total_w = pad * 2 + art_w + (layout.gap if art else 0) + info_w
    total_h = top + pad * 2 + body_h

    art_x, art_y = pad, top + pad + (body_h - art_h) / 2
    info_x, info_y = pad + art_w + (layout.gap if art else 0), top + pad + (body_h - info_h) / 2

    doc = _Doc()
    doc.css += [
        f".art{{fill:{theme['art']};font-size:{art_font:.2f}px}}",
        f".info{{font-size:{font}px}}",
        *(f".{role}{{fill:{theme[role]}}}" for role in ("header", "key", "value", "dots", "section")),
        "text{white-space:pre}",
    ]
    _frame(doc, theme, layout, total_w, total_h, header)

    # Timeline in seconds: art first, then info, then the cursor.
    t0, dur = anim.delay, max(0.5, anim.duration)
    style = anim.style
    art_time = dur * 0.45 if style in ("boot", "scan", "decode") else 0.0
    info_start = t0 + (art_time if style in ("boot", "scan", "decode") else 0.25)
    info_span = dur - art_time

    # ---- art -------------------------------------------------------------
    rng = random.Random(anim.seed)
    if art:
        if style == "fade" or style == "typewriter":
            doc.body.append('<g class="pf-fade" style="animation-duration:0.9s;'
                            f'animation-delay:{t0:.2f}s">')
        else:
            doc.body.append("<g>")
        for i, line in enumerate(art):
            y = art_y + (i + 0.8) * art_font
            attrs = f'x="{art_x:.2f}" y="{y:.2f}" textLength="{art_w:.2f}" lengthAdjust="spacing" xml:space="preserve"'
            row_delay = t0 + art_time * i / len(art)
            if style in ("boot", "scan"):
                doc.body.append(f'<text class="art pf-show" style="animation-delay:{row_delay:.3f}s" {attrs}>{escape(line)}</text>')
            elif style == "decode":
                settle = row_delay + 0.35 + rng.random() * 0.5
                noise = "".join(c if c == " " else rng.choice(SCRAMBLE) for c in line)
                doc.body.append(f'<text class="art pf-flash" style="animation-delay:{row_delay:.3f}s;'
                                f'animation-duration:{settle - row_delay:.3f}s" {attrs}>{escape(noise)}</text>')
                doc.body.append(f'<text class="art pf-show" style="animation-delay:{settle:.3f}s" {attrs}>{escape(line)}</text>')
            else:
                doc.body.append(f'<text class="art" {attrs}>{escape(line)}</text>')
        doc.body.append("</g>")
        if style == "scan":
            doc.css.append(
                f"@keyframes pf-scanline{{from{{opacity:1;transform:translateY(0)}}"
                f"99%{{opacity:1;transform:translateY({art_h:.1f}px)}}to{{opacity:0;transform:translateY({art_h:.1f}px)}}}}"
            )
            doc.body.append(
                f'<rect class="pf-scanline" x="{art_x - 6:.1f}" y="{art_y:.1f}" width="{art_w + 12:.1f}" height="2" '
                f'fill="{theme["cursor"]}" style="animation-delay:{t0:.2f}s;animation-duration:{art_time:.2f}s"/>'
            )

    # ---- info ------------------------------------------------------------
    n = len(rows)
    step = info_span / max(n, 1) * (0.6 if style == "typewriter" else 1.0)
    for i, spans in enumerate(rows):
        y = info_y + (i + 0.75) * lh
        chars = sum(len(s) for _, s in spans)
        inner = "".join(f'<tspan class="{role}">{escape(s)}</tspan>' for role, s in spans)
        attrs = (f'x="{info_x:.2f}" y="{y:.2f}" textLength="{chars * cw:.2f}" '
                 f'lengthAdjust="spacing" xml:space="preserve"')
        delay = info_start + i * step
        if style == "fade":
            doc.body.append(f'<text class="info pf-rise" style="animation-delay:{delay:.3f}s" {attrs}>{inner}</text>')
        elif style in ("boot",):
            doc.body.append(f'<text class="info pf-show" style="animation-delay:{delay:.3f}s" {attrs}>{inner}</text>')
        elif style in ("scan", "decode"):
            doc.body.append(f'<text class="info pf-fade" style="animation-delay:{delay:.3f}s" {attrs}>{inner}</text>')
        elif style == "typewriter":
            doc.body.append(f'<text class="info" {attrs}>{inner}</text>')
            typed = len(row_visible(spans))
            secs = max(0.2, typed / 70)
            doc.body.append(
                f'<rect class="pf-cover" x="{info_x - 1:.2f}" y="{y - 0.75 * lh:.2f}" width="{chars * cw + 2:.2f}" '
                f'height="{lh:.2f}" fill="{theme["background"]}" style="animation-delay:{delay:.3f}s;'
                f'animation-duration:{secs:.2f}s;animation-timing-function:steps({max(typed, 1)},end)"/>'
            )
        else:
            doc.body.append(f'<text class="info" {attrs}>{inner}</text>')

    # ---- cursor ----------------------------------------------------------
    if anim.cursor:
        done = info_start + (n - 1) * step + (0.6 if style == "typewriter" else 0.1)
        if style == "none":
            done = 0.0
        y = info_y + (n + 1 + 0.75) * lh
        prompt = f"{header} {anim.prompt} " if header else f"{anim.prompt} "
        show = "pf-show " if style != "none" else ""
        doc.body.append(
            f'<text class="info dots {show}" style="animation-delay:{done:.2f}s" x="{info_x:.2f}" y="{y:.2f}" '
            f'textLength="{len(prompt) * cw:.2f}" lengthAdjust="spacing" xml:space="preserve">{escape(prompt)}</text>'
        )
        doc.body.append(
            f'<rect class="pf-cursor" x="{info_x + len(prompt) * cw:.2f}" y="{y - 0.8 * font:.2f}" '
            f'width="{cw:.2f}" height="{font:.2f}" fill="{theme["cursor"]}" '
            f'style="animation-delay:{done:.2f}s,{done:.2f}s"/>'
        )

    doc.css += _keyframes(style)
    return _assemble(doc, total_w, total_h)


def row_visible(spans: list[Span]) -> str:
    return "".join(text for _, text in spans).rstrip()


def _frame(doc: _Doc, theme: dict, layout: Layout, w: float, h: float, header: str) -> None:
    if layout.window == "none":
        return
    doc.body.append(
        f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="12" '
        f'fill="{theme["background"]}" stroke="{theme["border"]}"/>'
    )
    if layout.window == "macos":
        doc.body.append(
            f'<path d="M0.5,{TITLEBAR} V12.5 A12,12 0 0 1 12.5,0.5 H{w - 12.5:.1f} '
            f'A12,12 0 0 1 {w - 0.5:.1f},12.5 V{TITLEBAR} Z" fill="{theme["titlebar"]}" stroke="{theme["border"]}"/>'
        )
        for k, color in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            doc.body.append(f'<circle cx="{20 + k * 20}" cy="{TITLEBAR / 2}" r="6" fill="{color}"/>')
        title = layout.title or (f"{header}: ~" if header else "portfetch")
        doc.body.append(
            f'<text x="{w / 2:.1f}" y="{TITLEBAR / 2 + 4.5:.1f}" text-anchor="middle" '
            f'style="font-size:12.5px" fill="{theme["dots"]}">{escape(title)}</text>'
        )


def _keyframes(style: str) -> list[str]:
    css = [
        # Short show/hide used for row-by-row reveals.
        ".pf-show{animation:pf-show .01s both}",
        "@keyframes pf-show{from{opacity:0}to{opacity:1}}",
        ".pf-fade{animation:pf-fade .6s ease-out both}",
        "@keyframes pf-fade{from{opacity:0}to{opacity:1}}",
        ".pf-rise{animation:pf-rise .5s ease-out both}",
        "@keyframes pf-rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}",
        ".pf-cursor{animation:pf-show .01s both,pf-blink 1.1s steps(1) infinite}",
        "@keyframes pf-blink{50%{opacity:0}}",
    ]
    if style == "typewriter":
        css += [
            ".pf-cover{transform-box:fill-box;transform-origin:right center;animation:pf-wipe 1s both}",
            "@keyframes pf-wipe{from{transform:scaleX(1)}to{transform:scaleX(0)}}",
        ]
    if style == "decode":
        css += [
            ".pf-flash{opacity:0;animation:pf-flash 1s steps(4) both}",
            "@keyframes pf-flash{0%{opacity:1}99%{opacity:1}100%{opacity:0}}",
        ]
    if style == "scan":
        css.append(".pf-scanline{opacity:0;animation:pf-scanline 1s linear both}")
    css.append(
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}"
        ".pf-cover,.pf-flash,.pf-scanline{display:none}}"
    )
    return css


def _assemble(doc: _Doc, w: float, h: float) -> str:
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.1f} {h:.1f}" font-family="{FONT_STACK}">'
    )
    return "\n".join([head, "<style>", *doc.css, "</style>", *doc.body, "</svg>"]) + "\n"
