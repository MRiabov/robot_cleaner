"""Simulator-neutral job site geometry, policy proposals, and gate outcomes."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D


class LocalizationEstimate(BaseModel):
    """Current repeatable localization input used by the navigation gate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    position: Point2D
    frame_id: Annotated[str, Field(min_length=1)] = "job_site.local"
    confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]


class WindowApproachPose(BaseModel):
    """A stable window approach target in the local job site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    position: Point2D
    frame_id: Annotated[str, Field(min_length=1)] = "job_site.local"
    heading_rad: Annotated[float, Field(ge=-3.14, le=3.14)] = 0.0


class Trajectory2D(BaseModel):
    """A bounded piecewise-linear policy proposal including its start point."""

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


class JobSiteGeometry(BaseModel):
    """Current job site operating geometry proposed by the estimated map or oracle truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_revision: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)] = "job_site.local"
    stay_region: Polygon2D
    no_go_regions: tuple[Polygon2D, ...] = ()
    safe_job_completion_pose: Point2D
    semantic_confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]


class NavigationPolicyConfiguration(BaseModel):
    """Versioned P0 thresholds for repeatable job site edge enforcement."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_semantic_confidence: Annotated[float, Field(ge=0.0, le=1.0)] = 0.8
    minimum_localization_confidence: Annotated[float, Field(ge=0.0, le=1.0)] = 0.8
    maximum_semantic_age_s: Annotated[float, Field(gt=0.0)] = 0.5
    maximum_localization_age_s: Annotated[float, Field(gt=0.0)] = 0.5
    job_site_edge_buffer_m: Annotated[float, Field(gt=0.0)] = 0.3
    maximum_linear_velocity_mps: Annotated[float, Field(gt=0.0, le=1.0)] = 0.2


class NavigationRejectionReason(StrEnum):
    """Stable refusal outcomes emitted by repeatable navigation enforcement."""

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
    JOB_SITE_EDGE_BUFFER = "JOB_SITE_EDGE_BUFFER"
    NO_GO_BUFFER = "NO_GO_BUFFER"
    RUNTIME_ACTUATOR_COMMAND_REJECTED = "RUNTIME_ACTUATOR_COMMAND_REJECTED"


class NavigationAuthorization(BaseModel):
    """The inspectable outcome of validating one bounded policy proposal."""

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
