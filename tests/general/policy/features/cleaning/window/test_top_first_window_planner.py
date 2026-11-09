"""The cleaning order is window-wide and top-first, not pane-first."""

from __future__ import annotations

import pytest

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeRegion,
    CreditedSegment,
    CreditedStrokeSweep,
    ExteriorMemberInterval,
    FrameRegion,
    WindowGeometry,
    WindowPanelGeometry,
    WindowWallReturn,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.wall_returns import (
    LaneEnvelope,
    member_swept_fraction,
    place_region_lanes,
)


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


def _sweep(
    stroke: CleaningStroke, points: list[PanePoint], width_m: float = 0.12
) -> CreditedStrokeSweep:
    return CreditedStrokeSweep(
        stroke=stroke,
        segments=tuple(
            CreditedSegment(start=start, end=end, engaged_width_m=width_m)
            for start, end in zip(points, points[1:], strict=False)
        ),
    )


def _along(stroke: CleaningStroke, count: int = 21) -> list[PanePoint]:
    return [
        PanePoint(
            x_m=stroke.start.x_m
            + (stroke.end.x_m - stroke.start.x_m) * index / (count - 1),
            y_m=stroke.start.y_m
            + (stroke.end.y_m - stroke.start.y_m) * index / (count - 1),
        )
        for index in range(count)
    ]


def test_a_run_that_sweeps_every_planned_stroke_is_credited_like_the_plan() -> None:
    window = _window()
    planner = _planner()
    plan = planner.plan(window)
    sweeps = tuple(_sweep(stroke, _along(stroke)) for stroke in plan.strokes)

    credited = planner.credited_pane_coverage_ratio(
        window, sweeps, samples_across=32, samples_up=32
    )

    assert credited >= 0.80
    assert credited == pytest.approx(
        planner.measured_pane_coverage_ratio(
            window, plan.strokes, samples_across=32, samples_up=32
        )
    )


def test_an_isolated_contact_credits_nothing() -> None:
    planner = _planner()
    plan = planner.plan(_window())
    glass = next(stroke for stroke in plan.strokes if stroke.pane_coverage_credit)
    lone = _sweep(glass, [glass.start])

    assert planner.stroke_credit_ratio(lone) == 0.0
    assert planner.credited_pane_coverage_ratio(_window(), (lone,)) == 0.0


def test_contact_off_the_planned_stroke_is_not_its_coverage() -> None:
    """Glass swept 0.5 m below the stroke is not coverage of that stroke."""
    planner = _planner()
    plan = planner.plan(_window())
    glass = next(stroke for stroke in plan.strokes if stroke.pane_coverage_credit)
    shifted = [PanePoint(x_m=point.x_m, y_m=point.y_m - 0.5) for point in _along(glass)]

    assert planner.stroke_credit_ratio(_sweep(glass, shifted)) == 0.0
    assert planner.stroke_credit_ratio(_sweep(glass, _along(glass))) > 0.9


def test_the_swath_is_the_engaged_width_not_the_carrier() -> None:
    """A 5 mm hold engages 0.071 m of the 0.12 m footprint (cleaning ADR 08)."""
    planner = _planner()
    glass = CleaningStroke(
        stroke_index=0,
        phase=CleaningStrokePhase.UPPER_BOX,
        contact_region_id="window.test",
        start=PanePoint(x_m=0.2, y_m=0.8),
        end=PanePoint(x_m=1.0, y_m=0.8),
        nominal_scale_m=0.8,
    )

    held = planner.stroke_credit_ratio(_sweep(glass, _along(glass), width_m=0.071))

    assert held == pytest.approx((0.071 - 0.010) / (0.12 - 0.010), abs=0.05)


def test_unreachable_upper_glass_is_refused_not_swept() -> None:
    with pytest.raises(ValueError, match="reachable window cannot contain"):
        _planner().plan(_window(), reachable_lower_y_m=1.30)


ENVELOPE = LaneEnvelope()


def _west_stile() -> FrameRegion:
    return FrameRegion(
        region_id="window.test.frame.west",
        contact_region=CleaningStrokeRegion.FRAME_STILE,
        lower_x_m=-0.11,
        upper_x_m=0.0,
        lower_y_m=-0.11,
        upper_y_m=1.54,
        proud_of_glass_m=0.0225,
    )


def _west_reveal() -> WindowWallReturn:
    return WindowWallReturn(
        return_id="window.test.reveal.west",
        lower_x_m=-0.11,
        upper_x_m=-0.06,
        lower_y_m=-0.11,
        upper_y_m=1.54,
        exterior_depth_m=0.10,
    )


def _lintel() -> WindowWallReturn:
    return WindowWallReturn(
        return_id="window.test.lintel",
        lower_x_m=-0.19,
        upper_x_m=1.502,
        lower_y_m=1.54,
        upper_y_m=1.70,
        exterior_depth_m=0.25,
    )


def _place(
    region: FrameRegion, returns: tuple[WindowWallReturn, ...]
) -> tuple[tuple[PanePoint, PanePoint], ...]:
    return place_region_lanes(
        region,
        along=(region.lower_y_m, region.upper_y_m),
        cross=(region.lower_x_m, region.upper_x_m),
        cross_span_m=0.38,
        along_span_m=0.12,
        overlap_ratio=0.20,
        reachable_lower_y_m=0.0,
        wall_returns=returns,
        envelope=ENVELOPE,
    )


def test_an_edge_lane_moves_inboard_until_the_head_clears_the_return() -> None:
    lanes = _place(_west_stile(), (_west_reveal(),))

    assert len(lanes) == 1
    start, end = lanes[0]
    expected = -0.06 + ENVELOPE.half_span_m + ENVELOPE.clearance_m
    assert start.x_m == end.x_m
    assert start.x_m == expected
    # The bed's end still reaches the 110 mm stile from that lane.
    assert start.x_m - 0.38 / 2.0 < 0.0


def test_a_lintel_shortens_the_stroke_by_the_heads_reach() -> None:
    lanes = _place(_west_stile(), (_west_reveal(), _lintel()))

    assert len(lanes) == 1
    start, _end = lanes[0]
    assert start.y_m == 1.54 - ENVELOPE.half_reach_m - ENVELOPE.along_clearance_m


def test_a_return_that_spans_the_whole_lane_leaves_no_lane() -> None:
    across = WindowWallReturn(
        return_id="window.test.reveal.across",
        lower_x_m=-0.20,
        upper_x_m=0.20,
        lower_y_m=-0.11,
        upper_y_m=1.54,
        exterior_depth_m=0.10,
    )

    assert _place(_west_stile(), (across,)) == ()


def test_a_member_wider_than_the_brush_keeps_its_centre_lane() -> None:
    mullion = FrameRegion(
        region_id="window.test.mullion",
        contact_region=CleaningStrokeRegion.FRAME_MULLION,
        lower_x_m=0.40,
        upper_x_m=0.50,
        lower_y_m=0.0,
        upper_y_m=1.43,
        proud_of_glass_m=0.0225,
    )

    lanes = _place(mullion, (_west_reveal(), _lintel()))

    assert len(lanes) == 1
    assert lanes[0][0].x_m == 0.45


def _segment(x_m: float, lower_y_m: float, upper_y_m: float) -> CreditedSegment:
    return CreditedSegment(
        start=PanePoint(x_m=x_m, y_m=lower_y_m),
        end=PanePoint(x_m=x_m, y_m=upper_y_m),
        engaged_width_m=0.05,
    )


def _stile_region() -> FrameRegion:
    return FrameRegion(
        region_id="window.test.frame.west",
        contact_region=CleaningStrokeRegion.FRAME_STILE,
        lower_x_m=-0.11,
        upper_x_m=0.0,
        lower_y_m=0.0,
        upper_y_m=1.54,
        proud_of_glass_m=0.0225,
    )


def test_a_side_pass_credits_only_the_member_width_it_covers() -> None:
    fraction = member_swept_fraction(
        _stile_region(),
        (_segment(0.16, 0.0, 1.54),),
        brush_span_m=0.5124,
        brush_height_m=0.12,
    )

    # The brush reaches u [-0.0962, 0.4162]; the stile is covered to -0.0962.
    assert fraction == pytest.approx(0.0962 / 0.11)


def test_a_pass_that_covers_part_of_the_member_height_credits_part() -> None:
    part = member_swept_fraction(
        _stile_region(),
        (_segment(0.16, 0.0, 0.77),),
        brush_span_m=0.5124,
        brush_height_m=0.12,
    )

    # The brush's half height reaches 60 mm past the stroke's lower end.
    covered_height_m = 0.77 + 0.06
    assert part == pytest.approx(0.0962 * covered_height_m / (0.11 * 1.54))


def test_overlapping_passes_do_not_credit_twice() -> None:
    once = member_swept_fraction(
        _stile_region(),
        (_segment(0.16, 0.0, 1.54),),
        brush_span_m=0.5124,
        brush_height_m=0.12,
    )
    twice = member_swept_fraction(
        _stile_region(),
        (_segment(0.16, 0.0, 1.54), _segment(0.16, 0.0, 1.54)),
        brush_span_m=0.5124,
        brush_height_m=0.12,
    )

    assert twice == pytest.approx(once)
