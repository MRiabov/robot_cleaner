"""TRACE-1 raw-record ordering, identity, and digest tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.job_records.trace import (
    RawTrace,
    RawTraceEntry,
    TraceIdentity,
    episode_replay_raw_trace,
)


def _entity_entry(
    sequence_id: int, time_s: float, *, frame_id: str = "job_site.local"
) -> RawTraceEntry:
    return RawTraceEntry(
        identity=TraceIdentity(
            scene_configuration_digest="a" * 64,
            openusd_stage_inventory_digest="b" * 64,
            sidecar_inventory_digest="c" * 64,
            runtime_mapping_revision="m9-load-fixture-v1",
            runtime_mapping_digest="d" * 64,
            sensor_rig_revision="m9-obs-fixture-v1",
            scene_id="residential:fixture",
            sensor_id="camera.front",
            sensor_frame_id="robot.camera.front",
            frame_id=frame_id,
        ),
        sequence_id=sequence_id,
        simulation_time_s=time_s,
        policy_observation_reference=f"fixture://observation/{sequence_id}",
        actuator_command_reference=f"fixture://command/{sequence_id}",
        actuator_command_result_reference=f"fixture://result/{sequence_id}",
    )


def test_replay_preserves_all_raw_records_and_canonical_digest() -> None:
    trace = RawTrace(
        trace_id="fixture-episode",
        records=(_entity_entry(1, 0.1), _entity_entry(2, 0.2)),
    )
    assert episode_replay_raw_trace(trace) == trace.records
    assert trace.digest == RawTrace.model_validate_json(trace.model_dump_json()).digest


@pytest.mark.parametrize(
    ("records", "reason"),
    (
        (
            (_entity_entry(2, 0.1), _entity_entry(1, 0.2)),
            "TRACE_SEQUENCE_NOT_APPEND_ONLY",
        ),
        ((_entity_entry(1, 0.2), _entity_entry(2, 0.1)), "TRACE_TIME_REORDERED"),
        (
            (_entity_entry(1, 0.1), _entity_entry(2, 0.2, frame_id="other")),
            "TRACE_IDENTITY_MISMATCH",
        ),
    ),
)
def test_trace_rejects_repairable_alignment_failures(
    records: tuple[RawTraceEntry, RawTraceEntry], reason: str
) -> None:
    with pytest.raises(ValidationError, match=reason):
        RawTrace(trace_id="fixture-episode", records=records)


def test_trace_rejects_unpaired_command_or_unobservable_record() -> None:
    document = _entity_entry(1, 0.1).model_dump()
    document["actuator_command_result_reference"] = None
    with pytest.raises(ValidationError, match="COMMAND_RESULT_ALIGNMENT"):
        RawTraceEntry.model_validate(document)
    document = _entity_entry(1, 0.1).model_dump()
    for field in (
        "policy_observation_reference",
        "actuator_command_reference",
        "actuator_command_result_reference",
        "faults_reference",
        "dynamic_events_reference",
    ):
        document[field] = None
    with pytest.raises(ValidationError, match="UNOBSERVABLE_ENTRY"):
        RawTraceEntry.model_validate(document)
