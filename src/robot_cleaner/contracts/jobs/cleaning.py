"""Typed pane/window geometry and deterministic cleaning-path contracts."""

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


class WindowGeometry(BaseModel):
    """Cleanable glass panels and exterior members for one window assembly."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)]
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]
    panels: Annotated[tuple[WindowPanelGeometry, ...], Field(min_length=1)]
    exterior_members: tuple[ExteriorMemberInterval, ...] = ()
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


class CleaningStrokePhase(StrEnum):
    """Deterministic top-first phase ordering for normal window cleaning."""

    TOP_FRAME_PASS = "TOP_FRAME_PASS"
    UPPER_BOX = "UPPER_BOX"
    MIDDLE_BOX = "MIDDLE_BOX"
    LOWER_BOX = "LOWER_BOX"
    LOCALIZED_SCRUB = "LOCALIZED_SCRUB"


class CleaningStrokeSurface(StrEnum):
    """Physical surface intent for one planned stroke."""

    FRAME_TOP = "FRAME_TOP"
    GLASS = "GLASS"


class CleaningTreatmentMode(StrEnum):
    """Deterministic treatment intent; it never grants motion authority."""

    NORMAL = "NORMAL"
    SCRUB = "SCRUB"


class PaneLocalCleaningBox(BaseModel):
    """One axis-aligned treatment request in a pane's lower-left frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    lower_x_m: Annotated[float, Field(ge=0.0)]
    upper_x_m: Annotated[float, Field(gt=0.0)]
    lower_y_m: Annotated[float, Field(ge=0.0)]
    upper_y_m: Annotated[float, Field(gt=0.0)]

    @model_validator(mode="after")
    def validate_bounds(self) -> "PaneLocalCleaningBox":
        if self.upper_x_m <= self.lower_x_m or self.upper_y_m <= self.lower_y_m:
            raise ValueError("ADDITIONAL_CLEANING_BOX_DEGENERATE")
        return self

    @property
    def area_m2(self) -> float:
        return (self.upper_x_m - self.lower_x_m) * (self.upper_y_m - self.lower_y_m)


class AdditionalCleaningRequest(BaseModel):
    """Bounded uncertain evidence requesting deterministic localized treatment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: Annotated[str, Field(min_length=1)]
    pane_id: Annotated[str, Field(min_length=1)]
    region: PaneLocalCleaningBox
    repeat_count: Annotated[int, Field(ge=1, le=2)]
    extra_scrub_required: bool
    confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]
    valid_until_s: Annotated[float, Field(gt=0.0)]
    evidence_revision: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def validate_horizon(self) -> "AdditionalCleaningRequest":
        if self.valid_until_s <= self.observed_at_s:
            raise ValueError("ADDITIONAL_CLEANING_VALIDITY_INVALID")
        return self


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
    intersected_member_ids: tuple[str, ...] = ()
    pane_edge_anchor_ids: tuple[str, ...] = ()
    treatment_mode: CleaningTreatmentMode = CleaningTreatmentMode.NORMAL
    treatment_pass_index: Annotated[int | None, Field(ge=0)] = None

    @model_validator(mode="after")
    def validate_treatment(self) -> "CleaningStroke":
        if (self.treatment_mode is CleaningTreatmentMode.SCRUB) != (
            self.treatment_pass_index is not None
        ):
            raise ValueError("CLEANING_STROKE_TREATMENT_PASS_MISMATCH")
        return self


class WindowCleaningPathPlan(BaseModel):
    """Window-wide normal pattern and its cleanable-glass coverage contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    strokes: Annotated[tuple[CleaningStroke, ...], Field(min_length=1)]
    top_sweep_count: Annotated[int, Field(ge=4, le=6)]
    planned_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    minimum_coverage_ratio: Annotated[float, Field(ge=0.8, le=1.0)]
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    path_within_window: bool
