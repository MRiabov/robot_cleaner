"""Typed pane/window geometry and deterministic cleaning-path contracts."""

from collections.abc import Mapping
from enum import StrEnum
from itertools import combinations
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PanePoint(BaseModel):
    """A point in metres in a pane's lower-left, right-handed local frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float


class PaneGeometry(BaseModel):
    """Exact rectangular pane geometry supplied by the simulator oracle."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)]
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]


class ExteriorMemberInterval(BaseModel):
    """A physical vertical member expressed in a pane's exact local frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    member_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float

    @model_validator(mode="after")
    def validate_positive_interval(self) -> "ExteriorMemberInterval":
        if self.upper_x_m <= self.lower_x_m:
            raise ValueError("EXTERIOR_MEMBER_INTERVAL_DEGENERATE")
        return self


class MastTargetPose(BaseModel):
    """A bounded mast target pose, never a simulator-specific actuator command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    yaw_rad: Annotated[float, Field(ge=-3.14, le=3.14)]
    elevation_rad: Annotated[float, Field(ge=0.0, le=1.57)]
    extension_m: Annotated[float, Field(ge=0.0, le=6.0)]


class PaneTarget(BaseModel):
    """Oracle target data needed to align, clean, and retract one pane."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry: PaneGeometry
    cleaning_start_pose: MastTargetPose
    retracted_pose: MastTargetPose


class VerticalPass(BaseModel):
    """One pane-local vertical stroke, with alternating direction allowed."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pass_index: Annotated[int, Field(ge=0)]
    start: PanePoint
    end: PanePoint


class CleaningPathPlan(BaseModel):
    """A deterministic vertical-pass plan and its geometric coverage result."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    passes: tuple[VerticalPass, ...]
    edge_or_rinse_path: tuple[PanePoint, ...] = ()
    coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    path_within_pane: bool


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
    """Deterministic top-first phase ordering for normal window cleaning.

    The band phases name the coverage order, not a fixed band count: a window
    taller than two broad strokes emits additional `LOWER_BOX` bands, each
    distinguished by `CleaningStroke.band_index`.
    """

    TOP_FRAME_PASS = "TOP_FRAME_PASS"
    FRAME_PASS = "FRAME_PASS"
    UPPER_BOX = "UPPER_BOX"
    MIDDLE_BOX = "MIDDLE_BOX"
    LOWER_BOX = "LOWER_BOX"
    # Repeated wide horizontal passes along a panel's top edge, emitted after the
    # bands. Distinct from the band phases because they are not part of a
    # zigzag: counting them as band strokes would break the N-pattern invariant
    # that each band has one more vertical stroke than it has lateral advances.
    TOP_CORNER_SCRUB = "TOP_CORNER_SCRUB"


class CleaningStrokeSurface(StrEnum):
    """Physical surface intent for one planned stroke.

    Each frame surface is distinct because members stand proud of the glass by
    different amounts, so they do not share a commanded approach plane.
    """

    FRAME_TOP = "FRAME_TOP"
    FRAME_STILE = "FRAME_STILE"
    FRAME_MULLION = "FRAME_MULLION"
    REVEAL = "REVEAL"
    LINTEL = "LINTEL"
    GLASS = "GLASS"


class FrameRegion(BaseModel):
    """One non-glass cleanable rectangle in the window-local frame.

    Regions are derived from geometry rather than named members, so a window
    with two panels and one with nine produce the same descriptor shape. A
    region is cleaned by the same zigzag primitive the glass bands use; only
    the surface class -- and therefore the commanded contact depth -- differs.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    region_id: Annotated[str, Field(min_length=1)]
    surface: CleaningStrokeSurface
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float

    @model_validator(mode="after")
    def validate_bounds(self) -> "FrameRegion":
        if self.upper_x_m <= self.lower_x_m or self.upper_y_m <= self.lower_y_m:
            raise ValueError("FRAME_REGION_BOUNDS_DEGENERATE")
        if self.surface is CleaningStrokeSurface.GLASS:
            raise ValueError("FRAME_REGION_SURFACE_MUST_NOT_BE_GLASS")
        return self

    @property
    def width_m(self) -> float:
        return self.upper_x_m - self.lower_x_m

    @property
    def height_m(self) -> float:
        return self.upper_y_m - self.lower_y_m

    @property
    def runs_vertically(self) -> bool:
        """Whether the region is taller than wide, so strokes run up its length."""
        return self.height_m >= self.width_m


class WindowGeometry(BaseModel):
    """Cleanable glass panels and exterior members for one window assembly."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)]
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]
    panels: Annotated[tuple[WindowPanelGeometry, ...], Field(min_length=1)]
    exterior_members: tuple[ExteriorMemberInterval, ...] = ()
    # Non-glass cleanable rectangles (stiles, reveals, lintel). Empty keeps the
    # historical glass-plus-top-rail behaviour, so existing callers are unaffected.
    frame_regions: tuple[FrameRegion, ...] = ()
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


class WindowTarget(BaseModel):
    """Accepted window assembly and safe mounted-cleaning poses."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry: WindowGeometry
    cleaning_start_pose: MastTargetPose
    retracted_pose: MastTargetPose


class SurfaceContactDepths(BaseModel):
    """Brush compression per cleanable surface, resolved to one approach axis.

    The mast mapping solves for the brush front point against the glass plane,
    so every commanded depth is expressed as a distance from that plane. A frame
    member's cleanable face stands proud of the glass, i.e. nearer the robot, so
    reaching it with the same compression means stopping short of the glass
    plane. Its resolved depth is therefore smaller than the glass depth, and
    negative whenever the member is more proud than the compression itself.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    glass_compression_m: Annotated[float, Field(gt=0.0, le=0.05)] = 0.0232
    frame_compression_m: Annotated[float, Field(gt=0.0, le=0.05)] = 0.0232
    # How far each non-glass surface stands proud of the glass plane. Members
    # differ: an M8 stile is flush with the top rail, while a reveal or lintel
    # reaches considerably further toward the robot.
    proud_of_glass_m: Annotated[
        Mapping[CleaningStrokeSurface, Annotated[float, Field(ge=0.0, le=0.5)]],
        Field(default_factory=dict),
    ]

    def for_surface(self, surface: CleaningStrokeSurface) -> float:
        """Return the commanded depth from the glass plane for one surface."""
        if surface is CleaningStrokeSurface.GLASS:
            return self.glass_compression_m
        return self.frame_compression_m - self.proud_of_glass_m.get(surface, 0.0)


class CleaningStroke(BaseModel):
    """One contacted window-region stroke; transitions are never implicit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_index: Annotated[int, Field(ge=0)]
    phase: CleaningStrokePhase
    contact_region_id: Annotated[str, Field(min_length=1)]
    start: PanePoint
    end: PanePoint
    nominal_scale_m: Annotated[float, Field(gt=0.0)]
    coverage_credit: bool = True
    surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS
    # Top-down index of the coverage band this stroke belongs to. Bands beyond
    # the named phases repeat LOWER_BOX, so the index is what orders them.
    band_index: Annotated[int, Field(ge=0)] = 0
    intersected_member_ids: tuple[str, ...] = ()
    pane_edge_anchor_ids: tuple[str, ...] = ()


class PanelCoverage(BaseModel):
    """Swept fraction of one panel, split into top and bottom bands."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    panel_id: Annotated[str, Field(min_length=1)]
    coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    top_band_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    bottom_band_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    # Lowest glass this panel's sweep could reach, and how much sits below it.
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    unreached_lower_band_m: Annotated[float, Field(ge=0.0)]


class WindowCoverageBreakdown(BaseModel):
    """Per-panel, per-band swept coverage for one window.

    A window-level mean is not evidence that any particular region was cleaned: a
    run scoring 0.827 overall had one panel at 0.612 with its whole bottom third
    untouched, carried over the bar by a 0.935 sibling. Acceptance is judged on
    the weakest panel and on the top band, not on this object's average.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    top_band_fraction: Annotated[float, Field(gt=0.0, le=1.0)]
    panels: Annotated[tuple[PanelCoverage, ...], Field(min_length=1)]

    @property
    def worst_panel_coverage_ratio(self) -> float:
        return min(panel.coverage_ratio for panel in self.panels)

    @property
    def worst_panel_top_band_coverage_ratio(self) -> float:
        return min(panel.top_band_coverage_ratio for panel in self.panels)

    @property
    def mean_coverage_ratio(self) -> float:
        """Reported for continuity with older runs; never use it as the gate."""
        return sum(panel.coverage_ratio for panel in self.panels) / len(self.panels)


class WindowCleaningPathPlan(BaseModel):
    """Window-wide normal pattern and its cleanable-glass coverage contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    strokes: Annotated[tuple[CleaningStroke, ...], Field(min_length=1)]
    # Zero when the top-frame pass is withheld because the tool envelope cannot
    # reach above the glass -- an opening tucked under the eaves. Otherwise 4-6.
    top_sweep_count: Annotated[int, Field(ge=0, le=6)]
    planned_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    minimum_coverage_ratio: Annotated[float, Field(ge=0.8, le=1.0)]
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    path_within_window: bool
