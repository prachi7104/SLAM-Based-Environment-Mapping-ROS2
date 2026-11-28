#!/usr/bin/env python3
"""Methodology flowchart for the SLAM mapping workflow as implemented.

The decision node is deliberately worded as "scripted duration elapsed, or
operator stops driving". There is no coverage detection and no autonomous
navigation in this project, and the diagram must not imply either.

    python3 scripts/make_flowchart.py -o results/methodology.png
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon  # noqa: E402

START = "#cfe3f7"
PROC = "#e3f0dc"
MINE = "#fde8c8"
DEC = "#fdf0c0"
END = "#ece3f5"
EDGE = "#44607a"


def box(ax, cx, cy, w, h, title, sub, colour, r=0.03):
    ax.add_patch(FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle=f"round,pad=0.012,rounding_size={r}",
        facecolor=colour, edgecolor=EDGE, linewidth=1.3))
    ax.text(cx, cy + (0.17 if sub else 0), title, ha="center", va="center",
            fontsize=9.6, fontweight="bold")
    if sub:
        ax.text(cx, cy - 0.19, sub, ha="center", va="center",
                fontsize=7.4, color="#33475b")


def diamond(ax, cx, cy, w, h, lines):
    ax.add_patch(Polygon([[cx, cy + h / 2], [cx + w / 2, cy],
                          [cx, cy - h / 2], [cx - w / 2, cy]],
                         closed=True, facecolor=DEC, edgecolor=EDGE,
                         linewidth=1.3))
    for i, l in enumerate(lines):
        ax.text(cx, cy + 0.27 - i * 0.26, l, ha="center", va="center",
                fontsize=7.6, fontweight="bold" if i == 0 else "normal")


def arrow(ax, p, q, label="", rad=0.0, off=(0, 0), fs=7.6):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=12,
                                 linewidth=1.2, color=EDGE,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], label,
                ha="center", va="center", fontsize=fs, color="#1f3b52",
                bbox=dict(boxstyle="round,pad=0.17", fc="white", ec="none",
                          alpha=0.94))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="results/methodology.png")
    args = ap.parse_args()

    fig, ax = plt.subplots(figsize=(7.4, 10.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.45, 14.6)
    ax.axis("off")

    cx = 4.5
    W, H = 5.4, 0.86

    ys = [13.7, 12.5, 11.3, 10.1, 8.9, 7.7]
    box(ax, cx, ys[0], 3.4, 0.7, "Start", "", START, r=0.3)
    box(ax, cx, ys[1], W, H, "Launch Gazebo simulation",
        "turtlebot3_world, Burger spawned", PROC)
    box(ax, cx, ys[2], W, H, "Initialise SLAM Toolbox and map_monitor",
        "async online mapping; monitor subscribes to /map", PROC)
    box(ax, cx, ys[3], W, H, "Move robot, acquire LiDAR scans",
        "/cmd_vel (TwistStamped)  ->  /scan, /odom, /tf", PROC)
    box(ax, cx, ys[4], W, H, "Estimate pose by scan matching",
        "match current scan against the existing map", PROC)
    box(ax, cx, ys[5], W, H, "Update pose graph and occupancy grid",
        "publish /map and the map -> odom correction", PROC)

    y_vis = 6.5
    box(ax, cx, y_vis, W, H, "Visualise in RViz2, record statistics",
        "map_monitor writes a row per grid to CSV", MINE)

    y_dec = 5.0
    diamond(ax, cx, y_dec, 4.9, 1.5,
            ["Exploration finished?",
             "scripted duration elapsed,",
             "or operator stops driving"])

    y_save = 3.3
    box(ax, cx, y_save, W, H, "Save map with map_saver_cli",
        "maps/<trial>_map.pgm  +  .yaml", PROC)
    y_rel = 2.1
    box(ax, cx, y_rel, W, H, "Independently reload the saved map",
        "SLAM stopped; map_server republishes /map", PROC)
    y_plot = 0.95
    box(ax, cx, y_plot, W, H, "Plot mapping progression from CSV",
        "plot_metrics.py  ->  progression graph", MINE)
    box(ax, cx, 0.02, 3.4, 0.60, "End", "", END, r=0.3)

    for a, b in zip(ys, ys[1:]):
        arrow(ax, (cx, a - 0.37), (cx, b + 0.43))
    arrow(ax, (cx, ys[5] - 0.43), (cx, y_vis + 0.43))
    arrow(ax, (cx, y_vis - 0.43), (cx, y_dec + 0.75))
    arrow(ax, (cx, y_dec - 0.75), (cx, y_save + 0.43), "yes", off=(0.34, 0))
    arrow(ax, (cx, y_save - 0.43), (cx, y_rel + 0.43))
    arrow(ax, (cx, y_rel - 0.43), (cx, y_plot + 0.43))
    arrow(ax, (cx, y_plot - 0.43), (cx, 0.34))

    # "no" branch: loop back to the movement step
    ax.add_patch(FancyArrowPatch(
        (cx + 2.45, y_dec), (cx + 3.4, y_dec), arrowstyle="-",
        linewidth=1.2, color=EDGE))
    ax.add_patch(FancyArrowPatch(
        (cx + 3.4, y_dec), (cx + 3.4, ys[3]), arrowstyle="-",
        linewidth=1.2, color=EDGE))
    arrow(ax, (cx + 3.4, ys[3]), (cx + W / 2, ys[3]))
    ax.text(cx + 3.62, (y_dec + ys[3]) / 2, "no\ncontinue\nexploring",
            ha="center", va="center", fontsize=7.6, color="#1f3b52")

    ax.text(5.0, 14.35,
            "Methodology: SLAM-based environment mapping workflow",
            ha="center", fontsize=11.6, fontweight="bold")

    handles = [plt.Rectangle((0, 0), 1, 1, fc=c, ec=EDGE)
               for c in (PROC, MINE, DEC)]
    ax.legend(handles,
              ["third-party ROS component", "written for this project",
               "decision"],
              loc="lower center", bbox_to_anchor=(0.5, -0.055), ncol=3,
              fontsize=8.2, frameon=False)

    fig.tight_layout()
    fig.savefig(args.output, dpi=170, bbox_inches="tight")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
