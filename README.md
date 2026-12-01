# portfetch

Your photo as an ASCII portrait, in a neofetch-style card for your GitHub profile.

<p align="center"><img src="example/portfetch-showcase.svg" alt="One portfetch card cycling through six looks: boot animation on GitHub dark, typewriter on Dracula in a macOS window, decode on Tokyo Night, scan on a green screen, fade on Catppuccin Latte, and boot on Gruvbox" width="100%"></p>

<p align="center"><sub>One config, six looks. This image is itself made by <code>portfetch showcase</code>, and it loops.</sub></p>

Give portfetch a headshot and a short YAML file. It turns the photo into ASCII art, sets your details beside it in aligned `Key: ...... value` lines, and writes a light and a dark SVG that follow each visitor's GitHub theme. The card can animate when someone opens your profile: the portrait can draw itself in row by row, decode from noise, or be revealed by a scanline. A GitHub Action rebuilds it every day, so live numbers like stars, commits and uptime stay current.

Live example: [github.com/ethanbrownecon](https://github.com/ethanbrownecon).

## Quick start

Run these in your profile repository (the public repo named after your username):

```sh
pipx install git+https://github.com/ethanbrownecon/portfetch   # or: pip install git+https://...
portfetch init --github YOUR_USERNAME --photo assets/photo.jpg  # starter config + workflow
portfetch preview --all            # opens every animation style in your browser
portfetch render                   # writes assets/portfetch-light.svg and -dark.svg
```

`init` fills the config from your public profile and writes `.github/workflows/portfetch.yml`. It also prints this snippet for your `README.md`:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/portfetch-dark.svg">
  <img alt="Your name: profile card" src="assets/portfetch-light.svg">
</picture>
```

Commit everything and push. From then on the workflow re-renders the card every day and whenever you change the config or the photo.

Python 3.10 or newer is required. The only dependencies are Pillow and PyYAML.

### Getting a good portrait

* A plain backdrop works best. `remove_background: true` flood-fills a gray or off-white wall from the edges and stops at your outline, so a light shirt survives. For a busy background, cut yourself out first with a tool like [remove.bg](https://www.remove.bg).
* Crop to head and shoulders and commit a resized copy (about 1000px tall). Everything in a public repo is public, and a 6MB original makes every clone slower.
* Run `portfetch preview` while you adjust `columns`, `charset`, `contrast` and `brightness`. The Replay button restarts the animation.

## Commands

| Command | What it does |
| --- | --- |
| `portfetch init` | Write a starter `portfetch.yml` and workflow. `--github USER` fills in your profile, `--photo PATH` sets the portrait. |
| `portfetch render` | Write the SVGs. `--offline` skips the GitHub API and uses sample numbers. |
| `portfetch preview` | Open a local page with the light and dark cards. `--all` adds every animation style. |
| `portfetch showcase` | Write one SVG that cycles through several animations, themes and windows. `-o PATH` sets the file. |
| `portfetch print` | Print the card in your terminal, in color. |
| `portfetch themes` | List the color themes with swatches. |
| `portfetch animations` | List the animation and window styles. |

All commands take `-c PATH` for a config file other than `portfetch.yml`.

## GitHub Action

`portfetch init` writes this for you:

```yaml
name: portfetch
on:
  workflow_dispatch:
  schedule:
    - cron: "0 6 * * *"
  push:
    branches: [main]
    paths: ["portfetch.yml", "assets/**"]
permissions:
  contents: write
jobs:
  render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ethanbrownecon/portfetch@v2
        # with:
        #   config: portfetch.yml
        #   commit-message: Update portfetch card
```

The action renders the cards and commits them only when they changed.

## Animations

Set `animation:` to a style name, or to a mapping for more control:

```yaml
animation:
  style: boot       # see the table
  duration: 2.5     # seconds for the whole intro
  delay: 0.2        # seconds before it starts
  cursor: true      # a blinking prompt under the info lines
  prompt: "~ $"     # text before the cursor, after your header
  loop: 4           # optional: hold the finished card 4 seconds, then replay forever
```

| Style | What visitors see |
| --- | --- |
| `none` | A still card. |
| `fade` | The portrait fades in, then the info lines rise in one after another. |
| `boot` | The portrait draws row by row, then the info prints line by line, like a boot log. |
| `typewriter` | The portrait fades in while every info line types itself out. |
| `scan` | A scanline sweeps down and reveals the portrait, then the info fades in. |
| `decode` | The portrait flickers through random characters before it resolves. |

By default animations play once, when the page loads; `loop` makes them replay. Visitors who turn on reduced motion in their system settings see the finished card with no animation.

## Showcase

`portfetch showcase` puts several versions of your card in one SVG. Each one plays its intro, holds, and crossfades into the next, forever. The next card fades in on top of the current one, so the image never flashes empty. It's how the image at the top of this page was made, and it works as a profile card too if you can't pick one look.

```yaml
showcase:
  output: assets/portfetch-showcase.svg   # `portfetch render` and the Action keep it updated
  hold: 2.5                               # seconds each finished card stays up
  fade: 0.9                               # seconds for each crossfade
  scenes:                                 # optional; without it you get the six above
    - {animation: boot, theme: github-dark, window: card}
    - {animation: typewriter, theme: dracula, window: macos}
    - {animation: decode, theme: {preset: nord, key: "#ff7b72"}, caption: "my favorite"}
```

Each scene takes `animation` (a name or a mapping), `theme` (a preset or a mapping), `window` and `caption`. The default caption names the combination; set `caption: ""` to hide it. Visitors with reduced motion see only the first scene, standing still.

| Scene | Animation | Theme | Window |
| --- | --- | --- | --- |
| 1 | `boot` | `github-dark` | `card` |
| 2 | `typewriter` | `dracula` | `macos` |
| 3 | `decode` | `tokyo-night` | `card` |
| 4 | `scan` | `green-screen` | `macos` |
| 5 | `fade` | `catppuccin-latte` | `card` |
| 6 | `boot` | `gruvbox-dark` | `macos` |

## Windows

| `window:` | Look |
| --- | --- |
| `card` | A rounded card with a thin border (the default). |
| `macos` | A terminal window with traffic lights and a title bar. Set `title:` to change the title. |
| `none` | No frame or background, so the card sits directly on the page. |

## Themes

Each output (`light`, `dark`, or any name you add) takes a preset, optionally with colors overridden:

```yaml
theme:
  light: catppuccin-latte
  dark:
    preset: tokyo-night
    key: "#ff9e64"
```

Presets: `github-light`, `github-dark` (the defaults), `dracula`, `nord`, `tokyo-night`, `catppuccin-mocha`, `catppuccin-latte`, `gruvbox-dark`, `gruvbox-light`, `solarized-dark`, `solarized-light` and `green-screen`.

Colors you can override: `background`, `border`, `titlebar`, `art`, `header`, `key`, `value`, `dots`, `section`, `cursor`.

To ship one theme only, list one output: `output: {dark: assets/card.svg}`.

## Config reference

```yaml
header: you@github          # first line of the panel; also the window title and prompt
width: 58                   # panel width in characters; every line is padded to this
font_size: 14               # panel font size in px (line_height, padding, gap also work)
github_user: you            # enables the GitHub placeholders
uptime_since: 2020-04-01    # enables {uptime}, e.g. "6 years, 7 months, 29 days"

ascii:
  image: assets/photo.jpg   # or `text: art.txt` for ASCII art you made yourself
  columns: 64               # art width in characters; more columns, more detail
  charset: letters          # detailed | letters | simple | dots | binary | your own string
  contrast: 1.3             # 1.0 = unchanged
  brightness: 1.0
  crop: [0.1, 0, 0.9, 1]    # optional [left, top, right, bottom] as fractions
  remove_background: true   # flood-fill a plain backdrop from the edges
  background_tolerance: 18  # how much the backdrop may vary between neighboring cells
  background_threshold: 245 # pixels brighter than this become blank (0-255)
  equalize: false           # spread the subject's tones across the whole charset
  invert: false             # dense characters for bright pixels instead of dark ones
  font_size: 8              # optional; by default the art matches the panel height

animation: boot             # or a mapping, see Animations
window: card                # card | macos | none

lines:
  - Role: Data scientist    # "Key: value" becomes ". Key: ........ value"
  - Research: Causal inference
  - Research: Labor economics   # keys can repeat
  - Methods.Learning: Reinforcement learning   # and contain dots
  -                         # a bare dash is a blank "." spacer
  - section: Contact        # a "─ Contact ─────" divider
  - Stars: "{stars}"        # placeholders are filled at render time
  - Plain text works too

output:
  light: assets/portfetch-light.svg
  dark: assets/portfetch-dark.svg

showcase:                   # optional, see Showcase
  output: assets/portfetch-showcase.svg
```

### Placeholders

| Placeholder | Value |
| --- | --- |
| `{repos}`, `{stars}`, `{forks}` | Public repos you own (not forks), and their stars and forks |
| `{followers}`, `{following}`, `{gists}` | From your profile |
| `{joined}` | The year you joined GitHub |
| `{commits}` | Public commits you authored, from the commit search API |
| `{prs}` | Pull requests you opened |
| `{top_language}`, `{top_languages}` | Your most common repo language, or the top three |
| `{uptime}` | Time since `uptime_since` |
| `{updated}`, `{year}` | The render date and year |

Numbers get thousands separators. Locally, portfetch uses `GITHUB_TOKEN`, `GH_TOKEN` or `gh auth token` if available; without a token it still works, with lower API rate limits.

Links can't be clickable inside an SVG shown as an image, so put them in Markdown under the card:

```markdown
[Website](https://example.com) · [LinkedIn](https://linkedin.com/in/you) · [Email](mailto:you@example.com)
```

## How it works

GitHub shows README images through `<img>`, which allows CSS animation but no scripts and no web fonts. portfetch is built around those limits:

* **Alignment in any font.** Visitors see the card in their own monospace font, and those differ in width. Every line has the same character count and a fixed `textLength`, so the browser adjusts letter spacing to fit and the columns line up in Menlo, Consolas or DejaVu Sans Mono alike.
* **Proportions.** A monospace glyph is about 0.6 times as wide as it is tall, so the photo is squashed vertically before it's sampled. The portrait keeps its shape.
* **Animation that fails safe.** Every element is visible in its resting state. The animations only hide things while they run, so if animation is turned off, the card is still complete.
* **One clock per file.** Each animated element is an event with a start time and a length. For a one-time intro those become CSS delays. For loops and the showcase, every event becomes keyframes placed inside one shared period, so many cards can take turns in a single image without JavaScript.

## Development

```sh
git clone https://github.com/ethanbrownecon/portfetch && cd portfetch
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest
.venv/bin/portfetch preview -c example/portfetch.yml --all --offline
```

## Credits

The card follows the layout of [neofetch](https://github.com/dylanaraps/neofetch) and its successors. [readmefetch](https://github.com/aurelioochoa/readmefetch) by aurelioochoa showed what an animated, terminal-style profile README can do; portfetch takes a different route, turning your own photo into the art. Thanks also to the profile READMEs that put ASCII portraits next to neofetch panels.

## License

MIT
