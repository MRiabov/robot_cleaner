"""Observable requirements for deterministic pane coverage planning."""

import pytest

from robot_cleaner.policy.features.cleaning.models import (
    PaneGeometry,
    PanePoint,
    VerticalPass,
)
from robot_cleaner.policy.features.cleaning.planning import (
    VerticalPassPlanner,
    calculate_pane_coverage,
)


def pane() -> PaneGeometry:
    return PaneGeometry(
        pane_id="pane.front.upstairs.left",
        frame_id="pane.front.upstairs.left.frame",
        width_m=1.2,
        height_m=1.0,
    )


def test_vertical_passes_cover_a_rectangular_pane_without_leaving_its_boundary() -> (
    None
):
    """Configured overlap yields full clipped coverage and alternating strokes."""
    plan = VerticalPassPlanner(brush_width_m=0.3, overlap_ratio=0.2).plan(pane())

    assert plan.pane_coverage_ratio == pytest.approx(1.0)
    assert plan.path_within_pane is True
    assert len(plan.passes) == 5
    assert all(
        cleaning_pass.start.x_m == cleaning_pass.end.x_m
        for cleaning_pass in plan.passes
    )
    assert [cleaning_pass.start.y_m for cleaning_pass in plan.passes] == [
        0.0,
        1.0,
        0.0,
        1.0,
        0.0,
    ]


def test_coverage_calculation_fails_closed_for_a_path_outside_the_pane() -> None:
    """Out-of-bound path points are reported rather than treated as valid coverage."""
    invalid_pass = VerticalPass(
        pass_index=0,
        start=PanePoint(x_m=-0.01, y_m=0.0),
        end=PanePoint(x_m=-0.01, y_m=1.0),
    )

    pane_coverage_ratio, path_within_pane = calculate_pane_coverage(
        pane=pane(), passes=(invalid_pass,), brush_width_m=0.3
    )

    assert pane_coverage_ratio == pytest.approx(0.0)
    assert path_within_pane is False


def test_unachievable_coverage_configuration_is_rejected() -> None:
    """Edge-clearance gaps cannot silently pass a high configured threshold."""
    planner = VerticalPassPlanner(
        brush_width_m=0.2,
        overlap_ratio=0.1,
        edge_clearance_m=0.1,
        minimum_pane_coverage_ratio=0.99,
    )

    with pytest.raises(ValueError, match="minimum pane coverage"):
        planner.plan(pane())


def test_optional_edge_or_rinse_path_is_closed_and_remains_within_the_pane() -> None:
    """The optional path has no coverage credit but is safe to execute as a rinse pass."""
    plan = VerticalPassPlanner(
        brush_width_m=0.3,
        overlap_ratio=0.2,
        include_edge_or_rinse_pass=True,
    ).plan(pane())

    assert plan.edge_or_rinse_path[0] == plan.edge_or_rinse_path[-1]
    assert len(plan.edge_or_rinse_path) == 5
    assert all(
        0.0 <= point.x_m <= pane().width_m and 0.0 <= point.y_m <= pane().height_m
        for point in plan.edge_or_rinse_path
    )
    assert plan.pane_coverage_ratio == pytest.approx(1.0)
