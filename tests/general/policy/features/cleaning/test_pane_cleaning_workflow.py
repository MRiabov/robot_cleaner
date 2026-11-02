"""Acceptance tests for M5's autonomous single-pane workflow and safe outcomes."""

from robot_cleaner.policy.features.cleaning.models import (
    MastTargetPose,
    PaneGeometry,
    PaneTarget,
)
from robot_cleaner.policy.features.cleaning.oracle_reference_policy import (
    OracleTruthPaneTargetSource,
)
from robot_cleaner.policy.features.cleaning.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningWorkflow,
)
from robot_cleaner.policy.features.cleaning.planning import VerticalPassPlanner
from robot_cleaner.policy.features.cleaning.safety import FakeCleaningSafetyGate
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CleaningFault,
    CleaningFaultCode,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.features.stability.models import StabilityReason
from robot_cleaner.runtime.models import EventName
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


def make_workflow(
    safety_gate: FakeCleaningSafetyGate | None = None,
) -> tuple[PaneCleaningWorkflow, RuntimeController, FakeSimulatorBackend]:
    """Build a current, stabilized runtime and its exact single-pane oracle."""
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(
        clock=clock, actuator_command_duration_s=0.01
    )
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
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
            tilt_observed_at_s=clock.now_s,
        )
    )
    runtime.transition_workflow(WorkflowState.ASSISTED)
    target = PaneTarget(
        geometry=PaneGeometry(
            pane_id="pane.front.upstairs.left",
            frame_id="pane.front.upstairs.left.frame",
            width_m=1.2,
            height_m=1.0,
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.5, extension_m=1.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
    workflow = PaneCleaningWorkflow(
        runtime=runtime,
        pane_target_source=OracleTruthPaneTargetSource(target),
        safety_gate=safety_gate or FakeCleaningSafetyGate(),
        planner=VerticalPassPlanner(brush_width_m=0.3, overlap_ratio=0.2),
    )
    workflow.start(target.geometry.pane_id)
    return workflow, runtime, simulator_backend


def advance_until(
    workflow: PaneCleaningWorkflow, target_phase: PaneCleaningPhase
) -> None:
    """Advance a bounded deterministic workflow to a requested observable phase."""
    for _ in range(20):
        if workflow.phase is target_phase:
            return
        workflow.advance()
    raise AssertionError(f"workflow did not reach {target_phase}")


def test_oracle_pane_completes_with_coverage_and_water_only_during_cleaning() -> None:
    """One pane runs autonomously through alignment, coverage, shutoff, and retraction."""
    workflow, runtime, simulator_backend = make_workflow()

    advance_until(workflow, PaneCleaningPhase.COMPLETED)

    result = workflow.result()
    assert result.pane_coverage_ratio == 1.0
    assert result.completed_passes == 5
    assert simulator_backend.water_enabled is False
    assert [
        actuator_command.enabled
        for actuator_command in simulator_backend.received_water_commands
    ] == [
        True,
        False,
    ]
    assert runtime.workflow_state is WorkflowState.READY_TO_CLEAN
    assert runtime.physical_mode is PhysicalMode.STABILIZING
    assert runtime.event_log.events[-1].event_name is EventName.CLEANING_RESULT


def test_denied_safe_to_clean_pauses_before_any_mast_or_water_command() -> None:
    """M5 fails closed on the authoritative safety decision without recreating M4."""
    workflow, runtime, simulator_backend = make_workflow(
        FakeCleaningSafetyGate(
            safe_to_clean=False,
            reasons=(StabilityReason.NEGATIVE_MARGIN,),
        )
    )

    workflow.advance()

    assert workflow.phase is PaneCleaningPhase.PAUSED
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert simulator_backend.received_mast_commands == []
    assert simulator_backend.received_water_commands == []
    assert simulator_backend.water_enabled is False
    fault_event = next(
        event
        for event in runtime.event_log.events
        if event.event_name is EventName.CLEANING_FAULT
    )
    assert fault_event.fields["fault_code"] == CleaningFaultCode.SAFETY_GATE_REJECTED
    assert fault_event.fields["detail"] == "NEGATIVE_MARGIN"


def test_pause_resume_reauthorizes_water_before_remaining_passes() -> None:
    """A paused pass resumes explicitly with water off until authorization repeats."""
    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)

    workflow.advance()
    workflow.pause()

    assert workflow.phase is PaneCleaningPhase.PAUSED
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert simulator_backend.water_enabled is False

    workflow.resume()

    # `resume` and `advance` mutate the narrowed members, so compare by value.
    assert workflow.phase == PaneCleaningPhase.ENABLING_WATER
    assert runtime.workflow_state == WorkflowState.READY_TO_CLEAN
    workflow.advance()
    assert workflow.phase == PaneCleaningPhase.CLEANING
    assert simulator_backend.water_enabled


def test_contact_and_low_water_faults_pause_with_water_disabled() -> None:
    """Recoverable cleaning faults request intervention instead of continuing silently."""
    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)

    workflow.inject_fault(
        CleaningFault(
            code=CleaningFaultCode.CONTACT_LOSS,
            occurred_at_s=runtime.clock.now_s,
        )
    )

    assert workflow.phase is PaneCleaningPhase.PAUSED
    assert runtime.workflow_state is WorkflowState.PAUSED
    assert simulator_backend.water_enabled is False

    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)
    workflow.inject_fault(
        CleaningFault(
            code=CleaningFaultCode.LOW_WATER,
            occurred_at_s=runtime.clock.now_s,
        )
    )

    assert workflow.phase is PaneCleaningPhase.PAUSED
    assert workflow.water_availability.value == "LOW"
    assert simulator_backend.water_enabled is False


def test_brush_contact_force_limit_actuator_limit_and_e_stop_outcomes() -> None:
    """Nonrecoverable faults lock out motion, while E-stop preempts the workflow."""
    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)
    workflow.inject_fault(
        CleaningFault(
            code=CleaningFaultCode.BRUSH_CONTACT_FORCE_LIMIT,
            occurred_at_s=runtime.clock.now_s,
        )
    )

    assert workflow.phase is PaneCleaningPhase.FAULTED
    assert runtime.workflow_state is WorkflowState.FAULT
    assert runtime.physical_mode is PhysicalMode.FAULT_LOCKOUT
    assert simulator_backend.water_enabled is False

    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)
    workflow.inject_fault(
        CleaningFault(
            code=CleaningFaultCode.ACTUATOR_LIMIT,
            occurred_at_s=runtime.clock.now_s,
        )
    )
    assert workflow.phase is PaneCleaningPhase.FAULTED
    assert runtime.physical_mode is PhysicalMode.FAULT_LOCKOUT

    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)
    workflow.inject_fault(
        CleaningFault(code=CleaningFaultCode.E_STOP, occurred_at_s=runtime.clock.now_s)
    )
    assert workflow.phase is PaneCleaningPhase.E_STOPPED
    assert runtime.workflow_state is WorkflowState.E_STOP
    assert simulator_backend.water_enabled is False


def test_abort_from_paused_returns_to_manual_with_water_disabled() -> None:
    """Abort remains a valid recovery action after a preceding pause."""
    workflow, runtime, simulator_backend = make_workflow()
    advance_until(workflow, PaneCleaningPhase.CLEANING)
    workflow.pause()

    workflow.abort()

    assert workflow.phase is PaneCleaningPhase.ABORTED
    assert runtime.workflow_state is WorkflowState.MANUAL
    assert simulator_backend.water_enabled is False
