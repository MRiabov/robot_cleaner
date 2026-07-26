"""Predictive Cartesian clearance for mounted mast and cleaning-head motion."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from math import asin, atan2, ceil, copysign, dist, hypot, isfinite, pi, sqrt

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.contracts.control.observations import (
    MeasuredMastGeometry,
    MeasuredToolPose,
)
from robot_cleaner.scene.model.geometry import Bounds3D


class MountedClearanceReason(StrEnum):
    """Stable fail-closed reasons for mounted Cartesian authorization."""

    GEOMETRY_INCOMPLETE = "MOUNTED_GEOMETRY_INCOMPLETE"
    TOOL_POSE_MISSING = "MOUNTED_TOOL_POSE_MISSING"
    TOOL_POSE_INVALID = "MOUNTED_TOOL_POSE_INVALID"
    TOOL_POSE_STALE = "MOUNTED_TOOL_POSE_STALE"
    MAST_GEOMETRY_MISSING = "MOUNTED_MAST_GEOMETRY_MISSING"
    MAST_GEOMETRY_INVALID = "MOUNTED_MAST_GEOMETRY_INVALID"
    MAST_GEOMETRY_STALE = "MOUNTED_MAST_GEOMETRY_STALE"
    MAST_GEOMETRY_INCONSISTENT = "MOUNTED_MAST_GEOMETRY_INCONSISTENT"
    MOTION_STEP_TOO_LARGE = "MOUNTED_MOTION_STEP_TOO_LARGE"
    TRACKING_ERROR = "MOUNTED_TOOL_TRACKING_ERROR"
    OBSTACLE_CLEARANCE = "MOUNTED_OBSTACLE_CLEARANCE"


class MountedBlockingComponent(StrEnum):
    """Physical envelope that caused an obstacle-clearance refusal."""

    RIGID_TOOL_SWEEP = "rigid_tool_sweep"
    COMPLIANT_TOOL_SWEEP = "compliant_tool_sweep"
    MEASURED_MAST = "measured_mast"
    PREDICTED_MAST = "predicted_mast"


class MountedObstacle(BaseModel):
    """One collision-relevant facade, vegetation, or protected-object bound."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    bounds: Bounds3D
    compliant_tool_contact_permitted: bool = False
    permitted_contact_region_ids: tuple[str, ...] = ()


class MountedClearanceAssessment(BaseModel):
    """Evidence for one proposed mounted motion or measured arrival."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    parameter_revision: str
    safe: bool
    reason: MountedClearanceReason | None = None
    blocking_geometry_id: str | None = None
    blocking_components: tuple[MountedBlockingComponent, ...] = ()
    minimum_clearance_m: float | None = Field(default=None, ge=0.0)
    uncertainty_inflation_m: float = Field(ge=0.0)
    tracking_error_m: float | None = Field(default=None, ge=0.0)
    target_head_position_m: tuple[float, float, float] | None = None
    measured_head_position_m: tuple[float, float, float] | None = None
    geometry_consistency_component: str | None = None
    geometry_consistency_error_m: float | None = Field(default=None, ge=0.0)


@dataclass(frozen=True)
class MountedClearanceParameters:
    """Conservative P0 envelope and freshness inputs, pending calibration."""

    revision: str = "m5-mounted-clearance-v3"
    mast_radius_m: float = 0.025
    mast_segment_radii_m: tuple[float, ...] = (
        0.025,
        0.022,
        0.019,
        0.016,
        0.013,
    )
    tool_back_extent_m: float = 0.055
    tool_front_extent_m: float = 0.175
    tool_lateral_half_extent_m: float = 0.175
    tool_axial_half_extent_m: float = 0.06
    rigid_tool_back_extent_m: float = 0.030
    rigid_tool_front_extent_m: float = 0.060
    rigid_tool_lateral_half_extent_m: float = 0.120
    rigid_tool_axial_half_extent_m: float = 0.030
    rigid_tool_axial_center_offset_m: float = -0.030
    tool_sweep_sample_spacing_m: float = 0.02
    hose_allowance_m: float = 0.008
    safety_margin_m: float = 0.03
    base_pose_error_bound_m: float = 0.02
    target_error_bound_m: float = 0.02
    geometry_error_bound_m: float = 0.01
    future_flex_error_bound_m: float = 0.03
    maximum_tracking_error_m: float = 0.03
    maximum_correction_error_m: float = 0.20
    maximum_base_drift_m: float = 0.02
    maximum_base_tilt_rad: float = 0.08726646259971647
    maximum_head_step_m: float = 0.25
    maximum_pose_age_s: float = 0.10

    def __post_init__(self) -> None:
        values = (
            self.mast_radius_m,
            self.tool_back_extent_m,
            self.tool_front_extent_m,
            self.tool_lateral_half_extent_m,
            self.tool_axial_half_extent_m,
            self.rigid_tool_back_extent_m,
            self.rigid_tool_front_extent_m,
            self.rigid_tool_lateral_half_extent_m,
            self.rigid_tool_axial_half_extent_m,
            self.tool_sweep_sample_spacing_m,
            self.hose_allowance_m,
            self.safety_margin_m,
            self.base_pose_error_bound_m,
            self.target_error_bound_m,
            self.geometry_error_bound_m,
            self.future_flex_error_bound_m,
            self.maximum_tracking_error_m,
            self.maximum_correction_error_m,
            self.maximum_base_drift_m,
            self.maximum_base_tilt_rad,
            self.maximum_head_step_m,
            self.maximum_pose_age_s,
        )
        if (
            not self.revision
            or any(not isfinite(value) or value < 0.0 for value in values)
            or not isfinite(self.rigid_tool_axial_center_offset_m)
            or not self.mast_segment_radii_m
            or any(
                not isfinite(value) or value <= 0.0
                for value in self.mast_segment_radii_m
            )
            or self.maximum_pose_age_s <= 0.0
            or self.tool_sweep_sample_spacing_m <= 0.0
        ):
            raise ValueError("invalid mounted-clearance parameters")

    @property
    def static_uncertainty_m(self) -> float:
        """Add bounds linearly because their correlations are not established."""
        return (
            self.base_pose_error_bound_m
            + self.target_error_bound_m
            + self.geometry_error_bound_m
            + self.safety_margin_m
        )


class MountedClearanceGate:
    """Interface consumed by deterministic mounted-cleaning execution."""

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment: ...

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment: ...

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment: ...

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        """Authorize the measured pose when bounded compliance owns normal depth."""
        ...


@dataclass
class PredictiveMountedClearanceGate(MountedClearanceGate):
    """Reject uncertainty-inflated tool/mast sweeps before physical contact."""

    pose_provider: Callable[[], MeasuredToolPose | None]
    mast_geometry_provider: Callable[[], MeasuredMastGeometry | None]
    mast_pivot_m: tuple[float, float, float]
    obstacles: tuple[MountedObstacle, ...]
    base_pose_provider: (
        Callable[
            [], tuple[tuple[float, float, float], tuple[float, float, float, float]]
        ]
        | None
    ) = None
    parameters: MountedClearanceParameters = field(
        default_factory=MountedClearanceParameters
    )
    geometry_complete: bool = True
    _expected_head_position_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )
    _reference_pivot_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )
    _reference_base_position_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        return self._authorize_motion(
            target_head_position_m,
            at_s=at_s,
            recovery_target_m=None,
            measured_contact=False,
            contact_region_id=contact_region_id,
        )

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        """Authorize a bounded recovery sweep from valid measured feedback."""
        return self._authorize_motion(
            target_head_position_m,
            at_s=at_s,
            recovery_target_m=desired_head_position_m,
            measured_contact=False,
            contact_region_id=contact_region_id,
        )

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        """Recheck base, measured mast, and current tool without nominal-depth error."""
        pose, rejected = self._current_pose(at_s)
        if rejected is not None:
            return rejected
        assert pose is not None and pose.position_m is not None
        assessment = self._authorize_motion(
            pose.position_m,
            at_s=at_s,
            recovery_target_m=pose.position_m,
            measured_contact=True,
            contact_region_id=contact_region_id,
        )
        if assessment.safe:
            self._expected_head_position_m = pose.position_m
        return assessment

    def _authorize_motion(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        recovery_target_m: tuple[float, float, float] | None,
        measured_contact: bool,
        contact_region_id: str | None,
    ) -> MountedClearanceAssessment:
        pose, rejected = self._current_pose(at_s)
        if rejected is not None:
            return rejected
        if not self.geometry_complete:
            return self._rejected(MountedClearanceReason.GEOMETRY_INCOMPLETE, pose)
        assert pose is not None and pose.position_m is not None
        base_rejected = self._base_stability(pose)
        if base_rejected is not None:
            return base_rejected
        mast_geometry, rejected = self._current_mast_geometry(at_s, pose)
        if rejected is not None:
            return rejected
        assert mast_geometry is not None
        assert mast_geometry.centerline_positions_m is not None
        tracking_error = (
            dist(pose.position_m, recovery_target_m)
            if recovery_target_m is not None
            else self._tracking_error(pose.position_m)
        )
        tracking_limit_m = (
            self.parameters.maximum_correction_error_m
            if recovery_target_m is not None
            else self.parameters.maximum_tracking_error_m
        )
        if tracking_error is not None and tracking_error > (
            tracking_limit_m + pose.position_error_bound_m
        ):
            return self._rejected(
                MountedClearanceReason.TRACKING_ERROR,
                pose,
                tracking_error_m=tracking_error,
                target_head_position_m=(
                    recovery_target_m
                    if recovery_target_m is not None
                    else target_head_position_m
                ),
            )
        head_step_m = dist(pose.position_m, target_head_position_m)
        if (
            head_step_m
            > self.parameters.maximum_head_step_m + pose.position_error_bound_m
        ):
            return self._rejected(
                MountedClearanceReason.MOTION_STEP_TOO_LARGE,
                pose,
                tracking_error_m=head_step_m,
                target_head_position_m=target_head_position_m,
            )
        inflation = self.parameters.static_uncertainty_m + pose.position_error_bound_m
        tool_path = (pose.position_m, target_head_position_m)
        centerline = mast_geometry.centerline_positions_m
        mast_paths = tuple(zip(centerline, centerline[1:], strict=False))
        mast_radii = _mast_radii_for_paths(self.parameters, len(mast_paths))
        predicted_centerline = _straight_centerline_like(
            centerline, target_head_position_m
        )
        predicted_mast_paths = tuple(
            zip(predicted_centerline, predicted_centerline[1:], strict=False)
        )
        minimum_clearance: float | None = None
        for obstacle in self.obstacles:
            selected_contact_permitted = _selected_contact_permitted(
                obstacle, contact_region_id
            )
            rigid_tool_blocked = (
                not selected_contact_permitted
                and _swept_tool_envelope_intersects_bounds(
                    tool_path,
                    current_axis=_vector_between(centerline[-2], centerline[-1]),
                    target_axis=(
                        _vector_between(centerline[-2], centerline[-1])
                        if measured_contact
                        else _vector_between(centerline[0], target_head_position_m)
                    ),
                    bounds=obstacle.bounds,
                    parameters=self.parameters,
                    inflation_m=(
                        inflation
                        + (
                            0.0
                            if measured_contact
                            else self.parameters.future_flex_error_bound_m
                        )
                    ),
                    extents=(
                        self.parameters.rigid_tool_back_extent_m,
                        self.parameters.rigid_tool_front_extent_m,
                        self.parameters.rigid_tool_lateral_half_extent_m,
                        self.parameters.rigid_tool_axial_half_extent_m,
                    ),
                    axial_center_offset_m=(
                        self.parameters.rigid_tool_axial_center_offset_m
                    ),
                )
            )
            compliant_tool_blocked = (
                not selected_contact_permitted
                and not obstacle.compliant_tool_contact_permitted
                and _swept_tool_envelope_intersects_bounds(
                    tool_path,
                    current_axis=_vector_between(centerline[-2], centerline[-1]),
                    target_axis=(
                        _vector_between(centerline[-2], centerline[-1])
                        if measured_contact
                        else _vector_between(centerline[0], target_head_position_m)
                    ),
                    bounds=obstacle.bounds,
                    parameters=self.parameters,
                    inflation_m=(
                        inflation
                        + (
                            0.0
                            if measured_contact
                            else self.parameters.future_flex_error_bound_m
                        )
                    ),
                    extents=(
                        self.parameters.tool_back_extent_m,
                        self.parameters.tool_front_extent_m,
                        self.parameters.tool_lateral_half_extent_m,
                        self.parameters.tool_axial_half_extent_m,
                    ),
                    axial_center_offset_m=0.0,
                )
            )
            current_mast_blocked = any(
                _segment_intersects_inflated_bounds(
                    start,
                    (
                        _shorten_segment_end(start, end, segment_inflation)
                        if index == len(mast_paths) - 1
                        else end
                    ),
                    obstacle.bounds,
                    segment_inflation,
                )
                for index, ((start, end), radius_m) in enumerate(
                    zip(mast_paths, mast_radii, strict=True)
                )
                if (
                    segment_inflation := radius_m
                    + self.parameters.hose_allowance_m
                    + self.parameters.static_uncertainty_m
                    + mast_geometry.position_error_bound_m
                )
            )
            predicted_mast_blocked = not measured_contact and any(
                _segment_intersects_inflated_bounds(
                    start,
                    (
                        _shorten_segment_end(start, end, segment_inflation)
                        if index == len(predicted_mast_paths) - 1
                        else end
                    ),
                    obstacle.bounds,
                    segment_inflation,
                )
                for index, ((start, end), radius_m) in enumerate(
                    zip(predicted_mast_paths, mast_radii, strict=True)
                )
                if (
                    segment_inflation := radius_m
                    + self.parameters.hose_allowance_m
                    + self.parameters.static_uncertainty_m
                    + mast_geometry.position_error_bound_m
                    + self.parameters.future_flex_error_bound_m
                )
            )
            if (
                rigid_tool_blocked
                or compliant_tool_blocked
                or current_mast_blocked
                or predicted_mast_blocked
            ):
                blocking_components = tuple(
                    component
                    for blocked, component in (
                        (
                            rigid_tool_blocked,
                            MountedBlockingComponent.RIGID_TOOL_SWEEP,
                        ),
                        (
                            compliant_tool_blocked,
                            MountedBlockingComponent.COMPLIANT_TOOL_SWEEP,
                        ),
                        (current_mast_blocked, MountedBlockingComponent.MEASURED_MAST),
                        (
                            predicted_mast_blocked,
                            MountedBlockingComponent.PREDICTED_MAST,
                        ),
                    )
                    if blocked
                )
                return MountedClearanceAssessment(
                    parameter_revision=self.parameters.revision,
                    safe=False,
                    reason=MountedClearanceReason.OBSTACLE_CLEARANCE,
                    blocking_geometry_id=obstacle.geometry_id,
                    blocking_components=blocking_components,
                    minimum_clearance_m=0.0,
                    uncertainty_inflation_m=inflation,
                    tracking_error_m=tracking_error,
                    target_head_position_m=target_head_position_m,
                    measured_head_position_m=pose.position_m,
                )
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=True,
            minimum_clearance_m=minimum_clearance,
            uncertainty_inflation_m=inflation,
            tracking_error_m=tracking_error,
            target_head_position_m=target_head_position_m,
            measured_head_position_m=pose.position_m,
        )

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del contact_region_id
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
                target_head_position_m=target_head_position_m,
            )
        self._expected_head_position_m = target_head_position_m
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=True,
            uncertainty_inflation_m=(
                self.parameters.static_uncertainty_m + pose.position_error_bound_m
            ),
            tracking_error_m=error,
            target_head_position_m=target_head_position_m,
            measured_head_position_m=pose.position_m,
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

    def _current_mast_geometry(
        self, at_s: float, pose: MeasuredToolPose
    ) -> tuple[MeasuredMastGeometry | None, MountedClearanceAssessment | None]:
        geometry = self.mast_geometry_provider()
        if geometry is None:
            return None, self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_MISSING, pose
            )
        centerline = geometry.centerline_positions_m
        if not geometry.state_valid or centerline is None or len(centerline) < 2:
            return geometry, self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_INVALID, pose
            )
        age_s = at_s - geometry.observed_at_s
        if age_s < 0.0 or age_s > self.parameters.maximum_pose_age_s:
            return geometry, self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_STALE, pose
            )
        if pose.position_m is None:
            return geometry, self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                pose,
                geometry_consistency_component="endpoint",
            )
        endpoint_error_m = dist(centerline[-1], pose.position_m)
        if endpoint_error_m > (
            geometry.position_error_bound_m + pose.position_error_bound_m + 1.0e-3
        ):
            return geometry, self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                pose,
                geometry_consistency_component="endpoint",
                geometry_consistency_error_m=endpoint_error_m,
            )
        if self.base_pose_provider is not None:
            return geometry, None
        pivot_error_m = dist(centerline[0], self.mast_pivot_m)
        if self._reference_pivot_m is None:
            if pivot_error_m > (
                geometry.position_error_bound_m
                + self.parameters.base_pose_error_bound_m
                + 1.0e-3
            ):
                return geometry, self._rejected(
                    MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                    pose,
                    geometry_consistency_component="pivot_registration",
                    geometry_consistency_error_m=pivot_error_m,
                )
            self._reference_pivot_m = centerline[0]
        else:
            pivot_drift_m = hypot(
                centerline[0][0] - self._reference_pivot_m[0],
                centerline[0][1] - self._reference_pivot_m[1],
            )
            if pivot_drift_m > (
                self.parameters.maximum_base_drift_m
                + 2.0 * geometry.position_error_bound_m
                + 1.0e-3
            ):
                return geometry, self._rejected(
                    MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                    pose,
                    geometry_consistency_component="pivot_drift",
                    geometry_consistency_error_m=pivot_drift_m,
                )
        return geometry, None

    def _base_stability(
        self, pose: MeasuredToolPose
    ) -> MountedClearanceAssessment | None:
        if self.base_pose_provider is None:
            return None
        position, quaternion = self.base_pose_provider()
        if not all(isfinite(value) for value in (*position, *quaternion)):
            return self._rejected(MountedClearanceReason.MAST_GEOMETRY_INVALID, pose)
        w, x, y, z = quaternion
        roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
        pitch_sine = 2.0 * (w * y - z * x)
        pitch = (
            copysign(pi / 2.0, pitch_sine)
            if abs(pitch_sine) >= 1.0
            else asin(pitch_sine)
        )
        if max(abs(roll), abs(pitch)) > self.parameters.maximum_base_tilt_rad:
            return self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                pose,
                geometry_consistency_component="base_tilt",
                geometry_consistency_error_m=max(abs(roll), abs(pitch)),
            )
        if self._reference_base_position_m is None:
            self._reference_base_position_m = position
            return None
        drift_m = hypot(
            position[0] - self._reference_base_position_m[0],
            position[1] - self._reference_base_position_m[1],
        )
        if drift_m > self.parameters.maximum_base_drift_m:
            return self._rejected(
                MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
                pose,
                geometry_consistency_component="base_planar_drift",
                geometry_consistency_error_m=drift_m,
            )
        return None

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
        target_head_position_m: tuple[float, float, float] | None = None,
        geometry_consistency_component: str | None = None,
        geometry_consistency_error_m: float | None = None,
    ) -> MountedClearanceAssessment:
        pose_error = 0.0 if pose is None else pose.position_error_bound_m
        return MountedClearanceAssessment(
            parameter_revision=self.parameters.revision,
            safe=False,
            reason=reason,
            uncertainty_inflation_m=self.parameters.static_uncertainty_m + pose_error,
            tracking_error_m=tracking_error_m,
            target_head_position_m=target_head_position_m,
            measured_head_position_m=(None if pose is None else pose.position_m),
            geometry_consistency_component=geometry_consistency_component,
            geometry_consistency_error_m=geometry_consistency_error_m,
        )


@dataclass
class FakeMountedClearanceGate(MountedClearanceGate):
    """Explicit test gate; production construction must supply predictive geometry."""

    safe: bool = True
    reason: MountedClearanceReason = MountedClearanceReason.OBSTACLE_CLEARANCE

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del target_head_position_m, at_s, contact_region_id
        return self._assessment()

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del target_head_position_m, at_s, contact_region_id
        return self._assessment()

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del target_head_position_m, desired_head_position_m, at_s, contact_region_id
        return self._assessment()

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return self._assessment()

    def _assessment(self) -> MountedClearanceAssessment:
        return MountedClearanceAssessment(
            parameter_revision="test-fake-mounted-clearance",
            safe=self.safe,
            reason=None if self.safe else self.reason,
            uncertainty_inflation_m=0.0,
        )


def _selected_contact_permitted(
    obstacle: MountedObstacle, contact_region_id: str | None
) -> bool:
    """Return whether the selected stroke is intentionally contacting an obstacle."""
    return (
        contact_region_id is not None
        and contact_region_id in obstacle.permitted_contact_region_ids
    )


def _segment_intersects_inflated_bounds(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    bounds: Bounds3D,
    inflation_m: float,
) -> bool:
    """Return whether a radial capsule reaches an obstacle's exact AABB."""
    lower = (bounds.minimum.x_m, bounds.minimum.y_m, bounds.minimum.z_m)
    upper = (bounds.maximum.x_m, bounds.maximum.y_m, bounds.maximum.z_m)
    return _segment_aabb_distance_squared(start, end, lower, upper) <= (
        inflation_m * inflation_m + 1.0e-15
    )


def _mast_radii_for_paths(
    parameters: MountedClearanceParameters, path_count: int
) -> tuple[float, ...]:
    """Map the mast's taper onto however many segments the centerline has.

    The mast is telescopic and genuinely tapered -- 25 mm at the root down to
    13 mm at the tip. Matching the profile only when the segment count happened to
    equal the number of declared stages meant every other resolution fell back to
    the *root* radius applied along the whole boom, inflating the thin outer
    sections by 12 mm each.

    That is not a rounding difference. Reaching a second-floor window, the boom
    clears the sill below it by 37.9 mm while the root-radius inflation is
    39.5 mm, so the gate refused by 1.6 mm and the upper storey measured as 14%
    reachable. Resampled onto the true taper the binding outer segment inflates to
    27.5 mm and clears by 10.4 mm.

    Stages are ordered root-to-tip and distributed by position along the boom, so
    a finer centerline subdivides the same physical profile rather than changing
    it.
    """
    stages = parameters.mast_segment_radii_m
    if not stages or path_count <= 0:
        return (parameters.mast_radius_m,) * max(path_count, 0)
    if path_count == len(stages):
        return stages
    return tuple(
        stages[min(index * len(stages) // path_count, len(stages) - 1)]
        for index in range(path_count)
    )


def _straight_centerline_like(
    measured_centerline: tuple[tuple[float, float, float], ...],
    target_head_position_m: tuple[float, float, float],
) -> tuple[tuple[float, float, float], ...]:
    """Preserve measured stage-length fractions on the predicted straight axis."""
    lengths = tuple(
        dist(start, end)
        for start, end in zip(
            measured_centerline, measured_centerline[1:], strict=False
        )
    )
    total_length = sum(lengths)
    if total_length <= 1.0e-12:
        raise ValueError("mounted mast centerline must have positive length")
    origin = measured_centerline[0]
    fractions = [0.0]
    traversed = 0.0
    for length_m in lengths:
        traversed += length_m
        fractions.append(traversed / total_length)
    return tuple(
        tuple(
            start + (target - start) * fraction
            for start, target in zip(origin, target_head_position_m, strict=True)
        )
        for fraction in fractions
    )


def _segment_aabb_distance_squared(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    lower: tuple[float, float, float],
    upper: tuple[float, float, float],
) -> float:
    """Return the exact squared Euclidean distance from a segment to an AABB."""
    delta = tuple(destination - origin for origin, destination in zip(start, end))
    breakpoints = {0.0, 1.0}
    for origin, direction, minimum, maximum in zip(
        start, delta, lower, upper, strict=True
    ):
        if abs(direction) <= 1.0e-12:
            continue
        for boundary in (minimum, maximum):
            crossing = (boundary - origin) / direction
            if 0.0 < crossing < 1.0:
                breakpoints.add(crossing)
    ordered = sorted(breakpoints)
    minimum_distance_squared = float("inf")
    for interval_start, interval_end in zip(ordered, ordered[1:], strict=False):
        midpoint = (interval_start + interval_end) / 2.0
        quadratic = linear = constant = 0.0
        for origin, direction, minimum, maximum in zip(
            start, delta, lower, upper, strict=True
        ):
            coordinate = origin + direction * midpoint
            if coordinate < minimum:
                intercept, slope = minimum - origin, -direction
            elif coordinate > maximum:
                intercept, slope = origin - maximum, direction
            else:
                continue
            quadratic += slope * slope
            linear += 2.0 * intercept * slope
            constant += intercept * intercept
        candidates = [interval_start, interval_end]
        if quadratic > 0.0:
            stationary = -linear / (2.0 * quadratic)
            if interval_start <= stationary <= interval_end:
                candidates.append(stationary)
        for parameter in candidates:
            value = quadratic * parameter * parameter + linear * parameter + constant
            minimum_distance_squared = min(minimum_distance_squared, max(0.0, value))
    return minimum_distance_squared


def _swept_tool_envelope_intersects_bounds(
    path: tuple[tuple[float, float, float], tuple[float, float, float]],
    *,
    current_axis: tuple[float, float, float],
    target_axis: tuple[float, float, float],
    bounds: Bounds3D,
    parameters: MountedClearanceParameters,
    inflation_m: float,
    extents: tuple[float, float, float, float],
    axial_center_offset_m: float,
) -> bool:
    """Sample the short swept oriented head/brush envelope conservatively."""
    start, end = path
    sample_count = max(
        1, ceil(dist(start, end) / parameters.tool_sweep_sample_spacing_m)
    )
    for index in range(sample_count + 1):
        fraction = index / sample_count
        position = tuple(
            origin + (destination - origin) * fraction
            for origin, destination in zip(start, end, strict=True)
        )
        axis = _normalise(
            tuple(
                origin + (destination - origin) * fraction
                for origin, destination in zip(current_axis, target_axis, strict=True)
            )
        )
        if _tool_envelope_intersects_bounds(
            position,
            axis,
            bounds,
            parameters=parameters,
            inflation_m=inflation_m,
            extents=extents,
            axial_center_offset_m=axial_center_offset_m,
        ):
            return True
    return False


def _tool_envelope_intersects_bounds(
    head_position_m: tuple[float, float, float],
    mast_axis: tuple[float, float, float],
    bounds: Bounds3D,
    *,
    parameters: MountedClearanceParameters,
    inflation_m: float,
    extents: tuple[float, float, float, float],
    axial_center_offset_m: float,
) -> bool:
    """Test one oriented asymmetric cleaning envelope through a world AABB."""
    axis_z = _normalise(mast_axis)
    horizontal = hypot(axis_z[0], axis_z[1])
    axis_y = (
        (0.0, 1.0, 0.0)
        if horizontal <= 1.0e-12
        else (-axis_z[1] / horizontal, axis_z[0] / horizontal, 0.0)
    )
    axis_x = (
        axis_y[1] * axis_z[2] - axis_y[2] * axis_z[1],
        axis_y[2] * axis_z[0] - axis_y[0] * axis_z[2],
        axis_y[0] * axis_z[1] - axis_y[1] * axis_z[0],
    )
    back_extent_m, front_extent_m, lateral_half_extent_m, axial_half_extent_m = extents
    local_x_center_m = (front_extent_m - back_extent_m) / 2.0
    local_x_half_extent_m = (front_extent_m + back_extent_m) / 2.0
    envelope_center = tuple(
        coordinate + local_x_center_m * normal + axial_center_offset_m * axial
        for coordinate, normal, axial in zip(
            head_position_m, axis_x, axis_z, strict=True
        )
    )
    envelope_half_extents = (
        local_x_half_extent_m + inflation_m,
        lateral_half_extent_m + inflation_m,
        axial_half_extent_m + inflation_m,
    )
    obstacle_center = (
        (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0,
        (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0,
        (bounds.minimum.z_m + bounds.maximum.z_m) / 2.0,
    )
    obstacle_half_extents = (
        (bounds.maximum.x_m - bounds.minimum.x_m) / 2.0,
        (bounds.maximum.y_m - bounds.minimum.y_m) / 2.0,
        (bounds.maximum.z_m - bounds.minimum.z_m) / 2.0,
    )
    return _oriented_box_intersects_axis_aligned_box(
        envelope_center,
        (axis_x, axis_y, axis_z),
        envelope_half_extents,
        obstacle_center,
        obstacle_half_extents,
    )


def _oriented_box_intersects_axis_aligned_box(
    oriented_center: tuple[float, float, float],
    oriented_axes: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
    oriented_half_extents: tuple[float, float, float],
    aligned_center: tuple[float, float, float],
    aligned_half_extents: tuple[float, float, float],
) -> bool:
    """Apply the complete 15-axis SAT for one OBB and one world AABB."""
    world_axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    center_delta = tuple(
        aligned - oriented
        for oriented, aligned in zip(oriented_center, aligned_center, strict=True)
    )
    candidate_axes = [*world_axes, *oriented_axes]
    candidate_axes.extend(
        _cross(oriented_axis, world_axis)
        for oriented_axis in oriented_axes
        for world_axis in world_axes
    )
    for candidate in candidate_axes:
        squared_length = _dot(candidate, candidate)
        if squared_length <= 1.0e-18:
            continue
        separation = abs(_dot(center_delta, candidate))
        oriented_radius = sum(
            half_extent * abs(_dot(axis, candidate))
            for half_extent, axis in zip(
                oriented_half_extents, oriented_axes, strict=True
            )
        )
        aligned_radius = sum(
            half_extent * abs(_dot(axis, candidate))
            for half_extent, axis in zip(aligned_half_extents, world_axes, strict=True)
        )
        if separation > oriented_radius + aligned_radius + 1.0e-12:
            return False
    return True


def _dot(left: tuple[float, float, float], right: tuple[float, float, float]) -> float:
    return sum(first * second for first, second in zip(left, right, strict=True))


def _cross(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def _vector_between(
    start: tuple[float, float, float], end: tuple[float, float, float]
) -> tuple[float, float, float]:
    return tuple(destination - origin for origin, destination in zip(start, end))


def _normalise(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    magnitude = sqrt(sum(component * component for component in vector))
    if magnitude <= 1.0e-12:
        raise ValueError("mounted tool axis must be non-degenerate")
    return tuple(component / magnitude for component in vector)


def _shorten_segment_end(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    distance_m: float,
) -> tuple[float, float, float]:
    """Remove the capsule-style forward endcap from a rigid mast segment."""
    length_m = dist(start, end)
    if length_m <= distance_m:
        return start
    retained_fraction = (length_m - distance_m) / length_m
    return tuple(
        origin + (destination - origin) * retained_fraction
        for origin, destination in zip(start, end, strict=True)
    )
