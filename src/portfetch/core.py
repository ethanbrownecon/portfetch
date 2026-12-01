"""Load a config and produce cards."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from portfetch import art as art_mod
from portfetch import panel, stats, svg, themes


@dataclass
class Card:
    art: list[str]
    rows: list[list[panel.Span]]
    header: str
    layout: svg.Layout
    animation: svg.Animation
    outputs: dict[str, tuple[Path, dict]]  # name -> (path, palette)
    showcase: dict | None = None
    base: Path | None = None


def load_config(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise panel.ConfigError(f"{path} should be a YAML mapping")
    return data


def build(config_path: Path, offline: bool = False) -> Card:
    config_path = config_path.resolve()
    cfg = load_config(config_path)
    base = config_path.parent

    values: dict[str, str] = {}
    if cfg.get("github_user"):
        values.update(stats.offline_stats() if offline else stats.github_stats(cfg["github_user"]))
    if cfg.get("uptime_since"):
        values["uptime"] = stats.uptime(cfg["uptime_since"])
    today = dt.date.today()
    values["updated"] = today.isoformat()
    values["year"] = str(today.year)

    ascii_cfg = cfg.get("ascii") or {}
    art = art_mod.load_art(ascii_cfg, base)
    rows = panel.build_rows(cfg, values)
    header = stats.fill(str(cfg.get("header", "user@github")), values)

    window = cfg.get("window", "card")
    if window not in svg.WINDOWS:
        raise panel.ConfigError(f"unknown window '{window}'. Choose from: {', '.join(svg.WINDOWS)}")
    layout = svg.Layout(
        width=int(cfg.get("width", 60)),
        font_size=float(cfg.get("font_size", 14)),
        line_height=float(cfg.get("line_height", 20)),
        padding=float(cfg.get("padding", 28)),
        gap=float(cfg.get("gap", 28)),
        art_font_size=ascii_cfg.get("font_size"),
        window=window,
        title=stats.fill(str(cfg.get("title", "")), values),
    )
    animation = svg.Animation.from_config(cfg.get("animation"))

    theme_cfg = cfg.get("theme") or {}
    outputs_cfg = cfg.get("output") or {"light": "portfetch-light.svg", "dark": "portfetch-dark.svg"}
    outputs = {
        name: (base / rel, themes.resolve(theme_cfg.get(name), name))
        for name, rel in outputs_cfg.items()
    }
    return Card(art, rows, header, layout, animation, outputs, cfg.get("showcase"), base)


def write(card: Card, animation: svg.Animation | None = None) -> list[Path]:
    written = []
    for path, palette in card.outputs.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            svg.render(card.art, card.rows, palette, card.layout, animation or card.animation, card.header),
            encoding="utf-8",
        )
        written.append(path)
    if card.showcase and card.showcase.get("output"):
        written.append(write_showcase(card, card.base / card.showcase["output"]))
    return written


DEFAULT_SCENES = [
    {"animation": "boot", "theme": "github-dark", "window": "card"},
    {"animation": "typewriter", "theme": "dracula", "window": "macos"},
    {"animation": "decode", "theme": "tokyo-night", "window": "card"},
    {"animation": "scan", "theme": "green-screen", "window": "macos"},
    {"animation": "fade", "theme": "catppuccin-latte", "window": "card"},
    {"animation": "boot", "theme": "gruvbox-dark", "window": "macos"},
]


def showcase_scenes(card: Card, specs: list[dict] | None = None) -> list[svg.Scene]:
    """One scene per spec: the same card with another animation, theme or window."""
    scenes = []
    for spec in specs or DEFAULT_SCENES:
        anim_spec = spec.get("animation", card.animation.style)
        anim = svg.Animation.from_config(anim_spec)
        if not isinstance(anim_spec, dict) or "cursor" not in anim_spec:
            anim.cursor = True
        window = spec.get("window", card.layout.window)
        if window not in svg.WINDOWS:
            raise panel.ConfigError(f"unknown window '{window}' in showcase")
        layout = replace(card.layout, window=window)
        theme_spec = spec.get("theme", "github-dark")
        palette = themes.resolve(theme_spec, "dark")
        theme_name = theme_spec if isinstance(theme_spec, str) else theme_spec.get("preset", "custom")
        caption = spec.get("caption", f"animation: {anim.style}  ·  theme: {theme_name}  ·  window: {window}")
        scenes.append(svg.Scene(card.art, card.rows, palette, layout, anim, card.header, caption))
    return scenes


def write_showcase(card: Card, path: Path, specs: list[dict] | None = None) -> Path:
    opts = card.showcase or {}
    scenes = showcase_scenes(card, specs or opts.get("scenes"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg.showcase(scenes, hold=float(opts.get("hold", 2.5)), fade=float(opts.get("fade", 0.9))), encoding="utf-8")
    return path
