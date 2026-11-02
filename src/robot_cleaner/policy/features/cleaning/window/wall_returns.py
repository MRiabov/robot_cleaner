"""Lane placement that keeps the cleaning head out of the window's wall returns.

A reveal or a lintel is an `ELEVATION_WALL` box standing in front of the frame
([cleaning ADR 10](../../../../../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
The bed is `0.38 m` long on an `0.11 m` stile, so a lane centred on an edge
member would carry the head through the return. The lane instead moves inboard
until the head clears, and the bed's side still passes over the member; where a
return crosses the stroke's own end, the stroke is shortened.

The panel is two independent one-dimensional problems:

- a return that spans the lane's *whole* long axis cannot be passed along that
  axis, so it blocks the lane's cross position;
- a return that crosses one *end* of the lane is passed by trimming that end.

Both use the head's box, not the bed's bristles: the head is rigid and is what a
collision measures, while the side of the bed is what wipes the member. A wall
contact is a stroke failure, never a tolerated overhang.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    FrameRegion,
    WindowWallReturn,
)
from robot_cleaner.policy.features.cleaning.window.records import CreditedSegment


class LaneEnvelope(BaseModel):
    """The head's footprint in the window plane and the clearance it keeps.

    `half_span_m` is half the head's lateral width and `half_reach_m` half its
    reach across the bed, both taken from the built head box rather than its
    bristles. `clearance_m` is the gap the lane leaves between the head's box
    and a wall return.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    half_span_m: float = Field(default=0.21, gt=0.0, lt=1.0)
    half_reach_m: float = Field(default=0.09, gt=0.0, lt=1.0)
    clearance_m: float = Field(default=0.01, ge=0.0, lt=0.2)
    # The long axis is the stroke's own direction of travel, where the mast's
    # lag is largest, so it keeps a wider margin than the cross axis.
    along_clearance_m: float = Field(default=0.05, ge=0.0, lt=0.3)

    def half_cross_m(self, *, vertical: bool) -> float:
        """Return the half extent across a vertical or horizontal lane."""
        return self.half_span_m if vertical else self.half_reach_m

    def half_along_m(self, *, vertical: bool) -> float:
        """Return the half extent along a vertical or horizontal lane."""
        return self.half_reach_m if vertical else self.half_span_m


def clear_lane(
    *,
    along: tuple[float, float],
    cross: tuple[float, float],
    cross_span_m: float,
    candidates: Sequence[float],
    wall_returns: Sequence[WindowWallReturn],
    envelope: LaneEnvelope,
    vertical: bool,
) -> tuple[tuple[float, ...], tuple[float, float] | None]:
    """Return the admissible lane centres and the trimmed long-axis extent.

    The candidates are the region's own lane centres, usually one for a member
    narrower than the brush. A return that spans the whole long axis blocks the
    cross position; a return that crosses an end trims that end by the head's
    half extent. No admissible centre, or no along extent left, means the lane
    cannot be swept.
    """
    blocked, trimmers = _split_returns(
        wall_returns,
        along=along,
        vertical=vertical,
        half_cross=envelope.half_cross_m(vertical=vertical),
        half_along=envelope.half_along_m(vertical=vertical),
        clearance_m=envelope.clearance_m,
    )
    lanes = _clear_centres(
        candidates,
        cross=cross,
        cross_span_m=cross_span_m,
        blocked=blocked,
    )
    trimmed = _trim_along(
        along,
        trimmers,
        envelope.half_along_m(vertical=vertical),
        envelope.along_clearance_m,
    )
    return (lanes, trimmed)


def _split_returns(
    wall_returns: Sequence[WindowWallReturn],
    *,
    along: tuple[float, float],
    vertical: bool,
    half_cross: float,
    half_along: float,
    clearance_m: float,
) -> tuple[tuple[tuple[float, float], ...], tuple[tuple[float, float], ...]]:
    """Split the returns into cross blockers and end trimmers."""
    blocked: list[tuple[float, float]] = []
    trimmers: list[tuple[float, float]] = []
    for item in wall_returns:
        item_along = (
            (item.lower_y_m, item.upper_y_m)
            if vertical
            else (item.lower_x_m, item.upper_x_m)
        )
        item_cross = (
            (item.lower_x_m, item.upper_x_m)
            if vertical
            else (item.lower_y_m, item.upper_y_m)
        )
        if item_along[0] <= along[0] + 1.0e-9 and item_along[1] >= along[1] - 1.0e-9:
            blocked.append(
                (
                    item_cross[0] - half_cross - clearance_m,
                    item_cross[1] + half_cross + clearance_m,
                )
            )
        elif max(item_along[0], along[0] - half_along) < min(
            item_along[1], along[1] + half_along
        ):
            trimmers.append(item_along)
    return (tuple(blocked), tuple(trimmers))


def _clear_centres(
    candidates: Sequence[float],
    *,
    cross: tuple[float, float],
    cross_span_m: float,
    blocked: Sequence[tuple[float, float]],
) -> tuple[float, ...]:
    """Move each candidate clear of the blocked spans, keeping the bed on the region."""
    cleared: list[float] = []
    for centre_m in candidates:
        lane_m = _nearest_clear(
            centre_m, cross=cross, cross_span_m=cross_span_m, blocked=blocked
        )
        if lane_m is None:
            continue
        if any(abs(lane_m - existing) <= 1.0e-9 for existing in cleared):
            continue
        cleared.append(lane_m)
    return tuple(sorted(cleared))


def _nearest_clear(
    centre_m: float,
    *,
    cross: tuple[float, float],
    cross_span_m: float,
    blocked: Sequence[tuple[float, float]],
) -> float | None:
    """Return the nearest cross position that is outside every blocked span."""
    low = cross[0] - cross_span_m / 2.0
    high = cross[1] + cross_span_m / 2.0
    if high < low:
        return None
    admissible: list[tuple[float, float]] = []
    cursor = low
    for block_low, block_high in sorted(blocked):
        if block_high <= cursor:
            continue
        if block_low > cursor:
            admissible.append((cursor, min(block_low, high)))
        cursor = max(cursor, block_high)
        if cursor >= high:
            break
    if cursor < high:
        admissible.append((cursor, high))
    admissible = [span for span in admissible if span[1] > span[0]]
    if not admissible:
        return None
    return min(
        (min(max(centre_m, start), end) for start, end in admissible),
        key=lambda value: abs(value - centre_m),
    )


def _trim_along(
    along: tuple[float, float],
    trimmers: Sequence[tuple[float, float]],
    half_along: float,
    clearance_m: float,
) -> tuple[float, float] | None:
    """Shorten a lane so the head clears a return that crosses its end.

    A return that crosses the middle of the lane cannot be passed without
    leaving a gap the stroke would have to jump, so the lane is dropped.
    """
    lower_m, upper_m = along
    gap_m = half_along + clearance_m
    for trim_low, trim_high in trimmers:
        if trim_high <= lower_m:
            lower_m = max(lower_m, trim_high + gap_m)
        elif trim_low >= upper_m:
            upper_m = min(upper_m, trim_low - gap_m)
        else:
            return None
    if upper_m <= lower_m:
        return None
    return (lower_m, upper_m)


def place_region_lanes(
    region: FrameRegion,
    *,
    along: tuple[float, float],
    cross: tuple[float, float],
    cross_span_m: float,
    along_span_m: float,
    overlap_ratio: float,
    reachable_lower_y_m: float,
    wall_returns: Sequence[WindowWallReturn],
    envelope: LaneEnvelope,
) -> tuple[tuple[PanePoint, PanePoint], ...]:
    """Place one frame region's lanes clear of the wall returns.

    A lane keeps the head's box clear of every return on its cross axis, and is
    shortened where a return crosses its long axis. A member at the window's
    edge is met by the bed's corner: the lane moves inboard until the head
    clears and the bed's end still reaches the member
    ([cleaning ADR 10](../../../../../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).

    The lowest `0.25 m` is best-effort for the frame exactly as it is for the
    glass ([CLN-009](../../../../../../docs/prd.md#cleaning)): a lane that
    would run below the reachable floor stops at the floor, and a horizontal
    region entirely below it emits no lane and is recorded.
    """
    floor_m = reachable_lower_y_m + along_span_m / 2.0
    vertical = region.runs_vertically
    lanes, trimmed = clear_lane(
        along=along,
        cross=cross,
        cross_span_m=cross_span_m,
        candidates=lane_centres(cross[0], cross[1], cross_span_m, overlap_ratio),
        wall_returns=wall_returns,
        envelope=envelope,
        vertical=vertical,
    )
    if not lanes or trimmed is None:
        return ()
    if vertical:
        lower_m = max(trimmed[0], floor_m)
        if trimmed[1] <= lower_m:
            return ()
        return tuple(
            (
                PanePoint(x_m=lane_m, y_m=trimmed[1]),
                PanePoint(x_m=lane_m, y_m=lower_m),
            )
            for lane_m in lanes
        )
    lanes = tuple(lane_m for lane_m in lanes if lane_m >= floor_m)
    if not lanes:
        return ()
    return tuple(
        (
            PanePoint(x_m=trimmed[0], y_m=lane_m),
            PanePoint(x_m=trimmed[1], y_m=lane_m),
        )
        for lane_m in lanes
    )


def lane_centres(
    lower_m: float, upper_m: float, brush_span_m: float, overlap_ratio: float
) -> tuple[float, ...]:
    """Space lanes across a region so the brush overlaps between passes."""
    inset_lower_m = lower_m + brush_span_m / 2.0
    inset_upper_m = upper_m - brush_span_m / 2.0
    if inset_upper_m <= inset_lower_m:
        # Narrower than the brush: one centred lane already covers it.
        return ((lower_m + upper_m) / 2.0,)
    advance_m = brush_span_m * (1.0 - overlap_ratio)
    count = max(2, math.ceil((inset_upper_m - inset_lower_m) / advance_m) + 1)
    return tuple(
        inset_lower_m + index * (inset_upper_m - inset_lower_m) / (count - 1)
        for index in range(count)
    )


def member_swept_fraction(
    region: FrameRegion,
    segments: Sequence[CreditedSegment],
    *,
    brush_span_m: float,
    brush_height_m: float,
) -> float:
    """Return the member area the brush footprints covered, as a fraction.

    Each accepted segment is the brush's centreline over that pass; the brush
    footprint is that line grown by the brush's half span and half height, and
    the pass is credited only where the grown rectangle overlaps the member
    ([ADR 10](../../../../../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
    The passes are united, so overlapping passes do not credit twice and a pass
    that covers part of the member credits only that part.
    """
    member_area_m2 = region.width_m * region.height_m
    if member_area_m2 <= 0.0:
        return 0.0
    rectangles: list[tuple[float, float, float, float]] = []
    for segment in segments:
        x0, x1 = sorted((segment.start.x_m, segment.end.x_m))
        y0, y1 = sorted((segment.start.y_m, segment.end.y_m))
        low_x = max(x0 - brush_span_m / 2.0, region.lower_x_m)
        low_y = max(y0 - brush_height_m / 2.0, region.lower_y_m)
        high_x = min(x1 + brush_span_m / 2.0, region.upper_x_m)
        high_y = min(y1 + brush_height_m / 2.0, region.upper_y_m)
        if high_x > low_x and high_y > low_y:
            rectangles.append((low_x, low_y, high_x, high_y))
    if not rectangles:
        return 0.0
    return min(1.0, _union_area(rectangles) / member_area_m2)


def _union_area(rectangles: Sequence[tuple[float, float, float, float]]) -> float:
    """Return the area of the union of axis-aligned rectangles."""
    xs = sorted({value for rect in rectangles for value in (rect[0], rect[2])})
    area_m2 = 0.0
    for low_x, high_x in zip(xs, xs[1:], strict=False):
        if high_x <= low_x:
            continue
        spans = sorted(
            (rect[1], rect[3])
            for rect in rectangles
            if rect[0] <= low_x and rect[2] >= high_x
        )
        covered_m = 0.0
        cursor = spans[0][0] if spans else 0.0
        for low_y, high_y in spans:
            if high_y <= cursor:
                continue
            covered_m += high_y - max(low_y, cursor)
            cursor = high_y
        area_m2 += (high_x - low_x) * covered_m
    return area_m2
