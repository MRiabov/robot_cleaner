"""M9 OBS-1 policy observation contracts for the policy seam.

These policy observations intentionally exclude exact simulator transforms
and all job specification or spawn truth.  Simulator capture remains an adapter
concern; this module owns the stable policy boundary only.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate


class ChannelState(StrEnum):
    AVAILABLE = "AVAILABLE"
    MISSING = "MISSING"
    OCCLUDED = "OCCLUDED"
    UNSUPPORTED = "UNSUPPORTED"
    STALE = "STALE"
    FAILED = "FAILED"


class SensorCaptureStatus(StrEnum):
    """Raw adapter outcome before timestamp freshness is resolved."""

    AVAILABLE = "AVAILABLE"
    MISSING = "MISSING"
    OCCLUDED = "OCCLUDED"
    UNSUPPORTED = "UNSUPPORTED"
    FAILED = "FAILED"


class PolicyObservationChannelReason(StrEnum):
    """Bounded policy-safe reason codes; raw adapter exceptions stay private."""

    CAPTURE_FAILED = "OBS_CAPTURE_FAILED"
    CAPTURE_TIMEOUT = "OBS_CAPTURE_TIMEOUT"
    INVALID_CAPTURE_DATA = "OBS_INVALID_CAPTURE_DATA"
    VIEW_OCCLUDED = "OBS_VIEW_OCCLUDED"
    SENSOR_UNSUPPORTED = "OBS_SENSOR_UNSUPPORTED"
    CAPTURE_DATA_MISSING = "OBS_CAPTURE_DATA_MISSING"
    CAPTURE_STALE = "OBS_CAPTURE_STALE"


_FAILURE_REASONS = frozenset(
    {
        PolicyObservationChannelReason.CAPTURE_FAILED,
        PolicyObservationChannelReason.CAPTURE_TIMEOUT,
        PolicyObservationChannelReason.INVALID_CAPTURE_DATA,
    }
)


class PolicyObservationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sensor_rig_revision: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)


class CameraCalibration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sensor_id: str = Field(min_length=1)
    sensor_frame_id: str = Field(min_length=1)
    robot_frame_id: str = Field(min_length=1)
    job_site_frame_id: str = Field(min_length=1)
    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    focal_length_px: tuple[float, float]
    principal_point_px: tuple[float, float]
    # Versioned calibrated extrinsics, not a simulator scene pose.
    robot_from_sensor_translation_m: tuple[float, float, float]
    robot_from_sensor_quaternion_wxyz: tuple[float, float, float, float]


class PolicyObservationChannel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    channel_state: ChannelState
    reference: str | None = Field(default=None, min_length=1)
    captured_at_s: float | None = Field(default=None, ge=0.0)
    reason_code: PolicyObservationChannelReason | None = None

    @model_validator(mode="after")
    def require_reference_only_for_available(self) -> "PolicyObservationChannel":
        if self.channel_state is ChannelState.AVAILABLE:
            if self.reference is None or self.captured_at_s is None:
                raise ValueError("available channel requires reference and timestamp")
            if self.reason_code is not None:
                raise ValueError("available channel must not retain a failure reason")
        elif self.reference is not None or self.captured_at_s is not None:
            raise ValueError(
                "unavailable channel must not retain a capture data reference"
            )
        if self.channel_state is ChannelState.FAILED and self.reason_code is None:
            raise ValueError("failed channel requires a structured reason")
        if (
            self.channel_state is ChannelState.FAILED
            and self.reason_code not in _FAILURE_REASONS
        ):
            raise ValueError("failed channel requires a failure reason code")
        return self


class SensorChannelCapture(BaseModel):
    """One raw channel result emitted by a simulator-neutral sensor adapter."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    status: SensorCaptureStatus
    reference: str | None = Field(default=None, min_length=1)
    captured_at_s: float | None = Field(default=None, ge=0.0)
    reason_code: PolicyObservationChannelReason | None = None

    @model_validator(mode="after")
    def validate_capture_result(self) -> "SensorChannelCapture":
        if self.status is SensorCaptureStatus.AVAILABLE:
            if self.reference is None or self.captured_at_s is None:
                raise ValueError("available capture requires reference and timestamp")
            if self.reason_code is not None:
                raise ValueError("available capture must not retain a failure reason")
        elif self.reference is not None or self.captured_at_s is not None:
            raise ValueError("unavailable capture must not retain a data reference")
        if self.status is SensorCaptureStatus.FAILED and self.reason_code is None:
            raise ValueError("failed capture requires a structured reason")
        if (
            self.status is SensorCaptureStatus.FAILED
            and self.reason_code not in _FAILURE_REASONS
        ):
            raise ValueError("failed capture requires a failure reason code")
        return self


class MeasuredRobotSample(BaseModel):
    """Policy-safe measured robot sample; no exact chassis transform is exposed."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    linear_velocity_mps: tuple[float, float, float]
    angular_velocity_radps: tuple[float, float, float]
    joint_positions: dict[str, float]
    contacts: dict[str, bool]


class PolicyObservation(BaseModel):
    """One calibrated multi-channel policy input frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal["m9-policy-observation-v2"] = "m9-policy-observation-v2"
    identity: PolicyObservationIdentity
    calibration: CameraCalibration
    localization: LocalizationEstimate
    measured_robot_run_state: MeasuredRobotSample
    rgb: PolicyObservationChannel
    depth: PolicyObservationChannel
    semantic: PolicyObservationChannel
    normal: PolicyObservationChannel

    @model_validator(mode="after")
    def validate_time_and_frames(self) -> "PolicyObservation":
        if self.localization.frame_id != self.calibration.job_site_frame_id:
            raise ValueError(
                "policy localization frame differs from the camera job site frame"
            )
        if self.localization.observed_at_s > self.identity.simulation_time_s:
            raise ValueError(
                "policy localization timestamp is after the policy observation time"
            )
        available_times = {
            channel.captured_at_s
            for channel in (self.rgb, self.depth, self.semantic, self.normal)
            if channel.channel_state is ChannelState.AVAILABLE
        }
        if available_times and available_times != {self.identity.simulation_time_s}:
            raise ValueError(
                "available channels are not synchronized to the policy observation time"
            )
        return self
