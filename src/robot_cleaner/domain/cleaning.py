"""Typed pane-local geometry and deterministic cleaning-path contracts."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.domain.scene_geometry import Transform3D, Vec3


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


class PaneSurfaceBoundary(BaseModel):
    """Exact pane outline and pose delivered to simulator-neutral cleaning policy."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    vertices: Annotated[tuple[PanePoint, ...], Field(min_length=3)]
    transform: Transform3D
    outward_normal: Vec3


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
