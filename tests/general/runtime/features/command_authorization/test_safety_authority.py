"""Milestone 2 deterministic safety and operator-authority acceptance tests."""

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    invariant,
    rule,
    run_state_machine_as_test,  # pyright: ignore[reportUnknownVariableType]
)

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
    RuntimeFault,
    RuntimeFaultCode,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def runtime() -> tuple[RuntimeController, FakeSimulatorBackend, FakeSimulationClock]:
    """Build a controller with its deterministic fake adapter."""
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(clock=clock)
    controller = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    controller.boot_complete()
    controller.enable_manual()
    controller.enter_mobility()
    return controller, simulator_backend, clock


def mast_ready(controller: RuntimeController, clock: FakeSimulationClock) -> None:
    """Supply the required independent stationary-support evidence."""
    controller.transition_physical_mode(PhysicalMode.STABILIZING)
    controller.update_safety_inputs(
        SafetyInputs(
            observed_at_s=clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=55.0,
            right_support_load_n=55.0,
            tilt_roll_rad=0.0,
            tilt_pitch_rad=0.0,
            tilt_observed_at_s=clock.now_s,
        )
    )
    controller.transition_physical_mode(PhysicalMode.MAST_OPERATION)


def test_a_stale_missing_or_unsafe_tilt_refuses_mast_operation() -> None:
    """ROB-007: a level default or an old measurement is not a measured stance."""
    controller, simulator_backend, clock = runtime()
    mast_ready(controller, clock)
    safety = SafetyInputs(
        observed_at_s=clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=55.0,
        right_support_load_n=55.0,
        tilt_roll_rad=0.0,
        tilt_pitch_rad=0.0,
        tilt_observed_at_s=clock.now_s,
    )
    mast = MastPositionActuatorCommand(
        sequence_id=controller.safety_gate.last_accepted_sequence_id + 1,
        issued_at_s=clock.now_s,
        yaw_rad=0.0,
        elevation_rad=0.5,
        extension_m=1.0,
    )
    cases: tuple[tuple[dict[str, Any], CommandRejectionReason], ...] = (
        ({"tilt_observed_at_s": clock.now_s - 0.2}, CommandRejectionReason.STALE_TILT),
        ({"tilt_observed_at_s": None}, CommandRejectionReason.MISSING_TILT),
        ({"tilt_roll_rad": 0.2}, CommandRejectionReason.UNSAFE_TILT),
    )
    for update, reason in cases:
        controller.update_safety_inputs(safety.model_copy(update=update))
        assert controller.execute_mast(mast) is reason
    assert simulator_backend.received_mast_commands == []


def test_cross_mode_drive_mast_and_water_commands_never_reach_adapter() -> None:
    """No adapter command can bypass the v1 drive/mast mutual-exclusion gate."""
    controller, simulator_backend, clock = runtime()
    mast = MastPositionActuatorCommand(
        sequence_id=1,
        issued_at_s=clock.now_s,
        yaw_rad=0.0,
        elevation_rad=0.5,
        extension_m=1.0,
    )
    water = WaterSetActuatorCommand(
        sequence_id=2, issued_at_s=clock.now_s, enabled=True
    )

    assert controller.execute_mast(mast) is CommandRejectionReason.INVALID_PHYSICAL_MODE
    assert (
        controller.execute_water(water) is CommandRejectionReason.INVALID_PHYSICAL_MODE
    )
    assert simulator_backend.received_mast_commands == []
    assert simulator_backend.received_water_commands == []

    mast_ready(controller, clock)
    drive = DriveVelocityActuatorCommand(
        sequence_id=3,
        issued_at_s=clock.now_s,
        linear_velocity_mps=0.2,
        angular_velocity_radps=0.0,
    )
    assert (
        controller.execute_drive(drive) is CommandRejectionReason.INVALID_PHYSICAL_MODE
    )
    assert simulator_backend.received_commands == []


def test_mast_velocity_uses_the_same_loaded_support_authority_gate() -> None:
    controller, simulator_backend, clock = runtime()
    actuator_command = MastVelocityActuatorCommand(
        sequence_id=1,
        issued_at_s=clock.now_s,
        yaw_velocity_radps=-0.3,
        elevation_velocity_radps=0.0,
        extension_velocity_mps=0.0,
    )

    assert (
        controller.execute_mast_velocity(actuator_command)
        is CommandRejectionReason.INVALID_PHYSICAL_MODE
    )
    assert simulator_backend.received_mast_velocity_commands == []

    mast_ready(controller, clock)
    result = controller.execute_mast_velocity(actuator_command)

    assert isinstance(result, ActuatorCommandResult)
    assert result.actuator_command_type == "mast_velocity"
    assert simulator_backend.received_mast_velocity_commands == [actuator_command]
    assert controller.motion_active

    hold = actuator_command.model_copy(
        update={
            "sequence_id": 2,
            "issued_at_s": clock.now_s,
            "yaw_velocity_radps": 0.0,
        }
    )
    assert controller.safety_inputs is not None
    controller.update_safety_inputs(
        controller.safety_inputs.model_copy(update={"observed_at_s": clock.now_s})
    )
    controller.execute_mast_velocity(hold)
    assert not controller.motion_active
    assert controller.last_motion_keepalive_s is None


def test_e_stop_preempts_every_actuator_path_and_explicit_reset_is_required() -> None:
    """E-stop stops the adapter and rejects drive, mast, and water uniformly."""
    controller, simulator_backend, clock = runtime()
    controller.activate_e_stop()

    assert controller.workflow_state is WorkflowState.E_STOP
    assert (
        controller.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=1,
                issued_at_s=clock.now_s,
                linear_velocity_mps=0.2,
                angular_velocity_radps=0.0,
            )
        )
        is CommandRejectionReason.E_STOP_ACTIVE
    )
    assert (
        controller.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=2,
                issued_at_s=clock.now_s,
                yaw_rad=0.0,
                elevation_rad=0.5,
                extension_m=1.0,
            )
        )
        is CommandRejectionReason.E_STOP_ACTIVE
    )
    assert (
        controller.execute_water(
            WaterSetActuatorCommand(
                sequence_id=3, issued_at_s=clock.now_s, enabled=True
            )
        )
        is CommandRejectionReason.E_STOP_ACTIVE
    )
    assert simulator_backend.motion_halt_count >= 1
    controller.reset_e_stop()
    assert controller.workflow_state == WorkflowState.DISABLED


@pytest.mark.parametrize(
    "starting_state",
    [run_state for run_state in WorkflowState if run_state is not WorkflowState.E_STOP],
)
def test_e_stop_preempts_each_workflow_state(starting_state: WorkflowState) -> None:
    """Every non-E-stop workflow state has the same immediate E-stop outcome."""
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(clock=clock)
    controller = RuntimeController(simulator_backend=simulator_backend, clock=clock)
    if starting_state is not WorkflowState.BOOTING:
        controller.boot_complete()
    if starting_state not in {WorkflowState.BOOTING, WorkflowState.DISABLED}:
        controller.enable_manual()
    if starting_state in {
        WorkflowState.ASSISTED,
        WorkflowState.READY_TO_CLEAN,
        WorkflowState.CLEANING,
    }:
        controller.transition_workflow(WorkflowState.ASSISTED)
    if starting_state in {WorkflowState.READY_TO_CLEAN, WorkflowState.CLEANING}:
        controller.transition_workflow(WorkflowState.READY_TO_CLEAN)
    if starting_state is WorkflowState.CLEANING:
        controller.transition_workflow(WorkflowState.CLEANING)
    if starting_state is WorkflowState.PAUSED:
        controller.pause()
    if starting_state is WorkflowState.FAULT:
        controller.raise_fault(
            RuntimeFault(
                code=RuntimeFaultCode.SIMULATED_FAULT,
                occurred_at_s=clock.now_s,
            )
        )

    assert controller.workflow_state is starting_state
    controller.activate_e_stop()
    assert controller.workflow_state is WorkflowState.E_STOP
    assert simulator_backend.motion_halt_count >= 1


def test_pause_resume_abort_and_watchdog_stop_motion() -> None:
    """Interruptions stop motion; resume is explicit; keepalive loss pauses safely."""
    controller, simulator_backend, clock = runtime()
    controller.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    controller.pause()
    assert controller.workflow_state is WorkflowState.PAUSED
    assert simulator_backend.motion_halt_count >= 1
    controller.resume(WorkflowState.MANUAL)
    controller.abort()
    assert controller.workflow_state == WorkflowState.MANUAL

    controller.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    clock.advance(0.6)
    assert controller.check_freshness_bound()
    assert controller.workflow_state is WorkflowState.PAUSED


def test_resume_and_fault_reset_require_explicit_authorized_transitions() -> None:
    """The runtime cannot silently resume or clear a fault lockout."""
    controller, _, clock = runtime()
    with pytest.raises(ValueError, match="resume requires the PAUSED workflow state"):
        controller.resume(WorkflowState.MANUAL)
    controller.raise_fault(
        RuntimeFault(code=RuntimeFaultCode.SIMULATED_FAULT, occurred_at_s=clock.now_s)
    )
    controller.reset_fault()
    assert controller.workflow_state is WorkflowState.DISABLED
    assert controller.physical_mode is PhysicalMode.TRANSPORT


def test_authority_and_stale_safety_inputs_fail_closed() -> None:
    """Remote control needs local enablement; stale telemetry blocks drive."""
    controller, simulator_backend, clock = runtime()
    remote_drive = DriveVelocityActuatorCommand(
        sequence_id=1,
        issued_at_s=clock.now_s,
        linear_velocity_mps=0.2,
        angular_velocity_radps=0.0,
        authority=ActuatorCommandAuthority.REMOTE,
    )
    assert (
        controller.execute_drive(remote_drive)
        is CommandRejectionReason.UNAUTHORIZED_ACTOR
    )
    controller.enable_remote_control()
    controller.select_control_source(ActuatorCommandAuthority.REMOTE)
    remote_result = controller.execute_drive(remote_drive)
    assert isinstance(remote_result, DriveActuatorCommandResult)
    assert remote_result.actuator_command_sequence_id == 1
    clock.advance(0.6)
    stale = DriveVelocityActuatorCommand(
        sequence_id=2,
        issued_at_s=clock.now_s,
        linear_velocity_mps=0.2,
        angular_velocity_radps=0.0,
        authority=ActuatorCommandAuthority.REMOTE,
    )
    assert controller.execute_drive(stale) is CommandRejectionReason.STALE_SAFETY_INPUTS
    assert len(simulator_backend.received_commands) == 1
    assert simulator_backend.drive_active is False
    assert controller.workflow_state is WorkflowState.PAUSED


def test_missing_future_and_stale_safety_inputs_fail_closed() -> None:
    """Mobility and mast modes require an explicit current simulator observation."""
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(clock=clock)
    controller = RuntimeController(simulator_backend=simulator_backend, clock=clock)
    controller.boot_complete()
    controller.enable_manual()
    with pytest.raises(ValueError, match="current safety inputs are required"):
        controller.enter_mobility()

    controller.update_safety_inputs(SafetyInputs(observed_at_s=1.0))
    with pytest.raises(ValueError, match="future-dated"):
        controller.enter_mobility()

    controller.update_safety_inputs(SafetyInputs(observed_at_s=clock.now_s))
    controller.enter_mobility()
    clock.advance(0.6)
    controller.transition_physical_mode(PhysicalMode.STABILIZING)
    with pytest.raises(ValueError, match="stale"):
        controller.transition_physical_mode(PhysicalMode.MAST_OPERATION)


def test_local_override_and_remote_lockout_define_control_source_precedence() -> None:
    """Local commands preempt selected remote control without an auth subsystem."""
    controller, simulator_backend, clock = runtime()
    controller.enable_remote_control()
    controller.select_control_source(ActuatorCommandAuthority.REMOTE)
    remote = DriveVelocityActuatorCommand(
        sequence_id=1,
        issued_at_s=clock.now_s,
        linear_velocity_mps=0.2,
        angular_velocity_radps=0.0,
        authority=ActuatorCommandAuthority.REMOTE,
    )
    assert isinstance(controller.execute_drive(remote), DriveActuatorCommandResult)

    local = DriveVelocityActuatorCommand(
        sequence_id=2,
        issued_at_s=clock.now_s,
        linear_velocity_mps=0.0,
        angular_velocity_radps=0.0,
    )
    assert isinstance(controller.execute_drive(local), DriveActuatorCommandResult)
    assert controller.active_authority is ActuatorCommandAuthority.LOCAL
    assert simulator_backend.drive_active is False

    controller.select_control_source(ActuatorCommandAuthority.REMOTE)
    controller.disable_remote_control()
    blocked_remote = remote.model_copy(
        update={"sequence_id": 3, "issued_at_s": clock.now_s}
    )
    assert (
        controller.execute_drive(blocked_remote)
        is CommandRejectionReason.UNAUTHORIZED_ACTOR
    )


def test_control_source_handoff_stops_existing_motion() -> None:
    """Changing the selected source cannot inherit another source's velocity."""
    controller, simulator_backend, clock = runtime()
    controller.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    assert simulator_backend.drive_active
    controller.enable_remote_control()
    controller.select_control_source(ActuatorCommandAuthority.REMOTE)
    assert not simulator_backend.drive_active
    assert controller.motion_active is False


def test_stale_safety_inputs_disable_persistent_water_and_pause() -> None:
    """Freshness loss applies the same halt-and-pause outcome to water flow."""
    controller, simulator_backend, clock = runtime()
    mast_ready(controller, clock)
    controller.transition_workflow(WorkflowState.ASSISTED)
    controller.transition_workflow(WorkflowState.READY_TO_CLEAN)
    controller.transition_workflow(WorkflowState.CLEANING)
    water_result = controller.execute_water(
        WaterSetActuatorCommand(sequence_id=1, issued_at_s=clock.now_s, enabled=True)
    )
    assert not isinstance(water_result, CommandRejectionReason)
    assert simulator_backend.water_enabled
    clock.advance(0.6)
    assert controller.check_safety_freshness()
    assert not simulator_backend.water_enabled
    assert controller.workflow_state is WorkflowState.PAUSED


def test_explicit_stop_disarms_watchdog() -> None:
    """A stopped chassis does not later produce a false watchdog pause."""
    controller, _, clock = runtime()
    controller.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    controller.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    clock.advance(1.0)
    assert controller.check_freshness_bound() is False
    assert controller.workflow_state is WorkflowState.MANUAL


@given(
    st.lists(
        st.sampled_from(["drive", "mast", "water", "pause", "estop"]),
        min_size=1,
        max_size=30,
    )
)
def test_generated_command_sequences_preserve_safety_invariants(
    actions: list[str],
) -> None:
    """Generated sequences never execute forbidden drive/mast/water combinations."""
    controller, simulator_backend, clock = runtime()
    sequence = 1
    for action in actions:
        if action == "drive":
            controller.execute_drive(
                DriveVelocityActuatorCommand(
                    sequence_id=sequence,
                    issued_at_s=clock.now_s,
                    linear_velocity_mps=0.1,
                    angular_velocity_radps=0.0,
                )
            )
        elif action == "mast":
            controller.execute_mast(
                MastPositionActuatorCommand(
                    sequence_id=sequence,
                    issued_at_s=clock.now_s,
                    yaw_rad=0.0,
                    elevation_rad=0.5,
                    extension_m=1.0,
                )
            )
        elif action == "water":
            controller.execute_water(
                WaterSetActuatorCommand(
                    sequence_id=sequence, issued_at_s=clock.now_s, enabled=True
                )
            )
        elif action == "pause" and controller.workflow_state is WorkflowState.MANUAL:
            controller.pause()
        elif action == "estop":
            controller.activate_e_stop()
        sequence += 1
        if controller.workflow_state is WorkflowState.E_STOP:
            assert simulator_backend.water_enabled is False
            assert (
                controller.physical_mode is not PhysicalMode.MAST_OPERATION
                or not simulator_backend.received_commands
            )


class RuntimeSafetyStateMachine(RuleBasedStateMachine):
    """Stateful generated coverage for non-bypassable actuator invariants."""

    def __init__(self) -> None:
        super().__init__()
        self.controller, self.simulator_backend, self.clock = runtime()
        self.sequence_id = 1

    @rule()
    def request_drive(self) -> None:
        self.controller.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=self.sequence_id,
                issued_at_s=self.clock.now_s,
                linear_velocity_mps=0.1,
                angular_velocity_radps=0.0,
            )
        )
        self.sequence_id += 1

    @rule()
    def request_mast(self) -> None:
        self.controller.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=self.sequence_id,
                issued_at_s=self.clock.now_s,
                yaw_rad=0.0,
                elevation_rad=0.5,
                extension_m=1.0,
            )
        )
        self.sequence_id += 1

    @rule()
    def request_water(self) -> None:
        self.controller.execute_water(
            WaterSetActuatorCommand(
                sequence_id=self.sequence_id,
                issued_at_s=self.clock.now_s,
                enabled=True,
            )
        )
        self.sequence_id += 1

    @rule()
    def enter_mast_mode(self) -> None:
        if (
            self.controller.physical_mode is PhysicalMode.MOBILITY
            and self.controller.workflow_state is WorkflowState.MANUAL
        ):
            mast_ready(self.controller, self.clock)

    @rule()
    def request_e_stop(self) -> None:
        self.controller.activate_e_stop()

    @invariant()
    def safety_invariants_hold(self) -> None:
        if self.controller.physical_mode is PhysicalMode.MAST_OPERATION:
            assert self.simulator_backend.drive_active is False
        if self.controller.workflow_state is WorkflowState.E_STOP:
            assert self.simulator_backend.drive_active is False
            assert self.simulator_backend.water_enabled is False


def test_stateful_runtime_safety_invariants() -> None:
    """Exercise stateful generated action sequences against safety invariants."""
    run_state_machine_as_test(RuntimeSafetyStateMachine)
