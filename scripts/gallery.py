"""Render the README gallery: one small card per animation, theme, window and charset.

Run from the repository root:  python scripts/gallery.py
"""

from __future__ import annotations

from pathlib import Path

from portfetch import art, panel, svg, themes

ROOT = Path(__file__).resolve().parent.parent
PHOTO = ROOT / "example" / "photo.png"
OUT = ROOT / "docs" / "gallery"

BASE_ART = {"columns": 34, "charset": "letters", "contrast": 1.5, "remove_background": True}


def card(path: Path, *, theme="github-dark", animation="none", window="card",
         charset="letters", loop=True, extra: list | None = None) -> None:
    lines = [
        {"Theme": theme}, {"Animation": animation}, {"Window": window}, {"Charset": charset},
        None, {"Stars": "{stars}"},
    ] + (extra or [])
    rows = panel.build_rows({"header": "you@github", "width": 30, "lines": lines}, {"stars": "1,337"})
    ascii_art = art.image_to_ascii(PHOTO, {**BASE_ART, "charset": charset})
    layout = svg.Layout(width=30, font_size=13, line_height=18, padding=20, gap=20, window=window)
    anim = svg.Animation(style=animation, duration=2.0, cursor=animation != "none",
                         loop=2.5 if loop and animation != "none" else None)
    palette = themes.resolve(theme, "dark")
    path.write_text(svg.render(ascii_art, rows, palette, layout, anim, "you@github"), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for style in svg.ANIMATIONS:
        if style != "none":
            card(OUT / f"animation-{style}.svg", animation=style)
    for name in themes.THEMES:
        card(OUT / f"theme-{name}.svg", theme=name)
    for window in svg.WINDOWS:
        # A frameless card sits on the page, so use mid-tone colors that read on light and dark.
        card(OUT / f"window-{window}.svg", window=window,
             theme="solarized-light" if window == "none" else "tokyo-night")
    for charset in art.CHARSETS:
        card(OUT / f"charset-{charset}.svg", charset=charset, theme="nord")
    print(f"wrote {len(list(OUT.glob('*.svg')))} cards to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
