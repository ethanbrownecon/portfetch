import datetime as dt
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from portfetch import art, cli, core, panel, stats, svg, themes

SVG_NS = "{http://www.w3.org/2000/svg}"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    img = Image.new("RGB", (200, 240), (225, 225, 225))
    d = ImageDraw.Draw(img)
    d.ellipse((60, 30, 140, 130), fill=(150, 120, 100))
    d.rectangle((30, 140, 170, 240), fill=(30, 30, 40))
    img.save(tmp_path / "me.png")
    (tmp_path / "portfetch.yml").write_text(
        """
header: me@github
width: 40
uptime_since: 2020-01-01
ascii: {image: me.png, columns: 30, remove_background: true}
animation: {style: boot, cursor: true}
window: macos
lines:
  - Role: Tester
  -
  - section: Contact
  - Email: me@example.com
  - Uptime: "{uptime}"
  - just a plain line
output: {light: out/l.svg, dark: out/d.svg}
theme: {dark: dracula, light: {preset: nord, key: "#ff0000"}}
""",
        encoding="utf-8",
    )
    return tmp_path


def test_rows_have_exact_width():
    rows = panel.build_rows(
        {"width": 50, "lines": [{"Role": "x"}, None, {"section": "S"}, "text"]}, {}
    )
    assert all(len(panel.row_text(r)) == 50 for r in rows)


def test_bad_line_raises():
    with pytest.raises(panel.ConfigError):
        panel.build_rows({"lines": [{"a": 1, "b": 2}]}, {})


def test_uptime():
    assert stats.uptime("2020-01-15", dt.date(2021, 3, 10)) == "1 year, 1 month, 23 days"
    assert stats.uptime("2024-05-01", dt.date(2024, 5, 1)) == "0 days"


def test_fill_keeps_unknown():
    assert stats.fill("{a} {b}", {"a": "1"}) == "1 {b}"


def test_background_removed(project: Path):
    lines = art.load_art({"image": "me.png", "columns": 30, "remove_background": True}, project)
    assert lines and all(len(l) == 30 for l in lines)
    assert lines[0][0] == " " and lines[0][-1] == " "


def test_theme_resolution():
    pal = themes.resolve({"preset": "nord", "key": "#123456"}, "light")
    assert pal["key"] == "#123456" and pal["background"] == themes.THEMES["nord"]["background"]
    with pytest.raises(ValueError):
        themes.resolve("nope", "dark")


@pytest.mark.parametrize("style", list(svg.ANIMATIONS))
@pytest.mark.parametrize("window", list(svg.WINDOWS))
def test_every_style_renders_valid_svg(project: Path, style: str, window: str):
    card = core.build(project / "portfetch.yml", offline=True)
    card.layout.window = window
    out = svg.render(card.art, card.rows, themes.THEMES["github-dark"], card.layout,
                     svg.Animation(style=style, cursor=True), card.header)
    root = ET.fromstring(out)
    assert root.tag == f"{SVG_NS}svg"
    assert "prefers-reduced-motion" in out


def test_render_command_writes_outputs(project: Path, monkeypatch):
    monkeypatch.chdir(project)
    cli.main(["render", "--offline"])
    light = (project / "out/l.svg").read_text()
    dark = (project / "out/d.svg").read_text()
    assert "#ff0000" in light and themes.THEMES["dracula"]["background"] in dark


def test_init_writes_starter_files(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cli.main(["init"])
    assert (tmp_path / "portfetch.yml").exists()
    assert (tmp_path / ".github/workflows/portfetch.yml").exists()
    with pytest.raises(SystemExit):
        cli.main(["init"])


def test_loop_mode_uses_infinite_keyframes(project: Path):
    card = core.build(project / "portfetch.yml", offline=True)
    out = svg.render(card.art, card.rows, themes.THEMES["nord"], card.layout,
                     svg.Animation(style="typewriter", loop=3), card.header)
    ET.fromstring(out)
    assert "infinite" in out and "@@pf-" not in out


def test_showcase_cycles_every_scene(project: Path, monkeypatch):
    monkeypatch.chdir(project)
    cli.main(["showcase", "--offline", "-o", "show.svg"])
    out = (project / "show.svg").read_text()
    ET.fromstring(out)
    for k in range(len(core.DEFAULT_SCENES)):
        assert f"s{k}-scene" in out
    assert "theme: dracula" in out
