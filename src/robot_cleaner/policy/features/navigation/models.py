"""Simulator-neutral site geometry, navigation proposals, and gate outcomes."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D


class LocalizationEstimate(BaseModel):
    """Current deterministic localization input used by the navigation gate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    position: Point2D
    frame_id: Annotated[str, Field(min_length=1)] = "site.local"
    confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]


class WindowApproachPose(BaseModel):
    """A stable window approach target in the local site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    position: Point2D
    frame_id: Annotated[str, Field(min_length=1)] = "site.local"
    heading_rad: Annotated[float, Field(ge=-3.14, le=3.14)] = 0.0


class Trajectory2D(BaseModel):
    """A bounded piecewise-linear navigation proposal including its start point."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    points: tuple[Point2D, ...]

    @model_validator(mode="after")
    def validate_points(self) -> "Trajectory2D":
        """Require at least one finite movement segment."""
        if len(self.points) < 2:
            raise ValueError("a trajectory requires a start and target point")
        if any(start == end for start, end in zip(self.points, self.points[1:])):
            raise ValueError("trajectory cannot contain a zero-length segment")
        return self


class SiteGeometry(BaseModel):
    """Current semantic operating geometry proposed by reconstruction or an oracle."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_revision: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)] = "site.local"
    stay_region: Polygon2D
    no_go_regions: tuple[Polygon2D, ...] = ()
    safe_completion_pose: Point2D
    semantic_confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]


class NavigationPolicyConfig(BaseModel):
    """Versioned P0 thresholds for deterministic site-boundary enforcement."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_semantic_confidence: Annotated[float, Field(ge=0.0, le=1.0)] = 0.8
    minimum_localization_confidence: Annotated[float, Field(ge=0.0, le=1.0)] = 0.8
    maximum_semantic_age_s: Annotated[float, Field(gt=0.0)] = 0.5
    maximum_localization_age_s: Annotated[float, Field(gt=0.0)] = 0.5
    boundary_buffer_m: Annotated[float, Field(gt=0.0)] = 0.3
    maximum_linear_velocity_mps: Annotated[float, Field(gt=0.0, le=1.0)] = 0.2


class NavigationRejectionReason(StrEnum):
    """Stable fail-closed outcomes emitted by deterministic navigation enforcement."""

    SEMANTIC_CONFIDENCE_LOW = "SEMANTIC_CONFIDENCE_LOW"
    SEMANTIC_GEOMETRY_STALE = "SEMANTIC_GEOMETRY_STALE"
    LOCALIZATION_CONFIDENCE_LOW = "LOCALIZATION_CONFIDENCE_LOW"
    LOCALIZATION_STALE = "LOCALIZATION_STALE"
    FRAME_MISMATCH = "FRAME_MISMATCH"
    TRAJECTORY_START_MISMATCH = "TRAJECTORY_START_MISMATCH"
    TARGET_MISMATCH = "TARGET_MISMATCH"
    START_OUTSIDE_STAY_REGION = "START_OUTSIDE_STAY_REGION"
    TARGET_OUTSIDE_STAY_REGION = "TARGET_OUTSIDE_STAY_REGION"
    TRAJECTORY_LEAVES_STAY_REGION = "TRAJECTORY_LEAVES_STAY_REGION"
    NO_GO_REGION = "NO_GO_REGION"
    BOUNDARY_BUFFER = "BOUNDARY_BUFFER"
    NO_GO_BUFFER = "NO_GO_BUFFER"
    RUNTIME_COMMAND_REJECTED = "RUNTIME_COMMAND_REJECTED"


class NavigationAuthorization(BaseModel):
    """The inspectable outcome of validating one bounded navigation proposal."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    authorized: bool
    reason: NavigationRejectionReason | None = None

    @model_validator(mode="after")
    def validate_reason(self) -> "NavigationAuthorization":
        """Keep success and rejection shapes unambiguous for event consumers."""
        if self.authorized != (self.reason is None):
            raise ValueError(
                "authorized decisions have no reason; rejections require one"
            )
        return self
