"""Deterministic whole-window, top-first N-pattern cleaning geometry."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, hypot, radians, tan

from robot_cleaner.contracts.jobs.cleaning import (
    AdditionalCleaningRequest,
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeSurface,
    CleaningTreatmentMode,
    PanePoint,
    WindowCleaningPathPlan,
    WindowGeometry,
    WindowPanelGeometry,
)


@dataclass(frozen=True)
class TopFirstWindowPlanner:
    """Plan top-frame passes followed by three window-wide N boxes."""

    brush_width_m: float
    brush_height_m: float
    overlap_ratio: float = 0.20
    top_sweep_count: int = 5
    top_box_stroke_m: float = 0.25
    nominal_advance_angle_deg: float = 30.0
    minimum_body_stroke_m: float = 0.50
    maximum_body_stroke_m: float = 0.75
    minimum_coverage_ratio: float = 0.80
    minimum_additional_cleaning_confidence: float = 0.80

    def __post_init__(self) -> None:
        if self.brush_width_m <= 0.0 or self.brush_height_m <= 0.0:
            raise ValueError("brush footprint must be positive")
        if not 0.0 <= self.overlap_ratio < 1.0:
            raise ValueError("overlap ratio must be in [0.0, 1.0)")
        if not 4 <= self.top_sweep_count <= 6:
            raise ValueError("top sweep count must be between four and six")
        if self.top_box_stroke_m != 0.25:
            raise ValueError("upper-box strokes must remain 0.25 m")
        if not 0.0 < self.nominal_advance_angle_deg < 90.0:
            raise ValueError("advance angle must lie between zero and 90 degrees")
        if not 0.50 <= self.minimum_body_stroke_m <= self.maximum_body_stroke_m <= 0.75:
            raise ValueError("body strokes must remain in the 0.50-0.75 m range")
        if not 0.80 <= self.minimum_coverage_ratio <= 1.0:
            raise ValueError("minimum coverage must be at least 80 percent")
        if not 0.0 <= self.minimum_additional_cleaning_confidence <= 1.0:
            raise ValueError("additional-cleaning confidence must be in [0, 1]")

    def plan(
        self,
        window: WindowGeometry,
        *,
        reachable_lower_y_m: float = 0.0,
    ) -> WindowCleaningPathPlan:
        """Return top-frame strokes and ordered upper, middle, and lower N boxes."""
        self._validate_window(window, reachable_lower_y_m)
        planned_coverage_ratio = self._reachable_coverage_ratio(
            window, reachable_lower_y_m
        )
        if planned_coverage_ratio + 1.0e-9 < self.minimum_coverage_ratio:
            raise ValueError("reachable glass coverage is below 80 percent")

        upper_y_m = window.height_m - self.brush_height_m / 2.0
        lower_y_m = reachable_lower_y_m + self.brush_height_m / 2.0
        upper_box_lower_y_m = upper_y_m - self.top_box_stroke_m
        middle_box, lower_box = self._body_boxes(upper_box_lower_y_m, lower_y_m)

        strokes: list[CleaningStroke] = []
        self._add_top_strokes(window, strokes)
        self._add_n_box(
            window,
            CleaningStrokePhase.UPPER_BOX,
            upper_y_m=upper_y_m,
            lower_y_m=upper_box_lower_y_m,
            starts_at_top=True,
            left_to_right=False,
            strokes=strokes,
        )
        self._add_n_box(
            window,
            CleaningStrokePhase.MIDDLE_BOX,
            upper_y_m=middle_box[0],
            lower_y_m=middle_box[1],
            starts_at_top=True,
            left_to_right=True,
            strokes=strokes,
        )
        self._add_n_box(
            window,
            CleaningStrokePhase.LOWER_BOX,
            upper_y_m=lower_box[0],
            lower_y_m=lower_box[1],
            starts_at_top=True,
            left_to_right=False,
            strokes=strokes,
        )

        path_within_window = all(
            self._stroke_footprint_within_window(stroke, window) for stroke in strokes
        )
        if not path_within_window:
            raise RuntimeError("window planner emitted a stroke outside the window")
        return WindowCleaningPathPlan(
            window_id=window.window_id,
            strokes=tuple(strokes),
            top_sweep_count=self.top_sweep_count,
            planned_coverage_ratio=planned_coverage_ratio,
            minimum_coverage_ratio=self.minimum_coverage_ratio,
            reachable_lower_y_m=reachable_lower_y_m,
            path_within_window=path_within_window,
        )

    def plan_localized_scrub(
        self,
        window: WindowGeometry,
        request: AdditionalCleaningRequest,
        *,
        at_s: float,
        first_stroke_index: int,
    ) -> tuple[CleaningStroke, ...]:
        """Validate one uncertain request and generate bounded scrub cycles."""
        panel = next(
            (item for item in window.panels if item.panel_id == request.pane_id), None
        )
        if panel is None:
            raise ValueError("ADDITIONAL_CLEANING_PANE_UNKNOWN")
        if not request.extra_scrub_required:
            raise ValueError("ADDITIONAL_CLEANING_SCRUB_INTENT_REQUIRED")
        if request.confidence < self.minimum_additional_cleaning_confidence:
            raise ValueError("ADDITIONAL_CLEANING_CONFIDENCE_LOW")
        if at_s < request.observed_at_s or at_s > request.valid_until_s:
            raise ValueError("ADDITIONAL_CLEANING_EVIDENCE_STALE")
        region = request.region
        if region.upper_x_m > panel.width_m or region.upper_y_m > panel.height_m:
            raise ValueError("ADDITIONAL_CLEANING_BOX_OUTSIDE_PANE")
        if region.area_m2 > panel.area_m2 * 0.25 + 1.0e-12:
            raise ValueError("ADDITIONAL_CLEANING_BOX_TOO_LARGE")

        centre_x_m = panel.lower_x_m + (region.lower_x_m + region.upper_x_m) / 2.0
        centre_y_m = panel.lower_y_m + (region.lower_y_m + region.upper_y_m) / 2.0
        safe_lower_x_m, safe_upper_x_m = self._panel_center_bounds(window, panel)
        safe_lower_y_m = panel.lower_y_m + self.brush_height_m / 2.0
        safe_upper_y_m = panel.upper_y_m - self.brush_height_m / 2.0
        centre_x_m = min(max(centre_x_m, safe_lower_x_m), safe_upper_x_m)
        centre_y_m = min(max(centre_y_m, safe_lower_y_m), safe_upper_y_m)
        requested_half_span_x_m = min(
            max((region.upper_x_m - region.lower_x_m) / 2.0, 0.025), 0.10
        )
        requested_half_span_y_m = min(
            max((region.upper_y_m - region.lower_y_m) / 2.0, 0.025), 0.10
        )
        path_lower_x_m = max(safe_lower_x_m, centre_x_m - requested_half_span_x_m)
        path_upper_x_m = min(safe_upper_x_m, centre_x_m + requested_half_span_x_m)
        path_lower_y_m = max(safe_lower_y_m, centre_y_m - requested_half_span_y_m)
        path_upper_y_m = min(safe_upper_y_m, centre_y_m + requested_half_span_y_m)
        if (
            path_upper_x_m - path_lower_x_m < 0.025
            or path_upper_y_m - path_lower_y_m < 0.025
        ):
            raise ValueError("ADDITIONAL_CLEANING_SCRUB_PATH_DEGENERATE")
        cycle = (
            PanePoint(
                x_m=path_lower_x_m,
                y_m=path_lower_y_m,
            ),
            PanePoint(
                x_m=path_upper_x_m,
                y_m=path_upper_y_m,
            ),
            PanePoint(
                x_m=path_lower_x_m,
                y_m=path_upper_y_m,
            ),
            PanePoint(
                x_m=path_upper_x_m,
                y_m=path_lower_y_m,
            ),
            PanePoint(
                x_m=path_lower_x_m,
                y_m=path_lower_y_m,
            ),
        )
        strokes: list[CleaningStroke] = []
        for treatment_pass_index in range(request.repeat_count):
            points = cycle if treatment_pass_index % 2 == 0 else tuple(reversed(cycle))
            for start, end in zip(points, points[1:]):
                strokes.append(
                    CleaningStroke(
                        stroke_index=first_stroke_index + len(strokes),
                        phase=CleaningStrokePhase.LOCALIZED_SCRUB,
                        contact_region_id=panel.panel_id,
                        start=start,
                        end=end,
                        nominal_scale_m=hypot(end.x_m - start.x_m, end.y_m - start.y_m),
                        coverage_credit=False,
                        surface=CleaningStrokeSurface.GLASS,
                        intersected_member_ids=self._intersected_member_ids(
                            window, start, end
                        ),
                        treatment_mode=CleaningTreatmentMode.SCRUB,
                        treatment_pass_index=treatment_pass_index,
                    )
                )
        return tuple(strokes)

    def _validate_window(
        self, window: WindowGeometry, reachable_lower_y_m: float
    ) -> None:
        if not 0.0 <= reachable_lower_y_m < window.height_m:
            raise ValueError("reachable lower bound lies outside the window")
        if window.width_m + 1.0e-9 < self.brush_width_m:
            raise ValueError("brush footprint exceeds the complete window")
        usable_height_m = window.height_m - reachable_lower_y_m - self.brush_height_m
        if usable_height_m + 1.0e-9 < self.top_box_stroke_m:
            raise ValueError("reachable window cannot contain the upper cleaning box")

    def _add_top_strokes(
        self,
        window: WindowGeometry,
        strokes: list[CleaningStroke],
    ) -> None:
        left_x_m, right_x_m = self._horizontal_center_bounds(window)
        y_positions = tuple(
            self._top_frame_contact_y(window) for _ in range(self.top_sweep_count)
        )
        for index, y_m in enumerate(reversed(y_positions)):
            start = PanePoint(x_m=left_x_m, y_m=y_m)
            end = PanePoint(x_m=right_x_m, y_m=y_m)
            if index % 2:
                start, end = end, start
            self._append_stroke(
                window,
                CleaningStrokePhase.TOP_FRAME_PASS,
                start,
                end,
                strokes,
                contact_region_id=window.frame_id,
                coverage_credit=False,
                surface=CleaningStrokeSurface.FRAME_TOP,
            )

    def _ordered_box_panels(
        self,
        window: WindowGeometry,
        *,
        upper_y_m: float,
        lower_y_m: float,
        left_to_right: bool,
    ) -> tuple[WindowPanelGeometry, ...]:
        panels = tuple(
            sorted(
                (
                    panel
                    for panel in window.panels
                    if self._panel_intersects_box(
                        panel, upper_y_m=upper_y_m, lower_y_m=lower_y_m
                    )
                ),
                key=lambda panel: panel.lower_x_m,
                reverse=not left_to_right,
            )
        )
        if not panels:
            raise ValueError("window box does not intersect any cleanable pane")
        return panels

    def _ordered_panel_columns(
        self,
        window: WindowGeometry,
        panel: WindowPanelGeometry,
        stroke_height_m: float,
        *,
        left_to_right: bool,
    ) -> tuple[float, ...]:
        bounds = self._panel_center_bounds(window, panel)
        if len(bounds) == 1:
            return bounds
        left_x_m, right_x_m = bounds
        maximum_coverage_advance_m = self.brush_width_m * (1.0 - self.overlap_ratio)
        nominal_angle_advance_m = stroke_height_m * tan(
            radians(self.nominal_advance_angle_deg)
        )
        maximum_advance_m = min(maximum_coverage_advance_m, nominal_angle_advance_m)
        count = max(2, ceil((right_x_m - left_x_m) / maximum_advance_m) + 1)
        positions = _sorted_unique_positions(
            (
                *_even_positions(left_x_m, right_x_m, count),
                left_x_m,
                right_x_m,
            )
        )
        if not left_to_right:
            positions = tuple(reversed(positions))
        return positions

    def _add_panel_n_box(
        self,
        window: WindowGeometry,
        panel: WindowPanelGeometry,
        phase: CleaningStrokePhase,
        *,
        upper_y_m: float,
        lower_y_m: float,
        starts_at_top: bool,
        left_to_right: bool,
        strokes: list[CleaningStroke],
    ) -> None:
        x_positions = self._ordered_panel_columns(
            window,
            panel,
            upper_y_m - lower_y_m,
            left_to_right=left_to_right,
        )
        for column_index, x_m in enumerate(x_positions):
            vertical_start_y_m, vertical_end_y_m = (
                (upper_y_m, lower_y_m) if starts_at_top else (lower_y_m, upper_y_m)
            )
            vertical_end = PanePoint(x_m=x_m, y_m=vertical_end_y_m)
            self._append_stroke(
                window,
                phase,
                PanePoint(x_m=x_m, y_m=vertical_start_y_m),
                vertical_end,
                strokes,
                contact_region_id=panel.panel_id,
                pane_edge_anchor_ids=self._pane_edge_anchor_ids(
                    window,
                    x_m,
                    upper_y_m=upper_y_m,
                    lower_y_m=lower_y_m,
                ),
            )
            if column_index == len(x_positions) - 1:
                continue
            self._append_stroke(
                window,
                phase,
                vertical_end,
                PanePoint(
                    x_m=x_positions[column_index + 1],
                    y_m=vertical_start_y_m,
                ),
                strokes,
                contact_region_id=panel.panel_id,
                coverage_credit=False,
            )

    def _add_n_box(
        self,
        window: WindowGeometry,
        phase: CleaningStrokePhase,
        *,
        upper_y_m: float,
        lower_y_m: float,
        starts_at_top: bool,
        left_to_right: bool,
        strokes: list[CleaningStroke],
    ) -> None:
        for panel in self._ordered_box_panels(
            window,
            upper_y_m=upper_y_m,
            lower_y_m=lower_y_m,
            left_to_right=left_to_right,
        ):
            self._add_panel_n_box(
                window,
                panel,
                phase,
                upper_y_m=upper_y_m,
                lower_y_m=lower_y_m,
                starts_at_top=starts_at_top,
                left_to_right=left_to_right,
                strokes=strokes,
            )

    def _body_boxes(
        self, upper_y_m: float, lower_y_m: float
    ) -> tuple[tuple[float, float], tuple[float, float]]:
        available_height_m = upper_y_m - lower_y_m
        if available_height_m + 1.0e-9 < self.minimum_body_stroke_m:
            raise ValueError("reachable window cannot contain broad body strokes")
        stroke_height_m = min(
            self.maximum_body_stroke_m,
            max(self.minimum_body_stroke_m, available_height_m / 2.0),
        )
        if available_height_m > 2.0 * self.maximum_body_stroke_m + 1.0e-9:
            raise ValueError("window is too tall for exactly two broad body boxes")
        middle = (upper_y_m, upper_y_m - stroke_height_m)
        lower = (lower_y_m + stroke_height_m, lower_y_m)
        return middle, lower

    def _append_stroke(
        self,
        window: WindowGeometry,
        phase: CleaningStrokePhase,
        start: PanePoint,
        end: PanePoint,
        strokes: list[CleaningStroke],
        *,
        contact_region_id: str | None = None,
        coverage_credit: bool = True,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
        pane_edge_anchor_ids: tuple[str, ...] = (),
    ) -> None:
        strokes.append(
            CleaningStroke(
                stroke_index=len(strokes),
                phase=phase,
                contact_region_id=contact_region_id or window.window_id,
                start=start,
                end=end,
                nominal_scale_m=hypot(end.x_m - start.x_m, end.y_m - start.y_m),
                coverage_credit=coverage_credit,
                surface=surface,
                intersected_member_ids=self._intersected_member_ids(window, start, end),
                pane_edge_anchor_ids=pane_edge_anchor_ids,
            )
        )

    def _pane_edge_anchor_ids(
        self,
        window: WindowGeometry,
        x_m: float,
        *,
        upper_y_m: float,
        lower_y_m: float,
    ) -> tuple[str, ...]:
        return tuple(
            panel.panel_id
            for panel in window.panels
            if self._panel_intersects_box(
                panel, upper_y_m=upper_y_m, lower_y_m=lower_y_m
            )
            and any(
                abs(x_m - edge_x_m) <= 1.0e-9
                for edge_x_m in self._panel_center_bounds(window, panel)
            )
        )

    def _panel_center_bounds(
        self, window: WindowGeometry, panel: WindowPanelGeometry
    ) -> tuple[float, ...]:
        window_lower_x_m, window_upper_x_m = self._horizontal_center_bounds(window)
        if panel.width_m <= self.brush_width_m:
            center_x_m = (panel.lower_x_m + panel.upper_x_m) / 2.0
            return (min(window_upper_x_m, max(window_lower_x_m, center_x_m)),)
        return (
            max(window_lower_x_m, panel.lower_x_m + self.brush_width_m / 2.0),
            min(window_upper_x_m, panel.upper_x_m - self.brush_width_m / 2.0),
        )

    def _panel_intersects_box(
        self,
        panel: WindowPanelGeometry,
        *,
        upper_y_m: float,
        lower_y_m: float,
    ) -> bool:
        return (
            panel.lower_y_m < upper_y_m + self.brush_height_m / 2.0
            and panel.upper_y_m > lower_y_m - self.brush_height_m / 2.0
        )

    def _horizontal_center_bounds(self, window: WindowGeometry) -> tuple[float, float]:
        return (
            self.brush_width_m / 2.0,
            window.width_m - self.brush_width_m / 2.0,
        )

    def _intersected_member_ids(
        self, window: WindowGeometry, start: PanePoint, end: PanePoint
    ) -> tuple[str, ...]:
        lower_x_m = min(start.x_m, end.x_m) - self.brush_width_m / 2.0
        upper_x_m = max(start.x_m, end.x_m) + self.brush_width_m / 2.0
        return tuple(
            member.member_id
            for member in window.exterior_members
            if lower_x_m < member.upper_x_m and upper_x_m > member.lower_x_m
        )

    def _stroke_footprint_within_window(
        self, stroke: CleaningStroke, window: WindowGeometry
    ) -> bool:
        tolerance_m = 1.0e-9
        upper_limit_y_m = (
            self._top_frame_contact_y(window) + self.brush_height_m / 2.0
            if stroke.surface is CleaningStrokeSurface.FRAME_TOP
            else window.height_m
        )
        return all(
            -tolerance_m
            <= point.x_m - self.brush_width_m / 2.0
            <= point.x_m + self.brush_width_m / 2.0
            <= window.width_m + tolerance_m
            and -tolerance_m
            <= point.y_m - self.brush_height_m / 2.0
            <= point.y_m + self.brush_height_m / 2.0
            <= upper_limit_y_m + tolerance_m
            for point in (stroke.start, stroke.end)
        )

    def _top_frame_contact_y(self, window: WindowGeometry) -> float:
        return (
            window.top_frame_contact_y_m
            if window.top_frame_contact_y_m is not None
            else window.height_m - self.brush_height_m / 2.0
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


def _sorted_unique_positions(values: tuple[float, ...]) -> tuple[float, ...]:
    positions: list[float] = []
    for value in sorted(values):
        if not positions or abs(value - positions[-1]) > 1.0e-9:
            positions.append(value)
    return tuple(positions)
