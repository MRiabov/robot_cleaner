"""Simulator-neutral binding from measured runtime state to an OBS-1 record."""

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.navigation import LocalizationEstimate
from robot_cleaner.domain.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotState,
    ObservationChannel,
    ObservationIdentity,
    PolicyObservation,
)
from robot_cleaner.simulation.contracts import SimulationObservation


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
        missing = ObservationChannel(state=ChannelState.MISSING)
        return cls(rgb=missing, depth=missing, semantic=missing, normal=missing)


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
