"""Command line interface: `portfetch init | render | preview | print | themes | animations`."""

from __future__ import annotations

import argparse
import html
import sys
import tempfile
import webbrowser
from pathlib import Path

from portfetch import __version__, core, panel, stats, svg, themes

WORKFLOW = """\
name: portfetch

on:
  workflow_dispatch:            # run by hand from the Actions tab
  schedule:
    - cron: "0 6 * * *"         # daily, keeps GitHub numbers and uptime fresh
  push:
    branches: [main]
    paths: ["{config}", "assets/**"]

permissions:
  contents: write

jobs:
  render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ethanbrownecon/portfetch@v2.3.0
        with:
          config: {config}
"""

SNIPPET = """\
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/portfetch-dark.svg">
  <img alt="{alt}" src="assets/portfetch-light.svg">
</picture>"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="portfetch",
        description="Your photo as an ASCII portrait in a neofetch-style profile card.",
    )
    parser.add_argument("--version", action="version", version=f"portfetch {__version__}")
    sub = parser.add_subparsers(dest="command")

    def with_config(p):
        p.add_argument("-c", "--config", default="portfetch.yml", help="config file (default: portfetch.yml)")
        p.add_argument("--offline", action="store_true", help="skip the GitHub API and use sample numbers")
        return p

    p = sub.add_parser("init", help="write a starter config, workflow and README snippet")
    p.add_argument("-c", "--config", default="portfetch.yml")
    p.add_argument("--github", metavar="USER", help="fill the config from this public GitHub profile")
    p.add_argument("--photo", metavar="PATH", help="portrait to use for the ASCII art")
    p.add_argument("--force", action="store_true", help="overwrite existing files")

    with_config(sub.add_parser("render", help="write the SVG cards (the default command)"))
    p = with_config(sub.add_parser("preview", help="open a local page with the cards in light and dark"))
    p.add_argument("--all", action="store_true", help="also show every animation style side by side")
    p.add_argument("--no-open", action="store_true", help="write the page without opening a browser")
    p = with_config(sub.add_parser("showcase", help="write one SVG that cycles through several styles"))
    p.add_argument("-o", "--output", help="file to write (default: showcase.output in the config)")
    with_config(sub.add_parser("print", help="print the card in this terminal"))
    sub.add_parser("themes", help="list color themes")
    sub.add_parser("animations", help="list animation styles and window styles")

    args = parser.parse_args(argv)
    command = args.command or "render"
    if command == "render" and not hasattr(args, "config"):
        args = parser.parse_args(["render", *(argv or sys.argv[1:])])

    try:
        {
            "init": cmd_init, "render": cmd_render, "showcase": cmd_showcase, "preview": cmd_preview, "print": cmd_print,
            "themes": cmd_themes, "animations": cmd_animations,
        }[command](args)
    except (FileNotFoundError, panel.ConfigError, ValueError) as exc:
        sys.exit(f"portfetch: {exc}")


# ---------------------------------------------------------------------------

def cmd_render(args) -> None:
    card = core.build(Path(args.config), offline=args.offline)
    for path in core.write(card):
        print(f"wrote {_rel(path)}")


def cmd_showcase(args) -> None:
    card = core.build(Path(args.config), offline=args.offline)
    target = args.output or (card.showcase or {}).get("output")
    path = Path(args.output) if args.output else (card.base / target if target else Path("portfetch-showcase.svg"))
    print(f"wrote {_rel(core.write_showcase(card, path))}")


def cmd_preview(args) -> None:
    card = core.build(Path(args.config), offline=args.offline)
    out = Path(tempfile.mkdtemp(prefix="portfetch-"))
    sections = []

    def add(title: str, anim: svg.Animation) -> None:
        cells = []
        for name, (_, palette) in card.outputs.items():
            file = out / f"{anim.style}-{name}.svg"
            file.write_text(svg.render(card.art, card.rows, palette, card.layout, anim, card.header), encoding="utf-8")
            page_bg = "#0d1117" if name == "dark" else "#ffffff"
            cells.append(f'<div class="cell" style="background:{page_bg}"><img src="{file.name}"></div>')
        sections.append(f"<h2>{html.escape(title)}</h2>" + "".join(cells))

    add(f"Your config: {card.animation.style}", card.animation)
    if args.all:
        for style, about in svg.ANIMATIONS.items():
            if style != card.animation.style:
                add(f"{style}: {about}", svg.Animation(style=style, duration=card.animation.duration,
                                                       cursor=card.animation.cursor or style != "none"))

    page = out / "index.html"
    page.write_text(
        "<!doctype html><meta charset=utf-8><title>portfetch preview</title>"
        "<style>body{font:15px system-ui;margin:24px;background:#f0f2f5}"
        ".cell{padding:24px;border-radius:8px;margin:8px 0}img{max-width:100%}"
        "button{position:fixed;top:16px;right:16px;font-size:15px;padding:8px 14px}</style>"
        "<button onclick=\"document.querySelectorAll('img').forEach(i=>i.src=i.src.split('?')[0]+'?'+Date.now())\">"
        "Replay</button>" + "".join(sections),
        encoding="utf-8",
    )
    print(f"preview: {page}")
    if not args.no_open:
        webbrowser.open(page.as_uri())


def cmd_print(args) -> None:
    card = core.build(Path(args.config), offline=args.offline)
    palette = next(iter(card.outputs.values()))[1]
    if "dark" in card.outputs:
        palette = card.outputs["dark"][1]

    def ansi(hex_color: str) -> str:
        h = hex_color.lstrip("#")
        return f"\033[38;2;{int(h[0:2], 16)};{int(h[2:4], 16)};{int(h[4:6], 16)}m"

    reset = "\033[0m"
    art_w = len(card.art[0]) if card.art else 0
    height = max(len(card.art), len(card.rows))
    art_off = (height - len(card.art)) // 2
    row_off = (height - len(card.rows)) // 2
    for i in range(height):
        a = card.art[i - art_off] if 0 <= i - art_off < len(card.art) else " " * art_w
        r = card.rows[i - row_off] if 0 <= i - row_off < len(card.rows) else []
        info = "".join(ansi(palette[role]) + text for role, text in r)
        print(f"{ansi(palette['art'])}{a}{reset}   {info}{reset}")


def cmd_themes(_args) -> None:
    for name, pal in themes.THEMES.items():
        swatch = "".join(
            f"\033[48;2;{int(pal[r][1:3], 16)};{int(pal[r][3:5], 16)};{int(pal[r][5:7], 16)}m  \033[0m"
            for r in ("background", "art", "key", "value", "section", "cursor")
        )
        print(f"{swatch}  {name}")


def cmd_animations(_args) -> None:
    print("Animations (animation: <style>):")
    for name, about in svg.ANIMATIONS.items():
        print(f"  {name:<11} {about}")
    print("\nWindows (window: <style>):")
    for name, about in svg.WINDOWS.items():
        print(f"  {name:<11} {about}")


def cmd_init(args) -> None:
    config = Path(args.config)
    workflow = Path(".github/workflows/portfetch.yml")
    for path in (config, workflow):
        if path.exists() and not args.force:
            sys.exit(f"portfetch: {path} already exists (use --force to overwrite)")

    profile: dict = {}
    if args.github:
        try:
            profile = stats.github_profile(args.github)
        except Exception as exc:  # network errors should not block a starter file
            print(f"warning: couldn't read the GitHub profile ({exc})", file=sys.stderr)

    user = args.github or "you"
    name = profile.get("name") or user
    photo = args.photo or "assets/photo.jpg"
    lines = [f"  - Name: {_yaml(name)}"]
    if profile.get("bio"):
        lines.append(f"  - Bio: {_yaml(profile['bio'][:40])}")
    lines.append(f"  - Role: {_yaml(profile.get('company') or 'Your role')}")
    lines.append("  - Uptime: \"{uptime}\"")
    lines += ["  -", "  - Interests: Something you love", "  - Interests: Another thing",
              "  -", "  - Languages: Python, SQL", "  - Tools: Git, LaTeX", "  - section: Contact"]
    if profile.get("blog"):
        lines.append(f"  - Website: {_yaml(profile['blog'])}")
    lines.append(f"  - GitHub: {user}")
    if profile.get("location"):
        lines.append(f"  - Location: {_yaml(profile['location'])}")
    lines += ["  - section: GitHub Stats", '  - Repos: "{repos}"', '  - Stars: "{stars}"',
              '  - Followers: "{followers}"', '  - Commits: "{commits}"']
    since = (profile.get("created_at") or "2020-01-01")[:10]

    config.write_text(f"""\
# portfetch config: https://github.com/ethanbrownecon/portfetch
# Render with `portfetch render`; preview with `portfetch preview --all`.

header: {user}@github
width: 58
github_user: {user}
uptime_since: {since}     # date for {{uptime}}; your GitHub join date by default

ascii:
  image: {photo}
  columns: 64
  charset: letters          # detailed | letters | simple | dots | binary | your own string
  contrast: 1.3
  remove_background: true  # drop a plain backdrop behind you

animation: boot             # none | fade | boot | typewriter | scan | decode
window: card                # card | macos | none

lines:
{chr(10).join(lines)}

output:
  light: assets/portfetch-light.svg
  dark: assets/portfetch-dark.svg

theme:
  light: github-light       # `portfetch themes` lists them all
  dark: github-dark
""", encoding="utf-8")
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(WORKFLOW.format(config=config.as_posix()), encoding="utf-8")

    print(f"wrote {config} and {workflow}")
    if not Path(photo).exists():
        print(f"next: add your portrait at {photo}")
    print("then: portfetch preview --all")
    print("\nAdd this to README.md:\n")
    print(SNIPPET.format(alt=html.escape(f"{name}: profile card")))


def _yaml(text: str) -> str:
    text = str(text).replace("\n", " ").strip()
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)
