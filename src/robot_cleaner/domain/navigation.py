"""Simulator-neutral site geometry, navigation proposals, and gate outcomes."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Point2D(BaseModel):
    """A point in metres in the local, right-handed site XY frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float


class Polygon2D(BaseModel):
    """A simple closed polygon represented by its non-repeated vertices."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    vertices: tuple[Point2D, ...]

    @model_validator(mode="after")
    def validate_simple_polygon(self) -> "Polygon2D":
        """Reject degenerate and self-intersecting region definitions at the boundary."""
        if len(self.vertices) < 3:
            raise ValueError("a polygon requires at least three vertices")
        if len({(point.x_m, point.y_m) for point in self.vertices}) != len(
            self.vertices
        ):
            raise ValueError("polygon vertices must be unique")
        if abs(_signed_area(self.vertices)) <= 1.0e-9:
            raise ValueError("polygon must enclose a non-zero area")
        edges = tuple(_edges(self.vertices))
        for index, first in enumerate(edges):
            for other_index, second in enumerate(edges[index + 1 :], start=index + 1):
                if _edges_are_adjacent(index, other_index, len(edges)):
                    continue
                if _segments_intersect(*first, *second):
                    raise ValueError("polygon edges must not self-intersect")
        return self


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


def _signed_area(vertices: tuple[Point2D, ...]) -> float:
    return (
        sum(
            start.x_m * end.y_m - end.x_m * start.y_m for start, end in _edges(vertices)
        )
        / 2.0
    )


def _edges(vertices: tuple[Point2D, ...]) -> tuple[tuple[Point2D, Point2D], ...]:
    return tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)])
        for index in range(len(vertices))
    )


def _edges_are_adjacent(first: int, second: int, count: int) -> bool:
    return second == first + 1 or (first == 0 and second == count - 1)


def _segments_intersect(
    first_start: Point2D,
    first_end: Point2D,
    second_start: Point2D,
    second_end: Point2D,
) -> bool:
    def orientation(origin: Point2D, first: Point2D, second: Point2D) -> float:
        return (first.x_m - origin.x_m) * (second.y_m - origin.y_m) - (
            first.y_m - origin.y_m
        ) * (second.x_m - origin.x_m)

    first = orientation(first_start, first_end, second_start)
    second = orientation(first_start, first_end, second_end)
    third = orientation(second_start, second_end, first_start)
    fourth = orientation(second_start, second_end, first_end)
    return first * second < 0.0 and third * fourth < 0.0
