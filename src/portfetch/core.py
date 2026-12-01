"""Load a config and produce cards."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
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
    return Card(art, rows, header, layout, animation, outputs)


def write(card: Card, animation: svg.Animation | None = None) -> list[Path]:
    written = []
    for path, palette in card.outputs.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            svg.render(card.art, card.rows, palette, card.layout, animation or card.animation, card.header),
            encoding="utf-8",
        )
        written.append(path)
    return written
