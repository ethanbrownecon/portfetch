# readme-neofetch

Turn a photo and a short YAML file into a neofetch-style card for your GitHub profile: an ASCII portrait on the left, aligned `key ...... value` lines on the right, and separate light and dark versions that follow the viewer's theme.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="example/dark_mode.svg">
  <img alt="Example profile card" src="example/light_mode.svg">
</picture>

The card is a plain SVG, so it works anywhere GitHub renders Markdown. An optional GitHub Action rebuilds it on a schedule so live values (repos, stars, followers, commits, uptime) stay current.

## Quick start

You need a [profile repository](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/customizing-your-profile/managing-your-profile-readme): a public repo named after your username.

1. Add a portrait to the repo, for example `assets/photo.jpg`. Any plain backdrop works with `remove_background: true`; for busy backgrounds, cut yourself out first with a tool like [remove.bg](https://www.remove.bg). A cropped, resized copy (about 1000px tall) keeps the repo small.
2. Copy [`example/neofetch.yml`](example/neofetch.yml) to the root of the repo and edit it. Point `ascii.image` at your photo and set the outputs to `assets/light_mode.svg` and `assets/dark_mode.svg`.
3. Copy [`workflow-template.yml`](workflow-template.yml) to `.github/workflows/neofetch.yml`.
4. Add the card to your `README.md`:

   ```html
   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="assets/dark_mode.svg">
     <img alt="Profile card" src="assets/light_mode.svg">
   </picture>
   ```

5. Push, then open the **Actions** tab and run **Update profile card** once. After that it runs daily and whenever you change the config or the photo.

SVGs shown through `<img>` can't contain clickable links, so put links in Markdown under the card:

```markdown
[Website](https://example.com) · [LinkedIn](https://linkedin.com/in/you) · [Email](mailto:you@example.com)
```

## Run it locally

```bash
pip install -r requirements.txt
python generate.py --config neofetch.yml            # uses the GitHub API if github_user is set
python generate.py --config neofetch.yml --offline  # skips the API
```

Open the SVGs in a browser to preview. Tune `ascii.columns`, `contrast` and `background_threshold` until the portrait reads well.

## Config reference

```yaml
header: you@github          # first line of the panel
width: 60                   # panel width in characters; every line is padded to this
github_user: you            # optional; enables the GitHub placeholders below
uptime_since: 2001-04-01    # optional; enables {uptime} ("25 years, 7 months, 29 days")

ascii:
  image: assets/photo.jpg   # or `text: art.txt` to use ASCII art you made yourself
  columns: 64               # art width in characters
  charset: detailed         # detailed | letters | simple | binary | any string, light to dense
  contrast: 1.2             # 1.0 = unchanged
  brightness: 1.0
  crop: [0.1, 0, 0.9, 1]    # optional [left, top, right, bottom] as fractions
  background_threshold: 245 # pixels brighter than this become blank (0-255)
  remove_background: true   # flood-fill a plain backdrop (gray, off-white) from the edges
  background_tolerance: 18  # how far a backdrop can vary between neighboring cells
  equalize: false           # spread the subject's tones over the whole charset
  invert: false             # dense characters for bright pixels instead of dark ones
  font_size: 8              # optional; by default the art is scaled to match the panel height

lines:
  - Role: Data scientist    # "Key: value" becomes ". Key: ........ value"
  - Research: Causal inference
  -                         # a bare dash is a blank "." spacer
  - section: Contact        # a "- Contact ─────" divider
  - Stars: "{stars}"        # placeholders are filled at build time

output:
  light: assets/light_mode.svg
  dark: assets/dark_mode.svg

theme:                      # optional overrides, per output name
  dark:
    key: "#ff7b72"
```

Keys can repeat (`Research:` three times is fine) and can contain dots, like `Methods.Learning`.

### Placeholders

| Placeholder | Value |
| --- | --- |
| `{repos}` | Public repos you own, excluding forks |
| `{stars}` | Stars across those repos |
| `{forks}` | Forks of those repos |
| `{followers}`, `{following}` | From your profile |
| `{commits}` | Public commits authored by you, from the commit search API |
| `{top_languages}` | Your three most common repo languages |
| `{uptime}` | Time since `uptime_since` |
| `{updated}` | Build date |

### Theme colors

Each theme takes `background`, `border`, `art`, `header`, `key`, `value`, `dots` and `section`. The defaults follow GitHub's own light and dark palettes.

## How it stays aligned

GitHub serves SVGs as images, so the card can't load web fonts. It falls back to the viewer's monospace font, and those differ in width. Every line in the card has the same character count and a fixed `textLength`, so the browser stretches or squeezes letter spacing to fit. The columns line up whether the viewer has Menlo, Consolas or DejaVu Sans Mono.

## License

MIT
