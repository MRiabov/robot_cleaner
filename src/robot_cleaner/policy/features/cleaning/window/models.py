"""Whole-window geometry, stroke, and pane coverage contracts.

The cleaning order is window-wide, not pane-first: the planner emits a dedicated
top-frame pass, then horizontal pane coverage bands that cross the whole window,
visiting the panels inside each pane coverage band. These models carry that
result without a simulator handle.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from itertools import combinations
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.policy.features.cleaning.models import PanePoint


class WindowPanelGeometry(BaseModel):
    """One cleanable glass panel in the lower-left window-local frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    panel_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float = 0.0
    upper_y_m: float

    @model_validator(mode="after")
    def validate_bounds(self) -> "WindowPanelGeometry":
        if self.upper_x_m <= self.lower_x_m or self.upper_y_m <= self.lower_y_m:
            raise ValueError("WINDOW_PANEL_BOUNDS_DEGENERATE")
        return self

    @property
    def width_m(self) -> float:
        return self.upper_x_m - self.lower_x_m

    @property
    def height_m(self) -> float:
        return self.upper_y_m - self.lower_y_m

    @property
    def area_m2(self) -> float:
        return self.width_m * self.height_m


class CleaningStrokePhase(StrEnum):
    """Repeatable top-first phase ordering for normal window cleaning.

    The pane coverage band phases name the pane coverage order, not a fixed pane
    coverage band count: a window taller than two broad strokes emits additional
    `LOWER_BOX` pane coverage bands, each distinguished by
    `CleaningStroke.pane_coverage_band_index`.
    """

    TOP_FRAME_PASS = "TOP_FRAME_PASS"
    FRAME_PASS = "FRAME_PASS"
    UPPER_BOX = "UPPER_BOX"
    MIDDLE_BOX = "MIDDLE_BOX"
    LOWER_BOX = "LOWER_BOX"
    # Repeated wide horizontal passes along a panel's top edge, emitted after the
    # pane coverage bands. Counting them as pane coverage band strokes would
    # break the N-pattern invariant.
    TOP_CORNER_SCRUB = "TOP_CORNER_SCRUB"


class CleaningStrokeRegion(StrEnum):
    """The window region one planned stroke contacts."""

    FRAME_TOP = "FRAME_TOP"
    FRAME_BOTTOM = "FRAME_BOTTOM"
    FRAME_STILE = "FRAME_STILE"
    FRAME_MULLION = "FRAME_MULLION"
    FRAME_TRANSOM = "FRAME_TRANSOM"
    REVEAL = "REVEAL"
    LINTEL = "LINTEL"
    GLASS = "GLASS"


class FrameRegion(BaseModel):
    """One non-glass cleanable rectangle in the window-local frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    region_id: Annotated[str, Field(min_length=1)]
    contact_region: CleaningStrokeRegion
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    proud_of_glass_m: Annotated[float, Field(ge=0.0, le=0.5)] = 0.0

    @model_validator(mode="after")
    def validate_bounds(self) -> "FrameRegion":
        if self.upper_x_m <= self.lower_x_m or self.upper_y_m <= self.lower_y_m:
            raise ValueError("FRAME_REGION_BOUNDS_DEGENERATE")
        if self.contact_region is CleaningStrokeRegion.GLASS:
            raise ValueError("FRAME_REGION_MUST_NOT_BE_GLASS")
        return self

    @property
    def width_m(self) -> float:
        return self.upper_x_m - self.lower_x_m

    @property
    def height_m(self) -> float:
        return self.upper_y_m - self.lower_y_m

    @property
    def runs_vertically(self) -> bool:
        return self.height_m >= self.width_m


class WindowWallReturn(BaseModel):
    """One wall return the window owns, projected onto the window face.

    A reveal or a lintel is an `ELEVATION_WALL` box, not a plastic member: it
    stands in front of the frame and no part of the head may enter it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    return_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    exterior_depth_m: float

    @model_validator(mode="after")
    def validate_bounds(self) -> "WindowWallReturn":
        if self.upper_x_m <= self.lower_x_m or self.upper_y_m <= self.lower_y_m:
            raise ValueError("WALL_RETURN_BOUNDS_DEGENERATE")
        return self

    def overlaps(
        self, lower_m: float, upper_m: float, other: tuple[float, float]
    ) -> bool:
        """Whether this return overlaps a rectangle on the window face."""
        return max(lower_m, other[0]) < min(upper_m, other[1])


class WindowGeometry(BaseModel):
    """Cleanable glass panels and exterior members for one window assembly."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)]
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]
    panels: Annotated[tuple[WindowPanelGeometry, ...], Field(min_length=1)]
    exterior_members: tuple["ExteriorMemberInterval", ...] = ()
    frame_regions: tuple[FrameRegion, ...] = ()
    wall_returns: tuple[WindowWallReturn, ...] = ()
    top_frame_contact_y_m: Annotated[float | None, Field(gt=0.0)] = None

    @model_validator(mode="after")
    def validate_partition(self) -> "WindowGeometry":
        panel_ids = [panel.panel_id for panel in self.panels]
        if len(set(panel_ids)) != len(panel_ids):
            raise ValueError("WINDOW_PANEL_ID_DUPLICATE")
        for panel in self.panels:
            if (
                panel.lower_x_m < 0.0
                or panel.upper_x_m > self.width_m
                or panel.lower_y_m < 0.0
                or panel.upper_y_m > self.height_m
            ):
                raise ValueError("WINDOW_PANEL_OUTSIDE_WINDOW")
        if any(
            max(left.lower_x_m, right.lower_x_m) < min(left.upper_x_m, right.upper_x_m)
            and max(left.lower_y_m, right.lower_y_m)
            < min(left.upper_y_m, right.upper_y_m)
            for left, right in combinations(self.panels, 2)
        ):
            raise ValueError("WINDOW_PANELS_OVERLAP")
        if any(
            member.lower_x_m < 0.0 or member.upper_x_m > self.width_m
            for member in self.exterior_members
        ):
            raise ValueError("WINDOW_MEMBER_OUTSIDE_WINDOW")
        region_ids = [region.region_id for region in self.frame_regions]
        if len(set(region_ids)) != len(region_ids):
            raise ValueError("WINDOW_FRAME_REGION_ID_DUPLICATE")
        if (
            self.top_frame_contact_y_m is not None
            and self.top_frame_contact_y_m <= self.height_m
        ):
            raise ValueError("WINDOW_TOP_FRAME_CONTACT_NOT_ABOVE_GLASS")
        return self

    @property
    def cleanable_area_m2(self) -> float:
        return sum(panel.area_m2 for panel in self.panels)


class ExteriorMemberInterval(BaseModel):
    """A physical vertical member expressed in the window-local frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    member_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float

    @model_validator(mode="after")
    def validate_positive_interval(self) -> "ExteriorMemberInterval":
        if self.upper_x_m <= self.lower_x_m:
            raise ValueError("EXTERIOR_MEMBER_INTERVAL_DEGENERATE")
        return self


class RegionContactDepths(BaseModel):
    """Brush compression per cleanable region, resolved to one approach axis."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    # Cleaning ADR 08: the plan presses 0.005 m, inside the accepted range.
    glass_compression_m: Annotated[float, Field(gt=0.0, le=0.05)] = 0.005
    frame_compression_m: Annotated[float, Field(gt=0.0, le=0.05)] = 0.005
    proud_of_glass_m: Annotated[
        Mapping[CleaningStrokeRegion, Annotated[float, Field(ge=0.0, le=0.5)]],
        Field(default_factory=dict),
    ]

    def for_region(self, pane_surface: CleaningStrokeRegion) -> float:
        """Return the tip depth behind the glass that presses this region."""
        return self.compression_m(pane_surface) - self.pane_surface_offset_m(
            pane_surface
        )

    def compression_m(self, pane_surface: CleaningStrokeRegion) -> float:
        """Return the design compression a stroke on this region holds."""
        if pane_surface is CleaningStrokeRegion.GLASS:
            return self.glass_compression_m
        return self.frame_compression_m

    def pane_surface_offset_m(self, pane_surface: CleaningStrokeRegion) -> float:
        """Return how far this region stands proud of the glass."""
        if pane_surface is CleaningStrokeRegion.GLASS:
            return 0.0
        return self.proud_of_glass_m.get(pane_surface, 0.0)


class CleaningStroke(BaseModel):
    """One contacted window-region stroke; transitions are never implicit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_index: Annotated[int, Field(ge=0)]
    phase: CleaningStrokePhase
    contact_region_id: Annotated[str, Field(min_length=1)]
    start: PanePoint
    end: PanePoint
    nominal_scale_m: Annotated[float, Field(gt=0.0)]
    pane_coverage_credit: bool = True
    contact_region: CleaningStrokeRegion = CleaningStrokeRegion.GLASS
    # How far the contacted region stands proud of the glass. The executor
    # presses at `glass_depth_m + proud_of_glass_m`, so a frame stroke and a
    # glass stroke never share one plane.
    proud_of_glass_m: Annotated[float, Field(ge=0.0, le=0.5)] = 0.0
    pane_coverage_band_index: Annotated[int, Field(ge=0)] = 0
    intersected_member_ids: tuple[str, ...] = ()
    pane_edge_anchor_ids: tuple[str, ...] = ()


class CreditedSegment(BaseModel):
    """A swept segment between two consecutive accepted waypoints of one stroke.

    The ends are the carrier's closest points to the pane, projected onto it,
    and the swath is the engaged width the bed puts on the pane at the
    compression the carrier held, the narrower of the two ends.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    start: PanePoint
    end: PanePoint
    engaged_width_m: Annotated[float, Field(ge=0.0, le=0.5)]


class CreditedStrokeSweep(BaseModel):
    """One planned stroke and the segments its run credited.

    Credit is per stroke: a segment never joins two strokes, and the credit is
    clipped to the planned stroke's footprint, so contact elsewhere on the pane
    is not pane coverage of this stroke.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke: CleaningStroke
    segments: tuple[CreditedSegment, ...] = Field(default=())


class PaneCoverage(BaseModel):
    """Swept fraction of one panel, split into top and bottom pane coverage bands."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    panel_id: Annotated[str, Field(min_length=1)]
    pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    top_pane_coverage_band_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    bottom_pane_coverage_band_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    unreached_lower_pane_coverage_band_m: Annotated[float, Field(ge=0.0)]


class WindowPaneCoverageBreakdown(BaseModel):
    """Per-panel swept pane coverage, split by pane coverage band, for one window.

    A window-level mean does not show that any particular region was cleaned:
    one panel can be carried by its sibling. Acceptance is judged on the weakest
    panel and on the top pane coverage band.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    top_pane_coverage_band_fraction: Annotated[float, Field(gt=0.0, le=1.0)]
    panels: Annotated[tuple[PaneCoverage, ...], Field(min_length=1)]

    @property
    def worst_pane_coverage_ratio(self) -> float:
        return min(panel.pane_coverage_ratio for panel in self.panels)

    @property
    def worst_pane_top_pane_coverage_band_ratio(self) -> float:
        return min(panel.top_pane_coverage_band_ratio for panel in self.panels)

    @property
    def mean_pane_coverage_ratio(self) -> float:
        return sum(panel.pane_coverage_ratio for panel in self.panels) / len(
            self.panels
        )


class WindowCleaningPathPlan(BaseModel):
    """Window-wide normal pattern and its cleanable-pane coverage contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    strokes: Annotated[tuple[CleaningStroke, ...], Field(min_length=1)]
    top_sweep_count: Annotated[int, Field(ge=0, le=6)]
    planned_pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    minimum_pane_coverage_ratio: Annotated[float, Field(ge=0.8, le=1.0)]
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    path_within_window: bool


WindowGeometry.model_rebuild()
