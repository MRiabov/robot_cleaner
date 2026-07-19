"""Deterministic panel-aware, top-first normal window-cleaning pattern."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Callable

from robot_cleaner.domain.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    PanePoint,
    WindowCleaningPathPlan,
    WindowGeometry,
    WindowPanelGeometry,
)

StrokeAppender = Callable[..., None]


@dataclass(frozen=True)
class TopFirstWindowPlanner:
    """Plan top-weighted cleaning without crossing exterior window members."""

    brush_width_m: float
    brush_height_m: float
    overlap_ratio: float = 0.20
    top_sweep_count: int = 5
    top_zone_depth_m: float = 0.25
    top_zigzag_step_m: float = 0.25
    panel_top_reinforcement_count: int = 2
    preferred_body_stroke_m: float = 0.60
    minimum_body_stroke_m: float = 0.50
    maximum_body_stroke_m: float = 0.75
    minimum_coverage_ratio: float = 0.80

    def __post_init__(self) -> None:
        if self.brush_width_m <= 0.0 or self.brush_height_m <= 0.0:
            raise ValueError("brush footprint must be positive")
        if not 0.0 <= self.overlap_ratio < 1.0:
            raise ValueError("overlap ratio must be in [0.0, 1.0)")
        if not 4 <= self.top_sweep_count <= 6:
            raise ValueError("top sweep count must be between four and six")
        if self.top_zigzag_step_m != 0.25:
            raise ValueError("top zigzag step must remain 0.25 m")
        if self.panel_top_reinforcement_count <= 0:
            raise ValueError("panel top reinforcement count must be positive")
        if not (
            0.50
            <= self.minimum_body_stroke_m
            <= self.preferred_body_stroke_m
            <= self.maximum_body_stroke_m
            <= 0.75
        ):
            raise ValueError("body strokes must remain in the 0.50-0.75 m range")
        if not 0.80 <= self.minimum_coverage_ratio <= 1.0:
            raise ValueError("minimum coverage must be at least 80 percent")

    def plan(
        self,
        window: WindowGeometry,
        *,
        reachable_lower_y_m: float = 0.0,
    ) -> WindowCleaningPathPlan:
        """Return the complete top phase followed by descending panel bands."""
        if not 0.0 <= reachable_lower_y_m < window.height_m:
            raise ValueError("reachable lower bound lies outside the window")
        if self.top_zone_depth_m >= window.height_m:
            raise ValueError("top zone consumes the complete window")
        if any(
            panel.width_m + 1.0e-9 < self.brush_width_m
            or panel.height_m + 1.0e-9 < self.brush_height_m
            for panel in window.panels
        ):
            raise ValueError("brush footprint exceeds a cleanable panel")
        planned_coverage_ratio = self._reachable_coverage_ratio(
            window, reachable_lower_y_m
        )
        if planned_coverage_ratio + 1e-9 < self.minimum_coverage_ratio:
            raise ValueError("reachable glass coverage is below 80 percent")

        strokes: list[CleaningStroke] = []

        def add(
            phase: CleaningStrokePhase,
            panel: WindowPanelGeometry,
            start: PanePoint,
            end: PanePoint,
            nominal_scale_m: float,
            *,
            coverage_credit: bool = True,
        ) -> None:
            strokes.append(
                CleaningStroke(
                    stroke_index=len(strokes),
                    phase=phase,
                    panel_id=panel.panel_id,
                    start=start,
                    end=end,
                    nominal_scale_m=nominal_scale_m,
                    coverage_credit=coverage_credit,
                )
            )

        self._add_top_conditioning(window, add)
        self._add_top_zigzags(window, add)
        self._add_panel_top_reinforcement(window, add)
        self._add_descending_body(window, reachable_lower_y_m, add)
        path_within_panels = all(
            self._stroke_footprint_within_panel(stroke, window) for stroke in strokes
        )
        if not path_within_panels:
            raise RuntimeError("window planner emitted a stroke outside its panel")
        return WindowCleaningPathPlan(
            window_id=window.window_id,
            strokes=tuple(strokes),
            top_sweep_count=self.top_sweep_count,
            planned_coverage_ratio=planned_coverage_ratio,
            minimum_coverage_ratio=self.minimum_coverage_ratio,
            reachable_lower_y_m=reachable_lower_y_m,
            path_within_panels=path_within_panels,
        )

    def _add_top_conditioning(
        self, window: WindowGeometry, add: StrokeAppender
    ) -> None:
        top_center_y = window.height_m - self.brush_height_m / 2.0
        bottom_center_y = max(
            self.brush_height_m / 2.0,
            window.height_m - self.top_zone_depth_m + self.brush_height_m / 2.0,
        )
        y_positions = _even_positions(
            bottom_center_y, top_center_y, self.top_sweep_count
        )
        for panel in window.panels:
            for sweep_index, y_m in enumerate(reversed(y_positions)):
                start, end = self._horizontal_endpoints(panel, y_m)
                if sweep_index % 2:
                    start, end = end, start
                add(
                    CleaningStrokePhase.TOP_CONDITIONING,
                    panel,
                    start,
                    end,
                    self.top_zone_depth_m,
                    coverage_credit=sweep_index == 0,
                )

    def _add_top_zigzags(self, window: WindowGeometry, add: StrokeAppender) -> None:
        top_y = window.height_m - self.brush_height_m / 2.0
        bottom_y = max(
            self.brush_height_m / 2.0,
            top_y - self.top_zigzag_step_m,
        )
        for panel in window.panels:
            lower_x, upper_x = self._horizontal_center_bounds(panel)
            x_positions = _bounded_positions(lower_x, upper_x, self.top_zigzag_step_m)
            if len(x_positions) == 1:
                points = (
                    PanePoint(x_m=x_positions[0], y_m=bottom_y),
                    PanePoint(x_m=x_positions[0], y_m=top_y),
                )
            else:
                points = tuple(
                    PanePoint(
                        x_m=x_m,
                        y_m=bottom_y if index % 2 == 0 else top_y,
                    )
                    for index, x_m in enumerate(x_positions)
                )
            round_trip = (*points, *reversed(points[:-1]))
            for start, end in zip(round_trip, round_trip[1:]):
                add(
                    CleaningStrokePhase.TOP_ZIGZAG,
                    panel,
                    start,
                    end,
                    self.top_zigzag_step_m,
                    coverage_credit=False,
                )

    def _add_panel_top_reinforcement(
        self, window: WindowGeometry, add: StrokeAppender
    ) -> None:
        top_center_y = window.height_m - self.brush_height_m / 2.0
        lower_center_y = max(
            self.brush_height_m / 2.0,
            top_center_y - self.top_zone_depth_m / 2.0,
        )
        positions = _even_positions(
            lower_center_y,
            top_center_y,
            self.panel_top_reinforcement_count,
        )
        for panel in window.panels:
            for index, y_m in enumerate(reversed(positions)):
                start, end = self._horizontal_endpoints(panel, y_m)
                if index % 2:
                    start, end = end, start
                add(
                    CleaningStrokePhase.PANEL_TOP_REINFORCEMENT,
                    panel,
                    start,
                    end,
                    self.top_zone_depth_m,
                    coverage_credit=False,
                )

    def _add_descending_body(
        self,
        window: WindowGeometry,
        reachable_lower_y_m: float,
        add: StrokeAppender,
    ) -> None:
        upper_y_m = window.height_m - self.top_zone_depth_m
        lower_center_y_m = reachable_lower_y_m + self.brush_height_m / 2.0
        bands = self._descending_bands(upper_y_m, lower_center_y_m)
        stroke_index = 0
        for band_upper_y_m, band_lower_y_m in bands:
            for panel in window.panels:
                for x_m in self._coverage_centers(panel):
                    lower = PanePoint(x_m=x_m, y_m=band_lower_y_m)
                    upper = PanePoint(x_m=x_m, y_m=band_upper_y_m)
                    start, end = (
                        (upper, lower) if stroke_index % 2 == 0 else (lower, upper)
                    )
                    add(
                        CleaningStrokePhase.DESCENDING_BODY,
                        panel,
                        start,
                        end,
                        band_upper_y_m - band_lower_y_m,
                    )
                    stroke_index += 1

    def _descending_bands(
        self, upper_y_m: float, lower_y_m: float
    ) -> tuple[tuple[float, float], ...]:
        total_height_m = upper_y_m - lower_y_m
        if total_height_m <= 0.0:
            return ()
        band_count = max(1, ceil(total_height_m / self.maximum_body_stroke_m))
        band_height_m = total_height_m / band_count
        if band_height_m < self.minimum_body_stroke_m and band_count > 1:
            # Keep every physical body stroke broad by overlapping adjacent
            # bands rather than emitting a short, mislabeled remainder.
            step_m = (
                total_height_m - self.minimum_body_stroke_m
            ) / (band_count - 1)
            return tuple(
                (
                    upper_y_m - index * step_m,
                    upper_y_m - index * step_m - self.minimum_body_stroke_m,
                )
                for index in range(band_count)
            )
        return tuple(
            (
                upper_y_m - index * band_height_m,
                upper_y_m - (index + 1) * band_height_m,
            )
            for index in range(band_count)
        )

    def _coverage_centers(self, panel: WindowPanelGeometry) -> tuple[float, ...]:
        if self.brush_width_m >= panel.width_m:
            return ((panel.lower_x_m + panel.upper_x_m) / 2.0,)
        stride_m = self.brush_width_m * (1.0 - self.overlap_ratio)
        count = ceil((panel.width_m - self.brush_width_m) / stride_m) + 1
        first = panel.lower_x_m + self.brush_width_m / 2.0
        last = panel.upper_x_m - self.brush_width_m / 2.0
        return _even_positions(first, last, count)

    def _horizontal_endpoints(
        self, panel: WindowPanelGeometry, y_m: float
    ) -> tuple[PanePoint, PanePoint]:
        lower_x, upper_x = self._horizontal_center_bounds(panel)
        return PanePoint(x_m=lower_x, y_m=y_m), PanePoint(x_m=upper_x, y_m=y_m)

    def _horizontal_center_bounds(
        self, panel: WindowPanelGeometry
    ) -> tuple[float, float]:
        if self.brush_width_m >= panel.width_m:
            center = (panel.lower_x_m + panel.upper_x_m) / 2.0
            return center, center
        return (
            panel.lower_x_m + self.brush_width_m / 2.0,
            panel.upper_x_m - self.brush_width_m / 2.0,
        )

    def _stroke_footprint_within_panel(
        self, stroke: CleaningStroke, window: WindowGeometry
    ) -> bool:
        panel = next(
            (item for item in window.panels if item.panel_id == stroke.panel_id),
            None,
        )
        if panel is None:
            return False
        tolerance_m = 1.0e-9
        return all(
            panel.lower_x_m - tolerance_m
            <= point.x_m - self.brush_width_m / 2.0
            <= point.x_m + self.brush_width_m / 2.0
            <= panel.upper_x_m + tolerance_m
            and panel.lower_y_m - tolerance_m
            <= point.y_m - self.brush_height_m / 2.0
            <= point.y_m + self.brush_height_m / 2.0
            <= panel.upper_y_m + tolerance_m
            for point in (stroke.start, stroke.end)
        )

    @staticmethod
    def _reachable_coverage_ratio(
        window: WindowGeometry, reachable_lower_y_m: float
    ) -> float:
        covered_area_m2 = sum(
            panel.width_m
            * max(0.0, panel.upper_y_m - max(panel.lower_y_m, reachable_lower_y_m))
            for panel in window.panels
        )
        return min(1.0, covered_area_m2 / window.cleanable_area_m2)


def _even_positions(lower: float, upper: float, count: int) -> tuple[float, ...]:
    if count <= 0:
        raise ValueError("position count must be positive")
    if count == 1:
        return ((lower + upper) / 2.0,)
    return tuple(
        lower + index * (upper - lower) / (count - 1) for index in range(count)
    )


def _bounded_positions(
    lower: float, upper: float, maximum_spacing_m: float
) -> tuple[float, ...]:
    if upper <= lower:
        return ((lower + upper) / 2.0,)
    count = ceil((upper - lower) / maximum_spacing_m) + 1
    return _even_positions(lower, upper, count)
