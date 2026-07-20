"""Deterministic local cleaning policy for physically divided O4 glazing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import atan2, cos, hypot, radians, sin, sqrt
from typing import Protocol

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningPathPlan,
    ExteriorMemberInterval,
    PaneGeometry,
    PanePoint,
)
from robot_cleaner.scene.model.geometry import Transform3D, Vec3
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    GablePrismGeometry,
    PolygonPaneGeometry,
    SceneObject,
)
from robot_cleaner.scene.model.surfaces import PaneSurfaceBoundary


class CleaningPathPlanner(Protocol):
    """Minimal planning operation needed by member-aware geometry partitioning."""

    brush_width_m: float
    edge_clearance_m: float

    def plan(self, pane: PaneGeometry) -> CleaningPathPlan: ...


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
    restrictor_stays: tuple[BoxGeometry, BoxGeometry]


@dataclass(frozen=True)
class TopHungMotionGeometry:
    """A top-hung outward leaf and the two stays supporting its lower edge."""

    closed_leaf: BoxGeometry
    open_leaf: BoxGeometry
    motion_envelope: BoxGeometry
    restrictor_stays: tuple[BoxGeometry, BoxGeometry]


@dataclass(frozen=True)
class VerticalSashMotionGeometry:
    """A vertically translated sash and its two fixed guide/balance channels."""

    closed_leaf: BoxGeometry
    open_leaf: BoxGeometry
    motion_envelope: BoxGeometry
    balance_channels: tuple[BoxGeometry, BoxGeometry]


def derive_casement_motion_geometry(
    closed_leaf: BoxGeometry,
    *,
    hinge_local_x_m: float,
    opening_yaw_deg: float,
    maximum_opening_yaw_deg: float = 90.0,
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
    if not 0.0 < maximum_opening_yaw_deg <= 90.0:
        raise ValueError("O4_CASEMENT_OPENING_LIMIT_INVALID")
    if abs(opening_yaw_deg) > maximum_opening_yaw_deg:
        raise ValueError("O4_CASEMENT_OPENING_LIMIT_EXCEEDED")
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
    closed_transform = closed_leaf.shared_geometry.transform
    open_transform = open_leaf.shared_geometry.transform
    free_edge_local_x_m = -hinge_local_x_m
    frame_anchor_local_x_m = free_edge_local_x_m * 0.72
    leaf_anchor_local_x_m = free_edge_local_x_m * 0.58
    stay_z_offsets_m = (
        -closed_leaf.size_z_m / 2.0 + 0.09,
        closed_leaf.size_z_m / 2.0 - 0.09,
    )
    restrictor_stays = tuple(
        _bar_between_points(
            closed_transform.apply(
                Vec3(
                    x_m=frame_anchor_local_x_m,
                    y_m=0.0,
                    z_m=z_offset_m,
                )
            ),
            open_transform.apply(
                Vec3(
                    x_m=leaf_anchor_local_x_m,
                    y_m=0.0,
                    z_m=z_offset_m,
                )
            ),
        )
        for z_offset_m in stay_z_offsets_m
    )
    return CasementMotionGeometry(
        closed_leaf=closed_leaf,
        open_leaf=open_leaf,
        motion_envelope=_bounds_envelope(closed_leaf, open_leaf),
        restrictor_stays=restrictor_stays,  # type: ignore[arg-type]
    )


def derive_top_hung_motion_geometry(
    closed_leaf: BoxGeometry,
    *,
    opening_angle_deg: float,
    maximum_opening_angle_deg: float = 45.0,
) -> TopHungMotionGeometry:
    """Rotate an outward awning section about its top edge with two side stays."""
    if closed_leaf.roll_deg != 0.0 or closed_leaf.pitch_deg != 0.0:
        raise ValueError("O4_TOP_HUNG_REQUIRES_UPRIGHT_LEAF")
    if not 0.0 < maximum_opening_angle_deg <= 90.0:
        raise ValueError("O4_TOP_HUNG_OPENING_LIMIT_INVALID")
    if not 0.0 <= opening_angle_deg <= maximum_opening_angle_deg:
        raise ValueError("O4_TOP_HUNG_OPENING_LIMIT_EXCEEDED")
    closed_transform = closed_leaf.shared_geometry.transform
    hinge = closed_transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=closed_leaf.size_z_m / 2.0)
    )
    opening_roll_deg = -opening_angle_deg
    hinge_transform = Transform3D(
        translation=hinge,
        roll_deg=opening_roll_deg,
        yaw_deg=closed_leaf.yaw_deg,
    )
    open_center = hinge_transform.apply(
        Vec3(x_m=0.0, y_m=0.0, z_m=-closed_leaf.size_z_m / 2.0)
    )
    open_leaf = closed_leaf.model_copy(
        update={
            "center_x_m": open_center.x_m,
            "center_y_m": open_center.y_m,
            "center_z_m": open_center.z_m,
            "roll_deg": opening_roll_deg,
        }
    )
    side_offsets_m = (
        -closed_leaf.size_x_m / 2.0 + 0.06,
        closed_leaf.size_x_m / 2.0 - 0.06,
    )
    restrictor_stays = tuple(
        _bar_between_points(
            closed_transform.apply(
                Vec3(x_m=x_offset_m, y_m=0.0, z_m=-closed_leaf.size_z_m * 0.22)
            ),
            hinge_transform.apply(
                Vec3(x_m=x_offset_m, y_m=0.0, z_m=-closed_leaf.size_z_m + 0.10)
            ),
        )
        for x_offset_m in side_offsets_m
    )
    return TopHungMotionGeometry(
        closed_leaf=closed_leaf,
        open_leaf=open_leaf,
        motion_envelope=_bounds_envelope(closed_leaf, open_leaf),
        restrictor_stays=restrictor_stays,  # type: ignore[arg-type]
    )


def derive_vertical_sash_motion_geometry(
    closed_leaf: BoxGeometry,
    *,
    travel_m: float,
    maximum_travel_m: float,
    track_offset_m: float = -0.045,
) -> VerticalSashMotionGeometry:
    """Slide one sash upward in a separate exterior track without rotation."""
    if closed_leaf.roll_deg != 0.0 or closed_leaf.pitch_deg != 0.0:
        raise ValueError("O4_VERTICAL_SASH_REQUIRES_UPRIGHT_LEAF")
    if not 0.0 < maximum_travel_m <= closed_leaf.size_z_m:
        raise ValueError("O4_VERTICAL_SASH_TRAVEL_LIMIT_INVALID")
    if not 0.0 <= travel_m <= maximum_travel_m:
        raise ValueError("O4_VERTICAL_SASH_TRAVEL_LIMIT_EXCEEDED")
    open_leaf = closed_leaf.model_copy(
        update={
            "center_y_m": closed_leaf.center_y_m + track_offset_m,
            "center_z_m": closed_leaf.center_z_m + travel_m,
        }
    )
    channel_height_m = closed_leaf.size_z_m + maximum_travel_m + 0.12
    channel_center_z_m = closed_leaf.center_z_m + maximum_travel_m / 2.0
    balance_channels = tuple(
        BoxGeometry(
            center_x_m=closed_leaf.center_x_m
            + direction * (closed_leaf.size_x_m / 2.0 + 0.035),
            center_y_m=closed_leaf.center_y_m + track_offset_m / 2.0,
            center_z_m=channel_center_z_m,
            size_x_m=0.035,
            size_y_m=0.045,
            size_z_m=channel_height_m,
            yaw_deg=closed_leaf.yaw_deg,
        )
        for direction in (-1.0, 1.0)
    )
    return VerticalSashMotionGeometry(
        closed_leaf=closed_leaf,
        open_leaf=open_leaf,
        motion_envelope=_bounds_envelope(closed_leaf, open_leaf),
        balance_channels=balance_channels,  # type: ignore[arg-type]
    )


def _bounds_envelope(closed_leaf: BoxGeometry, open_leaf: BoxGeometry) -> BoxGeometry:
    closed_bounds = closed_leaf.world_bounds
    open_bounds = open_leaf.world_bounds
    minimum_x_m = min(closed_bounds.minimum.x_m, open_bounds.minimum.x_m)
    maximum_x_m = max(closed_bounds.maximum.x_m, open_bounds.maximum.x_m)
    minimum_y_m = min(closed_bounds.minimum.y_m, open_bounds.minimum.y_m)
    maximum_y_m = max(closed_bounds.maximum.y_m, open_bounds.maximum.y_m)
    minimum_z_m = min(closed_bounds.minimum.z_m, open_bounds.minimum.z_m)
    maximum_z_m = max(closed_bounds.maximum.z_m, open_bounds.maximum.z_m)
    return BoxGeometry(
        center_x_m=(minimum_x_m + maximum_x_m) / 2.0,
        center_y_m=(minimum_y_m + maximum_y_m) / 2.0,
        center_z_m=(minimum_z_m + maximum_z_m) / 2.0,
        size_x_m=maximum_x_m - minimum_x_m,
        size_y_m=maximum_y_m - minimum_y_m,
        size_z_m=maximum_z_m - minimum_z_m,
    )


def _bar_between_points(start: Vec3, end: Vec3) -> BoxGeometry:
    dx_m = end.x_m - start.x_m
    dy_m = end.y_m - start.y_m
    dz_m = end.z_m - start.z_m
    horizontal_m = hypot(dx_m, dy_m)
    length_m = sqrt(horizontal_m**2 + dz_m**2)
    if length_m <= 0.005:
        raise ValueError("O4_WINDOW_HARDWARE_DEGENERATE")
    return BoxGeometry(
        center_x_m=(start.x_m + end.x_m) / 2.0,
        center_y_m=(start.y_m + end.y_m) / 2.0,
        center_z_m=(start.z_m + end.z_m) / 2.0,
        size_x_m=length_m,
        size_y_m=0.024,
        size_z_m=0.024,
        pitch_deg=-atan2(dz_m, horizontal_m) * 180.0 / 3.141592653589793,
        yaw_deg=atan2(dy_m, dx_m) * 180.0 / 3.141592653589793,
    )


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
