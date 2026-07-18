"""M9 OBS-1 policy-visible observation contracts.

These records intentionally exclude exact simulator transforms and all task or
spawn truth.  Genesis capture remains an adapter concern; this module owns the
stable policy boundary only.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.domain.navigation import LocalizationEstimate


class ChannelState(StrEnum):
    AVAILABLE = "AVAILABLE"
    MISSING = "MISSING"
    OCCLUDED = "OCCLUDED"
    UNSUPPORTED = "UNSUPPORTED"
    STALE = "STALE"


class ObservationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    environment_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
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
    site_frame_id: str = Field(min_length=1)
    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    focal_length_px: tuple[float, float]
    principal_point_px: tuple[float, float]
    # Versioned calibrated extrinsics, not a simulator world pose.
    robot_from_sensor_translation_m: tuple[float, float, float]
    robot_from_sensor_quaternion_wxyz: tuple[float, float, float, float]


class ObservationChannel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    state: ChannelState
    reference: str | None = Field(default=None, min_length=1)
    captured_at_s: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def require_reference_only_for_available(self) -> "ObservationChannel":
        if self.state is ChannelState.AVAILABLE:
            if self.reference is None or self.captured_at_s is None:
                raise ValueError("available channel requires reference and timestamp")
        elif self.reference is not None or self.captured_at_s is not None:
            raise ValueError("unavailable channel must not retain payload reference")
        return self


class MeasuredRobotState(BaseModel):
    """Policy-safe measured state; no exact chassis transform is exposed."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    linear_velocity_mps: tuple[float, float, float]
    angular_velocity_radps: tuple[float, float, float]
    joint_positions: dict[str, float]
    contacts: dict[str, bool]


class PolicyObservation(BaseModel):
    """One calibrated multi-channel policy input frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    identity: ObservationIdentity
    calibration: CameraCalibration
    localization: LocalizationEstimate
    measured_robot_state: MeasuredRobotState
    rgb: ObservationChannel
    depth: ObservationChannel
    semantic: ObservationChannel
    normal: ObservationChannel

    @model_validator(mode="after")
    def validate_time_and_frames(self) -> "PolicyObservation":
        if self.localization.frame_id != self.calibration.site_frame_id:
            raise ValueError("policy localization frame differs from camera site frame")
        if self.localization.observed_at_s > self.identity.simulation_time_s:
            raise ValueError("policy localization timestamp is after observation time")
        available_times = {
            channel.captured_at_s
            for channel in (self.rgb, self.depth, self.semantic, self.normal)
            if channel.state is ChannelState.AVAILABLE
        }
        if available_times and available_times != {self.identity.simulation_time_s}:
            raise ValueError(
                "available channels are not synchronized to observation time"
            )
        return self
