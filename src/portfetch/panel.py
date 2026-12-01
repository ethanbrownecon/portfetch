"""Build the info panel: rows of colored spans, each exactly `width` characters."""

from __future__ import annotations

import sys

from portfetch.stats import fill

RULE = "─"  # box-drawing horizontal line; one cell wide in monospace fonts

Span = tuple[str, str]  # (color role, text)


class ConfigError(ValueError):
    pass


def build_rows(cfg: dict, values: dict[str, str]) -> list[list[Span]]:
    width = int(cfg.get("width", 60))
    rows: list[list[Span]] = []

    header = fill(str(cfg.get("header", "user@github")), values)
    rows.append([("header", header + " "), ("dots", RULE * max(3, width - len(header) - 1))])

    for item in cfg.get("lines") or []:
        if item is None or item == "":
            rows.append([("dots", ".".ljust(width))])
        elif isinstance(item, dict) and "section" in item:
            title = fill(str(item["section"]), values)
            rows.append([("dots", RULE + " "), ("section", title + " "),
                         ("dots", RULE * max(3, width - len(title) - 3))])
        elif isinstance(item, dict) and len(item) == 1:
            key, value = next(iter(item.items()))
            key = fill(str(key), values)
            value = fill("" if value is None else str(value), values)
            gap = width - len(key) - len(value) - 5  # ". " + ":" + " " + dots + " "
            if gap < 1:
                print(f"warning: '{key}: {value}' is longer than width {width}", file=sys.stderr)
                gap = 1
            rows.append([("dots", ". "), ("key", key + ":"),
                         ("dots", " " + "." * gap + " "), ("value", value)])
        elif isinstance(item, str):
            rows.append([("value", ("  " + fill(item, values)).ljust(width))])
        else:
            raise ConfigError(
                f"can't read line {item!r}. Use 'Key: value', 'section: Title', plain text, or a bare '-'."
            )
    return rows


def row_text(row: list[Span]) -> str:
    return "".join(text for _, text in row)
