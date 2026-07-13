"""Deterministic local cleaning policy for physically divided O4 glazing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import cos, radians, sin

from robot_cleaner.domain.cleaning import (
    CleaningPathPlan,
    ExteriorMemberInterval,
    PaneGeometry,
    PanePoint,
    PaneSurfaceBoundary,
)
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    GablePrismGeometry,
    PolygonPaneGeometry,
    SceneObject,
)
from robot_cleaner.domain.scene_geometry import Transform3D, Vec3
from robot_cleaner.policy.cleaning import VerticalPassPlanner


class PanePartitionOutcome(StrEnum):
    CLEANABLE = "CLEANABLE"
    SKIP_MANUAL_NARROW_RESIDUAL = "SKIP_MANUAL_NARROW_RESIDUAL"


class ComplexPaneDisposition(StrEnum):
    MANUAL_EXACT_BOUNDARY_REQUIRED = "MANUAL_EXACT_BOUNDARY_REQUIRED"


@dataclass(frozen=True)
class PartitionedPanePlan:
    """The collision-safe result for one rectangular exterior glass pane."""

    outcome: PanePartitionOutcome
    plans: tuple[CleaningPathPlan, ...]
    residual_intervals_m: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class CasementMotionGeometry:
    """Closed/open physical leaf poses and their conservative scene envelope.

    This is deliberately simulator-neutral: it uses the same oriented boxes
    sent to OpenUSD and Genesis and does not assume a Genesis sweep query.
    """

    closed_leaf: BoxGeometry
    open_leaf: BoxGeometry
    motion_envelope: BoxGeometry


def derive_casement_motion_geometry(
    closed_leaf: BoxGeometry,
    *,
    hinge_local_x_m: float,
    opening_yaw_deg: float,
) -> CasementMotionGeometry:
    """Rotate an upright casement about one local vertical hinge and bound it.

    `hinge_local_x_m` is measured in the closed pane-local frame.  The result
    has the exact opened mesh pose plus an axis-aligned envelope spanning both
    states, which is suitable for a review overlay or policy clearance check.
    The physical open leaf remains the collidable object; the envelope must not
    be materialized as a second collision proxy.
    """
    if closed_leaf.roll_deg != 0.0 or closed_leaf.pitch_deg != 0.0:
        raise ValueError("O4_CASEMENT_REQUIRES_UPRIGHT_LEAF")
    half_width_m = closed_leaf.size_x_m / 2.0
    if not -half_width_m <= hinge_local_x_m <= half_width_m:
        raise ValueError("O4_CASEMENT_HINGE_OUTSIDE_LEAF")
    closed_yaw_rad = radians(closed_leaf.yaw_deg)
    hinge_x_m = closed_leaf.center_x_m + hinge_local_x_m * cos(closed_yaw_rad)
    hinge_y_m = closed_leaf.center_y_m + hinge_local_x_m * sin(closed_yaw_rad)
    open_yaw_deg = closed_leaf.yaw_deg + opening_yaw_deg
    open_yaw_rad = radians(open_yaw_deg)
    centre_from_hinge_m = -hinge_local_x_m
    open_leaf = closed_leaf.model_copy(
        update={
            "center_x_m": hinge_x_m + centre_from_hinge_m * cos(open_yaw_rad),
            "center_y_m": hinge_y_m + centre_from_hinge_m * sin(open_yaw_rad),
            "yaw_deg": open_yaw_deg,
        }
    )
    closed_bounds = closed_leaf.world_bounds
    open_bounds = open_leaf.world_bounds
    minimum_x_m = min(closed_bounds.minimum.x_m, open_bounds.minimum.x_m)
    maximum_x_m = max(closed_bounds.maximum.x_m, open_bounds.maximum.x_m)
    minimum_y_m = min(closed_bounds.minimum.y_m, open_bounds.minimum.y_m)
    maximum_y_m = max(closed_bounds.maximum.y_m, open_bounds.maximum.y_m)
    minimum_z_m = min(closed_bounds.minimum.z_m, open_bounds.minimum.z_m)
    maximum_z_m = max(closed_bounds.maximum.z_m, open_bounds.maximum.z_m)
    return CasementMotionGeometry(
        closed_leaf=closed_leaf,
        open_leaf=open_leaf,
        motion_envelope=BoxGeometry(
            center_x_m=(minimum_x_m + maximum_x_m) / 2.0,
            center_y_m=(minimum_y_m + maximum_y_m) / 2.0,
            center_z_m=(minimum_z_m + maximum_z_m) / 2.0,
            size_x_m=maximum_x_m - minimum_x_m,
            size_y_m=maximum_y_m - minimum_y_m,
            size_z_m=maximum_z_m - minimum_z_m,
        ),
    )


def plan_exterior_member_safe_paths(
    pane: PaneGeometry,
    exterior_members: tuple[ExteriorMemberInterval, ...],
    *,
    member_clearance_m: float,
    planner: VerticalPassPlanner,
) -> PartitionedPanePlan:
    """Split around physical members; do not split for printed/internal grids.

    Callers supply only physical exterior members.  A printed or between-glass
    grid has no collision interval and therefore leaves the exterior pane as
    one continuous cleaning surface.  Every residual narrower than the head's
    safe sweep width is explicitly marked for stable manual follow-up.
    """
    if member_clearance_m < 0.0:
        raise ValueError("EXTERIOR_MEMBER_CLEARANCE_NEGATIVE")
    blocked = sorted(
        (
            (
                max(0.0, member.lower_x_m - member_clearance_m),
                min(pane.width_m, member.upper_x_m + member_clearance_m),
            )
            for member in exterior_members
        )
    )
    if any(lower >= upper for lower, upper in blocked):
        raise ValueError("EXTERIOR_MEMBER_OUTSIDE_PANE")
    merged = _merge(blocked)
    intervals: list[tuple[float, float]] = []
    cursor = 0.0
    for lower, upper in merged:
        if lower > cursor:
            intervals.append((cursor, lower))
        cursor = max(cursor, upper)
    if cursor < pane.width_m:
        intervals.append((cursor, pane.width_m))
    safe_width_m = planner.brush_width_m + 2.0 * planner.edge_clearance_m
    residual = tuple(
        interval for interval in intervals if interval[1] - interval[0] < safe_width_m
    )
    if residual:
        return PartitionedPanePlan(
            outcome=PanePartitionOutcome.SKIP_MANUAL_NARROW_RESIDUAL,
            plans=(),
            residual_intervals_m=residual,
        )
    plans = tuple(
        planner.plan(
            PaneGeometry(
                pane_id=f"{pane.pane_id}.partition.{index}",
                frame_id=pane.frame_id,
                width_m=upper - lower,
                height_m=pane.height_m,
            )
        )
        for index, (lower, upper) in enumerate(intervals)
    )
    return PartitionedPanePlan(
        outcome=PanePartitionOutcome.CLEANABLE,
        plans=plans,
        residual_intervals_m=(),
    )


def exact_complex_pane_boundary(pane: SceneObject) -> PaneSurfaceBoundary:
    """Extract one exact O4 boundary without silently making it rectangular."""
    if isinstance(pane.geometry, PolygonPaneGeometry):
        geometry = pane.geometry
        return PaneSurfaceBoundary(
            pane_id=pane.semantic_id,
            vertices=tuple(
                PanePoint(x_m=x_m, y_m=z_m) for x_m, z_m in geometry.vertices_xz_m
            ),
            transform=geometry.shared_geometry.transform,
            outward_normal=_front_normal(geometry.yaw_deg),
        )
    if isinstance(pane.geometry, GablePrismGeometry):
        geometry = pane.geometry
        return PaneSurfaceBoundary(
            pane_id=pane.semantic_id,
            vertices=(
                PanePoint(x_m=-geometry.size_x_m / 2.0, y_m=-geometry.size_z_m / 2.0),
                PanePoint(x_m=geometry.size_x_m / 2.0, y_m=-geometry.size_z_m / 2.0),
                PanePoint(x_m=0.0, y_m=geometry.size_z_m / 2.0),
            ),
            transform=Transform3D(
                translation=Vec3(
                    x_m=geometry.center_x_m,
                    y_m=geometry.center_y_m,
                    z_m=geometry.center_z_m,
                )
            ),
            outward_normal=Vec3(x_m=0.0, y_m=-1.0, z_m=0.0),
        )
    raise ValueError(f"O4_UNSUPPORTED_COMPLEX_PANE_GEOMETRY:{pane.semantic_id}")


def complex_pane_disposition(pane: SceneObject) -> ComplexPaneDisposition:
    """Make non-rectangular panes manual until a bounded shape planner is selected."""
    exact_complex_pane_boundary(pane)
    return ComplexPaneDisposition.MANUAL_EXACT_BOUNDARY_REQUIRED


def _front_normal(yaw_deg: float) -> Vec3:
    yaw_rad = radians(yaw_deg)
    return Vec3(x_m=sin(yaw_rad), y_m=-cos(yaw_rad), z_m=0.0)


def _merge(intervals: list[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    if not intervals:
        return ()
    merged: list[tuple[float, float]] = []
    lower, upper = intervals[0]
    for next_lower, next_upper in intervals[1:]:
        if next_lower <= upper:
            upper = max(upper, next_upper)
        else:
            merged.append((lower, upper))
            lower, upper = next_lower, next_upper
    merged.append((lower, upper))
    return tuple(merged)
