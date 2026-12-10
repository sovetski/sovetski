#!/usr/bin/env python3
"""Trim the empty band above the snake animation.

snk leaves two cell rows (32 units) above the grid but the snake only ever
uses the one next to it, so half of that band is dead space in the README.
Usage: python3 scripts/trim_snake.py dist/*.svg
"""
import re
import sys

TRIM = 16

for path in sys.argv[1:]:
    svg = open(path, encoding="utf-8").read()
    head = re.search(r'viewBox="(-?[\d.]+) (-?[\d.]+) ([\d.]+) ([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)
    if not head:
        raise SystemExit(f"{path}: unexpected SVG header")
    x, y, w, h = (float(v) for v in head.groups()[:4])
    if y > -2 * TRIM:
        continue  # already trimmed, or a layout this script does not know
    new = f'viewBox="{x:g} {y + TRIM:g} {w:g} {h - TRIM:g}" width="{w:g}" height="{h - TRIM:g}"'
    open(path, "w", encoding="utf-8").write(svg.replace(head.group(0), new, 1))
