"""The cleaning order is window-wide and top-first, not pane-first."""

from __future__ import annotations

import pytest

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStrokePhase,
    ExteriorMemberInterval,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner


def _window() -> WindowGeometry:
    return WindowGeometry(
        window_id="window.test",
        frame_id="facade.test",
        width_m=1.20,
        height_m=1.40,
        panels=(
            WindowPanelGeometry(
                panel_id="pane.left", lower_x_m=0.0, upper_x_m=0.70, upper_y_m=1.40
            ),
            WindowPanelGeometry(
                panel_id="pane.right",
                lower_x_m=0.78,
                upper_x_m=1.20,
                upper_y_m=1.40,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(member_id="mullion", lower_x_m=0.70, upper_x_m=0.78),
        ),
    )


def _planner() -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(
        brush_width_m=0.35,
        brush_height_m=0.12,
        overlap_ratio=0.20,
        minimum_pane_coverage_ratio=0.80,
        pane_coverage_width_fraction=0.90,
    )


def test_top_frame_pass_is_emitted_first() -> None:
    plan = _planner().plan(_window())
    phases = [stroke.phase for stroke in plan.strokes]
    assert (
        phases[: plan.top_sweep_count]
        == [CleaningStrokePhase.TOP_FRAME_PASS] * plan.top_sweep_count
    )
    assert 4 <= plan.top_sweep_count <= 6


_BOX_PHASES = {
    CleaningStrokePhase.UPPER_BOX,
    CleaningStrokePhase.MIDDLE_BOX,
    CleaningStrokePhase.LOWER_BOX,
}


def test_pane_coverage_bands_run_top_to_bottom_across_the_whole_window() -> None:
    plan = _planner().plan(_window())
    pane_coverage_band_strokes = [
        stroke for stroke in plan.strokes if stroke.phase in _BOX_PHASES
    ]
    pane_coverage_band_indices = [
        stroke.pane_coverage_band_index for stroke in pane_coverage_band_strokes
    ]
    assert pane_coverage_band_indices == sorted(pane_coverage_band_indices)
    first_pane_coverage_band = [
        stroke
        for stroke in pane_coverage_band_strokes
        if stroke.pane_coverage_band_index == 0
    ]
    assert {stroke.contact_region_id for stroke in first_pane_coverage_band} == {
        "pane.left",
        "pane.right",
    }
    for pane_coverage_band in sorted(
        {stroke.pane_coverage_band_index for stroke in pane_coverage_band_strokes}
    ):
        strokes = [
            stroke
            for stroke in pane_coverage_band_strokes
            if stroke.pane_coverage_band_index == pane_coverage_band
        ]
        assert {stroke.contact_region_id for stroke in strokes} == {
            "pane.left",
            "pane.right",
        }


def test_a_pane_coverage_band_is_finished_before_the_next_one_starts() -> None:
    plan = _planner().plan(_window())
    last_index = -1
    for pane_coverage_band in sorted(
        {s.pane_coverage_band_index for s in plan.strokes if s.phase in _BOX_PHASES}
    ):
        indices = [
            s.stroke_index
            for s in plan.strokes
            if s.phase in _BOX_PHASES
            and s.pane_coverage_band_index == pane_coverage_band
        ]
        assert min(indices) > last_index
        last_index = max(indices)


def test_corner_scrubs_come_after_every_pane_coverage_band() -> None:
    plan = _planner().plan(_window())
    scrub_indices = [
        s.stroke_index
        for s in plan.strokes
        if s.phase is CleaningStrokePhase.TOP_CORNER_SCRUB
    ]
    box_stroke_indices = [
        s.stroke_index for s in plan.strokes if s.phase in _BOX_PHASES
    ]
    assert scrub_indices
    assert min(scrub_indices) > max(box_stroke_indices)


def test_every_stroke_stays_inside_the_window() -> None:
    window = _window()
    plan = _planner().plan(window)
    for stroke in plan.strokes:
        assert 0.0 <= stroke.start.x_m <= window.width_m
        assert 0.0 <= stroke.end.x_m <= window.width_m
        assert 0.0 <= stroke.start.y_m <= window.height_m + 0.1
        assert 0.0 <= stroke.end.y_m <= window.height_m + 0.1


def test_measured_coverage_meets_the_minimum() -> None:
    window = _window()
    planner = _planner()
    plan = planner.plan(window)
    assert planner.measured_pane_coverage_ratio(window, plan.strokes) >= 0.80


def test_observed_contact_sweeps_the_same_glass() -> None:
    window = _window()
    planner = _planner()
    plan = planner.plan(window)
    points: list[PanePoint] = []
    for stroke in plan.strokes:
        if not stroke.pane_coverage_credit:
            continue
        for index in range(21):
            points.append(
                PanePoint(
                    x_m=stroke.start.x_m
                    + (stroke.end.x_m - stroke.start.x_m) * index / 20,
                    y_m=stroke.start.y_m
                    + (stroke.end.y_m - stroke.start.y_m) * index / 20,
                )
            )
    assert (
        planner.swept_pane_coverage_ratio(
            window, tuple(points), samples_across=32, samples_up=32
        )
        >= 0.80
    )


def test_unreachable_upper_glass_is_refused_not_swept() -> None:
    with pytest.raises(ValueError, match="reachable window cannot contain"):
        _planner().plan(_window(), reachable_lower_y_m=1.30)
