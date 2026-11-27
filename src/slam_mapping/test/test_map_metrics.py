"""Unit tests for the occupancy grid statistics in map_monitor.

These tests exercise only the classification and area arithmetic of the custom
monitoring node. They say nothing about whether SLAM Toolbox's scan matching or
pose graph optimisation is correct; that is third-party behaviour and is
assessed separately by the simulation trials.
"""

import pytest

from slam_mapping.map_monitor import (
    FREE_THRESHOLD,
    OCCUPIED_THRESHOLD,
    UNKNOWN_VALUE,
    classify_grid,
)


def test_all_unknown_grid():
    stats = classify_grid([UNKNOWN_VALUE] * 100, 10, 10, 0.05)
    assert stats["total_cells"] == 100
    assert stats["unknown_cells"] == 100
    assert stats["known_cells"] == 0
    assert stats["known_area_m2"] == 0.0
    assert stats["percent_known"] == 0.0


def test_counts_free_occupied_and_unknown():
    # 2 free (0, 10), 2 occupied (100, 70), 1 unknown
    stats = classify_grid([0, 10, 100, 70, UNKNOWN_VALUE], 5, 1, 0.05)
    assert stats["free_cells"] == 2
    assert stats["occupied_cells"] == 2
    assert stats["unknown_cells"] == 1
    assert stats["indeterminate_cells"] == 0
    assert stats["known_cells"] == 4


def test_indeterminate_is_separate_from_free_and_occupied():
    """Values between the thresholds must not be silently counted as either."""
    middle = (FREE_THRESHOLD + OCCUPIED_THRESHOLD) // 2
    stats = classify_grid([middle] * 4, 2, 2, 0.05)
    assert stats["indeterminate_cells"] == 4
    assert stats["free_cells"] == 0
    assert stats["occupied_cells"] == 0
    # observed but inconclusive still counts as known
    assert stats["known_cells"] == 4


def test_threshold_boundaries_are_inclusive():
    stats = classify_grid([FREE_THRESHOLD, OCCUPIED_THRESHOLD], 2, 1, 0.05)
    assert stats["free_cells"] == 1
    assert stats["occupied_cells"] == 1
    assert stats["indeterminate_cells"] == 0


def test_component_counts_sum_to_total():
    data = [UNKNOWN_VALUE, 0, 30, 50, 80, 100, 12, 64, 65, -1]
    stats = classify_grid(data, 10, 1, 0.05)
    parts = (
        stats["free_cells"]
        + stats["occupied_cells"]
        + stats["indeterminate_cells"]
        + stats["unknown_cells"]
    )
    assert parts == stats["total_cells"]
    assert stats["known_cells"] + stats["unknown_cells"] == stats["total_cells"]


def test_area_uses_resolution_squared():
    # 4 free cells at 0.10 m resolution -> 4 * 0.01 = 0.04 m^2
    stats = classify_grid([0, 0, 0, 0], 2, 2, 0.10)
    assert stats["free_area_m2"] == pytest.approx(0.04)
    assert stats["known_area_m2"] == pytest.approx(0.04)


def test_area_scales_with_resolution():
    coarse = classify_grid([0] * 4, 2, 2, 0.10)
    fine = classify_grid([0] * 4, 2, 2, 0.05)
    # same cell count, quarter the area when resolution halves
    assert coarse["free_area_m2"] == pytest.approx(4 * fine["free_area_m2"])


@pytest.mark.parametrize(
    "data,width,height,resolution",
    [
        ([], 0, 0, 0.05),            # empty grid
        ([0] * 4, 0, 4, 0.05),       # zero width
        ([0] * 4, 4, 0, 0.05),       # zero height
        ([0] * 4, 2, 2, 0.0),        # zero resolution
        ([0] * 4, 2, 2, -0.05),      # negative resolution
        ([0] * 3, 2, 2, 0.05),       # data shorter than width*height
        ([0] * 9, 2, 2, 0.05),       # data longer than width*height
    ],
)
def test_invalid_grids_rejected(data, width, height, resolution):
    assert classify_grid(data, width, height, resolution) is None


def test_percent_known_is_a_ratio_of_the_current_grid():
    """percent_known is relative to the grid that exists right now.

    The same 4 known cells give a different percentage when the grid grows,
    which is exactly why percent_known cannot be compared across mapping
    stages and why known_area_m2 is the quantity reported as progression.
    """
    small = classify_grid([0, 0, 0, 0], 2, 2, 0.05)
    grown = classify_grid([0, 0, 0, 0] + [UNKNOWN_VALUE] * 12, 4, 4, 0.05)
    assert small["known_cells"] == grown["known_cells"] == 4
    assert small["known_area_m2"] == grown["known_area_m2"]
    assert small["percent_known"] == 100.0
    assert grown["percent_known"] == 25.0
