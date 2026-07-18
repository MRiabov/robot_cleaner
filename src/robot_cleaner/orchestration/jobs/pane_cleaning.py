"""Runtime-authorized deterministic workflow for cleaning one oracle pane."""

from dataclasses import dataclass, field
from enum import StrEnum
from math import ceil, hypot

from robot_cleaner.contracts.control.commands import (
    CommandAuthority,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.contracts.control.faults import (
    CleaningFault,
    CleaningFaultCode,
    CommandRejectionReason,
    RuntimeFault,
    RuntimeFaultCode,
)
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.control.stability import StabilityAssessment
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.contracts.jobs.cleaning import (
    CleaningPathPlan,
    MastTargetPose,
    PanePoint,
    PaneTarget,
    VerticalPass,
)
from robot_cleaner.policy.cleaning.planning import (
    VerticalPassPlanner,
    calculate_coverage,
)
from robot_cleaner.policy.cleaning.safety import CleaningSafetyGate
from robot_cleaner.policy.reference.oracle import PaneTargetProvider
from robot_cleaner.runtime.control.controller import RuntimeController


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


class WaterState(StrEnum):
    """Water availability distinct from a commanded water valve state."""

    AVAILABLE = "AVAILABLE"
    LOW = "LOW"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class PaneCleaningResult:
    """Separate planned and measured-stroke evidence for one pane attempt."""

    pane_id: str
    planned_coverage_ratio: float
    coverage_ratio: float
    completed_passes: int
    edge_or_rinse_completed: bool
    water_state: WaterState


@dataclass
class PaneCleaningWorkflow:
    """Coordinates one pane while delegating all actuator authority to runtime."""

    runtime: RuntimeController
    pane_provider: PaneTargetProvider
    safety_gate: CleaningSafetyGate
    planner: VerticalPassPlanner
    phase: PaneCleaningPhase = PaneCleaningPhase.IDLE
    water_state: WaterState = WaterState.AVAILABLE
    target: PaneTarget | None = field(default=None, init=False)
    plan: CleaningPathPlan | None = field(default=None, init=False)
    completed_passes: int = field(default=0, init=False)
    completed_edge_or_rinse_points: int = field(default=0, init=False)
    mast_pose_confirmation_tolerance: float = 0.011
    stroke_waypoint_spacing_m: float = 0.25
    _active_pass_waypoint_index: int = field(default=0, init=False)
    _confirmed_passes: list[VerticalPass] = field(default_factory=list, init=False)
    _next_sequence_id: int = field(default=1, init=False)
    _resume_phase: PaneCleaningPhase | None = field(default=None, init=False)
    _resume_runtime_state: WorkflowState | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.mast_pose_confirmation_tolerance <= 0.0:
            raise ValueError("mast pose confirmation tolerance must be positive")
        if self.stroke_waypoint_spacing_m <= 0.0:
            raise ValueError("stroke waypoint spacing must be positive")
        self._next_sequence_id = self.runtime.safety_gate.last_accepted_sequence_id + 1

    def start(self, pane_id: str) -> None:
        """Load an oracle target after the caller has entered assisted stabilization."""
        if self.phase is not PaneCleaningPhase.IDLE:
            raise ValueError("pane-cleaning workflow is already active")
        if self.runtime.workflow_state is not WorkflowState.ASSISTED:
            raise ValueError("pane cleaning requires ASSISTED runtime workflow state")
        if self.runtime.physical_mode is not PhysicalMode.STABILIZING:
            raise ValueError("pane cleaning requires STABILIZING physical mode")
        self.target = self.pane_provider.target_for(pane_id)
        self.plan = self.planner.plan(self.target.geometry)
        if not self.plan.path_within_pane:
            raise ValueError("planner produced a path outside the target pane")
        self.runtime.select_control_source(CommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.STABILIZING)

    def advance(self) -> PaneCleaningPhase:
        """Execute exactly one deterministic workflow action using simulation time."""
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
        self._resume_runtime_state = self.runtime.workflow_state
        self.runtime.pause(CommandAuthority.AUTONOMY)
        self._transition(PaneCleaningPhase.PAUSED)

    def resume(self) -> None:
        """Resume with water off, then reauthorize it before the next cleaning pass."""
        if self.phase is not PaneCleaningPhase.PAUSED or self._resume_phase is None:
            raise ValueError("resume requires a paused pane-cleaning workflow")
        if self._resume_runtime_state is WorkflowState.ASSISTED:
            self.runtime.resume(WorkflowState.MANUAL, CommandAuthority.AUTONOMY)
            self.runtime.transition_workflow(WorkflowState.ASSISTED)
        else:
            self.runtime.resume(WorkflowState.READY_TO_CLEAN, CommandAuthority.AUTONOMY)
        resumed_phase = self._resume_phase
        self._resume_phase = None
        self._resume_runtime_state = None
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
        self.runtime.abort(CommandAuthority.AUTONOMY)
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
                self.water_state = WaterState.LOW
            self._emit_fault(fault)
            self._pause_for_intervention()
            return
        runtime_code = (
            RuntimeFaultCode.FORCE_SPIKE
            if fault.code is CleaningFaultCode.FORCE_SPIKE
            else RuntimeFaultCode.ACTUATOR_LIMIT
        )
        self.runtime.raise_fault(
            RuntimeFault(code=runtime_code, occurred_at_s=fault.occurred_at_s)
        )
        self._emit_fault(fault)
        self._transition(PaneCleaningPhase.FAULTED)

    def result(self) -> PaneCleaningResult:
        """Return completion evidence only after every pass and retraction succeeds."""
        if self.phase is not PaneCleaningPhase.COMPLETED:
            raise ValueError("pane-cleaning result is unavailable before completion")
        plan = self._required_plan()
        target = self._required_target()
        measured_coverage_ratio, measured_path_within_pane = calculate_coverage(
            pane=target.geometry,
            passes=tuple(self._confirmed_passes),
            brush_width_m=self.planner.brush_width_m,
        )
        if not measured_path_within_pane:
            raise RuntimeError("confirmed cleaning path left the target pane")
        return PaneCleaningResult(
            pane_id=plan.pane_id,
            planned_coverage_ratio=plan.coverage_ratio,
            coverage_ratio=measured_coverage_ratio,
            completed_passes=self.completed_passes,
            edge_or_rinse_completed=(
                bool(plan.edge_or_rinse_path)
                and self.completed_edge_or_rinse_points == len(plan.edge_or_rinse_path)
            ),
            water_state=self.water_state,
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
        if self.water_state is not WaterState.AVAILABLE:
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
        result = self.runtime.execute_water(
            WaterSetCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                enabled=True,
            )
        )
        if not self._command_succeeded(result):
            self._pause_for_intervention()
            return
        self._transition(PaneCleaningPhase.CLEANING)

    def _execute_next_pass(self) -> None:
        plan = self._required_plan()
        if self.completed_passes < len(plan.passes):
            cleaning_pass = plan.passes[self.completed_passes]
            target = self._required_target()
            waypoints = self._stroke_waypoints(cleaning_pass)
            point = waypoints[self._active_pass_waypoint_index]
            target_pose = self.pane_provider.mast_target_for(target, point)
            if not self._safe_to_clean(target_pose):
                return
            if not self._execute_mast(target_pose):
                return
            self._active_pass_waypoint_index += 1
            if self._active_pass_waypoint_index == len(waypoints):
                self._confirmed_passes.append(cleaning_pass)
                self.completed_passes += 1
                self._active_pass_waypoint_index = 0
            return
        if self.completed_edge_or_rinse_points < len(plan.edge_or_rinse_path):
            target = self._required_target()
            point = plan.edge_or_rinse_path[self.completed_edge_or_rinse_points]
            target_pose = self.pane_provider.mast_target_for(target, point)
            if not self._safe_to_clean(target_pose):
                return
            if not self._execute_mast(target_pose):
                return
            self.completed_edge_or_rinse_points += 1
            return
        if self.completed_passes == len(plan.passes):
            measured_coverage_ratio, path_within_pane = calculate_coverage(
                pane=self._required_target().geometry,
                passes=tuple(self._confirmed_passes),
                brush_width_m=self.planner.brush_width_m,
            )
            if (
                not path_within_pane
                or measured_coverage_ratio < self.planner.minimum_coverage_ratio
            ):
                self.inject_fault(
                    CleaningFault(
                        code=CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                        occurred_at_s=self.runtime.clock.now_s,
                        detail=(
                            "confirmed mast strokes do not meet minimum pane coverage"
                        ),
                    )
                )
                return
            self._transition(PaneCleaningPhase.DISABLING_WATER)

    def _disable_water(self) -> None:
        result = self.runtime.execute_water(
            WaterSetCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                enabled=False,
            )
        )
        if not self._command_succeeded(result):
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
                "planned_coverage_ratio": result.planned_coverage_ratio,
                "coverage_ratio": result.coverage_ratio,
                "completed_passes": result.completed_passes,
                "edge_or_rinse_completed": result.edge_or_rinse_completed,
                "water_state": result.water_state,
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
        result = self.runtime.execute_mast(
            MastPositionCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                yaw_rad=target_pose.yaw_rad,
                elevation_rad=target_pose.elevation_rad,
                extension_m=target_pose.extension_m,
            )
        )
        if self._command_succeeded(result) and self._pose_confirmed(
            result, target_pose
        ):
            return True
        detail = "mast command was rejected by the runtime or environment"
        fault_code = CleaningFaultCode.ACTUATOR_LIMIT
        if isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
        ):
            fault_code = CleaningFaultCode.MOTION_FEEDBACK_INVALID
            detail = "mast command completed without matching measured terminal pose"
        self.inject_fault(
            CleaningFault(
                code=fault_code,
                occurred_at_s=self.runtime.clock.now_s,
                detail=detail,
            )
        )
        return False

    def _pose_confirmed(
        self, result: ActuatorCommandResult, requested: MastTargetPose
    ) -> bool:
        measured = result.measured_mast_pose
        if measured is None:
            return False
        tolerance = self.mast_pose_confirmation_tolerance
        return all(
            abs(actual - expected) <= tolerance
            for actual, expected in (
                (measured.yaw_rad, requested.yaw_rad),
                (measured.elevation_rad, requested.elevation_rad),
                (measured.extension_m, requested.extension_m),
            )
        )

    def _stroke_waypoints(self, cleaning_pass: VerticalPass) -> tuple[PanePoint, ...]:
        delta_x = cleaning_pass.end.x_m - cleaning_pass.start.x_m
        delta_y = cleaning_pass.end.y_m - cleaning_pass.start.y_m
        segment_count = max(
            1,
            ceil(hypot(delta_x, delta_y) / self.stroke_waypoint_spacing_m),
        )
        return tuple(
            PanePoint(
                x_m=cleaning_pass.start.x_m + delta_x * index / segment_count,
                y_m=cleaning_pass.start.y_m + delta_y * index / segment_count,
            )
            for index in range(segment_count + 1)
        )

    @staticmethod
    def _command_succeeded(
        result: ActuatorCommandResult | CommandRejectionReason,
    ) -> bool:
        return isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
        )

    def _pause_for_intervention(self) -> None:
        if self.phase is PaneCleaningPhase.PAUSED:
            return
        self._resume_phase = self.phase
        self._resume_runtime_state = self.runtime.workflow_state
        self.runtime.pause(CommandAuthority.AUTONOMY)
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
