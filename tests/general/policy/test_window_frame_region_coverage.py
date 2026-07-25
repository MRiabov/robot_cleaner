"""Observable requirements for full reachable-window coverage.

These pin the two properties that make coverage generic: every cleanable
surface -- glass and frame alike -- receives strokes, and the panel count does
not change the code path. A two-panel window and an irregular nine-panel one
are planned by the same primitive.
"""

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokePhase,
    CleaningStrokeSurface,
    FrameRegion,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner

STILE_WIDTH_M = 0.06
REVEAL_WIDTH_M = 0.05
LINTEL_HEIGHT_M = 0.12


SWEPT_FRAME_SURFACES = frozenset(
    (
        CleaningStrokeSurface.FRAME_STILE,
        CleaningStrokeSurface.FRAME_MULLION,
        CleaningStrokeSurface.REVEAL,
        CleaningStrokeSurface.LINTEL,
    )
)


def planner(
    frame_surfaces: frozenset[CleaningStrokeSurface] = SWEPT_FRAME_SURFACES,
) -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(
        brush_width_m=0.35, brush_height_m=0.12, frame_surfaces=frame_surfaces
    )


def frame_regions(
    window_id: str, width_m: float, height_m: float
) -> tuple[FrameRegion, ...]:
    """Stiles, reveals, and a lintel around one opening."""
    return (
        FrameRegion(
            region_id=f"{window_id}.frame.west",
            surface=CleaningStrokeSurface.FRAME_STILE,
            lower_x_m=0.0,
            upper_x_m=STILE_WIDTH_M,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.frame.east",
            surface=CleaningStrokeSurface.FRAME_STILE,
            lower_x_m=width_m - STILE_WIDTH_M,
            upper_x_m=width_m,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.reveal.west",
            surface=CleaningStrokeSurface.REVEAL,
            lower_x_m=-REVEAL_WIDTH_M,
            upper_x_m=0.0,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.lintel",
            surface=CleaningStrokeSurface.LINTEL,
            lower_x_m=-REVEAL_WIDTH_M,
            upper_x_m=width_m,
            lower_y_m=height_m,
            upper_y_m=height_m + LINTEL_HEIGHT_M,
        ),
    )


def grid_window(
    window_id: str,
    width_m: float,
    height_m: float,
    rows: tuple[int, ...],
    *,
    with_regions: bool = True,
) -> WindowGeometry:
    """Build a window whose rows may each hold a different number of panels.

    Rows are given top-down, so ``(2, 3, 4)`` is an irregular nine-panel window.
    """
    panels: list[WindowPanelGeometry] = []
    row_height_m = height_m / len(rows)
    for row_index, columns in enumerate(rows):
        upper_y_m = height_m - row_index * row_height_m
        lower_y_m = upper_y_m - row_height_m
        for column in range(columns):
            lower_x_m = width_m * column / columns
            upper_x_m = width_m * (column + 1) / columns
            panels.append(
                WindowPanelGeometry(
                    panel_id=f"{window_id}.pane.r{row_index}c{column}",
                    lower_x_m=lower_x_m + STILE_WIDTH_M / 2.0,
                    upper_x_m=upper_x_m - STILE_WIDTH_M / 2.0,
                    lower_y_m=lower_y_m + STILE_WIDTH_M / 2.0,
                    upper_y_m=upper_y_m - STILE_WIDTH_M / 2.0,
                )
            )
    return WindowGeometry(
        window_id=window_id,
        frame_id=f"{window_id}.frame",
        width_m=width_m,
        height_m=height_m,
        panels=tuple(panels),
        frame_regions=(
            frame_regions(window_id, width_m, height_m) if with_regions else ()
        ),
    )


@pytest.mark.parametrize(
    ("label", "width_m", "height_m", "rows", "expected_panels"),
    (
        ("two-panel", 1.268, 1.43, (2,), 2),
        ("four-panel", 2.40, 1.60, (2, 2), 4),
        ("irregular-nine-panel", 3.00, 2.10, (2, 3, 4), 9),
    ),
)
def test_every_panel_and_frame_region_receives_strokes(
    label: str,
    width_m: float,
    height_m: float,
    rows: tuple[int, ...],
    expected_panels: int,
) -> None:
    """No cleanable surface is skipped, whatever the panel layout."""
    window = grid_window(label, width_m, height_m, rows)
    assert len(window.panels) == expected_panels

    plan = planner().plan(window)
    touched = {stroke.contact_region_id for stroke in plan.strokes}

    assert {panel.panel_id for panel in window.panels} <= touched
    assert {region.region_id for region in window.frame_regions} <= touched


def test_frames_are_swept_before_any_glass() -> None:
    """Grit dislodged from a member must not fall onto cleaned glass."""
    plan = planner().plan(grid_window("ordering", 2.40, 1.60, (2, 2)))

    last_frame_index = max(
        stroke.stroke_index
        for stroke in plan.strokes
        if stroke.surface is not CleaningStrokeSurface.GLASS
    )
    first_glass_index = min(
        stroke.stroke_index
        for stroke in plan.strokes
        if stroke.surface is CleaningStrokeSurface.GLASS
    )

    assert last_frame_index < first_glass_index


def test_frame_regions_never_earn_glass_coverage_credit() -> None:
    """Frame strokes clean, but they are not glass area."""
    plan = planner().plan(grid_window("credit", 2.40, 1.60, (2, 2)))

    assert all(
        not stroke.coverage_credit
        for stroke in plan.strokes
        if stroke.surface is not CleaningStrokeSurface.GLASS
    )


def test_frame_pass_strokes_carry_their_own_surface_class() -> None:
    """Depth resolution keys off the surface, so it must survive planning."""
    plan = planner().plan(grid_window("surfaces", 2.40, 1.60, (2, 2)))
    frame_pass = tuple(
        stroke
        for stroke in plan.strokes
        if stroke.phase is CleaningStrokePhase.FRAME_PASS
    )

    assert frame_pass
    assert {stroke.surface for stroke in frame_pass} == {
        CleaningStrokeSurface.FRAME_STILE,
        CleaningStrokeSurface.REVEAL,
        CleaningStrokeSurface.LINTEL,
    }


def test_unauthorized_frame_surfaces_are_not_swept() -> None:
    """Reachability is scene-specific, so a surface can be declared and skipped.

    A zero-setback facade puts masonry within the compliant tool envelope of the
    reveals and lintel. The regions are still derived; they are simply not swept
    until measured clearance says they can be.
    """
    window = grid_window("gated", 2.40, 1.60, (2, 2))
    plan = planner(frozenset((CleaningStrokeSurface.FRAME_STILE,))).plan(window)

    swept = {
        stroke.surface
        for stroke in plan.strokes
        if stroke.phase is CleaningStrokePhase.FRAME_PASS
    }

    assert swept == {CleaningStrokeSurface.FRAME_STILE}
    assert window.frame_regions, "regions must still be derived from geometry"


def test_a_window_without_frame_regions_plans_glass_only() -> None:
    """Regions are additive: omitting them keeps the historical behaviour."""
    plan = planner().plan(
        grid_window("glass-only", 1.268, 1.43, (2,), with_regions=False)
    )

    assert all(
        stroke.phase is not CleaningStrokePhase.FRAME_PASS for stroke in plan.strokes
    )


@pytest.mark.parametrize(
    ("label", "width_m", "height_m", "rows"),
    (
        ("two-panel", 1.268, 1.43, (2,)),
        ("four-panel", 2.40, 1.60, (2, 2)),
        ("irregular-nine-panel", 3.00, 2.10, (2, 3, 4)),
    ),
)
def test_measured_glass_coverage_is_effectively_complete(
    label: str, width_m: float, height_m: float, rows: tuple[int, ...]
) -> None:
    """Coverage is measured from the swept path, not assumed from geometry."""
    window = grid_window(label, width_m, height_m, rows)
    active = planner()
    plan = active.plan(window)

    measured = active.measured_coverage_ratio(window, plan.strokes)

    assert measured >= 0.98


def test_measured_coverage_reports_nothing_for_an_empty_path() -> None:
    """The old ratio ignored strokes entirely; this one must not."""
    window = grid_window("empty", 1.268, 1.43, (2,))

    assert planner().measured_coverage_ratio(window, ()) == 0.0
