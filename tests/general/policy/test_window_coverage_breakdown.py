"""Per-panel, per-band coverage: the gate a window-level mean cannot be."""

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    PanePoint,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner


def window() -> WindowGeometry:
    """Two panels of very different width, as the exact M8 window has."""
    return WindowGeometry(
        window_id="house.window.front.left",
        frame_id="house.window.front.left.frame",
        width_m=1.268,
        height_m=1.43,
        panels=(
            WindowPanelGeometry(
                panel_id="wide",
                lower_x_m=0.0,
                upper_x_m=0.81124,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="narrow",
                lower_x_m=0.88624,
                upper_x_m=1.268,
                upper_y_m=1.43,
            ),
        ),
        top_frame_contact_y_m=1.445,
    )


def planner() -> TopFirstWindowPlanner:
    return TopFirstWindowPlanner(brush_width_m=0.35, brush_height_m=0.12)


def column_sweep(x_m: float, lower_y_m: float, upper_y_m: float) -> list[PanePoint]:
    """Densely sampled vertical pass, close enough to join into a swept band."""
    steps = 40
    return [
        PanePoint(x_m=x_m, y_m=lower_y_m + (upper_y_m - lower_y_m) * i / steps)
        for i in range(steps + 1)
    ]


def test_an_unswept_panel_bottom_is_visible_per_band() -> None:
    """The ground-floor regression: one panel's bottom third never touched.

    Overall the run scored 0.827 and passed. Per panel and per band the hole is
    unmissable, which is the entire point of not averaging.
    """
    built = planner()
    geometry = window()
    points: list[PanePoint] = []
    # Wide panel swept full height.
    for x_m in (0.175, 0.30, 0.43, 0.56, 0.68):
        points.extend(column_sweep(x_m, 0.30, 1.37))
    # Narrow panel swept only in its top half.
    for x_m in (0.99, 1.09):
        points.extend(column_sweep(x_m, 0.80, 1.37))

    breakdown = built.swept_coverage_breakdown(
        geometry, tuple(points), reachable_lower_y_m=0.286
    )

    by_id = {panel.panel_id: panel for panel in breakdown.panels}
    assert by_id["wide"].bottom_band_coverage_ratio > 0.80
    # The hole. A mean over both panels would dilute this by half.
    assert by_id["narrow"].bottom_band_coverage_ratio < 0.10
    assert breakdown.worst_panel_coverage_ratio < breakdown.mean_coverage_ratio
    # Top band is fine on both, which is exactly why the top-band gate has to be
    # read alongside the whole-panel one rather than instead of it.
    assert breakdown.worst_panel_top_band_coverage_ratio > 0.80


def test_reports_the_unreached_band_as_a_measured_number() -> None:
    built = planner()
    geometry = window()
    points = column_sweep(0.175, 0.40, 1.37)

    breakdown = built.swept_coverage_breakdown(
        geometry, tuple(points), reachable_lower_y_m=0.286
    )

    for panel in breakdown.panels:
        assert panel.reachable_lower_y_m == pytest.approx(0.286)
        assert panel.unreached_lower_band_m == pytest.approx(0.286)


def test_top_band_fraction_splits_reachable_glass_not_raw_height() -> None:
    """The band split is taken over *reachable* glass.

    Splitting raw height would put the boundary lower on a window with a big
    unreachable sill band, quietly making the top band easier to pass.
    """
    built = planner()
    geometry = window()
    # Sweep only the top 60% of reachable glass: 0.286 + 0.4*(1.43-0.286) = 0.744.
    points: list[PanePoint] = []
    for x_m in (0.175, 0.30, 0.43, 0.56, 0.68, 0.99, 1.09):
        points.extend(column_sweep(x_m, 0.75, 1.37))

    breakdown = built.swept_coverage_breakdown(
        geometry, tuple(points), reachable_lower_y_m=0.286, top_band_fraction=0.60
    )

    assert breakdown.worst_panel_top_band_coverage_ratio > 0.85
    for panel in breakdown.panels:
        # Not zero: the brush is 120 mm tall, so a pass whose centreline stops at
        # the band boundary still lays 60 mm of footprint below it.
        assert panel.bottom_band_coverage_ratio < 0.15


def test_empty_contact_history_scores_zero_rather_than_dividing_by_zero() -> None:
    breakdown = planner().swept_coverage_breakdown(
        window(), (), reachable_lower_y_m=0.286
    )

    assert breakdown.worst_panel_coverage_ratio == 0.0
    assert breakdown.worst_panel_top_band_coverage_ratio == 0.0
