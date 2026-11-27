#!/usr/bin/env python3
"""Render the system architecture diagram used in the README and report.

    python3 scripts/make_architecture.py -o results/architecture.png
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

SIM = "#d9e8f5"       # simulation
THIRD = "#e3f0dc"     # third-party ROS package
MINE = "#fde8c8"      # written for this project
VIEW = "#ece3f5"      # visualisation / output
EDGE = "#44607a"


def box(ax, x, y, w, h, title, subtitle, colour):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor=colour, edgecolor=EDGE, linewidth=1.3))
    ax.text(x + w / 2, y + h * 0.62, title,
            ha="center", va="center", fontsize=10, fontweight="bold")
    if subtitle:
        ax.text(x + w / 2, y + h * 0.26, subtitle,
                ha="center", va="center", fontsize=7.6, color="#33475b")


def arrow(ax, p, q, label="", rad=0.0, offset=(0, 0), fs=7.4):
    ax.add_patch(FancyArrowPatch(
        p, q, arrowstyle="-|>", mutation_scale=13,
        linewidth=1.25, color=EDGE,
        connectionstyle=f"arc3,rad={rad}"))
    if label:
        mx = (p[0] + q[0]) / 2 + offset[0]
        my = (p[1] + q[1]) / 2 + offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs,
                family="monospace", color="#1f3b52",
                bbox=dict(boxstyle="round,pad=0.18", fc="white",
                          ec="none", alpha=0.92))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="results/architecture.png")
    args = ap.parse_args()

    fig, ax = plt.subplots(figsize=(11.5, 7.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    box(ax, 0.2, 5.9, 2.5, 0.85, "teleop / auto_explore",
        "TwistStamped on /cmd_vel", THIRD)
    box(ax, 3.7, 5.9, 2.9, 0.85, "Gazebo Harmonic",
        "turtlebot3_world  ·  Burger\n360° LDS-01 LiDAR", SIM)
    box(ax, 3.7, 4.45, 2.9, 0.75, "ros_gz_bridge",
        "Gazebo topics  ↔  ROS 2", SIM)
    box(ax, 3.55, 2.85, 3.2, 1.0, "slam_toolbox",
        "async online mapping\nscan match → pose graph → loop closure", THIRD)
    box(ax, 0.2, 2.9, 2.6, 0.9, "map_monitor.py",
        "classify cells, compute\nareas, log time series", MINE)
    box(ax, 7.5, 2.9, 2.3, 0.9, "RViz2",
        "live map, scan,\nTF, odometry", VIEW)
    box(ax, 0.2, 1.25, 2.6, 0.8, "mapping_metrics.csv",
        "per-grid statistics", MINE)
    box(ax, 3.55, 1.25, 3.2, 0.8, "nav2_map_server",
        "map_saver_cli  →  .pgm + .yaml\nmap_server  →  reload check", THIRD)
    box(ax, 0.2, 0.15, 2.6, 0.72, "plot_metrics.py",
        "mapping progression graph", MINE)
    box(ax, 3.55, 0.15, 3.2, 0.72, "maps/turtlebot3_world_map",
        "exported occupancy grid", VIEW)

    # command path
    arrow(ax, (2.7, 6.32), (3.7, 6.32), "/cmd_vel", offset=(0, 0.2))
    arrow(ax, (5.15, 5.9), (5.15, 5.2), "")
    # sensing path into SLAM
    arrow(ax, (5.15, 4.45), (5.15, 3.85),
          "/scan  /odom  /clock  /tf", offset=(0, 0.17))
    # SLAM outputs
    arrow(ax, (3.55, 3.35), (2.8, 3.35), "/map", offset=(0, 0.2))
    arrow(ax, (6.75, 3.35), (7.5, 3.35), "/map  +  map->odom TF",
          offset=(0, 0.22), fs=6.9)
    arrow(ax, (6.3, 4.45), (7.9, 3.8), "/scan /tf", rad=-0.18, offset=(0.46, 0.22))
    # map saving: map_saver_cli subscribes to /map
    arrow(ax, (5.6, 2.85), (5.6, 2.05), "/map", offset=(0.34, 0.0))
    # metrics path
    arrow(ax, (1.5, 2.9), (1.5, 2.05), "")
    arrow(ax, (1.5, 1.25), (1.5, 0.87), "reads", offset=(0.42, 0.0))
    # export
    arrow(ax, (5.15, 1.25), (5.15, 0.87), "saves", offset=(0.52, 0.0))

    ax.text(5.0, 7.0,
            "SLAM-Based Environment Mapping — system architecture",
            ha="center", fontsize=13, fontweight="bold")
    ax.text(5.0, 6.78,
            "frames:  map → odom → base_footprint → base_scan"
            "     (slam_toolbox publishes map → odom)",
            ha="center", fontsize=8.2, color="#44607a", family="monospace")

    handles = [
        plt.Rectangle((0, 0), 1, 1, fc=SIM, ec=EDGE),
        plt.Rectangle((0, 0), 1, 1, fc=THIRD, ec=EDGE),
        plt.Rectangle((0, 0), 1, 1, fc=MINE, ec=EDGE),
        plt.Rectangle((0, 0), 1, 1, fc=VIEW, ec=EDGE),
    ]
    ax.legend(handles,
              ["simulation", "third-party ROS package",
               "written for this project", "output / visualisation"],
              loc="lower center", bbox_to_anchor=(0.5, -0.045),
              ncol=4, fontsize=8.6, frameon=False)

    fig.tight_layout()
    fig.savefig(args.output, dpi=160, bbox_inches="tight")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
