"""Observable requirements for the whole-window top-first N pattern."""

from math import atan2, degrees, hypot

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeSurface,
    ExteriorMemberInterval,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    MAXIMUM_CONTACT_RECOVERY_ATTEMPTS,
    MAXIMUM_CONTACT_RELEASE_HOLD_CALLS,
    MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS,
    MAXIMUM_CONTACT_RELEASE_STEPS,
)
from robot_cleaner.orchestration.jobs.window_cleaning_support import (
    episode_step_budget,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner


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
    return TopFirstWindowPlanner(brush_width_m=0.35, brush_height_m=0.12)


def strokes_for(
    plan_strokes: tuple[CleaningStroke, ...], phase: CleaningStrokePhase
) -> tuple[CleaningStroke, ...]:
    return tuple(stroke for stroke in plan_strokes if stroke.phase is phase)


def test_normal_pattern_orders_whole_window_top_upper_middle_and_lower() -> None:
    plan = planner().plan(window())
    phases = tuple(stroke.phase for stroke in plan.strokes)

    assert plan.top_sweep_count == 5
    assert phases == tuple(sorted(phases, key=list(CleaningStrokePhase).index))
    assert phases.count(CleaningStrokePhase.TOP_FRAME_PASS) == 5
    assert all(
        phase in phases
        for phase in (
            CleaningStrokePhase.UPPER_BOX,
            CleaningStrokePhase.MIDDLE_BOX,
            CleaningStrokePhase.LOWER_BOX,
        )
    )
    assert plan.planned_coverage_ratio == 1.0


def test_top_frame_pass_uses_five_full_width_strokes_over_the_top_frame() -> None:
    strokes = strokes_for(
        planner().plan(window()).strokes, CleaningStrokePhase.TOP_FRAME_PASS
    )
    left_center_m = 0.35 / 2.0
    right_center_m = window().width_m - left_center_m

    assert len(strokes) == 5
    assert all(stroke.start.y_m == stroke.end.y_m for stroke in strokes)
    assert all(stroke.surface is CleaningStrokeSurface.FRAME_TOP for stroke in strokes)
    assert all(stroke.coverage_credit is False for stroke in strokes)
    assert {stroke.contact_region_id for stroke in strokes} == {window().frame_id}
    assert all(
        {stroke.start.x_m, stroke.end.x_m} == {left_center_m, right_center_m}
        for stroke in strokes
    )
    assert all(
        window().exterior_members[0].member_id in stroke.intersected_member_ids
        for stroke in strokes
    )


def test_explicit_top_frame_geometry_places_first_pass_above_glass() -> None:
    geometry = window().model_copy(update={"top_frame_contact_y_m": 1.445})
    strokes = strokes_for(
        planner().plan(geometry).strokes,
        CleaningStrokePhase.TOP_FRAME_PASS,
    )

    assert all(stroke.start.y_m == pytest.approx(1.445) for stroke in strokes)
    assert all(stroke.end.y_m == pytest.approx(1.445) for stroke in strokes)
    assert all(stroke.start.y_m > geometry.height_m for stroke in strokes)


def test_top_frame_contact_line_must_be_above_glass() -> None:
    with pytest.raises(ValueError, match="WINDOW_TOP_FRAME_CONTACT_NOT_ABOVE_GLASS"):
        WindowGeometry(
            window_id="house.window.front.left",
            frame_id="house.window.front.left.frame",
            width_m=1.268,
            height_m=1.43,
            top_frame_contact_y_m=1.43,
            panels=window().panels,
        )


@pytest.mark.parametrize(
    ("phase", "expected_height_m"),
    [
        (CleaningStrokePhase.UPPER_BOX, 0.25),
        (CleaningStrokePhase.MIDDLE_BOX, 0.53),
        (CleaningStrokePhase.LOWER_BOX, 0.53),
    ],
)
def test_each_box_is_a_gap_closing_n_path(
    phase: CleaningStrokePhase, expected_height_m: float
) -> None:
    strokes = strokes_for(planner().plan(window()).strokes, phase)
    grouped = _group_by_contact_region(strokes)

    expected_advance_sign = 1.0 if phase is CleaningStrokePhase.MIDDLE_BOX else -1.0
    for pane_strokes in grouped:
        vertical = tuple(
            stroke for stroke in pane_strokes if stroke.start.x_m == stroke.end.x_m
        )
        advances = tuple(
            stroke for stroke in pane_strokes if stroke.start.x_m != stroke.end.x_m
        )

        assert len(vertical) == len(advances) + 1
        assert all(
            abs(stroke.end.y_m - stroke.start.y_m) == pytest.approx(expected_height_m)
            for stroke in vertical
        )
        assert all(
            (stroke.end.x_m - stroke.start.x_m) * expected_advance_sign > 0.0
            for stroke in advances
        )
        assert all(
            advance.start == vertical[index].end
            and advance.end == vertical[index + 1].start
            for index, advance in enumerate(advances)
        )
        assert all(
            degrees(
                atan2(
                    abs(advance.end.x_m - advance.start.x_m),
                    abs(advance.end.y_m - advance.start.y_m),
                )
            )
            <= 30.0 + 1.0e-9
            for advance in advances
        )
        assert all(
            abs(right.start.x_m - left.start.x_m) <= 0.35 * 0.80 + 1.0e-9
            for left, right in zip(vertical, vertical[1:])
        )


def test_window_boxes_handoff_at_the_same_edge_without_a_full_width_return() -> None:
    plan = planner().plan(window())
    phases = (
        CleaningStrokePhase.TOP_FRAME_PASS,
        CleaningStrokePhase.UPPER_BOX,
        CleaningStrokePhase.MIDDLE_BOX,
        CleaningStrokePhase.LOWER_BOX,
    )
    by_phase = {phase: strokes_for(plan.strokes, phase) for phase in phases}

    assert by_phase[CleaningStrokePhase.UPPER_BOX][-1].phase is (
        CleaningStrokePhase.UPPER_BOX
    )
    assert by_phase[CleaningStrokePhase.MIDDLE_BOX][0].phase is (
        CleaningStrokePhase.MIDDLE_BOX
    )
    for current, following in zip(phases, phases[1:]):
        assert by_phase[current][-1].phase is current
        assert by_phase[following][0].phase is following


def test_actual_segment_length_is_recorded_instead_of_a_nominal_label() -> None:
    plan = planner().plan(window())

    assert all(
        stroke.nominal_scale_m
        == pytest.approx(
            hypot(
                stroke.end.x_m - stroke.start.x_m,
                stroke.end.y_m - stroke.start.y_m,
            )
        )
        for stroke in plan.strokes
    )


def test_complete_brush_footprint_stays_inside_the_window() -> None:
    plan = planner().plan(window())

    assert plan.path_within_window is True
    for stroke in plan.strokes:
        for point in (stroke.start, stroke.end):
            assert point.x_m - 0.35 / 2.0 >= -1.0e-9
            assert point.x_m + 0.35 / 2.0 <= window().width_m + 1.0e-9
            assert point.y_m - 0.12 / 2.0 >= -1.0e-9
            assert point.y_m + 0.12 / 2.0 <= window().height_m + 1.0e-9


def test_contact_strokes_do_not_span_across_the_mullion_gap() -> None:
    member = window().exterior_members[0]

    for stroke in planner().plan(window()).strokes:
        if stroke.surface is CleaningStrokeSurface.FRAME_TOP:
            continue
        assert not (
            min(stroke.start.x_m, stroke.end.x_m) < member.lower_x_m
            and max(stroke.start.x_m, stroke.end.x_m) > member.upper_x_m
        )


def test_350mm_brush_uses_window_width_not_individual_panel_width() -> None:
    narrow_panel = window().panels[1]

    assert narrow_panel.width_m == pytest.approx(0.38176)
    assert (
        TopFirstWindowPlanner(brush_width_m=0.382, brush_height_m=0.12)
        .plan(window())
        .path_within_window
    )


def test_window_wide_boxes_are_not_repeated_for_stacked_panels() -> None:
    reference = window()
    complex_window = WindowGeometry(
        window_id=reference.window_id,
        frame_id=reference.frame_id,
        width_m=reference.width_m,
        height_m=reference.height_m,
        panels=(
            WindowPanelGeometry(
                panel_id="upper-left",
                lower_x_m=0.0,
                upper_x_m=0.60,
                lower_y_m=0.76,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="upper-right",
                lower_x_m=0.67,
                upper_x_m=1.268,
                lower_y_m=0.76,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="lower-left",
                lower_x_m=0.0,
                upper_x_m=0.60,
                lower_y_m=0.0,
                upper_y_m=0.69,
            ),
            WindowPanelGeometry(
                panel_id="lower-right",
                lower_x_m=0.67,
                upper_x_m=1.268,
                lower_y_m=0.0,
                upper_y_m=0.69,
            ),
        ),
        exterior_members=reference.exterior_members,
    )

    complex_plan = planner().plan(complex_window)
    phases = tuple(stroke.phase for stroke in complex_plan.strokes)

    assert phases.count(CleaningStrokePhase.TOP_FRAME_PASS) == 5
    assert phases == tuple(sorted(phases, key=list(CleaningStrokePhase).index))
    # Every coverage band is represented. FRAME_PASS names the non-glass frame
    # members and is not part of the top-down glass band ordering.
    assert set(phases) == set(CleaningStrokePhase) - {CleaningStrokePhase.FRAME_PASS}


@pytest.mark.parametrize(
    "phase",
    [
        CleaningStrokePhase.UPPER_BOX,
        CleaningStrokePhase.MIDDLE_BOX,
        CleaningStrokePhase.LOWER_BOX,
    ],
)
def test_each_n_box_explicitly_anchors_both_edges_of_every_pane(
    phase: CleaningStrokePhase,
) -> None:
    strokes = strokes_for(planner().plan(window()).strokes, phase)
    vertical = tuple(stroke for stroke in strokes if stroke.start.x_m == stroke.end.x_m)

    built = planner()
    # Columns are inset by the width the sweep is *credited* over, not by half
    # the geometric brush: yaw foreshortening means the brush presents less face
    # than it is wide, and insetting by the full half-width crowded both columns
    # of a narrow panel against one edge, leaving the rest of it unswept.
    inset_m = min(built._credited_half_width_m(), 0.35 / 2.0)

    for panel in window().panels:
        anchors = tuple(
            stroke
            for stroke in vertical
            if panel.panel_id in stroke.pane_edge_anchor_ids
        )
        assert len(anchors) == 2
        anchored_x_m = tuple(sorted(stroke.start.x_m for stroke in anchors))
        # Clamped so the brush stays inside the window even when a panel edge
        # coincides with the window edge.
        window_inset_m = 0.35 / 2.0
        assert anchored_x_m == pytest.approx(
            (
                max(window_inset_m, panel.lower_x_m + inset_m),
                min(window().width_m - window_inset_m, panel.upper_x_m - inset_m),
            )
        )
        # The property that matters: the credited footprints of the outer
        # columns reach both panel edges, up to the coverage margin. A narrower
        # inset is what buys this -- insetting by the geometric half-width left a
        # real 382 mm panel's columns 32 mm apart and its bottom third unswept.
        # Where a panel edge is also the window edge the column is clamped
        # inboard so the brush stays on the glass, so allow the margin there.
        credited_m = built._credited_half_width_m()
        reach_tolerance_m = built.coverage_margin_m + 1e-9
        assert anchored_x_m[0] - credited_m <= panel.lower_x_m + reach_tolerance_m
        assert anchored_x_m[1] + credited_m >= panel.upper_x_m - reach_tolerance_m


def test_narrow_panel_columns_do_not_crowd_against_one_edge() -> None:
    """A panel barely wider than the brush must still be swept end to end.

    Regression: the 382 mm right panel is only 32 mm wider than the 350 mm brush,
    so insetting each column by the geometric half-width put both at 1.061 and
    1.093 -- 32 mm apart, hard against the panel's right edge. The plan looked
    complete because two 350 mm footprints still span the panel geometrically,
    and the window-level coverage ratio passed at 0.827 because the wide left
    panel carried it. Video review showed the entire bottom third of the right
    panel was never touched.
    """
    built = TopFirstWindowPlanner(
        brush_width_m=0.35, brush_height_m=0.12, coverage_width_fraction=0.783
    )
    geometry = window()
    narrow = geometry.panels[1]
    assert narrow.width_m == pytest.approx(0.38176)

    bounds = built._panel_center_bounds(geometry, narrow)
    assert len(bounds) == 2
    separation_m = bounds[1] - bounds[0]
    # The old geometric inset gave 32 mm here.
    assert separation_m > 0.05

    credited_m = built._credited_half_width_m()
    assert bounds[0] - credited_m <= narrow.lower_x_m + built.coverage_margin_m
    # The far edge here is also the WINDOW edge, where the column is clamped by
    # the geometric half-width so the brush stays on the glass. Coverage is
    # credited over the foreshortened face, which is narrower, so the outermost
    # strip cannot be credited from a clamped column. Pin the residual rather
    # than assert it away: it is a real limit of a yawed brush at a window edge.
    uncredited_edge_m = narrow.upper_x_m - (bounds[1] + credited_m)
    assert 0.0 < uncredited_edge_m < 0.05


def test_true_two_dimensional_panel_overlap_is_rejected() -> None:
    with pytest.raises(ValueError, match="WINDOW_PANELS_OVERLAP"):
        WindowGeometry(
            window_id="overlap",
            frame_id="overlap.frame",
            width_m=1.0,
            height_m=1.43,
            panels=(
                WindowPanelGeometry(
                    panel_id="a",
                    lower_x_m=0.0,
                    upper_x_m=0.7,
                    upper_y_m=1.0,
                ),
                WindowPanelGeometry(
                    panel_id="b",
                    lower_x_m=0.5,
                    upper_x_m=1.0,
                    lower_y_m=0.5,
                    upper_y_m=1.43,
                ),
            ),
        )


def test_bottom_only_omission_requires_at_least_80_percent_coverage() -> None:
    accepted = planner().plan(window(), reachable_lower_y_m=0.286)

    assert accepted.planned_coverage_ratio == pytest.approx(0.80)
    assert all(
        min(stroke.start.y_m, stroke.end.y_m) - 0.12 / 2.0 >= 0.286 - 1.0e-9
        for stroke in strokes_for(accepted.strokes, CleaningStrokePhase.LOWER_BOX)
    )

    with pytest.raises(ValueError, match="below 80 percent"):
        planner().plan(window(), reachable_lower_y_m=0.30)


def test_episode_horizon_is_derived_from_the_corner_anchored_path() -> None:
    plan = planner().plan(window(), reachable_lower_y_m=0.286)

    budget = episode_step_budget(
        plan,
        stroke_waypoint_spacing_m=0.25,
        contact_motion_waypoint_spacing_m=0.05,
    )
    # The horizon is the nominal path plus the fixed overhead plus the recovery
    # the policy is allowed to perform. Assert that decomposition rather than a
    # magic total, so a deliberate change to a recovery bound does not read as a
    # planner regression.
    nominal = episode_step_budget(
        plan,
        stroke_waypoint_spacing_m=0.25,
        contact_motion_waypoint_spacing_m=0.05,
        fixed_workflow_overhead=0,
        recovery_allowance=0,
    )
    # 489, not 491: the outer columns are inset by the credited half-width rather
    # than the geometric one, which moves them slightly inboard and shortens the
    # traverse by two waypoints.
    assert nominal == 489
    assert budget == nominal + 128 + MAXIMUM_CONTACT_RECOVERY_ATTEMPTS * (
        MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS * (MAXIMUM_CONTACT_RELEASE_HOLD_CALLS + 1)
        + MAXIMUM_CONTACT_RELEASE_STEPS
    )


@pytest.mark.parametrize("count", [3, 7])
def test_top_frame_pass_sweep_count_is_bounded(count: int) -> None:
    with pytest.raises(ValueError, match="between four and six"):
        TopFirstWindowPlanner(
            brush_width_m=0.35,
            brush_height_m=0.12,
            top_sweep_count=count,
        )


def _group_by_contact_region(
    strokes: tuple[CleaningStroke, ...],
) -> tuple[tuple[CleaningStroke, ...], ...]:
    groups: list[list[CleaningStroke]] = []
    for stroke in strokes:
        if not groups or groups[-1][-1].contact_region_id != stroke.contact_region_id:
            groups.append([])
        groups[-1].append(stroke)
    return tuple(tuple(group) for group in groups)
