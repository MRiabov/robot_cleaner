"""Repeatable local cleaning policy for physically divided glazing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import cos, radians, sin
from typing import Protocol

from robot_cleaner.policy.features.cleaning.models import (
    CleaningPathPlan,
    ExteriorMemberInterval,
    PaneGeometry,
    PanePoint,
)
from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.features.openings.surfaces import (
    PaneSurfaceOutline,
)
from robot_cleaner.simulation.scene.models import SceneObject


class CleaningPathPlanner(Protocol):
    """Minimal planning operation needed by member-aware geometry partitioning."""

    brush_width_m: float
    edge_clearance_m: float

    def plan(self, pane: PaneGeometry) -> CleaningPathPlan: ...


class PanePartitionOutcome(StrEnum):
    CLEANABLE = "CLEANABLE"
    SKIP_MANUAL_NARROW_RESIDUAL = "SKIP_MANUAL_NARROW_RESIDUAL"


class ComplexPaneDisposition(StrEnum):
    MANUAL_EXACT_PANE_OUTLINE_REQUIRED = "MANUAL_EXACT_PANE_OUTLINE_REQUIRED"


@dataclass(frozen=True)
class PartitionedPanePlan:
    """The collision-safe result for one rectangular exterior glass pane."""

    outcome: PanePartitionOutcome
    plans: tuple[CleaningPathPlan, ...]
    residual_intervals_m: tuple[tuple[float, float], ...]


def plan_exterior_member_safe_paths(
    pane: PaneGeometry,
    exterior_members: tuple[ExteriorMemberInterval, ...],
    *,
    member_clearance_m: float,
    planner: CleaningPathPlanner,
) -> PartitionedPanePlan:
    """Split around physical members; do not split for printed/internal grids.

    Callers supply only physical exterior members.  A printed or between-glass
    grid has no collision interval and therefore leaves the exterior pane as
    one continuous pane surface.  Every residual narrower than the head's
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


def exact_complex_pane_outline(pane: SceneObject) -> PaneSurfaceOutline:
    """Extract the exact outline of one complex pane without silently making it rectangular."""
    if isinstance(pane.geometry, PolygonPaneGeometry):
        geometry = pane.geometry
        return PaneSurfaceOutline(
            pane_id=pane.semantic_id,
            vertices=tuple(
                PanePoint(x_m=x_m, y_m=z_m) for x_m, z_m in geometry.vertices_xz_m
            ),
            transform=geometry.shared_geometry.transform,
            outward_normal=_front_normal(geometry.yaw_deg),
        )
    if isinstance(pane.geometry, GablePrismGeometry):
        geometry = pane.geometry
        return PaneSurfaceOutline(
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
    exact_complex_pane_outline(pane)
    return ComplexPaneDisposition.MANUAL_EXACT_PANE_OUTLINE_REQUIRED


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
