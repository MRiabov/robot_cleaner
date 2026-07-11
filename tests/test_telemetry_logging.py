"""Tests for application logging of deterministic runtime events."""

from pathlib import Path

import pytest
from structlog.testing import capture_logs

from robot_cleaner.domain.events import EventName
from robot_cleaner.telemetry.logger import EventLog


def test_event_log_mirrors_a_durable_runtime_event_to_structlog() -> None:
    """Each event has its stable name, sequence, simulation time, and fields in logs."""
    event_log = EventLog()

    with capture_logs() as logs:
        event_log.emit(
            EventName.COMMAND_REJECTED,
            simulation_time_s=1.25,
            fields={"command_sequence_id": 7, "reason": "STALE_COMMAND"},
        )

    assert logs == [
        {
            "event": "runtime.command_rejected",
            "event_sequence_id": 0,
            "simulation_time_s": 1.25,
            "command_sequence_id": 7,
            "reason": "STALE_COMMAND",
            "log_level": "info",
        }
    ]


def test_event_log_reports_successful_jsonl_persistence(tmp_path: Path) -> None:
    """Artifact persistence logs its destination and the exact event count."""
    event_log = EventLog()
    path = tmp_path / "runtime-events.jsonl"

    with capture_logs() as logs:
        event_log.write_jsonl(path)

    assert logs == [
        {
            "event": "telemetry.event_log_written",
            "event_count": 0,
            "events_path": str(path),
            "log_level": "info",
        }
    ]


def test_event_log_reports_jsonl_persistence_failure(tmp_path: Path) -> None:
    """A persistence failure remains visible to operators and propagates to callers."""
    event_log = EventLog()

    with capture_logs() as logs, pytest.raises(IsADirectoryError):
        event_log.write_jsonl(tmp_path)

    assert logs[0]["event"] == "telemetry.event_log_write_failed"
    assert logs[0]["event_count"] == 0
    assert logs[0]["events_path"] == str(tmp_path)
    assert logs[0]["log_level"] == "error"
