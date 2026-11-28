#!/usr/bin/env python3
"""Trim the uniform black border the window capture leaves around each
screenshot. Only whole rows/columns that are entirely near-black at the very
edge are removed, so no part of the actual window content is touched.

    python3 scripts/crop_shots.py screenshots/ -o screenshots_cropped/
"""

import argparse
import os
import sys

from PIL import Image

THRESHOLD = 12          # a pixel this dark counts as border
EDGE_TOLERANCE = 0.995  # fraction of a line that must be dark to trim it


def dark_line(px, coords):
    dark = sum(1 for c in coords if max(px[c]) <= THRESHOLD)
    return dark / len(coords) >= EDGE_TOLERANCE


def crop_border(im):
    im = im.convert("RGB")
    w, h = im.size
    px = im.load()
    left, right, top, bottom = 0, w - 1, 0, h - 1

    while left < right and dark_line(px, [(left, y) for y in range(h)]):
        left += 1
    while right > left and dark_line(px, [(right, y) for y in range(h)]):
        right -= 1
    while top < bottom and dark_line(px, [(x, top) for x in range(w)]):
        top += 1
    while bottom > top and dark_line(px, [(x, bottom) for x in range(w)]):
        bottom -= 1

    if (left, top, right, bottom) == (0, 0, w - 1, h - 1):
        return im, None
    return im.crop((left, top, right + 1, bottom + 1)), (left, top, right, bottom)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    names = sorted(f for f in os.listdir(args.src) if f.lower().endswith(".png"))
    if not names:
        sys.exit(f"no PNGs in {args.src}")

    for name in names:
        src = os.path.join(args.src, name)
        im = Image.open(src)
        before = im.size
        out, box = crop_border(im)
        dst = os.path.join(args.out, name)
        out.save(dst)
        if box:
            print(f"  {name:26s} {before[0]}x{before[1]} -> "
                  f"{out.size[0]}x{out.size[1]}")
        else:
            print(f"  {name:26s} {before[0]}x{before[1]} (no border found)")


if __name__ == "__main__":
    main()
