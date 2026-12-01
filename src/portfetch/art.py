"""Turn a photo (or a text file) into ASCII art."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

# Characters ordered from light to dense.
CHARSETS = {
    "detailed": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "letters": " .,:;i1tfLCG08@",
    "simple": " .:-=+*#%@",
    "dots": " .:;+=xX$&",
    "binary": " #",
}

# A monospace glyph is about 0.6 times as wide as the font size. With line
# height equal to font size, one row of text is 1 / 0.6 times taller than a
# column is wide, so rows are squashed by this factor to keep proportions.
CHAR_ASPECT = 0.6


class ArtError(ValueError):
    pass


def load_art(cfg: dict | None, base: Path) -> list[str]:
    """Return the art as equal-length lines, or [] when no art is configured."""
    if not cfg:
        return []
    if cfg.get("text"):
        raw = (base / cfg["text"]).read_text(encoding="utf-8").splitlines()
        lines = trim_blank([line.rstrip() for line in raw])
        width = max((len(line) for line in lines), default=0)
        return [line.ljust(width) for line in lines]
    if cfg.get("image"):
        return image_to_ascii(base / cfg["image"], cfg)
    return []


def image_to_ascii(path: Path, cfg: dict) -> list[str]:
    cols = int(cfg.get("columns", 64))
    charset = cfg.get("charset", "letters")
    ramp = CHARSETS.get(charset, charset)
    if len(ramp) < 2:
        raise ArtError("ascii.charset needs at least two characters")

    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("RGBA")
    # Transparent areas (e.g. from a background remover) become white.
    canvas = Image.new("RGBA", img.size, (255, 255, 255, 255))
    canvas.alpha_composite(img)
    img = canvas.convert("L")

    crop = cfg.get("crop")  # [left, top, right, bottom] as fractions 0..1
    if crop:
        w, h = img.size
        left, top, right, bottom = crop
        img = img.crop((int(left * w), int(top * h), int(right * w), int(bottom * h)))

    if cfg.get("brightness", 1.0) != 1.0:
        img = ImageEnhance.Brightness(img).enhance(float(cfg["brightness"]))
    if cfg.get("contrast", 1.0) != 1.0:
        img = ImageEnhance.Contrast(img).enhance(float(cfg["contrast"]))

    w, h = img.size
    rows = max(1, round(cols * (h / w) * CHAR_ASPECT))
    img = img.resize((cols, rows), Image.LANCZOS)

    background: set[tuple[int, int]] = set()
    if cfg.get("remove_background"):
        background = flood_background(img, int(cfg.get("background_tolerance", 18)))

    if cfg.get("equalize"):
        img = equalize(img, background)

    invert = bool(cfg.get("invert", False))
    cutoff = int(cfg.get("background_threshold", 245))
    top_index = len(ramp) - 1
    out = []
    for y in range(rows):
        line = []
        for x in range(cols):
            v = img.getpixel((x, y))
            if (x, y) in background or (not invert and v >= cutoff):
                line.append(" ")
                continue
            density = (v / 255) if invert else (1 - v / 255)
            line.append(ramp[round(density * top_index)])
        out.append("".join(line))
    return trim_blank(out)


def flood_background(img: Image.Image, tolerance: int) -> set[tuple[int, int]]:
    """Flood-fill from the image edges to find a plain, roughly uniform backdrop.

    A cell joins the background when it is within `tolerance` of the neighbor
    it was reached from, so gentle gradients (studio lighting) are followed
    while the sharp edge of hair, skin or clothing stops the fill.
    """
    w, h = img.size
    px = img.load()
    edges = [(x, y) for x in range(w) for y in (0, h - 1)]
    edges += [(x, y) for y in range(h) for x in (0, w - 1)]
    values = sorted(px[p] for p in edges)
    median = values[len(values) // 2]
    stack = [p for p in edges if abs(px[p] - median) <= tolerance * 2]
    seen = set(stack)
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen:
                v = px[nx, ny]
                if abs(v - px[x, y]) <= tolerance and abs(v - median) <= tolerance * 3:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
    return seen


def equalize(img: Image.Image, background: set[tuple[int, int]]) -> Image.Image:
    """Spread the subject's tones over 0..255, ignoring the backdrop."""
    w, h = img.size
    values = sorted(img.getpixel((x, y)) for y in range(h) for x in range(w)
                    if (x, y) not in background)
    if not values:
        return img
    cdf: dict[int, float] = {}
    for i, v in enumerate(values):
        cdf[v] = (i + 1) / len(values)
    lut, last = [], 0.0
    for v in range(256):
        last = cdf.get(v, last)
        lut.append(round(last * 255))
    return img.point(lut)


def trim_blank(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines
