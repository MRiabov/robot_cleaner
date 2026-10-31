"""Bind policy-safe OBS-1 frames to append-only TRACE-1 raw records."""

from robot_cleaner.evaluation.features.job_records.trace import (
    RawTraceRecord,
    TraceIdentity,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    PolicyObservation,
)


def policy_observation_trace_record(
    observation: PolicyObservation,
    *,
    observation_reference: str,
    command_reference: str | None = None,
    command_result_reference: str | None = None,
    faults_reference: str | None = None,
    dynamic_events_reference: str | None = None,
) -> RawTraceRecord:
    """Preserve OBS provenance and aligned payload references without truth."""
    identity = observation.identity
    calibration = observation.calibration
    return RawTraceRecord(
        identity=TraceIdentity(
            environment_configuration_digest=(
                identity.environment_configuration_digest
            ),
            stage_inventory_digest=identity.stage_inventory_digest,
            sidecar_inventory_digest=identity.sidecar_inventory_digest,
            runtime_mapping_revision=identity.runtime_mapping_revision,
            runtime_mapping_digest=identity.runtime_mapping_digest,
            sensor_rig_revision=identity.sensor_rig_revision,
            scene_id=identity.scene_id,
            sensor_id=calibration.sensor_id,
            sensor_frame_id=calibration.sensor_frame_id,
            frame_id=calibration.site_frame_id,
        ),
        sequence_id=identity.sequence_id,
        simulation_time_s=identity.simulation_time_s,
        observation_reference=observation_reference,
        command_reference=command_reference,
        command_result_reference=command_result_reference,
        faults_reference=faults_reference,
        dynamic_events_reference=dynamic_events_reference,
    )
