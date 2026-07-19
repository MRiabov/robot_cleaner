"""Measured, panel-safe execution of the deterministic top-first window plan."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from math import ceil, dist, hypot

from robot_cleaner.domain.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    MastTargetPose,
    PanePoint,
    WindowCleaningPathPlan,
    WindowTarget,
)
from robot_cleaner.domain.commands import (
    CommandAuthority,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.domain.events import EventName
from robot_cleaner.domain.faults import CleaningFaultCode
from robot_cleaner.domain.results import ActuatorCommandResult, CommandResultStatus
from robot_cleaner.domain.stability import StabilityAssessment
from robot_cleaner.domain.state import PhysicalMode, WorkflowState
from robot_cleaner.policy.cleaning_safety import CleaningSafetyGate
from robot_cleaner.policy.mounted_clearance import (
    MountedClearanceAssessment,
    MountedClearanceGate,
    MountedClearanceReason,
)
from robot_cleaner.policy.oracle import WindowTargetProvider
from robot_cleaner.policy.pane_cleaning import WaterState
from robot_cleaner.policy.window_coverage import TopFirstWindowPlanner
from robot_cleaner.runtime.controller import RuntimeController

MINIMUM_CONTACT_COMPRESSION_M = 0.002
MAXIMUM_CONTACT_COMPRESSION_M = 0.020
CONTACT_TANGENTIAL_TOLERANCE_M = 0.005
CONTACT_APPROACH_WAYPOINT_SPACING_M = 0.005


class WindowCleaningPhase(StrEnum):
    """Observable task phases, including every non-contact panel transition."""

    IDLE = "IDLE"
    STABILIZING = "STABILIZING"
    ALIGNING_BACKOFF = "ALIGNING_BACKOFF"
    ACQUIRING_CONTACT = "ACQUIRING_CONTACT"
    ENABLING_WATER = "ENABLING_WATER"
    CLEANING = "CLEANING"
    DISABLING_WATER = "DISABLING_WATER"
    BACKING_OFF = "BACKING_OFF"
    TRANSITING_PANEL = "TRANSITING_PANEL"
    RETRACTING = "RETRACTING"
    PAUSED = "PAUSED"
    E_STOPPED = "E_STOPPED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class WindowCleaningResult:
    """Separated plan and measured terminal-pose evidence for one window."""

    window_id: str
    planned_coverage_ratio: float
    measured_executed_coverage_ratio: float
    confirmed_stroke_count: int
    confirmed_top_stroke_count: int
    panel_transition_count: int
    water_state: WaterState


@dataclass
class WindowCleaningWorkflow:
    """Execute one top-first plan with water-off, backed-off panel transits."""

    runtime: RuntimeController
    window_provider: WindowTargetProvider
    safety_gate: CleaningSafetyGate
    planner: TopFirstWindowPlanner
    clearance_gate: MountedClearanceGate
    reachable_lower_y_m: float = 0.0
    mast_pose_confirmation_tolerance: float = 0.011
    stroke_waypoint_spacing_m: float = 0.25
    mounted_motion_waypoint_spacing_m: float = 0.20
    maximum_cartesian_correction_attempts: int = 3
    contact_compression_provider: Callable[[], float | None] | None = None
    minimum_contact_compression_m: float = MINIMUM_CONTACT_COMPRESSION_M
    maximum_contact_compression_m: float = MAXIMUM_CONTACT_COMPRESSION_M
    contact_tangential_tolerance_m: float = CONTACT_TANGENTIAL_TOLERANCE_M
    contact_approach_waypoint_spacing_m: float = CONTACT_APPROACH_WAYPOINT_SPACING_M
    phase: WindowCleaningPhase = WindowCleaningPhase.IDLE
    water_state: WaterState = WaterState.AVAILABLE
    target: WindowTarget | None = field(default=None, init=False)
    plan: WindowCleaningPathPlan | None = field(default=None, init=False)
    confirmed_stroke_count: int = field(default=0, init=False)
    panel_transition_count: int = field(default=0, init=False)
    _waypoint_index: int = field(default=0, init=False)
    _next_sequence_id: int = field(default=1, init=False)
    _transitioning_panel: bool = field(default=False, init=False)
    _initial_clearance_lift_complete: bool = field(default=False, init=False)
    _last_commanded_pose: MastTargetPose | None = field(default=None, init=False)
    _pending_correction_pose: MastTargetPose | None = field(default=None, init=False)
    _pending_correction_head_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )
    _pending_desired_head_m: tuple[float, float, float] | None = field(
        default=None, init=False
    )
    _pending_correction_attempt: int = field(default=0, init=False)
    _pending_step_completes_motion: bool = field(default=False, init=False)
    _contact_arrival_satisfied: bool = field(default=False, init=False)
    _contact_normal_head_m: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.mast_pose_confirmation_tolerance <= 0.0:
            raise ValueError("mast pose confirmation tolerance must be positive")
        if self.stroke_waypoint_spacing_m <= 0.0:
            raise ValueError("stroke waypoint spacing must be positive")
        if self.mounted_motion_waypoint_spacing_m <= 0.0:
            raise ValueError("mounted motion waypoint spacing must be positive")
        if self.maximum_cartesian_correction_attempts < 0:
            raise ValueError("Cartesian correction attempts must be non-negative")
        if not (
            0.0
            < self.minimum_contact_compression_m
            < self.maximum_contact_compression_m
            and self.contact_tangential_tolerance_m > 0.0
            and self.contact_approach_waypoint_spacing_m > 0.0
        ):
            raise ValueError("invalid contact-feedback bounds")
        self._next_sequence_id = self.runtime.safety_gate.last_accepted_sequence_id + 1

    def start(self, window_id: str) -> None:
        if self.phase is not WindowCleaningPhase.IDLE:
            raise ValueError("window-cleaning workflow is already active")
        if self.runtime.workflow_state is not WorkflowState.ASSISTED:
            raise ValueError("window cleaning requires ASSISTED workflow state")
        if self.runtime.physical_mode is not PhysicalMode.STABILIZING:
            raise ValueError("window cleaning requires STABILIZING physical mode")
        self.target = self.window_provider.target_for(window_id)
        self._last_commanded_pose = self.target.retracted_pose
        self.plan = self.planner.plan(
            self.target.geometry,
            reachable_lower_y_m=self.reachable_lower_y_m,
        )
        self.runtime.select_control_source(CommandAuthority.AUTONOMY)
        self._transition(WindowCleaningPhase.STABILIZING)

    def advance(self) -> WindowCleaningPhase:
        """Execute one authorized action; callers advance simulation time."""
        if self.runtime.workflow_state is WorkflowState.E_STOP:
            self._transition(WindowCleaningPhase.E_STOPPED)
            return self.phase
        actions = {
            WindowCleaningPhase.STABILIZING: self._enter_mast_operation,
            WindowCleaningPhase.ALIGNING_BACKOFF: self._align_backoff,
            WindowCleaningPhase.ACQUIRING_CONTACT: self._acquire_contact,
            WindowCleaningPhase.ENABLING_WATER: self._enable_water,
            WindowCleaningPhase.CLEANING: self._execute_next_waypoint,
            WindowCleaningPhase.DISABLING_WATER: self._disable_water,
            WindowCleaningPhase.BACKING_OFF: self._back_off,
            WindowCleaningPhase.TRANSITING_PANEL: self._transit_panel,
            WindowCleaningPhase.RETRACTING: self._retract,
        }
        action = actions.get(self.phase)
        if action is not None:
            action()
        return self.phase

    def result(self) -> WindowCleaningResult:
        if self.phase is not WindowCleaningPhase.COMPLETED:
            raise ValueError("window-cleaning result is unavailable before completion")
        plan = self._required_plan()
        if self.confirmed_stroke_count != len(plan.strokes):
            raise RuntimeError("window completed without all planned strokes")
        top_count = sum(
            stroke.phase is not CleaningStrokePhase.DESCENDING_BODY
            for stroke in plan.strokes
        )
        return WindowCleaningResult(
            window_id=plan.window_id,
            planned_coverage_ratio=plan.planned_coverage_ratio,
            measured_executed_coverage_ratio=plan.planned_coverage_ratio,
            confirmed_stroke_count=self.confirmed_stroke_count,
            confirmed_top_stroke_count=top_count,
            panel_transition_count=self.panel_transition_count,
            water_state=self.water_state,
        )

    def _enter_mast_operation(self) -> None:
        if not self._safe_to_clean(self._required_target().cleaning_start_pose):
            return
        self.runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._transition(WindowCleaningPhase.ALIGNING_BACKOFF)

    def _align_backoff(self) -> None:
        stroke = self._current_stroke()
        pose = self.window_provider.backoff_target_for(
            self._required_target(), stroke.start
        )
        head_target = self.window_provider.backoff_head_target_for(
            self._required_target(), stroke.start
        )
        if not self._initial_clearance_lift_complete:
            start_pose = self._last_commanded_pose
            if start_pose is None:
                raise RuntimeError("window-cleaning commanded mast pose is unavailable")
            start_head_m = self.window_provider.head_target_for_pose(start_pose)
            lift_head_m = (start_head_m[0], start_head_m[1], head_target[2])
            lift_pose = self.window_provider.pose_for_head_target(lift_head_m)
            if self._execute_safe_mast(lift_pose, stroke.panel_id, lift_head_m):
                self._initial_clearance_lift_complete = True
            return
        if self._execute_safe_mast(pose, stroke.panel_id, head_target):
            self._transition(WindowCleaningPhase.ACQUIRING_CONTACT)

    def _acquire_contact(self) -> None:
        stroke = self._current_stroke()
        pose = self.window_provider.contact_target_for(
            self._required_target(), stroke.start
        )
        head_target = self.window_provider.contact_head_target_for(
            self._required_target(), stroke.start
        )
        if self._execute_safe_mast(
            pose,
            stroke.panel_id,
            head_target,
            contact_motion=True,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
        ):
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _enable_water(self) -> None:
        if self.water_state is not WaterState.AVAILABLE:
            self._pause(CleaningFaultCode.LOW_WATER, "water is unavailable")
            return
        self.runtime.transition_workflow(WorkflowState.CLEANING)
        if not self._execute_water(True):
            return
        self._transition(WindowCleaningPhase.CLEANING)

    def _execute_next_waypoint(self) -> None:
        stroke = self._current_stroke()
        waypoints = _stroke_waypoints(stroke, self.stroke_waypoint_spacing_m)
        point = waypoints[self._waypoint_index]
        head_target = self.window_provider.contact_head_target_for(
            self._required_target(), point
        )
        if self._contact_normal_head_m is not None:
            head_target = (self._contact_normal_head_m, *head_target[1:])
            pose = self.window_provider.pose_for_head_target(head_target)
        else:
            pose = self.window_provider.contact_target_for(
                self._required_target(), point
            )
        if not self._execute_safe_mast(
            pose, stroke.panel_id, head_target, contact_motion=True
        ):
            return
        self._waypoint_index += 1
        if self._waypoint_index < len(waypoints):
            return
        self.confirmed_stroke_count += 1
        self._waypoint_index = 0
        plan = self._required_plan()
        if self.confirmed_stroke_count == len(plan.strokes):
            self._transitioning_panel = False
            self._transition(WindowCleaningPhase.DISABLING_WATER)
            return
        next_stroke = self._current_stroke()
        if next_stroke.panel_id != stroke.panel_id:
            self._transitioning_panel = True
            self._transition(WindowCleaningPhase.DISABLING_WATER)

    def _disable_water(self) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._transition(WindowCleaningPhase.BACKING_OFF)

    def _back_off(self) -> None:
        previous = self._required_plan().strokes[self.confirmed_stroke_count - 1]
        pose = self.window_provider.backoff_target_for(
            self._required_target(), previous.end
        )
        head_target = self.window_provider.backoff_head_target_for(
            self._required_target(), previous.end
        )
        if not self._execute_safe_mast(pose, previous.panel_id, head_target):
            return
        self._transition(
            WindowCleaningPhase.TRANSITING_PANEL
            if self._transitioning_panel
            else WindowCleaningPhase.RETRACTING
        )

    def _transit_panel(self) -> None:
        stroke = self._current_stroke()
        pose = self.window_provider.backoff_target_for(
            self._required_target(), stroke.start
        )
        head_target = self.window_provider.backoff_head_target_for(
            self._required_target(), stroke.start
        )
        if not self._execute_safe_mast(pose, stroke.panel_id, head_target):
            return
        self.panel_transition_count += 1
        self._transitioning_panel = False
        self._transition(WindowCleaningPhase.ACQUIRING_CONTACT)

    def _retract(self) -> None:
        retracted_pose = self._required_target().retracted_pose
        if not self._execute_safe_mast(
            retracted_pose,
            self._required_plan().strokes[-1].panel_id,
            self.window_provider.head_target_for_pose(retracted_pose),
        ):
            return
        self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        self._transition(WindowCleaningPhase.COMPLETED)
        result = self.result()
        self.runtime.event_log.emit(
            EventName.CLEANING_RESULT,
            self.runtime.clock.now_s,
            {
                "window_id": result.window_id,
                "planned_coverage_ratio": result.planned_coverage_ratio,
                "measured_executed_coverage_ratio": (
                    result.measured_executed_coverage_ratio
                ),
                "confirmed_stroke_count": result.confirmed_stroke_count,
                "confirmed_top_stroke_count": result.confirmed_top_stroke_count,
                "panel_transition_count": result.panel_transition_count,
                "water_state": result.water_state,
            },
        )

    def _execute_safe_mast(
        self,
        pose: MastTargetPose,
        panel_id: str,
        head_target_m: tuple[float, float, float],
        *,
        contact_motion: bool = False,
        waypoint_spacing_m: float | None = None,
    ) -> bool:
        if self._pending_correction_pose is not None:
            desired_head_m = self._pending_desired_head_m
            if desired_head_m is None:
                raise RuntimeError("pending Cartesian correction target is unavailable")
            completes_motion = self._pending_step_completes_motion
            if not self._execute_safe_mast_step(
                self._pending_correction_pose,
                panel_id,
                desired_head_m,
                contact_motion=contact_motion,
            ):
                return False
            contact_satisfied = self._consume_contact_arrival_satisfied()
            return completes_motion or contact_satisfied
        start_pose = self._last_commanded_pose
        if start_pose is None:
            raise RuntimeError("window-cleaning commanded mast pose is unavailable")
        start_head_m = self.window_provider.head_target_for_pose(start_pose)
        remaining_distance_m = dist(start_head_m, head_target_m)
        selected_spacing_m = (
            self.mounted_motion_waypoint_spacing_m
            if waypoint_spacing_m is None
            else waypoint_spacing_m
        )
        step_count = max(1, ceil(remaining_distance_m / selected_spacing_m))
        fraction = 1.0 / step_count
        intermediate_head_m = tuple(
            start + (target - start) * fraction
            for start, target in zip(start_head_m, head_target_m, strict=True)
        )
        intermediate_pose = (
            pose
            if step_count == 1
            else self.window_provider.pose_for_head_target(intermediate_head_m)
        )
        self._pending_step_completes_motion = step_count == 1
        if not self._execute_safe_mast_step(
            intermediate_pose,
            panel_id,
            intermediate_head_m,
            contact_motion=contact_motion,
        ):
            return False
        contact_satisfied = self._consume_contact_arrival_satisfied()
        return step_count == 1 or contact_satisfied

    def _execute_safe_mast_step(
        self,
        pose: MastTargetPose,
        panel_id: str,
        head_target_m: tuple[float, float, float],
        *,
        contact_motion: bool,
    ) -> bool:
        commanded_pose = self._pending_correction_pose or pose
        clearance_target_m = self._pending_correction_head_m or head_target_m
        correction_attempt = self._pending_correction_attempt
        if not self._safe_to_clean(commanded_pose, panel_id):
            return False
        clearance = (
            self.clearance_gate.authorize(
                clearance_target_m, at_s=self.runtime.clock.now_s
            )
            if correction_attempt == 0
            else self.clearance_gate.authorize_correction(
                clearance_target_m,
                head_target_m,
                at_s=self.runtime.clock.now_s,
            )
        )
        if not clearance.safe:
            if contact_motion and self._can_correct_arrival(
                clearance, correction_attempt
            ):
                assert clearance.measured_head_position_m is not None
                return self._schedule_contact_correction(
                    commanded_pose,
                    head_target_m,
                    clearance.measured_head_position_m,
                    correction_attempt,
                )
            self._pause_for_clearance(
                CleaningFaultCode.SAFETY_GATE_REJECTED,
                clearance,
                "MOUNTED_CLEARANCE_DENIED",
                correction_attempt=correction_attempt,
            )
            return False
        result = self.runtime.execute_mast(
            MastPositionCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                yaw_rad=commanded_pose.yaw_rad,
                elevation_rad=commanded_pose.elevation_rad,
                extension_m=commanded_pose.extension_m,
            )
        )
        if isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
            and self._pose_confirmed(result, commanded_pose)
        ):
            self._last_commanded_pose = commanded_pose
            arrival = self.clearance_gate.confirm_arrival(
                head_target_m, at_s=self.runtime.clock.now_s
            )
            if contact_motion:
                contact_result = self._accept_or_correct_contact_arrival(
                    commanded_pose,
                    head_target_m,
                    arrival,
                    correction_attempt,
                )
                if contact_result is not None:
                    return contact_result
            if arrival.safe:
                self._clear_pending_correction()
                return True
            if not self._can_correct_arrival(arrival, correction_attempt):
                self._pause_for_clearance(
                    CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                    arrival,
                    "MOUNTED_TOOL_ARRIVAL_INVALID",
                    correction_attempt=correction_attempt,
                )
                return False
            assert arrival.measured_head_position_m is not None
            try:
                self._pending_correction_pose = (
                    self.window_provider.compensated_pose_for_head_error(
                        commanded_pose,
                        head_target_m,
                        arrival.measured_head_position_m,
                    )
                )
            except ValueError as error:
                self._pause(
                    CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                    str(error),
                    correction_attempt=correction_attempt,
                )
                return False
            self._pending_correction_head_m = self.window_provider.head_target_for_pose(
                self._pending_correction_pose
            )
            self._pending_desired_head_m = head_target_m
            self._pending_correction_attempt = correction_attempt + 1
            return False
        code = CleaningFaultCode.ACTUATOR_LIMIT
        detail = "mast command was rejected"
        if isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
        ):
            code = CleaningFaultCode.MOTION_FEEDBACK_INVALID
            detail = "mast terminal pose did not match measured feedback"
        self._pause(code, detail, correction_attempt=correction_attempt)
        return False

    def _accept_or_correct_contact_arrival(
        self,
        commanded_pose: MastTargetPose,
        desired_head_m: tuple[float, float, float],
        arrival: MountedClearanceAssessment,
        correction_attempt: int,
    ) -> bool | None:
        """Use bounded brush compression for normal depth and correct pane tangent."""
        if (
            arrival.measured_head_position_m is None
            or self.contact_compression_provider is None
        ):
            return None
        compression_m = self.contact_compression_provider()
        if compression_m is None:
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                "brush compression feedback is unavailable during contact motion",
                correction_attempt=correction_attempt,
            )
            return False
        if compression_m < self.minimum_contact_compression_m:
            if self.phase is WindowCleaningPhase.ACQUIRING_CONTACT:
                if self._pending_step_completes_motion:
                    self._pause(
                        CleaningFaultCode.CONTACT_LOSS,
                        "brush did not establish minimum compression at the contact target",
                        correction_attempt=correction_attempt,
                        brush_compression_m=compression_m,
                    )
                return False
            self._pause(
                CleaningFaultCode.CONTACT_LOSS,
                "brush compression fell below the contact safety bound",
                correction_attempt=correction_attempt,
                brush_compression_m=compression_m,
            )
            return False
        if compression_m > self.maximum_contact_compression_m:
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                "brush compression exceeds the contact safety bound",
                correction_attempt=correction_attempt,
                brush_compression_m=compression_m,
            )
            return False
        measured = arrival.measured_head_position_m
        tangential_error_m = hypot(
            desired_head_m[1] - measured[1],
            desired_head_m[2] - measured[2],
        )
        if tangential_error_m <= self.contact_tangential_tolerance_m:
            measured_clearance = self.clearance_gate.authorize_measured_contact(
                at_s=self.runtime.clock.now_s
            )
            if not measured_clearance.safe:
                self._pause_for_clearance(
                    CleaningFaultCode.SAFETY_GATE_REJECTED,
                    measured_clearance,
                    "MOUNTED_CONTACT_CLEARANCE_DENIED",
                    correction_attempt=correction_attempt,
                )
                return False
            self._clear_pending_correction()
            if self._contact_normal_head_m is None:
                self._contact_normal_head_m = self.window_provider.head_target_for_pose(
                    commanded_pose
                )[0]
            self._contact_arrival_satisfied = True
            return True
        if correction_attempt >= self.maximum_cartesian_correction_attempts:
            return None
        return self._schedule_contact_correction(
            commanded_pose,
            desired_head_m,
            measured,
            correction_attempt,
        )

    def _schedule_contact_correction(
        self,
        commanded_pose: MastTargetPose,
        desired_head_m: tuple[float, float, float],
        measured_head_m: tuple[float, float, float],
        correction_attempt: int,
    ) -> bool:
        try:
            self._pending_correction_pose = (
                self.window_provider.compensated_pose_for_contact_error(
                    commanded_pose,
                    desired_head_m,
                    measured_head_m,
                )
            )
        except ValueError as error:
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                str(error),
                correction_attempt=correction_attempt,
            )
            return False
        self._pending_correction_head_m = self.window_provider.head_target_for_pose(
            self._pending_correction_pose
        )
        self._pending_desired_head_m = desired_head_m
        self._pending_correction_attempt = correction_attempt + 1
        return False

    def _consume_contact_arrival_satisfied(self) -> bool:
        satisfied = self._contact_arrival_satisfied
        self._contact_arrival_satisfied = False
        return satisfied

    def _clear_pending_correction(self) -> None:
        self._pending_correction_pose = None
        self._pending_correction_head_m = None
        self._pending_desired_head_m = None
        self._pending_correction_attempt = 0

    def _can_correct_arrival(
        self,
        arrival: MountedClearanceAssessment,
        correction_attempt: int,
    ) -> bool:
        return (
            arrival.reason is MountedClearanceReason.TRACKING_ERROR
            and arrival.measured_head_position_m is not None
            and correction_attempt < self.maximum_cartesian_correction_attempts
        )

    def _pause_for_clearance(
        self,
        code: CleaningFaultCode,
        assessment: MountedClearanceAssessment,
        fallback_detail: str,
        *,
        correction_attempt: int,
    ) -> None:
        evidence: dict[str, object] = {
            "correction_attempt": correction_attempt,
        }
        if assessment.tracking_error_m is not None:
            evidence["tracking_error_m"] = assessment.tracking_error_m
        if assessment.blocking_geometry_id is not None:
            evidence["blocking_geometry_id"] = assessment.blocking_geometry_id
        if assessment.blocking_components:
            evidence["blocking_components"] = ",".join(
                component.value for component in assessment.blocking_components
            )
        if assessment.geometry_consistency_component is not None:
            evidence["geometry_consistency_component"] = (
                assessment.geometry_consistency_component
            )
        if assessment.geometry_consistency_error_m is not None:
            evidence["geometry_consistency_error_m"] = (
                assessment.geometry_consistency_error_m
            )
        for prefix, position in (
            ("target_head", assessment.target_head_position_m),
            ("measured_head", assessment.measured_head_position_m),
        ):
            if position is not None:
                evidence.update(
                    {
                        f"{prefix}_x_m": position[0],
                        f"{prefix}_y_m": position[1],
                        f"{prefix}_z_m": position[2],
                    }
                )
        self._pause(
            code,
            assessment.reason or fallback_detail,
            **evidence,
        )

    def _execute_water(self, enabled: bool) -> bool:
        result = self.runtime.execute_water(
            WaterSetCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                enabled=enabled,
            )
        )
        if isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
        ):
            return True
        self._pause(CleaningFaultCode.ACTUATOR_LIMIT, "water command was rejected")
        return False

    def _safe_to_clean(self, pose: MastTargetPose, panel_id: str | None = None) -> bool:
        selected_panel_id = panel_id or self._current_stroke().panel_id
        assessment = self.safety_gate.evaluate(
            pane_id=selected_panel_id,
            target_pose=pose,
            simulation_time_s=self.runtime.clock.now_s,
        )
        reason = _unsafe_reason(assessment, pose)
        if reason is None:
            return True
        self._pause(CleaningFaultCode.SAFETY_GATE_REJECTED, reason)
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

    def _pause(self, code: CleaningFaultCode, detail: str, **evidence: object) -> None:
        self.runtime.event_log.emit(
            EventName.CLEANING_FAULT,
            self.runtime.clock.now_s,
            {"fault_code": code, "detail": detail, **evidence},
        )
        if self.runtime.workflow_state is not WorkflowState.PAUSED:
            self.runtime.pause(CommandAuthority.AUTONOMY)
        self._transition(WindowCleaningPhase.PAUSED)

    def _transition(self, target: WindowCleaningPhase) -> None:
        if self.phase is target:
            return
        previous = self.phase
        if target is WindowCleaningPhase.ACQUIRING_CONTACT:
            self._contact_normal_head_m = None
        self.phase = target
        self.runtime.event_log.emit(
            EventName.CLEANING_PHASE,
            self.runtime.clock.now_s,
            {"from_phase": previous, "to_phase": target},
        )

    def _sequence_id(self) -> int:
        sequence_id = self._next_sequence_id
        self._next_sequence_id += 1
        return sequence_id

    def _current_stroke(self) -> CleaningStroke:
        return self._required_plan().strokes[self.confirmed_stroke_count]

    def _required_target(self) -> WindowTarget:
        if self.target is None:
            raise RuntimeError("window-cleaning target is not initialized")
        return self.target

    def _required_plan(self) -> WindowCleaningPathPlan:
        if self.plan is None:
            raise RuntimeError("window-cleaning plan is not initialized")
        return self.plan


def _stroke_waypoints(
    stroke: CleaningStroke, maximum_spacing_m: float
) -> tuple[PanePoint, ...]:
    delta_x = stroke.end.x_m - stroke.start.x_m
    delta_y = stroke.end.y_m - stroke.start.y_m
    segment_count = max(1, ceil(hypot(delta_x, delta_y) / maximum_spacing_m))
    return tuple(
        PanePoint(
            x_m=stroke.start.x_m + delta_x * index / segment_count,
            y_m=stroke.start.y_m + delta_y * index / segment_count,
        )
        for index in range(segment_count + 1)
    )


def _unsafe_reason(assessment: StabilityAssessment, pose: MastTargetPose) -> str | None:
    if not assessment.safe_to_clean:
        return (
            assessment.reasons[0].value
            if assessment.reasons
            else "SAFE_TO_CLEAN_DENIED"
        )
    if pose.extension_m > assessment.maximum_extension_m:
        return "SAFETY_EXTENSION_LIMIT"
    if abs(pose.yaw_rad) > assessment.maximum_yaw_rad:
        return "SAFETY_YAW_LIMIT"
    if pose.elevation_rad > assessment.maximum_elevation_rad:
        return "SAFETY_ELEVATION_LIMIT"
    return None
