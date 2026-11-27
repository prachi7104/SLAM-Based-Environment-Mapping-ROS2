#!/usr/bin/env python3
"""Plot mapping progression from the CSV written by map_monitor.

    python3 scripts/plot_metrics.py results/mapping_metrics.csv \
            -o results/mapping_progression.png

Produces a two-panel figure:

  top     known / free / occupied area in square metres against elapsed time
  bottom  grid size in cells, which shows SLAM Toolbox growing the occupancy
          grid as the robot explores

The second panel is the reason the top panel reports absolute area rather than
a percentage: the denominator of any percentage changes whenever the grid
grows, so percentages are not comparable between mapping stages.
"""

import argparse
import csv
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def read_metrics(path):
    rows = []
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                rows.append({k: float(v) for k, v in row.items() if k != "wall_clock"})
            except (TypeError, ValueError):
                continue
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="metrics CSV from map_monitor")
    parser.add_argument("-o", "--output", default="results/mapping_progression.png")
    parser.add_argument("--title", default="SLAM mapping progression")
    args = parser.parse_args()

    rows = read_metrics(args.csv)
    if not rows:
        print(f"no usable rows in {args.csv}", file=sys.stderr)
        return 1

    t = [r["elapsed_s"] for r in rows]
    known = [r["known_area_m2"] for r in rows]
    free = [r["free_area_m2"] for r in rows]
    occupied = [r["occupied_area_m2"] for r in rows]
    cells = [r["total_cells"] for r in rows]

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10, 7), sharex=True,
        gridspec_kw={"height_ratios": [2, 1]})

    ax1.plot(t, known, lw=1.8, color="#1f4e8c", label="known area")
    ax1.plot(t, free, lw=1.4, color="#2e8b57", label="free area")
    ax1.plot(t, occupied, lw=1.4, color="#b23a3a", label="occupied area")
    ax1.set_ylabel("area (m$^2$)")
    ax1.set_title(args.title)
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    ax2.plot(t, cells, lw=1.5, color="#6a4c93")
    ax2.set_ylabel("grid size (cells)")
    ax2.set_xlabel("elapsed time (s)")
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(args.output, dpi=150)
    print(f"wrote {args.output}")

    final = rows[-1]
    print(f"  samples            : {len(rows)}")
    print(f"  duration           : {final['elapsed_s']:.1f} s")
    print(f"  final resolution   : {final['resolution_m']} m/cell")
    print(f"  final grid         : {int(final['width_cells'])} x {int(final['height_cells'])} cells")
    print(f"  final known area   : {final['known_area_m2']:.2f} m^2")
    print(f"  final free area    : {final['free_area_m2']:.2f} m^2")
    print(f"  final occupied area: {final['occupied_area_m2']:.2f} m^2")
    print(f"  final unknown cells: {int(final['unknown_cells'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
