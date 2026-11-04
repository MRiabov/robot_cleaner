"""Tests for application logging of deterministic runtime events."""

import json
import tempfile
from pathlib import Path

import pytest
import structlog
from structlog.testing import capture_logs

from robot_cleaner.runtime.infrastructure.telemetry.events import (
    configure_logging,
    default_log_path,
)
from robot_cleaner.runtime.models import EventLog, EventName


def test_default_log_path_keeps_the_readout_outside_the_checkout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A chatty simulation writes to the temporary directory, not the checkout."""
    monkeypatch.delenv("ROBOT_CLEANER_LOG_DIR", raising=False)

    assert default_log_path("review-scene.jsonl") == (
        Path(tempfile.gettempdir()) / "robot-cleaner-logs" / "review-scene.jsonl"
    )


def test_default_log_path_honours_the_configured_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ROBOT_CLEANER_LOG_DIR moves the readout of every entry point."""
    monkeypatch.setenv("ROBOT_CLEANER_LOG_DIR", str(tmp_path))

    assert default_log_path("scene-review.jsonl") == tmp_path / "scene-review.jsonl"


def test_structlog_writes_jsonl_to_the_configured_persistent_file(
    tmp_path: Path,
) -> None:
    """The application logger uses structlog's native file writer, not a terminal."""
    path = tmp_path / "logs" / "application.jsonl"
    try:
        configure_logging(path)
        EventLog().emit(
            EventName.ACTUATOR_COMMAND_REJECTED,
            simulation_time_s=1.25,
            fields={
                "actuator_command_sequence_id": 7,
                "reason": "STALE_ACTUATOR_COMMAND",
            },
        )
    finally:
        structlog.reset_defaults()

    assert [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    ] == [
        {
            "actuator_command_sequence_id": 7,
            "event": "runtime.actuator_command_rejected",
            "event_sequence_id": 0,
            "level": "info",
            "reason": "STALE_ACTUATOR_COMMAND",
            "simulation_time_s": 1.25,
        }
    ]


def test_event_log_mirrors_a_durable_runtime_event_to_structlog() -> None:
    """Each event has its stable name, sequence, simulation time, and fields in logs."""
    event_log = EventLog()

    with capture_logs() as logs:
        event_log.emit(
            EventName.ACTUATOR_COMMAND_REJECTED,
            simulation_time_s=1.25,
            fields={
                "actuator_command_sequence_id": 7,
                "reason": "STALE_ACTUATOR_COMMAND",
            },
        )

    assert logs == [
        {
            "event": "runtime.actuator_command_rejected",
            "event_sequence_id": 0,
            "simulation_time_s": 1.25,
            "actuator_command_sequence_id": 7,
            "reason": "STALE_ACTUATOR_COMMAND",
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
