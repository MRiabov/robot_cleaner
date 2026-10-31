"""O4 cleaning semantics for exterior and non-colliding decorative grids."""

from typing import cast

from robot_cleaner.policy.features.cleaning.complex_glazing import (
    CleaningPathPlanner,
    PanePartitionOutcome,
    plan_exterior_member_safe_paths,
)
from robot_cleaner.policy.features.cleaning.models import (
    ExteriorMemberInterval,
    PaneGeometry,
)
from robot_cleaner.policy.features.cleaning.planning import VerticalPassPlanner


def _planner() -> CleaningPathPlanner:
    # `CleaningPathPlanner` declares read-write attributes while the frozen
    # `VerticalPassPlanner` inherits them read-only; the protocol only reads them.
    return cast(
        CleaningPathPlanner,
        VerticalPassPlanner(
            brush_width_m=0.22,
            overlap_ratio=0.2,
            edge_clearance_m=0.0,
        ),
    )


def _pane() -> PaneGeometry:
    return PaneGeometry(pane_id="bay", frame_id="bay-frame", width_m=1.20, height_m=1.0)


def test_o4_exterior_member_splits_paths_without_crossing_the_member() -> None:
    result = plan_exterior_member_safe_paths(
        _pane(),
        (ExteriorMemberInterval(member_id="mullion", lower_x_m=0.52, upper_x_m=0.60),),
        member_clearance_m=0.04,
        planner=_planner(),
    )

    assert result.outcome is PanePartitionOutcome.CLEANABLE
    assert len(result.plans) == 2
    assert all(plan.path_within_pane for plan in result.plans)


def test_o4_narrow_exterior_residual_is_stably_skipped_for_manual_work() -> None:
    result = plan_exterior_member_safe_paths(
        _pane(),
        (
            ExteriorMemberInterval(
                member_id="wide-member", lower_x_m=0.30, upper_x_m=1.0
            ),
        ),
        member_clearance_m=0.04,
        planner=_planner(),
    )

    assert result.outcome is PanePartitionOutcome.SKIP_MANUAL_NARROW_RESIDUAL
    assert result.plans == ()
    assert result.residual_intervals_m


def test_o4_internal_or_printed_grid_keeps_one_continuous_exterior_surface() -> None:
    result = plan_exterior_member_safe_paths(
        _pane(), (), member_clearance_m=0.04, planner=_planner()
    )

    assert result.outcome is PanePartitionOutcome.CLEANABLE
    assert len(result.plans) == 1
