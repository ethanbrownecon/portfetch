"""Color themes. Each theme sets every color role the card uses."""

from __future__ import annotations

ROLES = ("background", "border", "titlebar", "art", "header", "key", "value", "dots", "section", "cursor")

THEMES: dict[str, dict[str, str]] = {
    "github-light": {
        "background": "#f6f8fa", "border": "#d0d7de", "titlebar": "#eaeef2", "art": "#57606a",
        "header": "#24292f", "key": "#953800", "value": "#0a3069", "dots": "#8c959f",
        "section": "#24292f", "cursor": "#0969da",
    },
    "github-dark": {
        "background": "#161b22", "border": "#30363d", "titlebar": "#21262d", "art": "#c9d1d9",
        "header": "#e6edf3", "key": "#ffa657", "value": "#a5d6ff", "dots": "#6e7681",
        "section": "#e6edf3", "cursor": "#58a6ff",
    },
    "dracula": {
        "background": "#282a36", "border": "#44475a", "titlebar": "#21222c", "art": "#f8f8f2",
        "header": "#50fa7b", "key": "#ff79c6", "value": "#8be9fd", "dots": "#6272a4",
        "section": "#bd93f9", "cursor": "#f8f8f2",
    },
    "nord": {
        "background": "#2e3440", "border": "#3b4252", "titlebar": "#3b4252", "art": "#d8dee9",
        "header": "#88c0d0", "key": "#81a1c1", "value": "#a3be8c", "dots": "#4c566a",
        "section": "#ebcb8b", "cursor": "#88c0d0",
    },
    "tokyo-night": {
        "background": "#1a1b26", "border": "#292e42", "titlebar": "#16161e", "art": "#a9b1d6",
        "header": "#7aa2f7", "key": "#bb9af7", "value": "#9ece6a", "dots": "#565f89",
        "section": "#e0af68", "cursor": "#c0caf5",
    },
    "catppuccin-mocha": {
        "background": "#1e1e2e", "border": "#313244", "titlebar": "#181825", "art": "#cdd6f4",
        "header": "#89b4fa", "key": "#f5c2e7", "value": "#a6e3a1", "dots": "#6c7086",
        "section": "#fab387", "cursor": "#f5e0dc",
    },
    "catppuccin-latte": {
        "background": "#eff1f5", "border": "#ccd0da", "titlebar": "#e6e9ef", "art": "#5c5f77",
        "header": "#1e66f5", "key": "#8839ef", "value": "#40a02b", "dots": "#9ca0b0",
        "section": "#fe640b", "cursor": "#dc8a78",
    },
    "gruvbox-dark": {
        "background": "#282828", "border": "#3c3836", "titlebar": "#1d2021", "art": "#ebdbb2",
        "header": "#b8bb26", "key": "#fe8019", "value": "#83a598", "dots": "#665c54",
        "section": "#fabd2f", "cursor": "#ebdbb2",
    },
    "gruvbox-light": {
        "background": "#fbf1c7", "border": "#d5c4a1", "titlebar": "#ebdbb2", "art": "#504945",
        "header": "#79740e", "key": "#af3a03", "value": "#076678", "dots": "#a89984",
        "section": "#b57614", "cursor": "#3c3836",
    },
    "solarized-dark": {
        "background": "#002b36", "border": "#073642", "titlebar": "#073642", "art": "#93a1a1",
        "header": "#268bd2", "key": "#cb4b16", "value": "#2aa198", "dots": "#586e75",
        "section": "#b58900", "cursor": "#93a1a1",
    },
    "solarized-light": {
        "background": "#fdf6e3", "border": "#eee8d5", "titlebar": "#eee8d5", "art": "#586e75",
        "header": "#268bd2", "key": "#cb4b16", "value": "#2aa198", "dots": "#93a1a1",
        "section": "#b58900", "cursor": "#586e75",
    },
    "green-screen": {
        "background": "#0a0f0a", "border": "#1f3a1f", "titlebar": "#102010", "art": "#33ff66",
        "header": "#66ff99", "key": "#33ff66", "value": "#b3ffc6", "dots": "#1f7a3a",
        "section": "#66ff99", "cursor": "#33ff66",
    },
}

# Output names map to these presets unless the config says otherwise.
DEFAULT_FOR_OUTPUT = {"light": "github-light", "dark": "github-dark"}


def resolve(spec, output_name: str) -> dict[str, str]:
    """Build a full palette from a preset name or {preset: name, role: color, ...}."""
    preset = DEFAULT_FOR_OUTPUT.get(output_name, "github-dark")
    overrides: dict = {}
    if isinstance(spec, str):
        preset = spec
    elif isinstance(spec, dict):
        preset = spec.get("preset", preset)
        overrides = {k: v for k, v in spec.items() if k != "preset"}
    if preset not in THEMES:
        raise ValueError(f"unknown theme '{preset}'. Run `portfetch themes` to list them.")
    unknown = set(overrides) - set(ROLES)
    if unknown:
        raise ValueError(f"unknown theme colors: {', '.join(sorted(unknown))}. Valid: {', '.join(ROLES)}")
    return {**THEMES[preset], **overrides}
