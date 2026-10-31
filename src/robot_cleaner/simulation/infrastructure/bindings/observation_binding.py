"""Simulator-neutral binding from measured runtime state to an OBS-1 record."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotState,
    ObservationChannel,
    ObservationChannelReason,
    ObservationIdentity,
    PolicyObservation,
    SensorCaptureStatus,
    SensorChannelCapture,
)
from robot_cleaner.simulation.models import SimulationObservation


class ObservationBindingContext(BaseModel):
    """Policy-safe immutable identities needed to bind one runtime frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    environment_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sensor_rig_revision: str = Field(min_length=1)
    scene_id: str = Field(min_length=1)
    calibration: CameraCalibration


class ObservationChannels(BaseModel):
    """Four synchronized channel states for one calibrated camera."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    rgb: ObservationChannel
    depth: ObservationChannel
    semantic: ObservationChannel
    normal: ObservationChannel

    @classmethod
    def missing(cls) -> "ObservationChannels":
        """Represent a configured sensor for which capture produced no payload."""
        missing = ObservationChannel(channel_state=ChannelState.MISSING)
        return cls(rgb=missing, depth=missing, semantic=missing, normal=missing)

    @classmethod
    def from_capture_results(
        cls,
        *,
        observation_time_s: float,
        rgb: SensorChannelCapture,
        depth: SensorChannelCapture,
        semantic: SensorChannelCapture,
        normal: SensorChannelCapture,
    ) -> "ObservationChannels":
        """Resolve raw capture outcomes and derive staleness without repair."""
        if observation_time_s < 0.0:
            raise ValueError("OBS_OBSERVATION_TIME_NEGATIVE")
        return cls(
            rgb=_resolve_channel(rgb, observation_time_s),
            depth=_resolve_channel(depth, observation_time_s),
            semantic=_resolve_channel(semantic, observation_time_s),
            normal=_resolve_channel(normal, observation_time_s),
        )


class PolicySensorFrame(BaseModel):
    """Policy-safe sensor payload envelope before measured-state binding."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal["m9-policy-sensor-frame-v1"] = "m9-policy-sensor-frame-v1"
    identity: ObservationIdentity
    calibration: CameraCalibration
    channels: ObservationChannels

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
    context: ObservationBindingContext,
    runtime: SimulationObservation,
    localization: LocalizationEstimate,
    channels: ObservationChannels,
) -> PolicyObservation:
    """Build one policy view while intentionally dropping exact simulator pose."""
    return PolicyObservation(
        identity=ObservationIdentity(
            environment_configuration_digest=(context.environment_configuration_digest),
            stage_inventory_digest=context.stage_inventory_digest,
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
        measured_robot_state=MeasuredRobotState(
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
    context: ObservationBindingContext,
    runtime: SimulationObservation,
    localization: LocalizationEstimate,
    sensor_frame: PolicySensorFrame,
) -> PolicyObservation:
    """Join one sensor frame to exact measured runtime identity or fail closed."""
    expected_identity = ObservationIdentity(
        environment_configuration_digest=context.environment_configuration_digest,
        stage_inventory_digest=context.stage_inventory_digest,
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
    observation_time_s: float,
) -> ObservationChannel:
    if capture.status is SensorCaptureStatus.AVAILABLE:
        assert capture.captured_at_s is not None
        assert capture.reference is not None
        if capture.captured_at_s > observation_time_s:
            raise ValueError("OBS_CHANNEL_CAPTURE_FROM_FUTURE")
        if capture.captured_at_s < observation_time_s:
            return ObservationChannel(
                channel_state=ChannelState.STALE,
                reason_code=ObservationChannelReason.CAPTURE_STALE,
            )
        return ObservationChannel(
            channel_state=ChannelState.AVAILABLE,
            reference=capture.reference,
            captured_at_s=capture.captured_at_s,
        )
    return ObservationChannel(
        channel_state=ChannelState(capture.status.value),
        reason_code=capture.reason_code,
    )
