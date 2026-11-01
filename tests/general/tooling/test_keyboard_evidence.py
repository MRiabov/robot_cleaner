"""Contracts for manual-control latency evidence reduction."""

from pathlib import Path

from scripts.robot.capture_keyboard_evidence import (
    _percentile,
    _wait_for_applied_actuator_command,
)


def test_command_latency_wait_ignores_cycles_without_input(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(
        "not-json\n"
        '{"event":"simulation.manual_input_applied","input_event_count":0}\n'
        '{"event":"simulation.manual_input_applied","input_event_count":1}\n',
        encoding="utf-8",
    )

    _wait_for_applied_actuator_command(path, offset=0, timeout_s=0.1)


def test_latency_percentile_uses_nearest_rank() -> None:
    values = tuple(float(value) for value in range(1, 21))

    assert _percentile(values, 0.95) == 19.0
