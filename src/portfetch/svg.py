"""Render the card as an SVG with optional CSS animation.

GitHub shows README images through <img>, which allows CSS animations but no
scripts and no web fonts. Two rules keep the card robust under those limits:

* Every element is fully visible in its resting style. Animations only hide
  things while they run, so a viewer with `prefers-reduced-motion` sees the
  finished card.
* Every line gets a fixed `textLength`, so columns stay aligned in whatever
  monospace font the viewer has.

Animations are recorded on a Timeline as (from-state, to-state, start,
duration) events. A timeline is emitted either once (each element animates a
single time after a delay) or as a loop (each element gets keyframes placed
inside a repeating period). Loops let a card replay itself, and let the
showcase put several cards one after another in a single file.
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
HIDDEN = "opacity:0"
SHOWN = "opacity:1"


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
    loop: float | None = None  # seconds to hold the finished card before replaying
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
        if anim.loop is True:
            anim.loop = 4.0
        return anim


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------

@dataclass
class _Event:
    frm: str
    to: str
    start: float
    dur: float
    timing: str


class Timeline:
    """Collects animation events and turns them into CSS."""

    def __init__(self, prefix: str):
        self.prefix = prefix
        self.events: list[_Event] = []

    def attr(self, frm: str, to: str, start: float, dur: float, timing: str = "linear") -> str:
        """Return a placeholder style attribute, filled in by `finish`."""
        self.events.append(_Event(frm, to, max(0.0, start), max(0.01, dur), timing))
        return f' style="@@{self.prefix}{len(self.events) - 1}@@"'

    @property
    def end(self) -> float:
        return max((e.start + e.dur for e in self.events), default=0.0)

    def finish(self, body: str, loop: tuple[float, float] | None = None,
               reset: float | None = None) -> tuple[str, list[str]]:
        """Fill the placeholders.

        `loop` is (offset, period) in seconds, or None to play once. In a loop,
        `reset` is a time after which every element snaps back to its starting
        state, so a scene can sit ready, unplayed, before its next turn.
        """
        css: list[str] = []
        shared: dict[tuple[str, str], str] = {}
        for i, e in enumerate(self.events):
            token = f"@@{self.prefix}{i}@@"
            if loop is None:
                name = shared.get((e.frm, e.to))
                if name is None:
                    name = shared[(e.frm, e.to)] = f"{self.prefix}k{len(shared)}"
                    css.append(f"@keyframes {name}{{from{{{e.frm}}}to{{{e.to}}}}}")
                style = f"animation:{name} {e.dur:.3f}s {e.timing} {e.start:.3f}s both"
            else:
                offset, period = loop
                a = min(100.0, (offset + e.start) / period * 100)
                b = min(100.0, (offset + e.start + e.dur) / period * 100)
                name = f"{self.prefix}e{i}"
                tail = f"{b:.3f}%,100%{{{e.to}}}"
                if reset is not None and reset / period * 100 > b:
                    r = reset / period * 100
                    tail = f"{b:.3f}%,{r:.3f}%{{{e.to}}}{min(100.0, r + 0.001):.3f}%,100%{{{e.frm}}}"
                css.append(
                    f"@keyframes {name}{{0%,{a:.3f}%{{{e.frm};animation-timing-function:{e.timing}}}{tail}}}"
                )
                style = f"animation:{name} {period:.3f}s linear infinite"
            body = body.replace(token, style)
        return body, css


# ---------------------------------------------------------------------------
# Card
# ---------------------------------------------------------------------------

@dataclass
class Parts:
    width: float
    height: float
    css: list[str] = field(default_factory=list)
    body: str = ""
    timeline: Timeline | None = None


def render(art: list[str], rows: list[list[Span]], theme: dict, layout: Layout,
           anim: Animation | None = None, header: str = "") -> str:
    """Render one card as a complete SVG document."""
    anim = anim or Animation()
    parts = render_parts(art, rows, theme, layout, anim, header, prefix="pf-")
    loop = (0.0, parts.timeline.end + anim.loop) if anim.loop and anim.style != "none" else None
    body, css = parts.timeline.finish(parts.body, loop)
    return assemble(parts.width, parts.height, parts.css + css, body)


def render_parts(art: list[str], rows: list[list[Span]], theme: dict, layout: Layout,
                 anim: Animation, header: str, prefix: str) -> Parts:
    """Lay out one card. Its animations stay on the returned timeline until finished."""
    p = prefix
    tl = Timeline(p)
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
    info_x = pad + art_w + (layout.gap if art else 0)
    info_y = top + pad + (body_h - info_h) / 2

    css = [
        f".{p}art{{fill:{theme['art']};font-size:{art_font:.2f}px}}",
        f".{p}info{{font-size:{font}px}}",
        *(f".{p}{role}{{fill:{theme[role]}}}" for role in ("header", "key", "value", "dots", "section")),
        f".{p}noise,.{p}scanline{{opacity:0}}",
        f".{p}cover{{transform-box:fill-box;transform-origin:right center}}",
        f".{p}blink{{animation:{p}blink 1.1s steps(1) infinite}}",
        f"@keyframes {p}blink{{50%{{opacity:0}}}}",
        "@media (prefers-reduced-motion:reduce){"
        f".{p}cover,.{p}noise,.{p}scanline{{display:none}}}}",
    ]
    body: list[str] = []
    _frame(body, theme, layout, total_w, total_h, header)

    style = anim.style
    moving = style != "none"
    t0, dur = anim.delay, max(0.5, anim.duration)
    art_time = dur * 0.45 if style in ("boot", "scan", "decode") else 0.0
    info_start = t0 + (art_time if art_time else 0.25)
    info_span = dur - art_time

    def show(at: float) -> str:
        return tl.attr(HIDDEN, SHOWN, at, 0.01) if moving else ""

    # ---- art -------------------------------------------------------------
    rng = random.Random(anim.seed)
    if art:
        group = tl.attr(HIDDEN, SHOWN, t0, 0.9, "ease-out") if style in ("fade", "typewriter") else ""
        body.append(f"<g{group}>")
        for i, line in enumerate(art):
            y = art_y + (i + 0.8) * art_font
            attrs = (f'x="{art_x:.2f}" y="{y:.2f}" textLength="{art_w:.2f}" '
                     f'lengthAdjust="spacing" xml:space="preserve"')
            row_at = t0 + art_time * i / len(art)
            if style in ("boot", "scan"):
                body.append(f'<text class="{p}art"{show(row_at)} {attrs}>{escape(line)}</text>')
            elif style == "decode":
                settle = row_at + 0.35 + rng.random() * 0.5
                noise = "".join(c if c == " " else rng.choice(SCRAMBLE) for c in line)
                hide = tl.attr(SHOWN, HIDDEN, settle, 0.01)
                body.append(f'<text class="{p}art {p}noise"{hide} {attrs}>{escape(noise)}</text>')
                body.append(f'<text class="{p}art"{show(settle)} {attrs}>{escape(line)}</text>')
            else:
                body.append(f'<text class="{p}art" {attrs}>{escape(line)}</text>')
        body.append("</g>")
        if style == "scan":
            sweep = tl.attr("opacity:1;transform:translateY(0)",
                            f"opacity:0;transform:translateY({art_h:.1f}px)", t0, art_time)
            body.append(
                f'<rect class="{p}scanline"{sweep} x="{art_x - 6:.1f}" y="{art_y:.1f}" '
                f'width="{art_w + 12:.1f}" height="2" fill="{theme["cursor"]}"/>'
            )

    # ---- info ------------------------------------------------------------
    n = len(rows)
    step = info_span / max(n, 1) * (0.6 if style == "typewriter" else 1.0)
    last = info_start
    for i, spans in enumerate(rows):
        y = info_y + (i + 0.75) * lh
        chars = sum(len(s) for _, s in spans)
        inner = "".join(f'<tspan class="{p}{role}">{escape(s)}</tspan>' for role, s in spans)
        attrs = (f'x="{info_x:.2f}" y="{y:.2f}" textLength="{chars * cw:.2f}" '
                 f'lengthAdjust="spacing" xml:space="preserve"')
        at = info_start + i * step
        if style == "fade":
            effect = tl.attr("opacity:0;transform:translateY(6px)", "opacity:1;transform:none", at, 0.5, "ease-out")
        elif style == "boot":
            effect = show(at)
        elif style in ("scan", "decode"):
            effect = tl.attr(HIDDEN, SHOWN, at, 0.6, "ease-out")
        else:
            effect = ""
        body.append(f'<text class="{p}info"{effect} {attrs}>{inner}</text>')
        last = at + 0.5
        if style == "typewriter":
            typed = max(1, len("".join(s for _, s in spans).rstrip()))
            secs = max(0.2, typed / 70)
            wipe = tl.attr("transform:scaleX(1)", "transform:scaleX(0)", at, secs, f"steps({typed},end)")
            body.append(
                f'<rect class="{p}cover"{wipe} x="{info_x - 1:.2f}" y="{y - 0.75 * lh:.2f}" '
                f'width="{chars * cw + 2:.2f}" height="{lh:.2f}" fill="{theme["background"]}"/>'
            )
            last = at + secs

    # ---- cursor ----------------------------------------------------------
    if anim.cursor:
        y = info_y + (n + 1 + 0.75) * lh
        prompt = f"{header} {anim.prompt} " if header else f"{anim.prompt} "
        body.append(
            f'<g{show(last)}><text class="{p}info {p}dots" x="{info_x:.2f}" y="{y:.2f}" '
            f'textLength="{len(prompt) * cw:.2f}" lengthAdjust="spacing" xml:space="preserve">'
            f'{escape(prompt)}</text>'
            f'<rect class="{p}blink" x="{info_x + len(prompt) * cw:.2f}" y="{y - 0.8 * font:.2f}" '
            f'width="{cw:.2f}" height="{font:.2f}" fill="{theme["cursor"]}"/></g>'
        )

    return Parts(total_w, total_h, css, "\n".join(body), tl)


def _frame(body: list[str], theme: dict, layout: Layout, w: float, h: float, header: str) -> None:
    if layout.window == "none":
        return
    body.append(
        f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="12" '
        f'fill="{theme["background"]}" stroke="{theme["border"]}"/>'
    )
    if layout.window == "macos":
        body.append(
            f'<path d="M0.5,{TITLEBAR} V12.5 A12,12 0 0 1 12.5,0.5 H{w - 12.5:.1f} '
            f'A12,12 0 0 1 {w - 0.5:.1f},12.5 V{TITLEBAR} Z" fill="{theme["titlebar"]}" stroke="{theme["border"]}"/>'
        )
        for k, color in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            body.append(f'<circle cx="{20 + k * 20}" cy="{TITLEBAR / 2}" r="6" fill="{color}"/>')
        title = layout.title or (f"{header}: ~" if header else "portfetch")
        body.append(
            f'<text x="{w / 2:.1f}" y="{TITLEBAR / 2 + 4.5:.1f}" text-anchor="middle" '
            f'style="font-size:12.5px" fill="{theme["dots"]}">{escape(title)}</text>'
        )


def assemble(w: float, h: float, css: list[str], body: str) -> str:
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.1f} {h:.1f}" font-family="{FONT_STACK}">'
    )
    css = [*css, "text{white-space:pre}",
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"]
    return "\n".join([head, "<style>", *css, "</style>", body, "</svg>"]) + "\n"


# ---------------------------------------------------------------------------
# Showcase: several cards that take turns in one looping SVG
# ---------------------------------------------------------------------------

@dataclass
class Scene:
    art: list[str]
    rows: list[list[Span]]
    theme: dict
    layout: Layout
    anim: Animation
    header: str
    caption: str = ""


def _opacity_keyframes(name: str, points: list[tuple[float, float]], period: float) -> str:
    """Keyframes through (time, opacity) points, easing in and out between them."""
    points = sorted(points)
    if points[0][0] > 0:
        points.insert(0, (0.0, points[0][1]))
    if points[-1][0] < period:
        points.append((period, points[-1][1]))
    frames = "".join(
        f"{min(100.0, t / period * 100):.3f}%{{opacity:{v:g};animation-timing-function:ease-in-out}}"
        for t, v in points
    )
    return f"@keyframes {name}{{{frames}}}"


def showcase(scenes: list[Scene], hold: float = 2.5, fade: float = 0.9,
             caption_color: str = "#8b949e") -> str:
    """Play each scene's intro, hold it, cross-fade to the next, and loop forever.

    The incoming scene fades in on top of the outgoing one, which stays
    mostly opaque underneath, so the canvas never flashes empty. On the wrap
    from the last scene back to the first, the last one fades out instead,
    over the first scene, which has already been reset to its empty frame.
    """
    caption_h = 34 if any(s.caption for s in scenes) else 0
    built = [render_parts(sc.art, sc.rows, sc.theme, sc.layout, sc.anim, sc.header, prefix=f"s{k}-")
             for k, sc in enumerate(scenes)]

    # Scene k starts at starts[k] and begins handing over at ends[k].
    starts, ends, t = [], [], 0.0
    for parts in built:
        starts.append(t)
        t += parts.timeline.end + hold
        ends.append(t)
    period = ends[-1] + fade
    n = len(scenes)

    width = max(parts.width for parts in built)
    height = max(parts.height for parts in built) + caption_h

    css: list[str] = []
    body: list[str] = []
    for k, (scene, parts) in enumerate(zip(scenes, built)):
        reset = (ends[-1] - 0.01) if k == 0 and n > 1 else None
        scene_body, scene_css = parts.timeline.finish(parts.body, (starts[k], period), reset)
        css += parts.css + scene_css

        if n == 1:
            points = [(0.0, 1.0)]
        elif k == 0:
            points = [(0.0, 1.0), (ends[0] + 0.4 * fade, 1.0), (ends[0] + fade, 0.0),
                      (ends[-1] - 0.001, 0.0), (ends[-1], 1.0)]
        elif k == n - 1:
            points = [(0.0, 0.0), (starts[k], 0.0), (starts[k] + fade, 1.0), (ends[k], 1.0), (period, 0.0)]
        else:
            points = [(0.0, 0.0), (starts[k], 0.0), (starts[k] + fade, 1.0),
                      (ends[k] + 0.4 * fade, 1.0), (ends[k] + fade, 0.0)]
        css.append(_opacity_keyframes(f"s{k}-scene", points, period))

        resting = "" if k == 0 else "opacity:0;"
        x = (width - parts.width) / 2
        y = (height - caption_h - parts.height) / 2
        body.append(f'<g style="{resting}animation:s{k}-scene {period:.3f}s linear infinite">'
                    f'<g transform="translate({x:.1f},{y:.1f})">{scene_body}</g></g>')

    # Captions dip out and back in, so two never overlap.
    half = fade / 2
    for k, scene in enumerate(scenes):
        if not scene.caption:
            continue
        if n == 1:
            points = [(0.0, 1.0)]
        elif k == 0:
            points = [(0.0, 1.0), (ends[0], 1.0), (ends[0] + half, 0.0),
                      (period - half, 0.0), (period, 1.0)]
        else:
            out_at = ends[k]
            points = [(0.0, 0.0), (starts[k] + half, 0.0), (starts[k] + fade, 1.0),
                      (out_at, 1.0), (out_at + half, 0.0)]
        css.append(_opacity_keyframes(f"s{k}-caption", points, period))
        resting = "" if k == 0 else "opacity:0;"
        body.append(
            f'<text x="{width / 2:.1f}" y="{height - 10:.1f}" text-anchor="middle" xml:space="preserve" '
            f'style="{resting}font-size:13px;animation:s{k}-caption {period:.3f}s linear infinite" '
            f'fill="{caption_color}">{escape(scene.caption)}</text>'
        )

    return assemble(width, height, css, "\n".join(body))
