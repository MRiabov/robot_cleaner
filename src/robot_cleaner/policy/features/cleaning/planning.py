"""Repeatable vertical-pass planning and pane coverage measured in the pane frame."""

from dataclasses import dataclass
from math import ceil

from robot_cleaner.policy.features.cleaning.models import (
    CleaningPathPlan,
    PaneGeometry,
    PanePoint,
    VerticalPass,
)


@dataclass(frozen=True)
class VerticalPassPlanner:
    """Plan clipped, alternating vertical brush strokes for a rectangular pane."""

    brush_width_m: float
    overlap_ratio: float
    edge_clearance_m: float = 0.0
    minimum_pane_coverage_ratio: float = 0.98
    include_edge_or_rinse_pass: bool = False

    def __post_init__(self) -> None:
        if self.brush_width_m <= 0.0:
            raise ValueError("brush width must be positive")
        if not 0.0 <= self.overlap_ratio < 1.0:
            raise ValueError("overlap ratio must be in [0.0, 1.0)")
        if self.edge_clearance_m < 0.0:
            raise ValueError("edge clearance must be non-negative")
        if not 0.0 <= self.minimum_pane_coverage_ratio <= 1.0:
            raise ValueError("minimum pane coverage ratio must be in [0.0, 1.0]")

    def plan(self, pane: PaneGeometry) -> CleaningPathPlan:
        """Return a serpentine path whose brush swaths remain inside the pane."""
        usable_width_m = pane.width_m - 2.0 * self.edge_clearance_m
        usable_height_m = pane.height_m - 2.0 * self.edge_clearance_m
        if usable_width_m <= 0.0 or usable_height_m <= 0.0:
            raise ValueError("edge clearance leaves no cleanable pane area")

        pass_count = self._pass_count(usable_width_m)
        centers = self._pass_centers(usable_width_m, pass_count)
        passes = tuple(
            self._vertical_pass(
                pass_index=pass_index,
                x_m=self.edge_clearance_m + center_x_m,
                lower_y_m=self.edge_clearance_m,
                upper_y_m=pane.height_m - self.edge_clearance_m,
            )
            for pass_index, center_x_m in enumerate(centers)
        )
        pane_coverage_ratio, path_within_pane = calculate_pane_coverage(
            pane=pane,
            passes=passes,
            brush_width_m=self.brush_width_m,
        )
        if pane_coverage_ratio < self.minimum_pane_coverage_ratio:
            raise ValueError(
                "planned path does not meet the configured minimum pane coverage ratio"
            )
        return CleaningPathPlan(
            pane_id=pane.pane_id,
            passes=passes,
            edge_or_rinse_path=(
                _edge_or_rinse_path(pane) if self.include_edge_or_rinse_pass else ()
            ),
            pane_coverage_ratio=pane_coverage_ratio,
            path_within_pane=path_within_pane,
        )

    def _pass_count(self, usable_width_m: float) -> int:
        if self.brush_width_m >= usable_width_m:
            return 1
        stride_m = self.brush_width_m * (1.0 - self.overlap_ratio)
        return ceil((usable_width_m - self.brush_width_m) / stride_m) + 1

    def _pass_centers(
        self, usable_width_m: float, pass_count: int
    ) -> tuple[float, ...]:
        if pass_count == 1:
            return (usable_width_m / 2.0,)
        first_center_m = self.brush_width_m / 2.0
        last_center_m = usable_width_m - self.brush_width_m / 2.0
        spacing_m = (last_center_m - first_center_m) / (pass_count - 1)
        return tuple(
            first_center_m + pass_index * spacing_m for pass_index in range(pass_count)
        )

    @staticmethod
    def _vertical_pass(
        *,
        pass_index: int,
        x_m: float,
        lower_y_m: float,
        upper_y_m: float,
    ) -> VerticalPass:
        lower = PanePoint(x_m=x_m, y_m=lower_y_m)
        upper = PanePoint(x_m=x_m, y_m=upper_y_m)
        return VerticalPass(
            pass_index=pass_index,
            start=lower if pass_index % 2 == 0 else upper,
            end=upper if pass_index % 2 == 0 else lower,
        )


def calculate_pane_coverage(
    *,
    pane: PaneGeometry,
    passes: tuple[VerticalPass, ...],
    brush_width_m: float,
) -> tuple[float, bool]:
    """Calculate exact clipped rectangular-swath pane coverage for vertical passes."""
    if brush_width_m <= 0.0:
        raise ValueError("brush width must be positive")

    intervals: list[tuple[float, float]] = []
    vertical_bounds: list[tuple[float, float]] = []
    path_within_pane = True
    for cleaning_pass in passes:
        start = cleaning_pass.start
        end = cleaning_pass.end
        path_within_pane = path_within_pane and _point_within_pane(start, pane)
        path_within_pane = path_within_pane and _point_within_pane(end, pane)
        if start.x_m != end.x_m:
            path_within_pane = False
            continue
        lower_y_m = max(0.0, min(start.y_m, end.y_m))
        upper_y_m = min(pane.height_m, max(start.y_m, end.y_m))
        if upper_y_m <= lower_y_m:
            continue
        vertical_bounds.append((lower_y_m, upper_y_m))
        intervals.append(
            (
                max(0.0, start.x_m - brush_width_m / 2.0),
                min(pane.width_m, start.x_m + brush_width_m / 2.0),
            )
        )

    # The planner emits full-height strokes. Keep the calculator conservative when
    # a caller supplies mixed heights: only the common vertical overlap can count.
    if not path_within_pane or not intervals:
        return 0.0, path_within_pane
    common_lower_y_m = max(bounds[0] for bounds in vertical_bounds)
    common_upper_y_m = min(bounds[1] for bounds in vertical_bounds)
    if common_upper_y_m <= common_lower_y_m:
        return 0.0, path_within_pane

    merged_width_m = _merged_interval_width(sorted(intervals))
    covered_area_m2 = merged_width_m * (common_upper_y_m - common_lower_y_m)
    return min(1.0, covered_area_m2 / (pane.width_m * pane.height_m)), path_within_pane


def _merged_interval_width(intervals: list[tuple[float, float]]) -> float:
    if not intervals:
        return 0.0
    total_width_m = 0.0
    lower_m, upper_m = intervals[0]
    for next_lower_m, next_upper_m in intervals[1:]:
        if next_lower_m <= upper_m:
            upper_m = max(upper_m, next_upper_m)
            continue
        total_width_m += upper_m - lower_m
        lower_m, upper_m = next_lower_m, next_upper_m
    return total_width_m + upper_m - lower_m


def _point_within_pane(point: PanePoint, pane: PaneGeometry) -> bool:
    return 0.0 <= point.x_m <= pane.width_m and 0.0 <= point.y_m <= pane.height_m


def _edge_or_rinse_path(pane: PaneGeometry) -> tuple[PanePoint, ...]:
    """Return a closed perimeter path without assigning it pane-coverage credit."""
    return (
        PanePoint(x_m=0.0, y_m=0.0),
        PanePoint(x_m=pane.width_m, y_m=0.0),
        PanePoint(x_m=pane.width_m, y_m=pane.height_m),
        PanePoint(x_m=0.0, y_m=pane.height_m),
        PanePoint(x_m=0.0, y_m=0.0),
    )
