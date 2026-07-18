"""Predictive Cartesian clearance for mounted mast and cleaning-head motion."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from math import dist, isfinite

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.scene_geometry import Bounds3D, Vec3
from robot_cleaner.simulation.contracts import MeasuredToolPose


class MountedClearanceReason(StrEnum):
    """Stable fail-closed reasons for mounted Cartesian authorization."""

    GEOMETRY_INCOMPLETE = "MOUNTED_GEOMETRY_INCOMPLETE"
    TOOL_POSE_MISSING = "MOUNTED_TOOL_POSE_MISSING"
    TOOL_POSE_INVALID = "MOUNTED_TOOL_POSE_INVALID"
    TOOL_POSE_STALE = "MOUNTED_TOOL_POSE_STALE"
    TRACKING_ERROR = "MOUNTED_TOOL_TRACKING_ERROR"
    OBSTACLE_CLEARANCE = "MOUNTED_OBSTACLE_CLEARANCE"


class MountedObstacle(BaseModel):
    """One collision-relevant facade, vegetation, or protected-object bound."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    bounds: Bounds3D


class MountedClearanceAssessment(BaseModel):
    """Evidence for one proposed mounted motion or measured arrival."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    parameter_revision: str
    safe: bool
    reason: MountedClearanceReason | None = None
    blocking_geometry_id: str | None = None
    minimum_clearance_m: float | None = Field(default=None, ge=0.0)
    uncertainty_inflation_m: float = Field(ge=0.0)
    tracking_error_m: float | None = Field(default=None, ge=0.0)


@dataclass(frozen=True)
class MountedClearanceParameters:
    """Conservative P0 envelope and freshness inputs, pending calibration."""

    revision: str = "m5-mounted-clearance-v1"
    mast_radius_m: float = 0.07
    tool_radius_m: float = 0.23
    hose_allowance_m: float = 0.05
    safety_margin_m: float = 0.03
    base_pose_error_bound_m: float = 0.02
    target_error_bound_m: float = 0.02
    geometry_error_bound_m: float = 0.01
    elastic_wind_error_bound_m: float = 0.02
    maximum_tracking_error_m: float = 0.03
    maximum_pose_age_s: float = 0.10

    def __post_init__(self) -> None:
        values = (
            self.mast_radius_m,
            self.tool_radius_m,
            self.hose_allowance_m,
            self.safety_margin_m,
            self.base_pose_error_bound_m,
            self.target_error_bound_m,
            self.geometry_error_bound_m,
            self.elastic_wind_error_bound_m,
            self.maximum_tracking_error_m,
            self.maximum_pose_age_s,
        )
        if (
            not self.revision
            or any(not isfinite(value) or value < 0.0 for value in values)
            or self.maximum_pose_age_s <= 0.0
        ):
            raise ValueError("invalid mounted-clearance parameters")

    @property
    def static_uncertainty_m(self) -> float:
        """Add bounds linearly because their correlations are not established."""
        return (
            self.base_pose_error_bound_m
            + self.target_error_bound_m
            + self.geometry_error_bound_m
            + self.elastic_wind_error_bound_m
            + self.safety_margin_m
        )


class MountedClearanceGate:
    """Interface consumed by deterministic mounted-cleaning execution."""

    def authorize(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment: ...

    def confirm_arrival(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment: ...


@dataclass
class PredictiveMountedClearanceGate(MountedClearanceGate):
    """Reject uncertainty-inflated tool/mast sweeps before physical contact."""

    pose_provider: Callable[[], MeasuredToolPose | None]
    mast_pivot_m: tuple[float, float, float]
    obstacles: tuple[MountedObstacle, ...]
    parameters: MountedClearanceParameters = field(
        default_factory=MountedClearanceParameters
    )
    geometry_complete: bool = True
    _expected_head_position_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )

    def authorize(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment:
        pose, rejected = self._current_pose(at_s)
        if rejected is not None:
            return rejected
        if not self.geometry_complete:
            return self._rejected(MountedClearanceReason.GEOMETRY_INCOMPLETE, pose)
        assert pose is not None and pose.position_m is not None
        tracking_error = self._tracking_error(pose.position_m)
        if (
            tracking_error is not None
            and tracking_error
            > self.parameters.maximum_tracking_error_m + pose.position_error_bound_m
        ):
            return self._rejected(
                MountedClearanceReason.TRACKING_ERROR,
                pose,
                tracking_error_m=tracking_error,
            )
        inflation = self.parameters.static_uncertainty_m + pose.position_error_bound_m
        tool_bounds = _swept_bounds(
            (pose.position_m, target_head_position_m),
            self.parameters.tool_radius_m + inflation,
        )
        mast_bounds = _swept_bounds(
            (self.mast_pivot_m, pose.position_m, target_head_position_m),
            self.parameters.mast_radius_m
            + self.parameters.hose_allowance_m
            + inflation,
        )
        minimum_clearance: float | None = None
        for obstacle in self.obstacles:
            clearance = min(
                _bounds_distance(tool_bounds, obstacle.bounds),
                _bounds_distance(mast_bounds, obstacle.bounds),
            )
            minimum_clearance = (
                clearance
                if minimum_clearance is None
                else min(minimum_clearance, clearance)
            )
            if clearance == 0.0:
                return MountedClearanceAssessment(
                    parameter_revision=self.parameters.revision,
                    safe=False,
                    reason=MountedClearanceReason.OBSTACLE_CLEARANCE,
                    blocking_geometry_id=obstacle.geometry_id,
                    minimum_clearance_m=0.0,
                    uncertainty_inflation_m=inflation,
                    tracking_error_m=tracking_error,
                )
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=True,
            minimum_clearance_m=minimum_clearance,
            uncertainty_inflation_m=inflation,
            tracking_error_m=tracking_error,
        )

    def confirm_arrival(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment:
        pose, rejected = self._current_pose(at_s)
        if rejected is not None:
            return rejected
        assert pose is not None and pose.position_m is not None
        error = dist(pose.position_m, target_head_position_m)
        if (
            error
            > self.parameters.maximum_tracking_error_m + pose.position_error_bound_m
        ):
            return self._rejected(
                MountedClearanceReason.TRACKING_ERROR,
                pose,
                tracking_error_m=error,
            )
        self._expected_head_position_m = target_head_position_m
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=True,
            uncertainty_inflation_m=(
                self.parameters.static_uncertainty_m + pose.position_error_bound_m
            ),
            tracking_error_m=error,
        )

    def _current_pose(
        self, at_s: float
    ) -> tuple[MeasuredToolPose | None, MountedClearanceAssessment | None]:
        pose = self.pose_provider()
        if pose is None:
            return None, self._rejected(MountedClearanceReason.TOOL_POSE_MISSING, None)
        if not pose.state_valid or pose.position_m is None:
            return pose, self._rejected(MountedClearanceReason.TOOL_POSE_INVALID, pose)
        age_s = at_s - pose.observed_at_s
        if age_s < 0.0 or age_s > self.parameters.maximum_pose_age_s:
            return pose, self._rejected(MountedClearanceReason.TOOL_POSE_STALE, pose)
        return pose, None

    def _tracking_error(self, measured_m: tuple[float, float, float]) -> float | None:
        return (
            None
            if self._expected_head_position_m is None
            else dist(measured_m, self._expected_head_position_m)
        )

    def _rejected(
        self,
        reason: MountedClearanceReason,
        pose: MeasuredToolPose | None,
        *,
        tracking_error_m: float | None = None,
    ) -> MountedClearanceAssessment:
        pose_error = 0.0 if pose is None else pose.position_error_bound_m
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=False,
            reason=reason,
            uncertainty_inflation_m=self.parameters.static_uncertainty_m + pose_error,
            tracking_error_m=tracking_error_m,
        )


@dataclass
class FakeMountedClearanceGate(MountedClearanceGate):
    """Explicit test gate; production construction must supply predictive geometry."""

    safe: bool = True
    reason: MountedClearanceReason = MountedClearanceReason.OBSTACLE_CLEARANCE

    def authorize(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment:
        del target_head_position_m, at_s
        return self._assessment()

    def confirm_arrival(
        self, target_head_position_m: tuple[float, float, float], *, at_s: float
    ) -> MountedClearanceAssessment:
        del target_head_position_m, at_s
        return self._assessment()

    def _assessment(self) -> MountedClearanceAssessment:
        return MountedClearanceAssessment(
            parameter_revision="test-fake-mounted-clearance",
            safe=self.safe,
            reason=None if self.safe else self.reason,
            uncertainty_inflation_m=0.0,
        )


def _swept_bounds(
    points: tuple[tuple[float, float, float], ...], inflation_m: float
) -> Bounds3D:
    return Bounds3D(
        minimum=Vec3(
            x_m=min(point[0] for point in points) - inflation_m,
            y_m=min(point[1] for point in points) - inflation_m,
            z_m=min(point[2] for point in points) - inflation_m,
        ),
        maximum=Vec3(
            x_m=max(point[0] for point in points) + inflation_m,
            y_m=max(point[1] for point in points) + inflation_m,
            z_m=max(point[2] for point in points) + inflation_m,
        ),
    )


def _bounds_distance(first: Bounds3D, second: Bounds3D) -> float:
    deltas = (
        max(
            0.0,
            first.minimum.x_m - second.maximum.x_m,
            second.minimum.x_m - first.maximum.x_m,
        ),
        max(
            0.0,
            first.minimum.y_m - second.maximum.y_m,
            second.minimum.y_m - first.maximum.y_m,
        ),
        max(
            0.0,
            first.minimum.z_m - second.maximum.z_m,
            second.minimum.z_m - first.maximum.z_m,
        ),
    )
    return sum(value * value for value in deltas) ** 0.5
