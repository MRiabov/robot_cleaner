"""A stroke is judged on its own waypoint record, and the reward is windowed."""

from __future__ import annotations

from math import pi

import pytest

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
)
from robot_cleaner.policy.features.cleaning.window.records import (
    StrokeAttempt,
    StrokeCreditRule,
    StrokePredicate,
    WaypointRefusal,
    WindowStrokeResult,
    WindowWaypointResult,
    next_uncredited_strokes,
    reward_sequence,
)
from robot_cleaner.simulation.models import ActuatorId, BrushCarrierPose


def test_the_reward_window_scores_the_plans_worked_example() -> None:
    """The cleaning pass plan's table, strokes 1..10 renumbered from 0."""
    attempts = [
        StrokeAttempt(stroke_index=index - 1, credited=True)
        for index in (1, 8, 10, 5, 4, 3, 7)
    ]

    assert reward_sequence(attempts) == (1, 0, 0, 1, 1, 1, 1)


def test_a_failed_attempt_earns_nothing_and_does_not_move_the_frontier() -> None:
    attempts = [
        StrokeAttempt(stroke_index=0, credited=False),
        StrokeAttempt(stroke_index=5, credited=True),
        StrokeAttempt(stroke_index=0, credited=True),
        StrokeAttempt(stroke_index=5, credited=True),
    ]

    assert reward_sequence(attempts) == (0, 0, 1, 1)


def test_the_reward_window_is_the_first_five_uncredited_strokes_in_plan_order() -> None:
    assert next_uncredited_strokes(range(12), ()) == (0, 1, 2, 3, 4)
    assert next_uncredited_strokes(range(12), {0, 1, 2}) == (3, 4, 5, 6, 7)
    # A hole pins the window: crediting past stroke 0 does not move it.
    assert next_uncredited_strokes(range(12), {5, 6, 7}) == (0, 1, 2, 3, 4)
    assert next_uncredited_strokes(range(3), ()) == (0, 1, 2)
    # A plan cut for a diagnostic keeps its own stroke order.
    assert next_uncredited_strokes(range(5, 12), ()) == (5, 6, 7, 8, 9)


def _waypoint(
    index: int,
    *,
    gap_m: float = 0.0712,
    error_m: float = 0.005,
    tips: int = 3,
    residual_n_m: float = 6.0,
    refusal: WaypointRefusal | None = None,
) -> WindowWaypointResult:
    held = max(0.0, 0.0762 - gap_m)
    return WindowWaypointResult(
        stroke_index=0,
        waypoint_index=index,
        planned=PanePoint(x_m=0.1 * index, y_m=1.0),
        simulation_time_s=float(index),
        carrier_point=PanePoint(x_m=0.1 * index, y_m=1.0 + error_m),
        carrier_gap_m=gap_m,
        held_compression_m=held,
        engaged_width_m=0.071,
        in_plane_error_m=error_m,
        engaged_tip_count=tips,
        effort_residual={ActuatorId.MAST_ELEVATION: residual_n_m},
        head_speed_m_s=0.001,
        accepted=refusal is None,
        refusal=refusal,
    )


def test_a_stroke_held_at_the_design_gap_meets_all_five_predicates() -> None:
    rule = StrokeCreditRule()
    waypoints = [_waypoint(index) for index in range(4)]

    assert rule.failed_predicates(waypoints) == ()
    assert len(rule.credited_segments(waypoints)) == 3


@pytest.mark.parametrize(
    ("waypoint", "predicate"),
    [
        (_waypoint(3, gap_m=0.080), StrokePredicate.CARRIED),
        (_waypoint(3, tips=0), StrokePredicate.CARRIED),
        (_waypoint(3, residual_n_m=0.1), StrokePredicate.SEATED),
        (
            _waypoint(3, refusal=WaypointRefusal.OUTSIDE_STROKE_ENVELOPE),
            StrokePredicate.COMPLETE,
        ),
    ],
)
def test_one_bad_waypoint_fails_its_predicate(
    waypoint: WindowWaypointResult, predicate: StrokePredicate
) -> None:
    waypoints = [_waypoint(index) for index in range(3)] + [waypoint]

    assert predicate in StrokeCreditRule().failed_predicates(waypoints)


def test_an_off_plan_waypoint_reports_its_distance_without_failing_the_stroke() -> None:
    """ON_PLAN reports; the footprint credits (cleaning ADR 12)."""
    rule = StrokeCreditRule()
    waypoints = [_waypoint(index) for index in range(3)] + [_waypoint(3, error_m=0.05)]
    stroke = CleaningStroke(
        stroke_index=0,
        phase=CleaningStrokePhase.FRAME_PASS,
        contact_region_id="window.test.frame.top",
        start=PanePoint(x_m=0.0, y_m=1.0),
        end=PanePoint(x_m=0.3, y_m=1.0),
        nominal_scale_m=0.1,
    )

    result = WindowStrokeResult.judge(
        stroke,
        waypoints,
        rule,
        credit_ratio=1.0,
        segments=rule.credited_segments(waypoints),
    )

    assert waypoints[-1].in_plane_error_m == pytest.approx(0.05)
    assert StrokePredicate.ON_PLAN not in result.failed_predicates
    assert result.credited


def test_a_refused_waypoint_breaks_the_swept_segment() -> None:
    """Continuous: a segment never spans a refused waypoint."""
    rule = StrokeCreditRule()
    waypoints = [
        _waypoint(0),
        _waypoint(1, refusal=WaypointRefusal.OUTSIDE_JOINT_TRAVEL),
        _waypoint(2),
        _waypoint(3),
    ]

    assert StrokePredicate.CONTINUOUS in rule.failed_predicates(waypoints)
    segments = rule.credited_segments(waypoints)
    assert len(segments) == 1
    assert segments[0].start.x_m == pytest.approx(0.2)


def _carrier(face: tuple[float, float, float]) -> BrushCarrierPose:
    return BrushCarrierPose(
        axis_point=(0.0, 0.0, 0.0),
        axis_direction=(1.0, 0.0, 0.0),
        face_direction=face,
        root_radius_m=0.0508,
        half_arc_rad=pi / 4.0,
        half_length_m=0.18,
    )


def test_the_carrier_meets_a_square_pane_on_its_arc() -> None:
    """A pane square to the face meets the carrier at its arc's middle."""
    point, clearance = _carrier((0.0, 1.0, 0.0)).closest_point_to_plane(
        (0.0, 0.2, 0.0), (0.0, -1.0, 0.0)
    )

    assert clearance == pytest.approx(0.2 - 0.0508)
    assert point[1] == pytest.approx(0.0508)


def test_a_pane_past_the_arc_meets_the_carrier_at_its_edge() -> None:
    """Tilted 60 degrees off the face, the nearest carrier point is the edge."""
    tilted = (0.0, 0.5, 0.8660254037844386)
    _, clearance = _carrier(tilted).closest_point_to_plane(
        (0.0, 0.2, 0.0), (0.0, -1.0, 0.0)
    )

    # The edge sits 15 degrees past square: 0.0508 * cos(15 degrees) toward it.
    assert clearance == pytest.approx(0.2 - 0.0508 * 0.9659258, abs=1e-6)
