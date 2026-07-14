"""TRACE-1 raw-record ordering, identity, and digest tests."""

import pytest
from pydantic import ValidationError

from robot_cleaner.domain.trace import (
    RawTrace,
    RawTraceRecord,
    TraceIdentity,
    replay_raw_trace,
)


def _record(
    sequence_id: int, time_s: float, *, frame_id: str = "site.local"
) -> RawTraceRecord:
    return RawTraceRecord(
        identity=TraceIdentity(
            environment_configuration_digest="a" * 64,
            sensor_rig_revision="m9-obs-fixture-v1",
            frame_id=frame_id,
        ),
        sequence_id=sequence_id,
        simulation_time_s=time_s,
        observation_reference=f"fixture://observation/{sequence_id}",
        command_reference=f"fixture://command/{sequence_id}",
        command_result_reference=f"fixture://result/{sequence_id}",
    )


def test_replay_preserves_all_raw_records_and_canonical_digest() -> None:
    trace = RawTrace(
        trace_id="fixture-episode", records=(_record(1, 0.1), _record(2, 0.2))
    )
    assert replay_raw_trace(trace) == trace.records
    assert trace.digest == RawTrace.model_validate_json(trace.model_dump_json()).digest


@pytest.mark.parametrize(
    ("records", "reason"),
    (
        ((_record(2, 0.1), _record(1, 0.2)), "TRACE_SEQUENCE_NOT_APPEND_ONLY"),
        ((_record(1, 0.2), _record(2, 0.1)), "TRACE_TIME_REORDERED"),
        (
            (_record(1, 0.1), _record(2, 0.2, frame_id="other")),
            "TRACE_IDENTITY_MISMATCH",
        ),
    ),
)
def test_trace_rejects_repairable_alignment_failures(
    records: tuple[RawTraceRecord, RawTraceRecord], reason: str
) -> None:
    with pytest.raises(ValidationError, match=reason):
        RawTrace(trace_id="fixture-episode", records=records)
