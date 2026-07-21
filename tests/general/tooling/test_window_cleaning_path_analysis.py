"""NumPy swept-footprint evidence for the whole-window M5 path."""

import pytest

from robot_cleaner.contracts.jobs.cleaning import CleaningStrokePhase, WindowGeometry
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from scripts.robot.analyze_window_cleaning_path import (
    BRUSH_HEIGHT_M,
    BRUSH_WIDTH_M,
    _numpy_coverage,
    _phase_strokes,
    complex_stacked_window,
    review_window,
)


@pytest.mark.parametrize("geometry", [review_window(), complex_stacked_window()])
def test_numpy_swept_brush_covers_glass_and_every_pane_box_corner(
    geometry: WindowGeometry,
) -> None:
    plan = TopFirstWindowPlanner(
        brush_width_m=BRUSH_WIDTH_M,
        brush_height_m=BRUSH_HEIGHT_M,
    ).plan(geometry)
    phases = tuple(CleaningStrokePhase)
    result = _numpy_coverage(
        geometry,
        {phase: _phase_strokes(plan.strokes, phase) for phase in phases},
    )

    assert result["swept_glass_coverage_ratio"] == 1.0
    assert result["all_pane_box_corners_touched"] is True
    assert (
        result["pane_box_corner_touched_count"]
        == result["pane_box_corner_target_count"]
    )
    assert result["missed_pane_box_corners"] == ()
