"""Bind policy-safe OBS-1 frames to append-only TRACE-1 raw records."""

from robot_cleaner.evaluation.features.job_records.trace import (
    RawTraceEntry,
    TraceIdentity,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    PolicyObservation,
)


def policy_observation_episode_trace(
    runtime_snapshot: PolicyObservation,
    *,
    policy_observation_reference: str,
    actuator_command_reference: str | None = None,
    actuator_command_result_reference: str | None = None,
    faults_reference: str | None = None,
    dynamic_events_reference: str | None = None,
) -> RawTraceEntry:
    """Preserve where each OBS frame came from and its aligned references without truth."""
    identity = runtime_snapshot.identity
    calibration = runtime_snapshot.calibration
    return RawTraceEntry(
        identity=TraceIdentity(
            scene_configuration_digest=(
                identity.scene_configuration_digest
            ),
            openusd_stage_inventory_digest=identity.openusd_stage_inventory_digest,
            sidecar_inventory_digest=identity.sidecar_inventory_digest,
            runtime_mapping_revision=identity.runtime_mapping_revision,
            runtime_mapping_digest=identity.runtime_mapping_digest,
            sensor_rig_revision=identity.sensor_rig_revision,
            scene_id=identity.scene_id,
            sensor_id=calibration.sensor_id,
            sensor_frame_id=calibration.sensor_frame_id,
            frame_id=calibration.job_site_frame_id,
        ),
        sequence_id=identity.sequence_id,
        simulation_time_s=identity.simulation_time_s,
        policy_observation_reference=policy_observation_reference,
        actuator_command_reference=actuator_command_reference,
        actuator_command_result_reference=actuator_command_result_reference,
        faults_reference=faults_reference,
        dynamic_events_reference=dynamic_events_reference,
    )
