"""Runtime-authorized repeatable workflow for cleaning one pane from oracle truth."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from robot_cleaner.policy.features.cleaning.models import (
    CleaningPathPlan,
    MastTargetPose,
    PaneTarget,
)
from robot_cleaner.policy.features.cleaning.oracle_reference_policy import (
    PaneTargetSource,
)
from robot_cleaner.policy.features.cleaning.planning import VerticalPassPlanner
from robot_cleaner.policy.features.cleaning.safety import CleaningSafetyGate
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    MastPositionActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CleaningFault,
    CleaningFaultCode,
    CommandRejectionReason,
    RuntimeFault,
    RuntimeFaultCode,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.features.stability.models import StabilityAssessment
from robot_cleaner.runtime.models import EventName


class PaneCleaningPhase(StrEnum):
    """Task-level phase; intentionally separate from runtime workflow state."""

    IDLE = "IDLE"
    STABILIZING = "STABILIZING"
    ALIGNING = "ALIGNING"
    ENABLING_WATER = "ENABLING_WATER"
    CLEANING = "CLEANING"
    DISABLING_WATER = "DISABLING_WATER"
    RETRACTING = "RETRACTING"
    PAUSED = "PAUSED"
    ABORTED = "ABORTED"
    FAULTED = "FAULTED"
    E_STOPPED = "E_STOPPED"
    COMPLETED = "COMPLETED"


class WaterAvailability(StrEnum):
    """Water availability distinct from a commanded water valve channel state."""

    AVAILABLE = "AVAILABLE"
    LOW = "LOW"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class PaneCleaningResult:
    """Repeatable pane-completion result for one pane-cleaning attempt."""

    pane_id: str
    pane_coverage_ratio: float
    completed_passes: int
    edge_or_rinse_completed: bool
    water_availability: WaterAvailability


@dataclass
class PaneCleaningWorkflow:
    """Coordinates one pane while delegating all actuator authority to runtime."""

    runtime: RuntimeController
    pane_target_source: PaneTargetSource
    safety_gate: CleaningSafetyGate
    planner: VerticalPassPlanner
    # Supplies a current safety input before each actuator command. A scenario
    # without a measurement source keeps whatever the runtime already holds.
    safety_input_source: Callable[[], SafetyInputs] | None = None
    phase: PaneCleaningPhase = PaneCleaningPhase.IDLE
    water_availability: WaterAvailability = WaterAvailability.AVAILABLE
    target: PaneTarget | None = field(default=None, init=False)
    plan: CleaningPathPlan | None = field(default=None, init=False)
    completed_passes: int = field(default=0, init=False)
    completed_edge_or_rinse_points: int = field(default=0, init=False)
    _next_sequence_id: int = field(default=1, init=False)
    _resume_phase: PaneCleaningPhase | None = field(default=None, init=False)
    _resume_workflow_state: WorkflowState | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._next_sequence_id = self.runtime.safety_gate.last_accepted_sequence_id + 1

    def start(self, pane_id: str) -> None:
        """Load an oracle-truth target after the caller has entered assisted stabilization."""
        if self.phase is not PaneCleaningPhase.IDLE:
            raise ValueError("pane-cleaning workflow is already active")
        if self.runtime.workflow_state is not WorkflowState.ASSISTED:
            raise ValueError("pane cleaning requires ASSISTED runtime workflow state")
        if self.runtime.physical_mode is not PhysicalMode.STABILIZING:
            raise ValueError("pane cleaning requires STABILIZING physical mode")
        self.target = self.pane_target_source.target_for(pane_id)
        self.plan = self.planner.plan(self.target.geometry)
        if not self.plan.path_within_pane:
            raise ValueError("planner produced a path outside the target pane")
        self.runtime.select_control_source(ActuatorCommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.STABILIZING)

    def advance(self) -> PaneCleaningPhase:
        """Execute exactly one repeatable workflow action using simulation time."""
        if self.runtime.workflow_state is WorkflowState.E_STOP:
            self._transition(PaneCleaningPhase.E_STOPPED)
            return self.phase
        if self.phase is PaneCleaningPhase.STABILIZING:
            self._enter_mast_operation()
        elif self.phase is PaneCleaningPhase.ALIGNING:
            self._align_start_pose()
        elif self.phase is PaneCleaningPhase.ENABLING_WATER:
            self._enable_water()
        elif self.phase is PaneCleaningPhase.CLEANING:
            self._execute_next_pass()
        elif self.phase is PaneCleaningPhase.DISABLING_WATER:
            self._disable_water()
        elif self.phase is PaneCleaningPhase.RETRACTING:
            self._retract()
        return self.phase

    def pause(self) -> None:
        """Pause autonomously and require a later explicit runtime resume."""
        if self.phase not in {
            PaneCleaningPhase.STABILIZING,
            PaneCleaningPhase.ALIGNING,
            PaneCleaningPhase.ENABLING_WATER,
            PaneCleaningPhase.CLEANING,
            PaneCleaningPhase.DISABLING_WATER,
            PaneCleaningPhase.RETRACTING,
        }:
            raise ValueError("pause is not valid in the current pane-cleaning phase")
        self._resume_phase = self.phase
        self._resume_workflow_state = self.runtime.workflow_state
        self.runtime.pause(ActuatorCommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.PAUSED)

    def resume(self) -> None:
        """Resume with water off, then reauthorize it before the next cleaning pass."""
        if self.phase is not PaneCleaningPhase.PAUSED or self._resume_phase is None:
            raise ValueError("resume requires a paused pane-cleaning workflow")
        if self._resume_workflow_state is WorkflowState.ASSISTED:
            self.runtime.resume(WorkflowState.MANUAL, ActuatorCommandAuthority.AUTONOMY)
            self.runtime.transition_workflow(WorkflowState.ASSISTED)
        else:
            self.runtime.resume(
                WorkflowState.READY_TO_CLEAN, ActuatorCommandAuthority.AUTONOMY
            )
        resumed_phase = self._resume_phase
        self._resume_phase = None
        self._resume_workflow_state = None
        if resumed_phase in {
            PaneCleaningPhase.ENABLING_WATER,
            PaneCleaningPhase.CLEANING,
        }:
            resumed_phase = PaneCleaningPhase.ENABLING_WATER
        self._transition(resumed_phase)

    def abort(self) -> None:
        """Stop water and return runtime control to manual recovery."""
        if self.phase in {
            PaneCleaningPhase.IDLE,
            PaneCleaningPhase.ABORTED,
            PaneCleaningPhase.COMPLETED,
            PaneCleaningPhase.E_STOPPED,
            PaneCleaningPhase.FAULTED,
        }:
            raise ValueError("abort is not valid in the current pane-cleaning phase")
        self.runtime.abort(ActuatorCommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.ABORTED)

    def inject_fault(self, fault: CleaningFault) -> None:
        """Apply an explicit scenario fault through its defined safe outcome."""
        if fault.code is CleaningFaultCode.E_STOP:
            self.runtime.activate_e_stop()
            self._emit_fault(fault)
            self._transition(PaneCleaningPhase.E_STOPPED)
            return
        if fault.code in {CleaningFaultCode.CONTACT_LOSS, CleaningFaultCode.LOW_WATER}:
            if fault.code is CleaningFaultCode.LOW_WATER:
                self.water_availability = WaterAvailability.LOW
            self._emit_fault(fault)
            self._pause_for_intervention()
            return
        runtime_code = (
            RuntimeFaultCode.BRUSH_CONTACT_FORCE_LIMIT
            if fault.code is CleaningFaultCode.BRUSH_CONTACT_FORCE_LIMIT
            else RuntimeFaultCode.ACTUATOR_LIMIT
        )
        self.runtime.raise_fault(
            RuntimeFault(code=runtime_code, occurred_at_s=fault.occurred_at_s)
        )
        self._emit_fault(fault)
        self._transition(PaneCleaningPhase.FAULTED)

    def result(self) -> PaneCleaningResult:
        """Return the pane-completion result only after every pass and retraction succeeds."""
        if self.phase is not PaneCleaningPhase.COMPLETED:
            raise ValueError(
                "pane-cleaning result is unavailable before pane completion"
            )
        plan = self._required_plan()
        return PaneCleaningResult(
            pane_id=plan.pane_id,
            pane_coverage_ratio=plan.pane_coverage_ratio,
            completed_passes=self.completed_passes,
            edge_or_rinse_completed=(
                bool(plan.edge_or_rinse_path)
                and self.completed_edge_or_rinse_points == len(plan.edge_or_rinse_path)
            ),
            water_availability=self.water_availability,
        )

    def _enter_mast_operation(self) -> None:
        target = self._required_target()
        if not self._safe_to_clean(target.cleaning_start_pose):
            return
        self.runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._transition(PaneCleaningPhase.ALIGNING)

    def _align_start_pose(self) -> None:
        target = self._required_target()
        if not self._safe_to_clean(target.cleaning_start_pose):
            return
        if not self._execute_mast(target.cleaning_start_pose):
            return
        self._transition(PaneCleaningPhase.ENABLING_WATER)

    def _enable_water(self) -> None:
        target = self._required_target()
        if self.water_availability is not WaterAvailability.AVAILABLE:
            self.inject_fault(
                CleaningFault(
                    code=CleaningFaultCode.LOW_WATER,
                    occurred_at_s=self.runtime.clock.now_s,
                    detail="water is not available for a cleaning pass",
                )
            )
            return
        if not self._safe_to_clean(target.cleaning_start_pose):
            return
        self.runtime.transition_workflow(WorkflowState.CLEANING)
        self._refresh_safety_inputs()
        result = self.runtime.execute_water(
            WaterSetActuatorCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                enabled=True,
            )
        )
        if not self._actuator_command_succeeded(result):
            self._pause_for_intervention()
            return
        self._transition(PaneCleaningPhase.CLEANING)

    def _execute_next_pass(self) -> None:
        plan = self._required_plan()
        if self.completed_passes < len(plan.passes):
            cleaning_pass = plan.passes[self.completed_passes]
            target = self._required_target()
            target_pose = self.pane_target_source.mast_target_for(
                target, cleaning_pass.end
            )
            if not self._safe_to_clean(target_pose):
                return
            if not self._execute_mast(target_pose):
                return
            self.completed_passes += 1
            return
        if self.completed_edge_or_rinse_points < len(plan.edge_or_rinse_path):
            target = self._required_target()
            point = plan.edge_or_rinse_path[self.completed_edge_or_rinse_points]
            target_pose = self.pane_target_source.mast_target_for(target, point)
            if not self._safe_to_clean(target_pose):
                return
            if not self._execute_mast(target_pose):
                return
            self.completed_edge_or_rinse_points += 1
            return
        if self.completed_passes == len(plan.passes):
            self._transition(PaneCleaningPhase.DISABLING_WATER)

    def _disable_water(self) -> None:
        self._refresh_safety_inputs()
        result = self.runtime.execute_water(
            WaterSetActuatorCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                enabled=False,
            )
        )
        if not self._actuator_command_succeeded(result):
            self._pause_for_intervention()
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._transition(PaneCleaningPhase.RETRACTING)

    def _retract(self) -> None:
        if not self._execute_mast(self._required_target().retracted_pose):
            return
        self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        self._transition(PaneCleaningPhase.COMPLETED)
        result = self.result()
        self.runtime.event_log.emit(
            EventName.CLEANING_RESULT,
            self.runtime.clock.now_s,
            {
                "pane_id": result.pane_id,
                "pane_coverage_ratio": result.pane_coverage_ratio,
                "completed_passes": result.completed_passes,
                "edge_or_rinse_completed": result.edge_or_rinse_completed,
                "water_availability": result.water_availability,
            },
        )

    def _safe_to_clean(self, target_pose: MastTargetPose) -> bool:
        target = self._required_target()
        assessment = self.safety_gate.evaluate(
            pane_id=target.geometry.pane_id,
            target_pose=target_pose,
            simulation_time_s=self.runtime.clock.now_s,
        )
        reason = self._unsafe_reason(assessment, target_pose)
        if reason is None:
            return True
        self._emit_fault(
            CleaningFault(
                code=CleaningFaultCode.SAFETY_GATE_REJECTED,
                occurred_at_s=self.runtime.clock.now_s,
                detail=reason,
            )
        )
        self._pause_for_intervention()
        return False

    def _unsafe_reason(
        self, assessment: StabilityAssessment, target_pose: MastTargetPose
    ) -> str | None:
        if not assessment.safe_to_clean:
            return (
                assessment.reasons[0].value
                if assessment.reasons
                else "SAFE_TO_CLEAN_DENIED"
            )
        if target_pose.extension_m > assessment.maximum_extension_m:
            return "SAFETY_EXTENSION_LIMIT"
        if abs(target_pose.yaw_rad) > assessment.maximum_yaw_rad:
            return "SAFETY_YAW_LIMIT"
        if target_pose.elevation_rad > assessment.maximum_elevation_rad:
            return "SAFETY_ELEVATION_LIMIT"
        return None

    def _execute_mast(self, target_pose: MastTargetPose) -> bool:
        self._refresh_safety_inputs()
        result = self.runtime.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                yaw_rad=target_pose.yaw_rad,
                elevation_rad=target_pose.elevation_rad,
                extension_m=target_pose.extension_m,
            )
        )
        if self._actuator_command_succeeded(result):
            return True
        self.inject_fault(
            CleaningFault(
                code=CleaningFaultCode.ACTUATOR_LIMIT,
                occurred_at_s=self.runtime.clock.now_s,
                detail="mast actuator command was rejected by the runtime or simulator backend",
            )
        )
        return False

    def _refresh_safety_inputs(self) -> None:
        if self.safety_input_source is not None:
            self.runtime.update_safety_inputs(self.safety_input_source())

    @staticmethod
    def _actuator_command_succeeded(
        result: ActuatorCommandResult | CommandRejectionReason,
    ) -> bool:
        return isinstance(result, ActuatorCommandResult) and (
            result.status is ActuatorCommandResultStatus.SUCCEEDED
        )

    def _pause_for_intervention(self) -> None:
        if self.phase is PaneCleaningPhase.PAUSED:
            return
        self._resume_phase = self.phase
        self._resume_workflow_state = self.runtime.workflow_state
        self.runtime.pause(ActuatorCommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.PAUSED)

    def _transition(self, target: PaneCleaningPhase) -> None:
        if self.phase is target:
            return
        previous = self.phase
        self.phase = target
        self.runtime.event_log.emit(
            EventName.CLEANING_PHASE,
            self.runtime.clock.now_s,
            {"from_phase": previous, "to_phase": target},
        )

    def _emit_fault(self, fault: CleaningFault) -> None:
        self.runtime.event_log.emit(
            EventName.CLEANING_FAULT,
            self.runtime.clock.now_s,
            {"fault_code": fault.code, "detail": fault.detail},
        )

    def _required_target(self) -> PaneTarget:
        if self.target is None:
            raise RuntimeError("pane-cleaning target has not been initialized")
        return self.target

    def _required_plan(self) -> CleaningPathPlan:
        if self.plan is None:
            raise RuntimeError("pane-cleaning plan has not been initialized")
        return self.plan

    def _sequence_id(self) -> int:
        sequence_id = self._next_sequence_id
        self._next_sequence_id += 1
        return sequence_id
