#!/usr/bin/env python3
"""Mapping monitor for SLAM-based environment mapping.

Subscribes to the occupancy grid published by SLAM Toolbox and records how the
map grows over time. Every grid message is reduced to a row of statistics and
appended to a CSV file, which the plotting script later turns into a mapping
progression graph.

Occupancy grid value semantics (nav_msgs/msg/OccupancyGrid):

    -1          unknown, never observed
    0 .. 100    probability (percent) that the cell is occupied

A cell is classified as:

    free           0 <= value <= 25      (FREE_THRESHOLD     = 25)
    occupied       value >= 65           (OCCUPIED_THRESHOLD = 65)
    indeterminate  26 <= value <= 64     observed, but neither confident free
                                         nor confident occupied

The occupied threshold matches the occupied_thresh of 0.65 that the Nav2 map
saver records in the exported map YAML. The free threshold does not: the saver
writes free_thresh 0.196. In the runs carried out here the difference has no
effect, because SLAM Toolbox published a trinary grid containing only -1, 0
and 100, so no cell ever fell in any intermediate band and the counts are
independent of where the thresholds sit between 1 and 99. The indeterminate
count is reported precisely so that this assumption is visible rather than
hidden: if it is ever non-zero, the thresholds start to matter.

"Indeterminate" is counted separately and is deliberately not folded into free
or occupied. A cell being indeterminate still means it has been observed, so it
counts towards the known total.

Area is computed as:

    area = number_of_cells * resolution^2

Note on interpretation: SLAM Toolbox grows the occupancy grid as the robot
explores, so width and height change between messages. The percentage of known
cells is therefore a ratio against a moving denominator and is NOT a measure of
how much of the real environment has been covered. The absolute known area in
square metres is the meaningful progression quantity; percent_known is logged
only to show the shape of the grid at each instant.
"""

import csv
import math
import os
from datetime import datetime

import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

# Classification thresholds, expressed in the 0-100 scale of the occupancy grid.
FREE_THRESHOLD = 25
OCCUPIED_THRESHOLD = 65
UNKNOWN_VALUE = -1

CSV_FIELDS = [
    "wall_clock",
    "elapsed_s",
    "resolution_m",
    "width_cells",
    "height_cells",
    "total_cells",
    "known_cells",
    "unknown_cells",
    "free_cells",
    "occupied_cells",
    "indeterminate_cells",
    "known_area_m2",
    "free_area_m2",
    "occupied_area_m2",
    "percent_known",
]


def classify_grid(data, width, height, resolution):
    """Reduce a raw occupancy grid to a dictionary of statistics.

    Args:
        data: flat sequence of occupancy values (-1, or 0..100).
        width, height: grid dimensions in cells.
        resolution: edge length of one cell, in metres.

    Returns:
        dict of statistics, or None if the grid is empty or inconsistent.
    """
    if width <= 0 or height <= 0:
        return None
    if resolution is None or resolution <= 0 or not math.isfinite(resolution):
        return None

    cells = np.asarray(data, dtype=np.int16)
    expected = width * height
    if cells.size == 0 or cells.size != expected:
        return None

    unknown = cells == UNKNOWN_VALUE
    free = (cells >= 0) & (cells <= FREE_THRESHOLD)
    occupied = cells >= OCCUPIED_THRESHOLD
    indeterminate = (cells > FREE_THRESHOLD) & (cells < OCCUPIED_THRESHOLD)

    unknown_cells = int(np.count_nonzero(unknown))
    free_cells = int(np.count_nonzero(free))
    occupied_cells = int(np.count_nonzero(occupied))
    indeterminate_cells = int(np.count_nonzero(indeterminate))

    total_cells = int(cells.size)
    known_cells = total_cells - unknown_cells
    cell_area = resolution * resolution

    return {
        "resolution_m": round(resolution, 4),
        "width_cells": int(width),
        "height_cells": int(height),
        "total_cells": total_cells,
        "known_cells": known_cells,
        "unknown_cells": unknown_cells,
        "free_cells": free_cells,
        "occupied_cells": occupied_cells,
        "indeterminate_cells": indeterminate_cells,
        "known_area_m2": round(known_cells * cell_area, 3),
        "free_area_m2": round(free_cells * cell_area, 3),
        "occupied_area_m2": round(occupied_cells * cell_area, 3),
        "percent_known": round(100.0 * known_cells / total_cells, 2),
    }


class MapMonitor(Node):
    """Logs occupancy grid statistics to CSV as the map is built."""

    def __init__(self):
        super().__init__("map_monitor")

        self.declare_parameter("map_topic", "/map")
        self.declare_parameter("csv_path", "results/mapping_metrics.csv")
        self.declare_parameter("log_every_n", 1)

        self.map_topic = self.get_parameter("map_topic").value
        self.csv_path = os.path.expanduser(self.get_parameter("csv_path").value)
        self.log_every_n = max(1, int(self.get_parameter("log_every_n").value))

        directory = os.path.dirname(self.csv_path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        self._start_time = None
        self._message_count = 0
        self._written_rows = 0
        self._rejected = 0

        with open(self.csv_path, "w", newline="") as handle:
            csv.DictWriter(handle, fieldnames=CSV_FIELDS).writeheader()

        # SLAM Toolbox latches /map (RELIABLE + TRANSIENT_LOCAL, depth 1).
        # TRANSIENT_LOCAL is requested here so that a late-joining monitor
        # immediately receives the currently retained grid instead of waiting
        # for the next periodic publish. A VOLATILE subscriber would also be
        # compatible with this publisher -- durability compatibility only
        # fails the other way round, when a TRANSIENT_LOCAL subscriber meets a
        # VOLATILE publisher -- but it would miss that retained first message.
        # The actual publisher QoS is confirmed at runtime; see
        # results/qos_map.txt.
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(OccupancyGrid, self.map_topic, self.on_map, qos)

        self.get_logger().info(f"map_monitor listening on {self.map_topic}")
        self.get_logger().info(f"writing metrics to {self.csv_path}")

    def on_map(self, msg: OccupancyGrid):
        self._message_count += 1

        stats = classify_grid(
            msg.data,
            msg.info.width,
            msg.info.height,
            msg.info.resolution,
        )
        if stats is None:
            self._rejected += 1
            self.get_logger().warn(
                f"ignored invalid/empty grid "
                f"({msg.info.width}x{msg.info.height} @ {msg.info.resolution})"
            )
            return

        now = self.get_clock().now().nanoseconds / 1e9
        if self._start_time is None:
            self._start_time = now

        if self._message_count % self.log_every_n:
            return

        stats["wall_clock"] = datetime.now().isoformat(timespec="seconds")
        stats["elapsed_s"] = round(now - self._start_time, 2)

        with open(self.csv_path, "a", newline="") as handle:
            csv.DictWriter(handle, fieldnames=CSV_FIELDS).writerow(stats)
        self._written_rows += 1

        self.get_logger().info(
            f"t={stats['elapsed_s']:7.1f}s  "
            f"grid={stats['width_cells']}x{stats['height_cells']}  "
            f"known={stats['known_area_m2']:8.2f} m2  "
            f"free={stats['free_cells']:6d}  "
            f"occ={stats['occupied_cells']:5d}  "
            f"unk={stats['unknown_cells']:7d}"
        )

    def summary(self):
        self.get_logger().info(
            f"received {self._message_count} grid messages, "
            f"wrote {self._written_rows} rows, rejected {self._rejected}"
        )


def main(args=None):
    rclpy.init(args=args)
    node = MapMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.summary()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
