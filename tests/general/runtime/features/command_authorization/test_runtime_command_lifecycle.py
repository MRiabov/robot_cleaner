"""Acceptance tests for Milestone 1's bounded drive command lifecycle."""

import json
from pathlib import Path

import pytest

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
    RuntimeFault,
    RuntimeFaultCode,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.runtime.models import EventName
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def make_runtime(
    seed: int = 0,
) -> tuple[RuntimeController, FakeSimulatorBackend, FakeSimulationClock]:
    """Create a fresh deterministic runtime and its inspectable fake adapter."""
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(clock=clock, seed=seed)
    return (
        RuntimeController(
            simulator_backend=simulator_backend,
            clock=clock,
            safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
        ),
        simulator_backend,
        clock,
    )


def enable_mobility(runtime: RuntimeController) -> None:
    """Take the valid bootstrap path required before a drive command."""
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()


def drive_command(sequence_id: int, issued_at_s: float) -> DriveVelocityActuatorCommand:
    """Create a valid bounded drive command with deterministic values."""
    return DriveVelocityActuatorCommand(
        sequence_id=sequence_id,
        issued_at_s=issued_at_s,
        linear_velocity_mps=0.2,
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
            tilt_roll_rad=0.0,
            tilt_pitch_rad=0.0,
            tilt_observed_at_s=0.0,
        )
    )
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)


def test_valid_bootstrap_and_bounded_drive_reach_fake_environment() -> None:
    """A drive command reaches the adapter only after explicit valid transitions."""
    runtime, simulator_backend, clock = make_runtime()

    enable_mobility(runtime)
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert runtime.workflow_state is WorkflowState.MANUAL
    assert runtime.physical_mode is PhysicalMode.MOBILITY
    assert isinstance(result, DriveActuatorCommandResult)
    assert simulator_backend.received_commands == [
        drive_command(sequence_id=1, issued_at_s=0.0)
    ]
    assert [event.event_name for event in runtime.event_log.events] == [
        EventName.WORKFLOW_STATE_TRANSITION,
        EventName.WORKFLOW_STATE_TRANSITION,
        EventName.PHYSICAL_MODE_TRANSITION,
        EventName.ACTUATOR_COMMAND_ACCEPTED,
        EventName.ACTUATOR_COMMAND_RESULT,
    ]
    assert runtime.event_log.events[-1].fields["status"] == (
        ActuatorCommandResultStatus.SUCCEEDED
    )


def test_adapter_drive_rejection_is_audited_and_halts_to_paused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, simulator_backend, clock = make_runtime()
    enable_mobility(runtime)

    def reject(
        actuator_command: DriveVelocityActuatorCommand,
    ) -> DriveActuatorCommandResult:
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=clock.now_s,
            applied_linear_velocity_mps=0.0,
            applied_angular_velocity_radps=0.0,
            status=ActuatorCommandResultStatus.REJECTED,
            failure_reason="ACTUATOR_LIMIT",
        )

    monkeypatch.setattr(simulator_backend, "execute_drive", reject)
    result = runtime.execute_drive(drive_command(1, clock.now_s))

    assert isinstance(result, DriveActuatorCommandResult)
    assert result.status is ActuatorCommandResultStatus.REJECTED
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert runtime.motion_active is False
    assert simulator_backend.motion_halt_count == 1
    result_event = next(
        event
        for event in reversed(runtime.event_log.events)
        if event.event_name is EventName.ACTUATOR_COMMAND_RESULT
    )
    assert result_event.fields["status"] == ActuatorCommandResultStatus.REJECTED
    assert result_event.fields["failure_reason"] == "ACTUATOR_LIMIT"


def test_adapter_water_rejection_never_marks_water_active(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, simulator_backend, clock = make_runtime()
    enable_mobility(runtime)
    enter_mast_operation(runtime, clock)
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
    runtime.transition_workflow(WorkflowState.CLEANING)
    halt_count = simulator_backend.motion_halt_count

    def reject(actuator_command: WaterSetActuatorCommand) -> ActuatorCommandResult:
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=clock.now_s,
            actuator_command_type="water_set",
            status=ActuatorCommandResultStatus.REJECTED,
            failure_reason="ELASTIC_MAST_INVALID_MECHANICS",
        )

    monkeypatch.setattr(simulator_backend, "execute_water", reject)
    result = runtime.execute_water(
        WaterSetActuatorCommand(sequence_id=1, issued_at_s=clock.now_s, enabled=True)
    )

    assert isinstance(result, ActuatorCommandResult)
    assert result.status is ActuatorCommandResultStatus.REJECTED
    assert runtime.water_active is False
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert simulator_backend.motion_halt_count == halt_count + 1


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
    runtime, simulator_backend, clock = make_runtime()

    enable_mobility(runtime)
    enter_mast_operation(runtime, clock)

    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.INVALID_PHYSICAL_MODE
    assert simulator_backend.received_commands == []
    assert (
        runtime.event_log.events[-1].event_name is EventName.ACTUATOR_COMMAND_REJECTED
    )
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.INVALID_PHYSICAL_MODE
    )


def test_drive_command_is_rejected_in_fault_lockout_without_adapter_execution() -> None:
    """A fault moves the runtime into a non-executable physical lockout."""
    runtime, simulator_backend, clock = make_runtime()

    enable_mobility(runtime)
    runtime.raise_fault(
        RuntimeFault(code=RuntimeFaultCode.SIMULATED_FAULT, occurred_at_s=clock.now_s)
    )
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.INVALID_PHYSICAL_MODE
    assert runtime.physical_mode is PhysicalMode.FAULT_LOCKOUT
    assert simulator_backend.received_commands == []
    assert (
        runtime.event_log.events[-1].event_name is EventName.ACTUATOR_COMMAND_REJECTED
    )
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.INVALID_PHYSICAL_MODE
    )


def test_drive_command_is_rejected_during_e_stop_without_adapter_execution() -> None:
    """E-stop always prevents a drive command reaching the environment."""
    runtime, simulator_backend, clock = make_runtime()

    enable_mobility(runtime)
    runtime.activate_e_stop()
    result = runtime.execute_drive(
        drive_command(sequence_id=1, issued_at_s=clock.now_s)
    )

    assert result is CommandRejectionReason.E_STOP_ACTIVE
    assert simulator_backend.received_commands == []
    assert (
        runtime.event_log.events[-1].event_name is EventName.ACTUATOR_COMMAND_REJECTED
    )
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.E_STOP_ACTIVE
    )


def test_stale_drive_command_is_rejected_with_a_stable_reason_code() -> None:
    """The safety gate fails closed when command freshness has expired."""
    runtime, simulator_backend, clock = make_runtime()

    enable_mobility(runtime)
    clock.advance(0.6)
    result = runtime.execute_drive(drive_command(sequence_id=1, issued_at_s=0.0))

    assert result is CommandRejectionReason.STALE_ACTUATOR_COMMAND
    assert simulator_backend.received_commands == []
    assert (
        runtime.event_log.events[-1].fields["reason"]
        == CommandRejectionReason.STALE_ACTUATOR_COMMAND
    )


def test_invalid_workflow_transition_is_auditable() -> None:
    """An invalid workflow transition is recorded before its caller is rejected."""
    runtime, _, _ = make_runtime()

    with pytest.raises(ValueError, match="invalid workflow transition"):
        runtime.transition_workflow(WorkflowState.CLEANING)

    assert (
        runtime.event_log.events[-1].event_name
        is EventName.WORKFLOW_STATE_TRANSITION_REJECTED
    )
    assert runtime.event_log.events[-1].fields == {
        "from_workflow_state": WorkflowState.BOOTING,
        "to_workflow_state": WorkflowState.CLEANING,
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
            DriveVelocityActuatorCommand(
                sequence_id=2,
                issued_at_s=clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        return [event.model_dump(mode="json") for event in runtime.event_log.events]

    assert run(seed=17) == run(seed=17)
    assert run(seed=17) != run(seed=18)


def test_event_log_writes_structured_jsonl_and_records_the_write(
    tmp_path: Path,
) -> None:
    """Persisting the log keeps the runtime events in JSONL and audits the write."""
    application_path = tmp_path / "application.jsonl"
    events_path = tmp_path / "runtime-events.jsonl"
    configure_logging(application_path)
    runtime, _, clock = make_runtime()
    runtime.persist_run_seed(0)
    enable_mobility(runtime)
    runtime.execute_drive(drive_command(sequence_id=1, issued_at_s=clock.now_s))
    runtime.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )

    runtime.event_log.write_jsonl(events_path)

    lines = events_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(runtime.event_log.events)
    assert '"seed": 0' in lines[0]
    assert '"event_name": "runtime.actuator_command_result"' in lines[-1]
    application_logs = [
        json.loads(line)
        for line in application_path.read_text(encoding="utf-8").splitlines()
    ]
    assert application_logs[-1] == {
        "event": "telemetry.event_log_written",
        "event_count": len(lines),
        "events_path": str(events_path),
        "level": "info",
    }
