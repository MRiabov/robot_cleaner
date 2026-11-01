"""Simulator-neutral binding from a measured runtime state snapshot to a policy observation record."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotSample,
    PolicyObservation,
    PolicyObservationChannel,
    PolicyObservationChannelReason,
    PolicyObservationIdentity,
    SensorCaptureStatus,
    SensorChannelCapture,
)
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot


class PolicyObservationBindingContext(BaseModel):
    """Policy-safe identities needed to bind one runtime frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sensor_rig_revision: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    calibration: CameraCalibration


class PolicyObservationChannels(BaseModel):
    """Four synchronized channel states for one calibrated camera."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    rgb: PolicyObservationChannel
    depth: PolicyObservationChannel
    semantic: PolicyObservationChannel
    normal: PolicyObservationChannel

    @classmethod
    def missing(cls) -> "PolicyObservationChannels":
        """Represent a configured sensor whose capture produced no data."""
        missing = PolicyObservationChannel(channel_state=ChannelState.MISSING)
        return cls(rgb=missing, depth=missing, semantic=missing, normal=missing)

    @classmethod
    def from_capture_results(
        cls,
        *,
        policy_observation_time_s: float,
        rgb: SensorChannelCapture,
        depth: SensorChannelCapture,
        semantic: SensorChannelCapture,
        normal: SensorChannelCapture,
    ) -> "PolicyObservationChannels":
        """Resolve raw capture outcomes and derive staleness without repair."""
        if policy_observation_time_s < 0.0:
            raise ValueError("OBS_POLICY_OBSERVATION_TIME_NEGATIVE")
        return cls(
            rgb=_resolve_channel(rgb, policy_observation_time_s),
            depth=_resolve_channel(depth, policy_observation_time_s),
            semantic=_resolve_channel(semantic, policy_observation_time_s),
            normal=_resolve_channel(normal, policy_observation_time_s),
        )


class PolicySensorFrame(BaseModel):
    """Policy-safe sensor data envelope before binding to a runtime state snapshot."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal["m9-policy-sensor-frame-v1"] = "m9-policy-sensor-frame-v1"
    identity: PolicyObservationIdentity
    calibration: CameraCalibration
    channels: PolicyObservationChannels

    @model_validator(mode="after")
    def require_synchronized_available_channels(self) -> "PolicySensorFrame":
        available_times = {
            channel.captured_at_s
            for channel in (
                self.channels.rgb,
                self.channels.depth,
                self.channels.semantic,
                self.channels.normal,
            )
            if channel.channel_state is ChannelState.AVAILABLE
        }
        if available_times and available_times != {self.identity.simulation_time_s}:
            raise ValueError("OBS_SENSOR_FRAME_CHANNEL_TIME_MISMATCH")
        return self


def bind_policy_observation(
    context: PolicyObservationBindingContext,
    runtime: SimulationRuntimeStateSnapshot,
    localization: LocalizationEstimate,
    channels: PolicyObservationChannels,
) -> PolicyObservation:
    """Build one policy view while intentionally dropping exact simulator pose."""
    return PolicyObservation(
        identity=PolicyObservationIdentity(
            scene_configuration_digest=(context.scene_configuration_digest),
            openusd_stage_inventory_digest=context.openusd_stage_inventory_digest,
            sidecar_inventory_digest=context.sidecar_inventory_digest,
            runtime_mapping_revision=context.runtime_mapping_revision,
            runtime_mapping_digest=context.runtime_mapping_digest,
            sensor_rig_revision=context.sensor_rig_revision,
            scene_id=context.scene_id,
            sequence_id=runtime.sequence_id,
            simulation_time_s=runtime.simulation_time_s,
        ),
        calibration=context.calibration,
        localization=localization,
        measured_robot_run_state=MeasuredRobotSample(
            linear_velocity_mps=runtime.chassis_velocity[:3],
            angular_velocity_radps=runtime.chassis_velocity[3:],
            joint_positions={
                key.value: value for key, value in runtime.joint_positions.items()
            },
            contacts={key.value: value for key, value in runtime.contacts.items()},
        ),
        rgb=channels.rgb,
        depth=channels.depth,
        semantic=channels.semantic,
        normal=channels.normal,
    )


def bind_synchronized_policy_observation(
    context: PolicyObservationBindingContext,
    runtime: SimulationRuntimeStateSnapshot,
    localization: LocalizationEstimate,
    sensor_frame: PolicySensorFrame,
) -> PolicyObservation:
    """Join one sensor frame to exact measured runtime identity or refuse with a reason."""
    expected_identity = PolicyObservationIdentity(
        scene_configuration_digest=context.scene_configuration_digest,
        openusd_stage_inventory_digest=context.openusd_stage_inventory_digest,
        sidecar_inventory_digest=context.sidecar_inventory_digest,
        runtime_mapping_revision=context.runtime_mapping_revision,
        runtime_mapping_digest=context.runtime_mapping_digest,
        sensor_rig_revision=context.sensor_rig_revision,
        scene_id=context.scene_id,
        sequence_id=runtime.sequence_id,
        simulation_time_s=runtime.simulation_time_s,
    )
    if sensor_frame.identity != expected_identity:
        raise ValueError("OBS_SENSOR_FRAME_IDENTITY_MISMATCH")
    if sensor_frame.calibration != context.calibration:
        raise ValueError("OBS_SENSOR_FRAME_CALIBRATION_MISMATCH")
    return bind_policy_observation(
        context,
        runtime,
        localization,
        sensor_frame.channels,
    )


def _resolve_channel(
    capture: SensorChannelCapture,
    policy_observation_time_s: float,
) -> PolicyObservationChannel:
    if capture.status is SensorCaptureStatus.AVAILABLE:
        assert capture.captured_at_s is not None
        assert capture.reference is not None
        if capture.captured_at_s > policy_observation_time_s:
            raise ValueError("OBS_CHANNEL_CAPTURE_FROM_FUTURE")
        if capture.captured_at_s < policy_observation_time_s:
            return PolicyObservationChannel(
                channel_state=ChannelState.STALE,
                reason_code=PolicyObservationChannelReason.CAPTURE_STALE,
            )
        return PolicyObservationChannel(
            channel_state=ChannelState.AVAILABLE,
            reference=capture.reference,
            captured_at_s=capture.captured_at_s,
        )
    return PolicyObservationChannel(
        channel_state=ChannelState(capture.status.value),
        reason_code=capture.reason_code,
    )
