"""Repeatable whole-window, top-first N-pattern cleaning geometry."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from math import ceil, hypot, radians, tan

import numpy as np

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeRegion,
    CreditedSegment,
    CreditedStrokeSweep,
    FrameRegion,
    PaneCoverage,
    WindowCleaningPathPlan,
    WindowGeometry,
    WindowPaneCoverageBreakdown,
    WindowPanelGeometry,
    WindowWallReturn,
)
from robot_cleaner.policy.features.cleaning.window.wall_returns import (
    LaneEnvelope,
    clear_lane,
    place_region_lanes,
)

# Footprint edge that pane coverage does not credit. Mirrors the executor's
# `CONTACT_TANGENTIAL_TOLERANCE_M`; duplicated rather than imported because the
# executor imports this planner, so the dependency cannot also point back.
_PANE_COVERAGE_TRACKING_MARGIN_M = 0.005
# Extra end-to-end passes over the top corner strokes. The corners are the only
# glass with no neighbouring stroke on one side, so a single tangential pass
# there is both the least overlapped and the most tracking-sensitive part of the
# window.
_CORNER_REPEAT_PASSES = 2
# Overhang onto a proud glazing member that still lets the brush seat on glass.
# Mirrors the 10 mm target contact compression: a shallower overhang cannot lift
# the bristles clear of the glass plane, while a 34 mm overhang onto two 95 mm
# proud mullions held measured compression to 2.9 mm against a 9 mm acquisition
# threshold and failed a whole window at zero strokes.
_SEATING_OVERHANG_LIMIT_M = 0.010


def _ratio(covered: int, total: int) -> float:
    return covered / total if total else 0.0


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
    minimum_pane_coverage_ratio: float = 0.80
    # Footprint edge that pane coverage does not credit, because the brush cannot be
    # relied on to arrive there. Sized to the contract's tangential tolerance:
    # a commanded stroke may sit this far off in the pane plane and still be
    # accepted, so anything closer than this to the footprint edge does not
    # show that the pane surface was swept. The window's extreme corners are only
    # samples with no neighbouring stroke to fall back on, so they are exactly
    # where an over-generous footprint shows up as a real miss.
    pane_coverage_margin_m: float = _PANE_COVERAGE_TRACKING_MARGIN_M
    # Fraction of the brush width that survives the worst mast yaw in this scene.
    # A yawed brush presents a foreshortened face to the glass: at the leftmost
    # column of the exact M8 window the mast yaws 0.567 rad and 350 mm of bristle
    # covers only 295 mm of pane, so crediting the full width overstates pane coverage
    # by 55 mm exactly where the outermost strokes are. The planner cannot compute
    # this -- yaw is mast geometry, which lives outside the policy layer -- so the
    # caller that owns the mapping supplies it. 1.0 keeps the geometric width for
    # scenes that have not measured their own.
    pane_coverage_width_fraction: float = 1.0
    # The head's collision envelope and the clearance it keeps from a wall
    # return. The bed is `brush_width_m` long from tip to tip, but the rigid
    # head box is `0.42 m` wide, so a lane the bed can reach can still put a
    # corner of the head inside a return. A member at the window's edge is swept
    # by the side of the bed instead (cleaning ADR 10).
    lane_envelope: LaneEnvelope = field(default_factory=LaneEnvelope)
    # Whether the dedicated top-frame pass is emitted. It sweeps *above* the glass,
    # at `top_frame_contact_y_m`, so on an opening tucked under the eaves it is the
    # one stroke set that cannot clear: at the upper-storey window the pass wants
    # head z 6.2907 while the roof fascia hangs to 6.273, and being stroke 0 it
    # failed the whole window at 0/37 before any glass was touched. Every GLASS
    # stroke there tops out at 6.2184 and is clear, so 97.2% of the pane
    # (1098 of 1130 mm) is reachable once the frame pass is withheld.
    #
    # The per-region preflight in `plan_window_pass` owns whether the top rail can
    # be seated; this flag lets a diagnostic plan withhold its repeats without
    # changing the frame-region derivation.
    sweep_top_frame: bool = True

    def __post_init__(self) -> None:
        if self.brush_width_m <= 0.0 or self.brush_height_m <= 0.0:
            raise ValueError("brush footprint must be positive")
        if self.pane_coverage_margin_m < 0.0:
            raise ValueError("pane coverage margin must not be negative")
        if not 0.0 <= self.overlap_ratio < 1.0:
            raise ValueError("overlap ratio must be in [0.0, 1.0)")
        if not 4 <= self.top_sweep_count <= 6:
            raise ValueError("top sweep count must be between four and six")
        if self.top_box_stroke_m <= 0.0:
            raise ValueError("upper-box stroke height must be positive")
        if not 0.0 < self.nominal_advance_angle_deg < 90.0:
            raise ValueError("advance angle must lie between zero and 90 degrees")
        if not 0.50 <= self.minimum_body_stroke_m <= self.maximum_body_stroke_m <= 0.75:
            raise ValueError("body strokes must remain in the 0.50-0.75 m range")
        if not 0.80 <= self.minimum_pane_coverage_ratio <= 1.0:
            raise ValueError("minimum pane coverage must be at least 80 percent")

    def plan(
        self,
        window: WindowGeometry,
        *,
        reachable_lower_y_m: float = 0.0,
        reachable_upper_y_m: float | None = None,
    ) -> WindowCleaningPathPlan:
        """Return top-frame strokes and ordered upper, middle, and lower N boxes.

        `reachable_upper_y_m` is the mirror of `reachable_lower_y_m`: the highest
        glass the tool envelope can occupy. It exists because an opening tucked
        under the eaves is bounded from above exactly as a projecting sill bounds
        it from below -- at the upper-storey window the roof fascia hangs to
        z 6.273 against glass topping at 6.305, and the compliant sweep envelope
        clips it until the top pane coverage band drops about 100 mm. None keeps
        the full height.
        """
        ceiling_y_m = (
            window.height_m if reachable_upper_y_m is None else reachable_upper_y_m
        )
        self._validate_window(window, reachable_lower_y_m, ceiling_y_m)
        planned_pane_coverage_ratio = self._reachable_pane_coverage_ratio(
            window, reachable_lower_y_m, ceiling_y_m
        )
        if planned_pane_coverage_ratio + 1.0e-9 < self.minimum_pane_coverage_ratio:
            raise ValueError("reachable pane coverage is below 80 percent")

        upper_y_m = ceiling_y_m - self.brush_height_m / 2.0
        lower_y_m = reachable_lower_y_m + self.brush_height_m / 2.0
        upper_box_lower_y_m = upper_y_m - self.top_box_stroke_m
        body_boxes = self._body_boxes(upper_box_lower_y_m, lower_y_m)

        strokes: list[CleaningStroke] = []
        top_sweep_count = self._add_top_strokes(window, strokes)
        # Frames before glass: swarf and grit dislodged from a member would
        # otherwise fall onto glass already cleaned below it.
        self._add_frame_region_strokes(
            window, strokes, reachable_lower_y_m=reachable_lower_y_m
        )
        # The upper box is the fixed-height first pane coverage band; the body
        # splitter owns everything beneath it. Direction alternates so
        # consecutive pane coverage bands hand off at the same edge instead of
        # returning across the whole window.
        pane_coverage_bands = (
            (upper_y_m, upper_box_lower_y_m),
            *body_boxes,
        )
        for pane_coverage_band_index, (
            pane_coverage_band_upper_y_m,
            pane_coverage_band_lower_y_m,
        ) in enumerate(pane_coverage_bands):
            self._add_n_box(
                window,
                _pane_coverage_band_phase(pane_coverage_band_index),
                upper_y_m=pane_coverage_band_upper_y_m,
                lower_y_m=pane_coverage_band_lower_y_m,
                # Sweep each column upward, not downward. Descending a stroke
                # requires the mast to retract: measured 0.87-0.91 mm of
                # retraction per mm of descent, so a pane coverage band 2
                # down-stroke asks for 430 mm of retraction while the brush is
                # loaded. The extension axis cannot do that -- 200 N against an
                # 80 kN/m gain holds 2.5 mm of error -- and the head stalls
                # exactly where it runs out: at extension 0.593 m, head z 2.3264
                # against a measured 2.3243, leaving 163 mm of the
                # pane coverage band unswept while every stroke
                # still reported confirmed. Extending under load is instead
                # *assisted* by the brush reaction.
                starts_at_top=False,
                left_to_right=pane_coverage_band_index % 2 == 1,
                pane_coverage_band_index=pane_coverage_band_index,
                strokes=strokes,
            )

        self._add_top_corner_scrubs(window, upper_y_m, strokes)

        path_within_window = all(
            self._stroke_footprint_within_window(stroke, window) for stroke in strokes
        )
        if not path_within_window:
            raise RuntimeError("window planner emitted a stroke outside the window")
        return WindowCleaningPathPlan(
            window_id=window.window_id,
            strokes=tuple(strokes),
            top_sweep_count=top_sweep_count,
            planned_pane_coverage_ratio=planned_pane_coverage_ratio,
            minimum_pane_coverage_ratio=self.minimum_pane_coverage_ratio,
            reachable_lower_y_m=reachable_lower_y_m,
            path_within_window=path_within_window,
        )

    def _validate_window(
        self,
        window: WindowGeometry,
        reachable_lower_y_m: float,
        reachable_upper_y_m: float,
    ) -> None:
        if not 0.0 <= reachable_lower_y_m < window.height_m:
            raise ValueError("reachable lower bound lies outside the window")
        if not reachable_lower_y_m < reachable_upper_y_m <= window.height_m:
            raise ValueError("reachable upper bound lies outside the window")
        if window.width_m + 1.0e-9 < self.brush_width_m:
            raise ValueError("brush footprint exceeds the complete window")
        usable_height_m = (
            reachable_upper_y_m - reachable_lower_y_m - self.brush_height_m
        )
        if usable_height_m + 1.0e-9 < self.top_box_stroke_m:
            raise ValueError("reachable window cannot contain the upper cleaning box")

    def _add_top_strokes(
        self,
        window: WindowGeometry,
        strokes: list[CleaningStroke],
    ) -> int:
        """Emit the repeated top-rail pass and return how many sweeps it took.

        The pass keeps the head clear of the lintel above and the reveals beside
        it, so it stops short of both and runs on the rail's lower edge where
        the head's box still fits under the lintel. A pass with no admissible
        line is withheld, exactly as `sweep_top_frame` withholds it; the frame
        preflight owns whether the rail can be seated.
        """
        if not self.sweep_top_frame:
            return 0
        top_region = next(
            (
                region
                for region in window.frame_regions
                if region.contact_region is CleaningStrokeRegion.FRAME_TOP
            ),
            None,
        )
        if top_region is not None:
            lanes, trimmed = clear_lane(
                along=self._lane_extent(
                    top_region.lower_x_m, top_region.upper_x_m, self.brush_width_m
                ),
                cross=(top_region.lower_y_m, top_region.upper_y_m),
                cross_span_m=self.brush_height_m,
                candidates=((top_region.lower_y_m + top_region.upper_y_m) / 2.0,),
                wall_returns=window.wall_returns,
                envelope=self.lane_envelope,
                vertical=False,
            )
            if not lanes or trimmed is None:
                return 0
            left_x_m, right_x_m = trimmed
            y_positions = tuple(lanes[0] for _ in range(self.top_sweep_count))
            contact_region_id = top_region.region_id
            proud_of_glass_m = top_region.proud_of_glass_m
        else:
            left_x_m, right_x_m = self._horizontal_center_bounds(window)
            y_positions = tuple(
                self._top_frame_contact_y(window) for _ in range(self.top_sweep_count)
            )
            contact_region_id = window.frame_id
            proud_of_glass_m = 0.0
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
                contact_region_id=contact_region_id,
                pane_coverage_credit=False,
                contact_region=CleaningStrokeRegion.FRAME_TOP,
                proud_of_glass_m=proud_of_glass_m,
            )
        return len(y_positions)

    def _add_top_corner_scrubs(
        self,
        window: WindowGeometry,
        upper_y_m: float,
        strokes: list[CleaningStroke],
    ) -> None:
        """Scrub the top corners with repeated full-width end-to-end passes.

        The vertical pane coverage band strokes reach the top corners only with
        the outermost corner of the brush, on a single tangential pass, with no
        neighbouring stroke on either the outboard or the upper side. Measured
        against the exact M8 window the rightmost pane coverage band centreline
        stops 160 mm short of the glass edge in x and 45 mm short in y, so the
        corner was credited purely
        by an idealised half-brush overhang landing exactly on both edges -- zero
        margin, against 18.8 mm mean measured mast lag.

        A horizontal pass along a panel's full width covers both of that panel's
        top corners in one continuous motion and overlaps every vertical pane
        coverage band it crosses, so a corner stops depending on a single pass
        arriving perfectly. The pass is emitted per panel, not across the window:
        a glass stroke may not cross a mullion in contact, which requires a dry
        backed-off transition. They come last so the least-certain glass is
        revisited after the pane coverage bands have finished, and they repeat
        because one pass at the least overlapped part of the window is what
        created this gap.
        """
        for panel in window.panels:
            if panel.upper_y_m <= upper_y_m:
                continue
            if not self._panel_is_sweepable(window, panel):
                continue
            bounds = self._panel_center_bounds(window, panel)
            if len(bounds) == 1:
                continue
            left_x_m, right_x_m = bounds
            if right_x_m <= left_x_m:
                continue
            for index in range(_CORNER_REPEAT_PASSES):
                start = PanePoint(x_m=left_x_m, y_m=upper_y_m)
                end = PanePoint(x_m=right_x_m, y_m=upper_y_m)
                # Alternate so the second pass returns along the same line rather
                # than dry-transiting the panel width to restart at the same edge.
                if index % 2:
                    start, end = end, start
                self._append_stroke(
                    window,
                    CleaningStrokePhase.TOP_CORNER_SCRUB,
                    start,
                    end,
                    strokes,
                    contact_region_id=panel.panel_id,
                    contact_region=CleaningStrokeRegion.GLASS,
                )

    def _add_frame_region_strokes(
        self,
        window: WindowGeometry,
        strokes: list[CleaningStroke],
        *,
        reachable_lower_y_m: float,
    ) -> None:
        """Sweep every non-glass region with the same serpentine primitive.

        A region is swept along its long axis so a tall stile gets vertical
        strokes and a wide lintel horizontal ones. Lane spacing reuses the glass
        overlap rule, so a member narrower than one brush needs a single lane
        down its centre and nothing wider is left unswept.

        Regions are visited highest-first, then left to right, so consecutive
        sweeps are neighbours. Declaration order would send the brush back and
        forth across the whole opening between members.
        """
        for region in self._ordered_frame_regions(window):
            for stroke_index, (start, end) in enumerate(
                self.region_lanes(
                    region,
                    reachable_lower_y_m=reachable_lower_y_m,
                    wall_returns=window.wall_returns,
                )
            ):
                if hypot(end.x_m - start.x_m, end.y_m - start.y_m) <= 1.0e-9:
                    # A region shorter than the brush along its own long axis is
                    # already covered by the neighbouring pass; a zero-length
                    # stroke would carry no contact direction.
                    continue
                # The stroke presses the plane the bed meets. A lane centred on
                # its member presses the member; a lane moved inboard to clear a
                # wall return presses the glass beside it and wipes the member
                # with the side of the bed (cleaning ADR 10).
                on_member = (
                    region.lower_x_m <= start.x_m <= region.upper_x_m
                    if region.runs_vertically
                    else region.lower_y_m <= start.y_m <= region.upper_y_m
                )
                self._append_stroke(
                    window,
                    CleaningStrokePhase.FRAME_PASS,
                    start if stroke_index % 2 == 0 else end,
                    end if stroke_index % 2 == 0 else start,
                    strokes,
                    contact_region_id=region.region_id,
                    pane_coverage_credit=False,
                    contact_region=region.contact_region,
                    proud_of_glass_m=(region.proud_of_glass_m if on_member else 0.0),
                )

    def _ordered_frame_regions(self, window: WindowGeometry) -> tuple[FrameRegion, ...]:
        """Order swept regions so the brush moves between adjacent members."""
        return tuple(
            sorted(
                (
                    region
                    for region in window.frame_regions
                    # The top rail is swept by the dedicated top pass, which
                    # repeats its line; a second region sweep would double it.
                    if region.contact_region is not CleaningStrokeRegion.FRAME_TOP
                ),
                key=lambda region: (-region.upper_y_m, region.lower_x_m),
            )
        )

    def region_lanes(
        self,
        region: FrameRegion,
        *,
        reachable_lower_y_m: float = 0.0,
        wall_returns: Sequence[WindowWallReturn] = (),
    ) -> tuple[tuple[PanePoint, PanePoint], ...]:
        """Return centre-line lanes covering one region along its long axis.

        The placement keeps the head's box clear of every wall return and shortens
        the stroke where a return crosses it; a member at the window's edge is
        swept by the side of the bed (cleaning ADR 10).
        """
        vertical = region.runs_vertically
        return place_region_lanes(
            region,
            along=self._lane_extent(
                region.lower_y_m if vertical else region.lower_x_m,
                region.upper_y_m if vertical else region.upper_x_m,
                self.brush_height_m if vertical else self.brush_width_m,
            ),
            cross=(
                (region.lower_x_m, region.upper_x_m)
                if vertical
                else (region.lower_y_m, region.upper_y_m)
            ),
            cross_span_m=self.brush_width_m if vertical else self.brush_height_m,
            along_span_m=self.brush_height_m if vertical else self.brush_width_m,
            overlap_ratio=self.overlap_ratio,
            reachable_lower_y_m=reachable_lower_y_m,
            wall_returns=wall_returns,
            envelope=self.lane_envelope,
        )

    @staticmethod
    def _lane_extent(
        lower_m: float, upper_m: float, brush_span_m: float
    ) -> tuple[float, float]:
        """Return the travel limits of one lane, collapsing if shorter than the brush."""
        inset_lower_m = lower_m + brush_span_m / 2.0
        inset_upper_m = upper_m - brush_span_m / 2.0
        if inset_upper_m <= inset_lower_m:
            centre_m = (lower_m + upper_m) / 2.0
            return (centre_m, centre_m)
        return (inset_lower_m, inset_upper_m)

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
                    and self._panel_is_sweepable(window, panel)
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
        maximum_pane_coverage_advance_m = self.brush_width_m * (
            1.0 - self.overlap_ratio
        )
        nominal_angle_advance_m = stroke_height_m * tan(
            radians(self.nominal_advance_angle_deg)
        )
        maximum_advance_m = min(
            maximum_pane_coverage_advance_m, nominal_angle_advance_m
        )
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
        pane_coverage_band_index: int,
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
                pane_coverage_band_index=pane_coverage_band_index,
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
                pane_coverage_credit=False,
                pane_coverage_band_index=pane_coverage_band_index,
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
        pane_coverage_band_index: int = 0,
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
                pane_coverage_band_index=pane_coverage_band_index,
                strokes=strokes,
            )

    def _body_boxes(
        self, upper_y_m: float, lower_y_m: float
    ) -> tuple[tuple[float, float], ...]:
        """Split the body height into as many broad pane coverage bands as it needs.

        Pane coverage bands are laid out from the top down at a uniform height
        chosen inside the broad-stroke range. The final pane coverage band is
        anchored to the bottom rather than left short, so consecutive pane
        coverage bands overlap instead of leaving an uncleaned seam where a
        division falls between two stroke heights.
        """
        available_height_m = upper_y_m - lower_y_m
        if available_height_m + 1.0e-9 < self.minimum_body_stroke_m:
            raise ValueError("reachable window cannot contain broad body strokes")
        pane_coverage_band_count = max(
            2, ceil(available_height_m / self.maximum_body_stroke_m)
        )
        stroke_height_m = min(
            self.maximum_body_stroke_m,
            max(
                self.minimum_body_stroke_m,
                available_height_m / pane_coverage_band_count,
            ),
        )
        pane_coverage_bands = [
            (
                upper_y_m - index * stroke_height_m,
                upper_y_m - (index + 1) * stroke_height_m,
            )
            for index in range(pane_coverage_band_count - 1)
        ]
        pane_coverage_bands.append((lower_y_m + stroke_height_m, lower_y_m))
        return tuple(pane_coverage_bands)

    def _append_stroke(
        self,
        window: WindowGeometry,
        phase: CleaningStrokePhase,
        start: PanePoint,
        end: PanePoint,
        strokes: list[CleaningStroke],
        *,
        contact_region_id: str | None = None,
        pane_coverage_credit: bool = True,
        contact_region: CleaningStrokeRegion = CleaningStrokeRegion.GLASS,
        proud_of_glass_m: float = 0.0,
        pane_coverage_band_index: int = 0,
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
                pane_coverage_credit=pane_coverage_credit,
                pane_coverage_band_index=pane_coverage_band_index,
                contact_region=contact_region,
                proud_of_glass_m=proud_of_glass_m,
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

    def _credited_half_width_m(self) -> float:
        """Half-width pane coverage may credit, after yaw foreshortening and margin."""
        return (
            self.brush_width_m * self.pane_coverage_width_fraction / 2.0
            - self.pane_coverage_margin_m
        )

    def _panel_is_sweepable(
        self, window: WindowGeometry, panel: WindowPanelGeometry
    ) -> bool:
        """Whether the brush can seat on this panel without riding a proud member.

        A panel narrower than the brush is swept from a single centre line, so the
        footprint overhangs both edges. Where those edges are proud glazing
        members that is not a harmless overhang: the members stand about 95 mm in
        front of the glass, so the brush rides up on them and never reaches the
        glass plane at all. Measured on a 282 mm panel between two 75 mm mullions
        the brush overhung 34 mm onto each and compression peaked at 2.9 mm
        against a 9 mm acquisition threshold, so the window failed at 0 of 28
        strokes.

        Declining the panel keeps the rest of the window cleanable and reports the
        shortfall through the pane coverage ratio, which is a truthful partial result
        rather than a whole-window fault. A narrower tool is what would actually
        reach these panels.
        """
        if panel.width_m + 1.0e-9 >= self.brush_width_m:
            return True
        # Judge the *depth* of the overhang, not merely that one exists. A brush
        # a fraction of a millimetre wider than its panel grazes the neighbouring
        # member and still seats on glass; the failure needs enough of the
        # footprint up on a proud member to hold the bristles off the glass. The
        # threshold is the compression the policy must develop to call contact
        # acquired, since an overhang shallower than that cannot rob it.
        half_width_m = self.brush_width_m / 2.0
        center_x_m = (panel.lower_x_m + panel.upper_x_m) / 2.0
        lower_x_m = center_x_m - half_width_m
        upper_x_m = center_x_m + half_width_m
        return not any(
            min(upper_x_m, member.upper_x_m) - max(lower_x_m, member.lower_x_m)
            > _SEATING_OVERHANG_LIMIT_M
            for member in window.exterior_members
        )

    def _panel_center_bounds(
        self, window: WindowGeometry, panel: WindowPanelGeometry
    ) -> tuple[float, ...]:
        window_lower_x_m, window_upper_x_m = self._horizontal_center_bounds(window)
        # Inset by half the PHYSICAL brush. Pane coverage is credited over the narrower
        # foreshortened face, and insetting by that credited half-width instead
        # does spread the columns further out -- but on this window it put two of
        # them at 1.0183 and 0.6792, whose 350 mm footprints straddle the 95 mm
        # proud mullion at [0.8112, 0.8862]. The brush cannot seat on glass while
        # riding a member that proud, and a window that had been cleaning 37/37
        # dropped to 21/37 on MOUNTED_OBSTACLE_CLEARANCE.
        #
        # Clamping the columns off the mullion afterwards was tried and is not
        # worth its complexity: it reintroduces the edge cases the plain inset
        # never had, for a few percent of edge pane coverage. The narrow-panel shortfall
        # this was meant to address is real but belongs in stroke *count* or an
        # explicit edge pass, not in moving the outer column onto a member.
        inset_m = self.brush_width_m / 2.0
        if panel.width_m <= self.brush_width_m:
            center_x_m = (panel.lower_x_m + panel.upper_x_m) / 2.0
            return (min(window_upper_x_m, max(window_lower_x_m, center_x_m)),)
        return (
            max(window_lower_x_m, panel.lower_x_m + inset_m),
            min(window_upper_x_m, panel.upper_x_m - inset_m),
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
        """Confirm a stroke's brush footprint stays inside its own region bounds.

        Glass strokes are held to the glass box. Frame-region strokes are held to
        the region that produced them instead, because reveals and the lintel are
        wall returns that legitimately lie outside the glass opening.
        """
        tolerance_m = 1.0e-9
        match stroke.contact_region:
            case CleaningStrokeRegion.GLASS:
                bounds = (0.0, window.width_m, 0.0, window.height_m)
            case _:
                region = self._region_for(window, stroke.contact_region_id)
                if region is None:
                    if stroke.contact_region is not CleaningStrokeRegion.FRAME_TOP:
                        return False
                    bounds = (
                        0.0,
                        window.width_m,
                        0.0,
                        self._top_frame_contact_y(window) + self.brush_height_m / 2.0,
                    )
                else:
                    # A member narrower than the brush cannot be swept without
                    # the footprint overhanging it, so the region is allowed one
                    # brush half-span of margin on each axis. That overhang lands
                    # on the adjacent glass or wall, which is cleanable either
                    # way; what matters is that the stroke stays anchored to its
                    # own member.
                    bounds = (
                        region.lower_x_m - self.brush_width_m / 2.0,
                        region.upper_x_m + self.brush_width_m / 2.0,
                        region.lower_y_m - self.brush_height_m / 2.0,
                        region.upper_y_m + self.brush_height_m / 2.0,
                    )
        lower_x_m, upper_x_m, lower_y_m, upper_y_m = bounds
        if stroke.contact_region is CleaningStrokeRegion.GLASS:
            return all(
                lower_x_m - tolerance_m
                <= point.x_m - self.brush_width_m / 2.0
                <= point.x_m + self.brush_width_m / 2.0
                <= upper_x_m + tolerance_m
                and lower_y_m - tolerance_m
                <= point.y_m - self.brush_height_m / 2.0
                <= point.y_m + self.brush_height_m / 2.0
                <= upper_y_m + tolerance_m
                for point in (stroke.start, stroke.end)
            )
        # A frame member narrower than the brush is swept by the bed's corner,
        # so the lane centre may sit up to half a brush span past the member:
        # the bound is on the lane, not on the whole footprint.
        return all(
            lower_x_m - tolerance_m <= point.x_m <= upper_x_m + tolerance_m
            and lower_y_m - tolerance_m <= point.y_m <= upper_y_m + tolerance_m
            for point in (stroke.start, stroke.end)
        )

    @staticmethod
    def _region_for(
        window: WindowGeometry, contact_region_id: str
    ) -> FrameRegion | None:
        return next(
            (
                region
                for region in window.frame_regions
                if region.region_id == contact_region_id
            ),
            None,
        )

    def _top_frame_contact_y(self, window: WindowGeometry) -> float:
        return (
            window.top_frame_contact_y_m
            if window.top_frame_contact_y_m is not None
            else window.height_m - self.brush_height_m / 2.0
        )

    def _reachable_pane_coverage_ratio(
        self,
        window: WindowGeometry,
        reachable_lower_y_m: float,
        reachable_upper_y_m: float,
    ) -> float:
        """Return the fraction of glass lying above the reach floor.

        This is the *plannable* upper bound, used to reject a window whose glass
        is mostly out of reach before any stroke is emitted. It deliberately does
        not measure the emitted path; `measured_pane_coverage_ratio` does that, and
        the two are compared once strokes exist.

        A panel the brush cannot seat on counts as uncovered here rather than
        being silently dropped, so a window whose narrow panels put it under the
        minimum is refused up front instead of running to a partial result.
        """
        covered_area_m2 = sum(
            panel.width_m
            * max(
                0.0,
                min(panel.upper_y_m, reachable_upper_y_m)
                - max(panel.lower_y_m, reachable_lower_y_m),
            )
            for panel in window.panels
            if self._panel_is_sweepable(window, panel)
        )
        return min(1.0, covered_area_m2 / window.cleanable_area_m2)

    def credited_pane_coverage_ratio(
        self,
        window: WindowGeometry,
        sweeps: tuple[CreditedStrokeSweep, ...],
        *,
        reachable_lower_y_m: float = 0.0,
        samples_across: int = 160,
        samples_up: int = 160,
    ) -> float:
        """Measure reachable glass credited by the strokes a run actually swept.

        Credit is per stroke (cleaning requirement 10). A segment joins two
        consecutive accepted waypoints of one stroke and is never drawn across
        from one stroke to the next, so a jump between strokes credits nothing; an
        isolated waypoint has no segment and credits nothing; and a segment
        credits only the part of the pane inside its own planned stroke's
        footprint, so contact elsewhere is not pane coverage of that stroke.

        Consecutive samples are still joined: stamping waypoints alone is
        structurally unable to score a correct run, because the waypoints are
        further apart than the swath is tall.
        """
        covered = 0
        total = 0
        for panel in window.panels:
            mask = self._panel_credit_mask(
                window,
                panel,
                sweeps,
                reachable_lower_y_m=reachable_lower_y_m,
                samples_across=samples_across,
                samples_up=samples_up,
            )
            if mask is None:
                continue
            covered += int(mask[0].sum())
            total += mask[0].size
        return _ratio(covered, total)

    def credited_pane_coverage_breakdown(
        self,
        window: WindowGeometry,
        sweeps: tuple[CreditedStrokeSweep, ...],
        *,
        reachable_lower_y_m: float = 0.0,
        top_pane_coverage_band_fraction: float = 0.60,
        samples_across: int = 160,
        samples_up: int = 160,
    ) -> WindowPaneCoverageBreakdown:
        """Measure credited glass per panel, and per pane coverage band within
        each panel.

        A window-level mean does not show that any particular region was
        cleaned. A run scoring 0.827 overall had its right panel at 0.612 with the
        whole bottom third of it never touched: the wide panel's 0.935 carried the
        average over the bar. Averaging is exactly the wrong operation for a
        question of the form "was every part of it swept".

        The top pane coverage band is reported separately because it is the part
        that matters most -- it is the dirtiest, and water sheeting down means a
        missed strip at the sill is far less costly than a missed strip at the
        head.
        """
        panels: list[PaneCoverage] = []
        for panel in window.panels:
            mask = self._panel_credit_mask(
                window,
                panel,
                sweeps,
                reachable_lower_y_m=reachable_lower_y_m,
                samples_across=samples_across,
                samples_up=samples_up,
            )
            if mask is None:
                continue
            covered, grid_y = mask
            lower_y_m = max(panel.lower_y_m, reachable_lower_y_m)
            split_y_m = (
                panel.upper_y_m
                - (panel.upper_y_m - lower_y_m) * top_pane_coverage_band_fraction
            )
            top = grid_y >= split_y_m
            panels.append(
                PaneCoverage(
                    panel_id=panel.panel_id,
                    pane_coverage_ratio=_ratio(int(covered.sum()), covered.size),
                    top_pane_coverage_band_ratio=_ratio(
                        int(covered[top].sum()), int(top.sum())
                    ),
                    bottom_pane_coverage_band_ratio=_ratio(
                        int(covered[~top].sum()), int((~top).sum())
                    ),
                    reachable_lower_y_m=lower_y_m,
                    unreached_lower_pane_coverage_band_m=max(
                        0.0, lower_y_m - panel.lower_y_m
                    ),
                )
            )
        return WindowPaneCoverageBreakdown(
            window_id=window.window_id,
            top_pane_coverage_band_fraction=top_pane_coverage_band_fraction,
            panels=tuple(panels),
        )

    def stroke_credit_ratio(
        self, sweep: CreditedStrokeSweep, *, samples_along: int = 96
    ) -> float:
        """Return the fraction of a planned stroke's footprint its run swept.

        This is the stroke's own number, whatever region it contacts, so a
        frame stroke is read the same way as a glass one.
        """
        half_width_m = self._credited_half_width_m()
        half_height_m = self.brush_height_m / 2.0 - self.pane_coverage_margin_m
        stroke = sweep.stroke
        lower_x_m = min(stroke.start.x_m, stroke.end.x_m) - half_width_m
        upper_x_m = max(stroke.start.x_m, stroke.end.x_m) + half_width_m
        lower_y_m = min(stroke.start.y_m, stroke.end.y_m) - half_height_m
        upper_y_m = max(stroke.start.y_m, stroke.end.y_m) + half_height_m
        grid_x, grid_y = np.meshgrid(
            np.linspace(lower_x_m, upper_x_m, samples_along),
            np.linspace(lower_y_m, upper_y_m, samples_along),
        )
        planned = self._footprint_mask(
            grid_x, grid_y, stroke.start, stroke.end, half_height_m
        )
        swept = self._sweep_mask(grid_x, grid_y, sweep) & planned
        return _ratio(int(swept.sum()), int(planned.sum()))

    def measured_pane_coverage_ratio(
        self,
        window: WindowGeometry,
        strokes: tuple[CleaningStroke, ...],
        *,
        reachable_lower_y_m: float = 0.0,
        samples_across: int = 160,
        samples_up: int = 160,
    ) -> float:
        """Measure the reachable glass the emitted strokes would sweep.

        The plan is credited as if every stroke ran end to end at the planned
        footprint, through the same raster the run's credit uses. The grid is
        laid over reachable glass only, so an unreachable sill pane coverage
        band does not count against the score.
        """
        sweeps = tuple(
            CreditedStrokeSweep(
                stroke=stroke,
                segments=(
                    CreditedSegment(
                        start=stroke.start,
                        end=stroke.end,
                        engaged_width_m=self.brush_height_m,
                    ),
                ),
            )
            for stroke in strokes
        )
        return self.credited_pane_coverage_ratio(
            window,
            sweeps,
            reachable_lower_y_m=reachable_lower_y_m,
            samples_across=samples_across,
            samples_up=samples_up,
        )

    def _panel_credit_mask(
        self,
        window: WindowGeometry,
        panel: WindowPanelGeometry,
        sweeps: tuple[CreditedStrokeSweep, ...],
        *,
        reachable_lower_y_m: float,
        samples_across: int,
        samples_up: int,
    ) -> tuple[np.ndarray, np.ndarray] | None:
        """Return the credited grid over one panel's reachable glass and its y."""
        del window
        lower_y_m = max(panel.lower_y_m, reachable_lower_y_m)
        if lower_y_m >= panel.upper_y_m:
            return None
        grid_x, grid_y = np.meshgrid(
            panel.lower_x_m
            + panel.width_m * (np.arange(samples_across) + 0.5) / samples_across,
            lower_y_m
            + (panel.upper_y_m - lower_y_m)
            * (np.arange(samples_up) + 0.5)
            / samples_up,
        )
        covered = np.zeros(grid_x.shape, dtype=bool)
        half_height_m = self.brush_height_m / 2.0 - self.pane_coverage_margin_m
        for sweep in sweeps:
            if (
                not sweep.stroke.pane_coverage_credit
                or sweep.stroke.contact_region is not CleaningStrokeRegion.GLASS
            ):
                continue
            planned = self._footprint_mask(
                grid_x, grid_y, sweep.stroke.start, sweep.stroke.end, half_height_m
            )
            covered |= planned & self._sweep_mask(grid_x, grid_y, sweep)
        return covered, grid_y

    def _sweep_mask(
        self, grid_x: np.ndarray, grid_y: np.ndarray, sweep: CreditedStrokeSweep
    ) -> np.ndarray:
        swept = np.zeros(grid_x.shape, dtype=bool)
        for segment in sweep.segments:
            half_height_m = segment.engaged_width_m / 2.0 - self.pane_coverage_margin_m
            if half_height_m <= 0.0:
                continue
            swept |= self._footprint_mask(
                grid_x, grid_y, segment.start, segment.end, half_height_m
            )
        return swept

    def _footprint_mask(
        self,
        grid_x: np.ndarray,
        grid_y: np.ndarray,
        start: PanePoint,
        end: PanePoint,
        half_height_m: float,
    ) -> np.ndarray:
        """Whether each grid point falls inside the footprint swept along a segment.

        Credit only the part of the footprint that survives tracking error.
        Crediting the full half-brush assumes the brush arrives exactly where it
        was commanded, and the extreme corners of a window are covered by
        nothing else: the top-right sample sat at stroke centre + 0.175 m in x
        and + 0.060 m in y, both exactly the half-brush, so the credit had zero
        margin in either axis. A rectangle the brush must overlap by the pane
        coverage margin is the honest footprint.
        """
        half_width_m = self._credited_half_width_m()
        if half_width_m <= 0.0 or half_height_m <= 0.0:
            raise ValueError("pane coverage margin exceeds the brush footprint")
        segment_x_m = end.x_m - start.x_m
        segment_y_m = end.y_m - start.y_m
        length_squared = segment_x_m**2 + segment_y_m**2
        if length_squared <= 1.0e-12:
            travel = np.zeros(grid_x.shape)
        else:
            travel = np.clip(
                (
                    (grid_x - start.x_m) * segment_x_m
                    + (grid_y - start.y_m) * segment_y_m
                )
                / length_squared,
                0.0,
                1.0,
            )
        nearest_x_m = start.x_m + travel * segment_x_m
        nearest_y_m = start.y_m + travel * segment_y_m
        return (np.abs(grid_x - nearest_x_m) <= half_width_m + 1.0e-9) & (
            np.abs(grid_y - nearest_y_m) <= half_height_m + 1.0e-9
        )


def _pane_coverage_band_phase(
    pane_coverage_band_index: int,
) -> CleaningStrokePhase:
    """Name a pane coverage band.

    Pane coverage bands past the named three repeat LOWER_BOX.
    """
    match pane_coverage_band_index:
        case 0:
            return CleaningStrokePhase.UPPER_BOX
        case 1:
            return CleaningStrokePhase.MIDDLE_BOX
        case _:
            return CleaningStrokePhase.LOWER_BOX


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
