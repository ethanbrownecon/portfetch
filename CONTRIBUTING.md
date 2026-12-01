# Contributing to portfetch

Thanks for helping. Bug reports, new themes, animation ideas and documentation fixes are all welcome.

## Set up

```sh
git clone https://github.com/ethanbrownecon/portfetch && cd portfetch
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest
```

Preview your changes in a browser:

```sh
.venv/bin/portfetch preview -c example/portfetch.yml --all --offline
```

## Adding a theme

1. Add an entry to `THEMES` in `src/portfetch/themes.py`. Every theme sets all ten color roles.
2. Run `.venv/bin/python scripts/gallery.py` to render its gallery card.
3. Add the card to the Themes table in `README.md` and the name to the preset list.

Check that `key`, `value` and `art` are readable on `background`. A contrast ratio of at least 4.5:1 is a good target.

## Adding an animation

Animations live in `render_parts` in `src/portfetch/svg.py`. Record each effect with `Timeline.attr(from_state, to_state, start, duration)` instead of writing CSS by hand. The timeline then works for one-time intros, `loop`, and the showcase without extra code.

Keep two rules:

* Every element must look finished in its resting style. Animations may only hide things while they run, so visitors with reduced motion still see the whole card.
* Don't use JavaScript or web fonts. GitHub strips them.

Add the style to `ANIMATIONS`, to the gallery, and to the table in `README.md`. The test suite renders every animation with every window style, so new styles are covered automatically.

## Pull requests

* Keep each pull request to one change.
* Run `pytest` before you push. CI runs it on Python 3.10, 3.12 and 3.13.
* If the output changes, include a screenshot or regenerate the example and gallery images.
