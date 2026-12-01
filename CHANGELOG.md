# Changelog

## 2.3.0

* Gallery of every animation, theme, window style and character set in the README, built by `scripts/gallery.py`.
* Contributor guide, issue templates and a release workflow for PyPI.
* Published on PyPI: `pipx install portfetch`.

## 2.2.0

* Smoother showcase transitions: the next scene fades in over the current one with easing, captions never overlap, and the loop wraps without a flash. Set the length with `showcase.fade`.

## 2.1.0

* `portfetch showcase` writes one SVG that cycles through several animation, theme and window combinations.
* `animation.loop` replays a card's intro after a pause.
* Fixed the cursor appearing before the intro finished.

## 2.0.0

* Renamed from readme-neofetch to portfetch, and rebuilt as an installable package with a command line tool: `init`, `render`, `preview`, `print`, `themes`, `animations`.
* Animations: `fade`, `boot`, `typewriter`, `scan` and `decode`, with an optional blinking cursor.
* Window styles: `card`, `macos` and `none`.
* Twelve theme presets with per-color overrides.

## 1.0.0

* First release: ASCII portraits from photos, aligned info panels, light and dark SVGs, GitHub stats, and a GitHub Action.
