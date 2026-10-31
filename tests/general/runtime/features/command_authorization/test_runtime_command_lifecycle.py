"""Acceptance tests for Milestone 1's bounded drive command lifecycle."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from robot_cleaner.orchestration.cli.main import app
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
    RuntimeFault,
    RuntimeFaultCode,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.models import EventName
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeEnvironment
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def make_runtime(
    seed: int = 0,
) -> tuple[RuntimeController, FakeEnvironment, FakeSimulationClock]:
    """Create a fresh deterministic runtime and its inspectable fake adapter."""
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed)
    return (
        RuntimeController(
            simulator_backend=environment,
            clock=clock,
            safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
        ),
        environment,
        clock,
    )


def enable_mobility(runtime: RuntimeController) -> None:
    """Take the valid bootstrap path required before a drive command."""
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()


def drive_command(sequence_id: int, issued_at_s: float) -> DriveVelocityCommand:
    """Create a valid bounded drive command with deterministic values."""
    return DriveVelocityCommand(
        sequence_id=sequence_id,
        issued_at_s=issued_at_s,
        linear_velocity_mps=0.3,
        angular_velocity_radps=0.0,
    )


def enter_mast_operation(
    runtime: RuntimeController, clock: FakeSimulationClock
) -> None:
    """Establish the explicit support telemetry required before mast operation."""
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(
        SafetyInputs(
            observed_at_s=clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=60.0,
            right_support_load_n=60.0,
        )
    )
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)


def test_valid_bootstrap_and_bounded_drive_reach_fake_environment() -> None:
    """A drive command reaches the adapter only after explicit valid transitions."""
    runtime, environment, clock = make_runtime()

    enable_mobility(runtime)
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert runtime.workflow_state is WorkflowState.MANUAL
    assert runtime.physical_mode is PhysicalMode.MOBILITY
    assert isinstance(result, CommandResult)
    assert environment.received_commands == [
        drive_command(sequence_id=1, issued_at_s=0.0)
    ]
    assert [event.event_name for event in runtime.event_log.events] == [
        EventName.STATE_TRANSITION,
        EventName.STATE_TRANSITION,
        EventName.PHYSICAL_MODE_TRANSITION,
        EventName.COMMAND_ACCEPTED,
        EventName.COMMAND_RESULT,
    ]
    assert runtime.event_log.events[-1].fields["status"] == (
        CommandResultStatus.SUCCEEDED
    )


def test_adapter_drive_rejection_is_audited_and_halts_to_paused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, environment, clock = make_runtime()
    enable_mobility(runtime)

    def reject(command: DriveVelocityCommand) -> CommandResult:
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=clock.now_s,
            applied_linear_velocity_mps=0.0,
            applied_angular_velocity_radps=0.0,
            status=CommandResultStatus.REJECTED,
            failure_reason="ACTUATOR_LIMIT",
        )

    monkeypatch.setattr(environment, "execute_drive", reject)
    result = runtime.execute_drive(drive_command(1, clock.now_s))

    assert isinstance(result, CommandResult)
    assert result.status is CommandResultStatus.REJECTED
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert runtime.motion_active is False
    assert environment.motion_halt_count == 1
    result_event = next(
        event
        for event in reversed(runtime.event_log.events)
        if event.event_name is EventName.COMMAND_RESULT
    )
    assert result_event.fields["status"] == CommandResultStatus.REJECTED
    assert result_event.fields["failure_reason"] == "ACTUATOR_LIMIT"


def test_adapter_water_rejection_never_marks_water_active(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, environment, clock = make_runtime()
    enable_mobility(runtime)
    enter_mast_operation(runtime, clock)
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
    runtime.transition_workflow(WorkflowState.CLEANING)
    halt_count = environment.motion_halt_count

    def reject(command: WaterSetCommand) -> ActuatorCommandResult:
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=clock.now_s,
            command_type="water_set",
            status=CommandResultStatus.REJECTED,
            failure_reason="ELASTIC_MAST_INVALID_MECHANICS",
        )

    monkeypatch.setattr(environment, "execute_water", reject)
    result = runtime.execute_water(
        WaterSetCommand(sequence_id=1, issued_at_s=clock.now_s, enabled=True)
    )

    assert isinstance(result, ActuatorCommandResult)
    assert result.status is CommandResultStatus.REJECTED
    assert runtime.water_active is False
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert environment.motion_halt_count == halt_count + 1


def test_observation_sequence_is_a_state_revision() -> None:
    """Observation revisions advance only when authoritative state changes."""
    runtime, _, clock = make_runtime()

    assert runtime.runtime_state_snapshot().sequence_id == 0
    runtime.boot_complete()
    assert runtime.runtime_state_snapshot().sequence_id == 1
    runtime.enable_manual()
    assert runtime.runtime_state_snapshot().sequence_id == 2
    runtime.enter_mobility()
    assert runtime.runtime_state_snapshot().sequence_id == 3

    runtime.execute_drive(drive_command(sequence_id=1, issued_at_s=clock.now_s))

    assert runtime.runtime_state_snapshot().sequence_id == 3
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    assert runtime.runtime_state_snapshot().sequence_id == 4


def test_drive_command_is_rejected_in_mast_operation_without_adapter_execution() -> (
    None
):
    """Mast operation is not a drive-capable physical mode."""
    runtime, environment, clock = make_runtime()

    enable_mobility(runtime)
    enter_mast_operation(runtime, clock)

    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.INVALID_PHYSICAL_MODE
    assert environment.received_commands == []
    assert runtime.event_log.events[-1].event_name is EventName.COMMAND_REJECTED
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.INVALID_PHYSICAL_MODE
    )


def test_drive_command_is_rejected_in_fault_lockout_without_adapter_execution() -> None:
    """A fault moves the runtime into a non-executable physical lockout."""
    runtime, environment, clock = make_runtime()

    enable_mobility(runtime)
    runtime.raise_fault(
        RuntimeFault(code=RuntimeFaultCode.SIMULATED_FAULT, occurred_at_s=clock.now_s)
    )
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.INVALID_PHYSICAL_MODE
    assert runtime.physical_mode is PhysicalMode.FAULT_LOCKOUT
    assert environment.received_commands == []
    assert runtime.event_log.events[-1].event_name is EventName.COMMAND_REJECTED
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.INVALID_PHYSICAL_MODE
    )


def test_drive_command_is_rejected_during_e_stop_without_adapter_execution() -> None:
    """E-stop always prevents a drive command reaching the environment."""
    runtime, environment, clock = make_runtime()

    enable_mobility(runtime)
    runtime.activate_e_stop()
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.E_STOP_ACTIVE
    assert environment.received_commands == []
    assert runtime.event_log.events[-1].event_name is EventName.COMMAND_REJECTED
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.E_STOP_ACTIVE
    )


def test_stale_drive_command_is_rejected_with_a_stable_reason_code() -> None:
    """The safety gate fails closed when command freshness has expired."""
    runtime, environment, clock = make_runtime()

    enable_mobility(runtime)
    clock.advance(0.6)
    result = runtime.execute_drive(drive_command(sequence_id=1, issued_at_s=0.0))

    assert result is CommandRejectionReason.STALE_COMMAND
    assert environment.received_commands == []
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.STALE_COMMAND
    )


def test_invalid_workflow_transition_is_auditable() -> None:
    """An invalid workflow transition is recorded before its caller is rejected."""
    runtime, _, _ = make_runtime()

    with pytest.raises(ValueError, match="invalid workflow transition"):
        runtime.transition_workflow(WorkflowState.CLEANING)

    assert (
        runtime.event_log.events[-1].event_name is EventName.STATE_TRANSITION_REJECTED
    )
    assert runtime.event_log.events[-1].fields == {
        "from_state": WorkflowState.BOOTING,
        "to_state": WorkflowState.CLEANING,
        "reason": "INVALID_TRANSITION",
    }


def test_invalid_physical_mode_transition_is_auditable() -> None:
    """An invalid physical-mode transition is recorded before its caller is rejected."""
    runtime, _, _ = make_runtime()

    with pytest.raises(ValueError, match="invalid physical-mode transition"):
        runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)

    assert (
        runtime.event_log.events[-1].event_name
        is EventName.PHYSICAL_MODE_TRANSITION_REJECTED
    )
    assert runtime.event_log.events[-1].fields == {
        "from_mode": PhysicalMode.TRANSPORT,
        "to_mode": PhysicalMode.MAST_OPERATION,
        "reason": "INVALID_TRANSITION",
    }


def test_same_fixed_input_and_seed_produce_the_same_ordered_event_stream() -> None:
    """The lifecycle records and reproduces the fixed seed without wall-clock input."""

    def run(seed: int) -> list[dict[str, object]]:
        runtime, _, clock = make_runtime(seed=seed)
        runtime.persist_run_seed(seed)
        enable_mobility(runtime)
        runtime.execute_drive(drive_command(sequence_id=1, issued_at_s=clock.now_s))
        runtime.execute_drive(
            DriveVelocityCommand(
                sequence_id=2,
                issued_at_s=clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        return [event.model_dump(mode="json") for event in runtime.event_log.events]

    assert run(seed=17) == run(seed=17)
    assert run(seed=17) != run(seed=18)


def test_cli_demo_writes_structured_event_log(tmp_path: Path) -> None:
    """The CLI writes persistent JSONL logs without writing runtime logs to a terminal."""
    result = CliRunner().invoke(app, ["--logs-dir", str(tmp_path), "demo"])

    assert result.exit_code == 0
    assert result.stdout == ""
    events_path = tmp_path / "runtime-events.jsonl"
    lines = events_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 8
    assert '"seed": 0' in lines[0]
    assert '"event_name": "runtime.command_result"' in lines[-1]
    application_logs = [
        json.loads(line)
        for line in (tmp_path / "application.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert application_logs[0]["event"] == "runtime.run_started"
    assert application_logs[-1] == {
        "event": "telemetry.event_log_written",
        "event_count": 8,
        "events_path": str(events_path),
        "level": "info",
    }
