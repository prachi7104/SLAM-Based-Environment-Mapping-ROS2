#!/usr/bin/env python3
"""Render a saved occupancy grid (.pgm + .yaml) as a labelled PNG figure.

    python3 scripts/render_map.py maps/trial1_map.yaml -o results/final_map.png

The PGM written by the Nav2 map saver uses the convention:
    255 (white) free, 0 (black) occupied, 205 (grey) unknown.
This reads the actual file rather than re-deriving the map from anything else,
so the figure in the report is the exported artefact itself.
"""

import argparse
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def read_pgm(path):
    """Minimal binary (P5) / ascii (P2) PGM reader."""
    with open(path, "rb") as f:
        data = f.read()

    # strip comments, parse header tokens
    tokens = []
    i = 0
    while len(tokens) < 4 and i < len(data):
        if data[i:i + 1] == b"#":
            while i < len(data) and data[i:i + 1] not in b"\r\n":
                i += 1
        elif data[i:i + 1].isspace():
            i += 1
        else:
            j = i
            while j < len(data) and not data[j:j + 1].isspace():
                j += 1
            tokens.append(data[i:j])
            i = j
    magic, width, height, maxval = (tokens[0].decode(), int(tokens[1]),
                                    int(tokens[2]), int(tokens[3]))
    i += 1  # single whitespace after maxval

    if magic == "P5":
        px = np.frombuffer(data[i:i + width * height], dtype=np.uint8)
    elif magic == "P2":
        px = np.array(data[i:].split(), dtype=np.uint8)
    else:
        raise ValueError(f"unsupported PGM magic {magic}")

    if px.size != width * height:
        raise ValueError(f"expected {width*height} pixels, got {px.size}")
    return magic, px.reshape(height, width), maxval


def read_yaml(path):
    meta = {}
    txt = open(path, encoding="utf8").read()
    for key in ("image", "resolution", "origin", "negate",
                "occupied_thresh", "free_thresh", "mode"):
        m = re.search(rf"^{key}:\s*(.+)$", txt, re.M)
        if m:
            meta[key] = m.group(1).strip()
    return meta, txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("yaml")
    ap.add_argument("-o", "--output", default="results/final_map.png")
    ap.add_argument("--title", default=None)
    args = ap.parse_args()

    meta, raw = read_yaml(args.yaml)
    img_name = meta.get("image", "")
    pgm = os.path.join(os.path.dirname(os.path.abspath(args.yaml)),
                       os.path.basename(img_name))
    if not os.path.exists(pgm):
        sys.exit(f"PGM not found: {pgm}")

    magic, grid, maxval = read_pgm(pgm)
    res = float(meta.get("resolution", 0.05))
    h, w = grid.shape

    # Nav2 map convention
    free = int((grid > 250).sum())
    occupied = int((grid < 10).sum())
    unknown = int(((grid >= 10) & (grid <= 250)).sum())
    cell = res * res

    fig, ax = plt.subplots(figsize=(8.5, 8.5 * h / w + 1.1))
    ax.imshow(grid, cmap="gray", vmin=0, vmax=255, interpolation="nearest")
    ax.set_xticks([])
    ax.set_yticks([])
    title = args.title or os.path.basename(args.yaml).replace(".yaml", "")
    ax.set_title(f"Exported occupancy grid: {title}", fontsize=13,
                 fontweight="bold")

    extent_x = w * res
    extent_y = h * res
    ax.set_xlabel(
        f"{w} x {h} cells at {res} m/cell  =  "
        f"{extent_x:.2f} m x {extent_y:.2f} m\n"
        f"free {free:,} cells ({free*cell:.2f} m$^2$)   ·   "
        f"occupied {occupied:,} ({occupied*cell:.2f} m$^2$)   ·   "
        f"unknown {unknown:,}",
        fontsize=9.5)

    fig.tight_layout()
    fig.savefig(args.output, dpi=160, bbox_inches="tight")
    print(f"wrote {args.output}")
    print(f"  source pgm   : {pgm} ({magic}, maxval {maxval})")
    print(f"  grid         : {w} x {h} cells @ {res} m")
    print(f"  free         : {free:,} cells = {free*cell:.2f} m^2")
    print(f"  occupied     : {occupied:,} cells = {occupied*cell:.2f} m^2")
    print(f"  unknown      : {unknown:,} cells")
    print(f"  yaml metadata:")
    for line in raw.strip().splitlines():
        print(f"    {line}")


if __name__ == "__main__":
    main()
