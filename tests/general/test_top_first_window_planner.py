"""Observable requirements for the panel-aware top-first cleaning pattern."""

import pytest

from robot_cleaner.domain.cleaning import (
    CleaningStrokePhase,
    ExteriorMemberInterval,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.window_coverage import TopFirstWindowPlanner


def window() -> WindowGeometry:
    return WindowGeometry(
        window_id="house.window.front.left",
        frame_id="house.window.front.left.frame",
        width_m=1.268,
        height_m=1.43,
        panels=(
            WindowPanelGeometry(
                panel_id="house.window.front.left.pane",
                lower_x_m=0.0,
                upper_x_m=0.81124,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="house.window.front.left.pane.column.1",
                lower_x_m=0.88624,
                upper_x_m=1.268,
                upper_y_m=1.43,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(
                member_id="house.window.front.left.mullion.center",
                lower_x_m=0.81124,
                upper_x_m=0.88624,
            ),
        ),
    )


def planner() -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(brush_width_m=0.38, brush_height_m=0.12)


def test_normal_pattern_finishes_every_top_phase_before_descending() -> None:
    plan = planner().plan(window())
    phases = [stroke.phase for stroke in plan.strokes]
    first_body = phases.index(CleaningStrokePhase.DESCENDING_BODY)

    assert plan.top_sweep_count == 5
    assert phases[:first_body].count(CleaningStrokePhase.TOP_CONDITIONING) == 10
    assert CleaningStrokePhase.TOP_ZIGZAG in phases[:first_body]
    assert CleaningStrokePhase.PANEL_TOP_REINFORCEMENT in phases[:first_body]
    assert set(phases[first_body:]) == {CleaningStrokePhase.DESCENDING_BODY}
    assert plan.planned_coverage_ratio == 1.0


def test_strokes_stay_inside_panels_and_never_cross_the_mullion() -> None:
    geometry = window()
    by_id = {panel.panel_id: panel for panel in geometry.panels}
    plan = planner().plan(geometry)

    assert plan.path_within_panels is True
    for stroke in plan.strokes:
        panel = by_id[stroke.panel_id]
        assert panel.lower_x_m <= stroke.start.x_m <= panel.upper_x_m
        assert panel.lower_x_m <= stroke.end.x_m <= panel.upper_x_m
        assert panel.lower_y_m <= stroke.start.y_m <= panel.upper_y_m
        assert panel.lower_y_m <= stroke.end.y_m <= panel.upper_y_m


def test_top_zigzags_use_25cm_scale_and_body_strokes_use_50_to_75cm() -> None:
    plan = planner().plan(window())
    top_zigzags = tuple(
        stroke
        for stroke in plan.strokes
        if stroke.phase is CleaningStrokePhase.TOP_ZIGZAG
    )
    body = tuple(
        stroke
        for stroke in plan.strokes
        if stroke.phase is CleaningStrokePhase.DESCENDING_BODY
    )

    assert top_zigzags
    assert all(stroke.nominal_scale_m == 0.25 for stroke in top_zigzags)
    assert body
    assert all(0.50 <= stroke.nominal_scale_m <= 0.75 for stroke in body)


def test_bottom_only_omission_requires_at_least_80_percent_coverage() -> None:
    accepted = planner().plan(window(), reachable_lower_y_m=0.286)

    assert accepted.planned_coverage_ratio == pytest.approx(0.80)
    assert all(
        min(stroke.start.y_m, stroke.end.y_m) >= 0.286
        for stroke in accepted.strokes
    )

    with pytest.raises(ValueError, match="below 80 percent"):
        planner().plan(window(), reachable_lower_y_m=0.30)


@pytest.mark.parametrize("count", [3, 7])
def test_top_conditioning_sweep_count_is_bounded(count: int) -> None:
    with pytest.raises(ValueError, match="between four and six"):
        TopFirstWindowPlanner(
            brush_width_m=0.38,
            brush_height_m=0.12,
            top_sweep_count=count,
        )
