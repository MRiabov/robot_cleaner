"""Deterministic local cleaning policy for physically divided O4 glazing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from robot_cleaner.domain.cleaning import (
    CleaningPathPlan,
    ExteriorMemberInterval,
    PaneGeometry,
)
from robot_cleaner.policy.cleaning import VerticalPassPlanner


class PanePartitionOutcome(StrEnum):
    CLEANABLE = "CLEANABLE"
    SKIP_MANUAL_NARROW_RESIDUAL = "SKIP_MANUAL_NARROW_RESIDUAL"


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
