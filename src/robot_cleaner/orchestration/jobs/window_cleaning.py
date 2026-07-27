"""Measured execution of the deterministic whole-window top-first plan."""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import ceil, dist, hypot

import robot_cleaner.orchestration.jobs.window_cleaning_support as cleaning_support
from robot_cleaner.contracts.control.commands import (
    CommandAuthority,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.contracts.control.faults import CleaningFaultCode
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeSurface,
    MastTargetPose,
    PanePoint,
    WindowCleaningPathPlan,
    WindowTarget,
)
from robot_cleaner.orchestration.jobs.pane_cleaning import WaterState
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    CONTACT_APPROACH_WAYPOINT_SPACING_M,
    CONTACT_MOTION_WAYPOINT_SPACING_M,
    CONTACT_REGULATION_MAXIMUM_M,
    CONTACT_REGULATION_MINIMUM_M,
    CONTACT_RELEASE_STEP_M,
    CONTACT_TANGENTIAL_TOLERANCE_M,
    CORRECTION_STEP_MARGIN_M,
    MAXIMUM_CONTACT_COMPRESSION_M,
    MAXIMUM_CONTACT_RECOVERY_ATTEMPTS,
    MAXIMUM_CONTACT_RELEASE_HOLD_CALLS,
    MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS,
    MAXIMUM_CONTACT_RELEASE_STEPS,
    MAXIMUM_MOUNTED_HEAD_STEP_M,
    MINIMUM_CONTACT_COMPRESSION_M,
    TARGET_CONTACT_COMPRESSION_M,
    HeadPosition,
    WindowCleaningPhase,
    WindowCleaningResult,
)
from robot_cleaner.orchestration.jobs.window_cleaning_recovery import (
    WindowContactRecoveryMixin,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedClearanceAssessment,
    MountedClearanceGate,
    MountedClearanceReason,
)
from robot_cleaner.policy.cleaning.safety import CleaningSafetyGate
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.policy.reference.oracle import WindowTargetProvider
from robot_cleaner.runtime.control.controller import RuntimeController


@dataclass
class WindowCleaningWorkflow(WindowContactRecoveryMixin):
    runtime: RuntimeController
    window_provider: WindowTargetProvider
    safety_gate: CleaningSafetyGate
    planner: TopFirstWindowPlanner
    clearance_gate: MountedClearanceGate
    reachable_lower_y_m: float = 0.0
    mast_pose_confirmation_tolerance: float = 0.011
    stroke_waypoint_spacing_m: float = 0.25
    mounted_motion_waypoint_spacing_m: float = 0.20
    contact_motion_waypoint_spacing_m: float = CONTACT_MOTION_WAYPOINT_SPACING_M
    # Clamping each correction to a reachable step (see `_reachable_correction_pose`)
    # makes every attempt smaller, so convergence needs more of them: measured on
    # the upper-storey approach the lag fell 272 -> 46 mm over three attempts and
    # was still 1.26 mm outside the 45 mm bound when the budget expired. This
    # bounds how long a correction may take, not how far it may go -- the
    # tracking bound, the step limit and the clamp are all untouched. Same shape
    # as the release budget going 32 -> 64 for the same reason.
    maximum_cartesian_correction_attempts: int = 8
    maximum_contact_recovery_attempts: int = MAXIMUM_CONTACT_RECOVERY_ATTEMPTS
    maximum_contact_release_steps: int = MAXIMUM_CONTACT_RELEASE_STEPS
    contact_release_step_m: float = CONTACT_RELEASE_STEP_M
    maximum_contact_release_normal_steps: int = MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS
    maximum_contact_release_hold_calls: int = MAXIMUM_CONTACT_RELEASE_HOLD_CALLS
    contact_compression_provider: Callable[[], float | None] | None = None
    minimum_contact_compression_m: float = MINIMUM_CONTACT_COMPRESSION_M
    target_contact_compression_m: float = TARGET_CONTACT_COMPRESSION_M
    maximum_contact_compression_m: float = MAXIMUM_CONTACT_COMPRESSION_M
    contact_regulation_minimum_m: float = CONTACT_REGULATION_MINIMUM_M
    contact_regulation_maximum_m: float = CONTACT_REGULATION_MAXIMUM_M
    contact_tangential_tolerance_m: float = CONTACT_TANGENTIAL_TOLERANCE_M
    contact_approach_waypoint_spacing_m: float = CONTACT_APPROACH_WAYPOINT_SPACING_M
    phase: WindowCleaningPhase = WindowCleaningPhase.IDLE
    water_state: WaterState = WaterState.AVAILABLE
    target: WindowTarget | None = field(default=None, init=False)
    plan: WindowCleaningPathPlan | None = field(default=None, init=False)
    confirmed_stroke_count: int = field(default=0, init=False)
    # Strokes that were commanded and completed but never measured in contact.
    # Kept separate so the confirmed count stays evidence of swept glass while the
    # run still advances and reports the shortfall.
    _unswept_stroke_count: int = field(default=0, init=False)
    panel_transition_count: int = field(default=0, init=False)
    _waypoint_index: int = field(default=0, init=False)
    _next_sequence_id: int = field(default=1, init=False)
    _transitioning_panel: bool = field(default=False, init=False)
    _initial_clearance_lift_complete: bool = field(default=False, init=False)
    _last_commanded_pose: MastTargetPose | None = field(default=None, init=False)
    _last_desired_head_m: HeadPosition | None = field(default=None, init=False)
    _pending_correction_pose: MastTargetPose | None = field(default=None, init=False)
    _pending_correction_head_m: HeadPosition | None = field(default=None, init=False)
    _pending_desired_head_m: HeadPosition | None = field(default=None, init=False)
    _pending_correction_attempt: int = field(default=0, init=False)
    _pending_step_completes_motion: bool = field(default=False, init=False)
    _contact_arrival_satisfied: bool = field(default=False, init=False)
    _contact_normal_head_m: float | None = field(default=None, init=False)
    _contact_tangent_command_offset_m: tuple[float, float] = field(
        default=(0.0, 0.0), init=False
    )
    _contact_recovery_attempts: int = field(default=0, init=False)
    # Side of the pending soft-band excursion (True low, False high, None none),
    # used to confirm it on consecutive samples before recovering.
    _contact_regulation_excursion: bool | None = field(default=None, init=False)
    _contact_recovery_direction: int = field(default=0, init=False)
    _contact_release_steps: int = field(default=0, init=False)
    # Last measured head position seen by an arrival check. The reset path emits
    # no contact samples, so without this there is no evidence whether the head
    # moves at all while backing off.
    _last_measured_head_m: HeadPosition | None = field(default=None, init=False)
    # Guarded normal-release steps already spent on the current over-compression
    # recovery. Bounded separately from `_contact_release_steps`, which counts
    # motion attempts rather than command retreats.
    _contact_release_normal_steps: int = field(default=0, init=False)
    # Whether a guarded release retreat is still being executed. One retreat can
    # take several `_execute_safe_mast` calls, and each must re-issue the same
    # target instead of stepping the command again.
    _contact_release_in_flight: bool = field(default=False, init=False)
    # Calls the current retreat has spent waiting to be reported complete.
    _contact_release_hold_calls: int = field(default=0, init=False)
    # Waypoints at which the brush was *measured* in accepted cleaning contact,
    # with the head's residual distance from that waypoint's target. Coverage
    # computed from commanded stroke geometry alone is a deterministic function of
    # the plan: it reports the same number whether the brush reached the glass or
    # stopped a hand's breadth short, which is how a 163 mm unswept band passed as
    # a complete run. Pairing the waypoint with its residual keeps the pane-local
    # frame the planner already uses -- inverting the mast kinematics to recover
    # pane coordinates from a world head position is the error that produced a
    # spurious 93 mm offset in my own analysis.
    _contact_waypoint_residuals: list[tuple[PanePoint, float]] = field(
        default_factory=list, init=False
    )
    # How many contact observations had accumulated when the previous stroke was
    # confirmed, so each stroke reports only its own swept waypoints.
    _stroke_contact_mark: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if self.mast_pose_confirmation_tolerance <= 0.0:
            raise ValueError("mast pose confirmation tolerance must be positive")
        if self.stroke_waypoint_spacing_m <= 0.0:
            raise ValueError("stroke waypoint spacing must be positive")
        if self.mounted_motion_waypoint_spacing_m <= 0.0:
            raise ValueError("mounted motion waypoint spacing must be positive")
        if self.contact_motion_waypoint_spacing_m <= 0.0:
            raise ValueError("contact motion waypoint spacing must be positive")
        if self.maximum_cartesian_correction_attempts < 0:
            raise ValueError("Cartesian correction attempts must be non-negative")
        if self.maximum_contact_recovery_attempts < 0:
            raise ValueError("contact recovery attempts must be non-negative")
        if self.maximum_contact_release_steps <= 0:
            raise ValueError("contact release steps must be positive")
        if not (
            0.0
            < self.minimum_contact_compression_m
            < self.target_contact_compression_m
            < self.maximum_contact_compression_m
            and self.minimum_contact_compression_m
            < self.contact_regulation_minimum_m
            < self.target_contact_compression_m
            < self.contact_regulation_maximum_m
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
        self._last_desired_head_m = self.window_provider.head_target_for_pose(
            self.target.retracted_pose
        )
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
            WindowCleaningPhase.DISABLING_WATER_FOR_CONTACT_RECOVERY: (
                self._disable_water_for_contact_recovery
            ),
            WindowCleaningPhase.RECOVERING_CONTACT: self._recover_contact,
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
            stroke.phase
            in (CleaningStrokePhase.TOP_FRAME_PASS, CleaningStrokePhase.UPPER_BOX)
            for stroke in plan.strokes
        )
        # Measure the swept footprints of the strokes that were actually
        # confirmed. Reporting `plan.planned_coverage_ratio` here made the
        # "measured" field a restatement of intent: it was identical to the
        # planned ratio by construction and would have read the same had no glass
        # been touched, so it could never contradict the plan. An independent
        # review of a passing run caught exactly that.
        return WindowCleaningResult(
            window_id=plan.window_id,
            planned_coverage_ratio=plan.planned_coverage_ratio,
            measured_executed_coverage_ratio=self.planner.swept_coverage_ratio(
                self._required_target().geometry,
                tuple(
                    waypoint
                    for waypoint, residual_m in self._contact_waypoint_residuals
                    if residual_m <= self.contact_tangential_tolerance_m
                ),
                reachable_lower_y_m=self.reachable_lower_y_m,
            ),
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
            if self._execute_safe_mast(
                lift_pose, stroke.contact_region_id, lift_head_m
            ):
                self._initial_clearance_lift_complete = True
            return
        if self._execute_safe_mast(pose, stroke.contact_region_id, head_target):
            self._transition(WindowCleaningPhase.ACQUIRING_CONTACT)

    def _acquire_contact(self) -> None:
        self._acquire_contact_at(self._current_stroke().start)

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
        waypoints = cleaning_support.stroke_waypoints(
            stroke, self.stroke_waypoint_spacing_m
        )
        point = waypoints[self._waypoint_index]
        desired_head_m = self.window_provider.contact_head_target_for(
            self._required_target(), point, stroke.surface
        )
        if self._contact_normal_head_m is not None:
            desired_head_m = (self._contact_normal_head_m, *desired_head_m[1:])
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        pose = self.window_provider.pose_for_head_target(head_target)
        if not self._execute_safe_mast(
            pose,
            stroke.contact_region_id,
            head_target,
            contact_motion=True,
            desired_head_target_m=desired_head_m,
        ):
            return
        self._waypoint_index += 1
        self._contact_recovery_attempts = 0
        if self._waypoint_index < len(waypoints):
            return
        # Record the normal-axis error at the stroke's terminal waypoint, plus how
        # many of its waypoints were ever observed in accepted contact.
        #
        # Deliberately *not* the total distance to the terminal target. The last
        # measured head position is captured at whichever waypoint most recently
        # confirmed, which is generally not the terminal one, so a total distance
        # is dominated by that tangential lag and reads 300-600 mm on healthy
        # strokes -- an artefact of the sampling, not a shortfall. The normal-axis
        # component is comparable because the normal command is held constant
        # across a stroke once seated.
        measured_head_m = self._last_measured_head_m
        # Count only what this stroke contributed. Matching the accumulated list
        # against the current waypoints also matches identical points from earlier
        # strokes -- the bands revisit the same pane-x lines -- which reported 19
        # observed waypoints for a 5-waypoint stroke.
        swept_here = len(self._contact_waypoint_residuals) - self._stroke_contact_mark
        self._stroke_contact_mark = len(self._contact_waypoint_residuals)
        if measured_head_m is not None:
            self.runtime.event_log.emit(
                EventName.CLEANING_STROKE_CONFIRMED,
                self.runtime.clock.now_s,
                {
                    "stroke_index": stroke.stroke_index,
                    "band_index": stroke.band_index,
                    "waypoint_count": len(waypoints),
                    "observed_contact_waypoints": swept_here,
                    "terminal_normal_error_m": abs(
                        measured_head_m[0] - desired_head_m[0]
                    ),
                },
            )
        # A stroke counts as confirmed only if the brush was ever measured in
        # accepted contact along it. Incrementing unconditionally is how a
        # PASS at 37/37 coexisted with the bottom 340-375 mm of the narrow panel
        # having zero brush contact across all 632 frames of the video: the
        # planner emits credited strokes to y=0.346 on both panels, the executor
        # commanded them, and strokes that swept nothing were counted the same as
        # strokes that swept everything. `observed_contact_waypoints` was already
        # being recorded -- it simply gated nothing.
        # Only gate where contact evidence actually exists. Without a compression
        # provider no waypoint is ever recorded as observed, so requiring evidence
        # would mark every stroke unswept -- including in the fake-driven tests,
        # which is how this scoping was caught rather than shipped.
        contact_evidence_available = self.contact_compression_provider is not None
        stroke_swept = swept_here > 0 or not stroke.coverage_credit
        if stroke_swept or not contact_evidence_available:
            self.confirmed_stroke_count += 1
        else:
            self._unswept_stroke_count += 1
        self._waypoint_index = 0
        plan = self._required_plan()
        # Advance on strokes *attempted*, not strokes confirmed: an unswept stroke
        # must not re-run forever, it must be reported. `confirmed_stroke_count` is
        # now the evidence of what was actually swept and the scenario contract
        # compares it against the plan, so a run that skips glass fails its own
        # stroke-count gate instead of passing with a full tally.
        if self.confirmed_stroke_count + self._unswept_stroke_count == len(
            plan.strokes
        ):
            self._transitioning_panel = False
            self._transition(WindowCleaningPhase.DISABLING_WATER)
            return
        next_stroke = self._current_stroke()
        # Dry transition on a panel change only. Band changes were briefly routed
        # here too, on the theory that descending to the next band forced a loaded
        # mast retraction. Sweeping columns upward removed that retraction at its
        # source, so the extra transitions bought nothing and cost real base drift:
        # they raised the count from 5 to 8, and each one travels with the mast
        # extended, which is where the chassis actually walks. The run tripped the
        # 20 mm base-drift bound 0.33 s into the acquisition following one.
        if next_stroke.contact_region_id != stroke.contact_region_id:
            self._transitioning_panel = True
            self._transition(WindowCleaningPhase.DISABLING_WATER)

    def _disable_water(self) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._transition(WindowCleaningPhase.BACKING_OFF)

    def _back_off(self) -> None:
        previous = self._required_plan().strokes[self.confirmed_stroke_count - 1]
        # Retreat from a point low enough that the swept path out clears whatever
        # overhangs the window. Backing off retracts along the pane normal, moving
        # the head ~245 mm toward the facade, so under eaves the *sweep* between the
        # contact pose and the retreated pose passes through the fascia's x-band.
        # Measured on the upper storey: the retreat from y=0.980 subdivides into two
        # steps and the second lands at x 0.4268 inside a fascia spanning
        # x 0.355-0.475, with 157 mm of clearance beneath -- refused on
        # `compliant_tool_sweep`. Rows retreating with ~355 mm cleared in the same
        # run.
        #
        # Height alone is not the constraint: clearance is ~155 mm at every step of
        # that path, which is why moving the reach ceiling changed nothing. Dropping
        # the retreat point down the glass first buys real clearance -- 336 mm from
        # y=0.800 -- because the head descends while still outside the band.
        retreat_point = self._clear_retreat_point(previous.end)
        pose = self.window_provider.backoff_target_for(
            self._required_target(), retreat_point
        )
        head_target = self.window_provider.backoff_head_target_for(
            self._required_target(), retreat_point
        )
        if not self._execute_safe_mast(pose, previous.contact_region_id, head_target):
            return
        self._transition(
            WindowCleaningPhase.TRANSITING_PANEL
            if self._transitioning_panel
            else WindowCleaningPhase.RETRACTING
        )

    def _clear_retreat_point(self, stroke_end: PanePoint) -> PanePoint:
        """Lower the retreat point until the gate authorises backing off from it.

        Keeps the pane x, so the head descends along the glass it just cleaned
        before pulling away, and never goes below the reachable floor.
        """
        target = self._required_target()
        candidate_y_m = stroke_end.y_m
        while candidate_y_m > self.reachable_lower_y_m:
            point = PanePoint(x_m=stroke_end.x_m, y_m=candidate_y_m)
            head_m = self.window_provider.backoff_head_target_for(target, point)
            verdict = self.clearance_gate.authorize(
                head_m,
                at_s=self.runtime.clock.now_s,
                contact_region_id=self._required_plan()
                .strokes[self.confirmed_stroke_count - 1]
                .contact_region_id,
            )
            if verdict.safe or verdict.reason is not (
                MountedClearanceReason.OBSTACLE_CLEARANCE
            ):
                return point
            candidate_y_m -= self.stroke_waypoint_spacing_m
        return stroke_end

    def _transit_panel(self) -> None:
        stroke = self._current_stroke()
        pose = self.window_provider.backoff_target_for(
            self._required_target(), stroke.start
        )
        head_target = self.window_provider.backoff_head_target_for(
            self._required_target(), stroke.start
        )
        if not self._execute_safe_mast(pose, stroke.contact_region_id, head_target):
            return
        self.panel_transition_count += 1
        self._transitioning_panel = False
        self._transition(WindowCleaningPhase.ACQUIRING_CONTACT)

    def _retract(self) -> None:
        retracted_pose = self._required_target().retracted_pose
        if not self._execute_safe_mast(
            retracted_pose,
            self._required_plan().strokes[-1].contact_region_id,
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
        desired_head_target_m: tuple[float, float, float] | None = None,
    ) -> bool:
        final_desired_head_m = desired_head_target_m or head_target_m
        if self._pending_correction_pose is not None:
            desired_head_m = self._pending_desired_head_m
            if desired_head_m is None:
                raise RuntimeError("pending Cartesian correction target is unavailable")
            completes_motion = self._pending_step_completes_motion
            if not self._execute_safe_mast_step(
                self._pending_correction_pose,
                panel_id,
                self._pending_correction_head_m or desired_head_m,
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
        start_desired_head_m = self._last_desired_head_m or start_head_m
        selected_spacing_m = waypoint_spacing_m or (
            self.contact_motion_waypoint_spacing_m
            if contact_motion
            else self.mounted_motion_waypoint_spacing_m
        )
        # Size the subdivision against the larger of the commanded gap and the gap
        # the clearance gate will actually measure, which it takes from the measured
        # head. Sizing on the commanded gap alone under-counts steps whenever the
        # head is behind its commanded pose: on the first upper-storey glass
        # approach the head sat at x=-0.029, nearly stowed, and one nominal step
        # arrived as 289 mm against the 250 mm limit. Taking the measured gap gives
        # two steps and a 145 mm first move.
        #
        # Only the step COUNT uses the measured head. The interpolation origin stays
        # the commanded pose: anchoring that to `_last_measured_head_m` walked an
        # approach 1132 mm backwards, because the value is captured at whichever
        # waypoint most recently confirmed and is generally not on this path.
        measured_head_m = self._last_measured_head_m
        remaining_distance_m = dist(start_head_m, head_target_m)
        if measured_head_m is not None and not contact_motion:
            remaining_distance_m = max(
                remaining_distance_m, dist(measured_head_m, head_target_m)
            )
        step_count = max(
            1,
            ceil(max(0.0, remaining_distance_m - 1.0e-12) / selected_spacing_m),
        )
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
        intermediate_desired_head_m = tuple(
            start + (target - start) * fraction
            for start, target in zip(
                start_desired_head_m, final_desired_head_m, strict=True
            )
        )
        self._pending_step_completes_motion = step_count == 1
        if not self._execute_safe_mast_step(
            intermediate_pose,
            panel_id,
            intermediate_head_m,
            intermediate_desired_head_m,
            contact_motion=contact_motion,
        ):
            return False
        contact_satisfied = self._consume_contact_arrival_satisfied()
        return step_count == 1 or contact_satisfied

    def _execute_safe_mast_step(
        self,
        pose: MastTargetPose,
        panel_id: str,
        clearance_target_m: tuple[float, float, float],
        desired_head_m: tuple[float, float, float],
        *,
        contact_motion: bool,
    ) -> bool:
        commanded_pose = self._pending_correction_pose or pose
        correction_attempt = self._pending_correction_attempt
        if not self._safe_to_clean(commanded_pose, panel_id):
            return False
        clearance = (
            self.clearance_gate.authorize(
                clearance_target_m,
                at_s=self.runtime.clock.now_s,
                contact_region_id=panel_id,
            )
            if correction_attempt == 0
            else self.clearance_gate.authorize_correction(
                clearance_target_m,
                desired_head_m,
                at_s=self.runtime.clock.now_s,
                contact_region_id=panel_id,
            )
        )
        if not clearance.safe:
            if contact_motion and self._can_correct_arrival(
                clearance, correction_attempt
            ):
                assert clearance.measured_head_position_m is not None
                return self._schedule_contact_correction(
                    commanded_pose,
                    desired_head_m,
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
        # Emit what was actually commanded, before the gate sees it. Every
        # second-floor failure this session took multiple 10-minute renders to
        # localise because the trace carried only contact/phase/fault events: a
        # refused target could not be matched to the move that produced it, and
        # offline reconstructions of the planner disagreed with each other.
        self.runtime.event_log.emit(
            EventName.CLEANING_MAST_SAMPLE,
            self.runtime.clock.now_s,
            {
                "phase": self.phase,
                "contact_motion": contact_motion,
                "correction_attempt": correction_attempt,
                "commanded_head_x_m": clearance_target_m[0],
                "commanded_head_y_m": clearance_target_m[1],
                "commanded_head_z_m": clearance_target_m[2],
                "elevation_rad": commanded_pose.elevation_rad,
                "extension_m": commanded_pose.extension_m,
            },
        )
        result = self.runtime.execute_mast(
            MastPositionCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                yaw_rad=commanded_pose.yaw_rad,
                elevation_rad=commanded_pose.elevation_rad,
                extension_m=commanded_pose.extension_m,
                # Free-space moves must land settled, or the next step is planned
                # from a pose the head has not reached yet. Contact motion must
                # not: a loaded brush never goes quiet.
                require_settled_head=not contact_motion,
            )
        )
        if isinstance(result, ActuatorCommandResult) and (
            result.status is CommandResultStatus.SUCCEEDED
            and self._pose_confirmed(result, commanded_pose)
        ):
            self._last_commanded_pose = commanded_pose
            self._last_desired_head_m = desired_head_m
            arrival = self.clearance_gate.confirm_arrival(
                desired_head_m,
                at_s=self.runtime.clock.now_s,
                contact_region_id=panel_id,
            )
            if arrival.measured_head_position_m is not None:
                self._last_measured_head_m = arrival.measured_head_position_m
            if contact_motion:
                contact_result = self._accept_or_correct_contact_arrival(
                    commanded_pose,
                    desired_head_m,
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
                        desired_head_m,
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
            self._pending_correction_pose = self._reachable_correction_pose(
                self._pending_correction_pose,
                arrival.measured_head_position_m,
                desired_head_m,
            )
            self._pending_correction_head_m = self.window_provider.head_target_for_pose(
                self._pending_correction_pose
            )
            self._pending_desired_head_m = desired_head_m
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
        self._record_contact_sample(
            compression_m,
            commanded_normal_m=desired_head_m[0],
            measured_normal_m=arrival.measured_head_position_m[0],
            measured_tangent_m=(
                arrival.measured_head_position_m[1],
                arrival.measured_head_position_m[2],
            ),
            desired_tangent_m=(desired_head_m[1], desired_head_m[2]),
        )
        required_compression_m = cleaning_support.required_contact_compression(
            self.minimum_contact_compression_m,
            self.target_contact_compression_m,
            acquiring=(
                self.phase is WindowCleaningPhase.ACQUIRING_CONTACT
                or (
                    self.phase is WindowCleaningPhase.RECOVERING_CONTACT
                    and self._contact_recovery_direction >= 0
                )
            ),
        )
        if compression_m < required_compression_m:
            if self.phase is WindowCleaningPhase.ACQUIRING_CONTACT:
                if self._pending_step_completes_motion:
                    self._pause(
                        CleaningFaultCode.CONTACT_LOSS,
                        "brush did not establish target compression at the contact target",
                        correction_attempt=correction_attempt,
                        brush_compression_m=compression_m,
                    )
                elif correction_attempt > 0:
                    self._clear_pending_correction()
                return False
            if self.phase is WindowCleaningPhase.RECOVERING_CONTACT:
                if self._pending_step_completes_motion:
                    self._pause(
                        CleaningFaultCode.CONTACT_LOSS,
                        "brush did not recover target compression at the contact target",
                        correction_attempt=correction_attempt,
                        brush_compression_m=compression_m,
                    )
                elif correction_attempt > 0:
                    self._clear_pending_correction()
                return False
            if (
                self.phase is WindowCleaningPhase.CLEANING
                and self._contact_recovery_attempts
                < self.maximum_contact_recovery_attempts
            ):
                self._begin_contact_recovery(direction=1)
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
        if self._regulate_cleaning_contact(compression_m):
            return False
        if (
            self.phase is WindowCleaningPhase.RECOVERING_CONTACT
            and self._contact_recovery_direction < 0
            and compression_m > self.contact_regulation_maximum_m
        ):
            if correction_attempt > 0:
                self._clear_pending_correction()
            return False
        measured = arrival.measured_head_position_m
        tangential_error_m = hypot(
            desired_head_m[1] - measured[1],
            desired_head_m[2] - measured[2],
        )
        if tangential_error_m <= self.contact_tangential_tolerance_m:
            measured_clearance = self.clearance_gate.authorize_measured_contact(
                at_s=self.runtime.clock.now_s,
                contact_region_id=self._current_stroke().contact_region_id,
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
            # This waypoint is genuinely swept: compression is in band, tangential
            # error is inside tolerance and measured clearance authorised it.
            # Record it with the head's residual so executed coverage can be
            # measured from observation rather than recomputed from the plan.
            #
            # Only strokes that carry coverage credit on glass count. Recording
            # every accepted contact -- frame passes, and the lateral advances
            # that deliberately carry no credit -- put 118 points into a metric
            # whose denominator is glass, and the join-gap rule then stitched
            # segments between unrelated strokes. That reported 0.180 for a run
            # whose every waypoint was observed in contact and whose ideal score
            # is 0.864.
            current_stroke = self._current_stroke()
            if (
                self.phase is WindowCleaningPhase.CLEANING
                and current_stroke.coverage_credit
                and current_stroke.surface is CleaningStrokeSurface.GLASS
            ):
                swept_point = self._current_waypoint()
                # Store the *tangential* error, which is what the coverage filter
                # re-tests against `contact_tangential_tolerance_m`. Storing the
                # full 3-D distance mixed in the normal-axis lag, and that lag is
                # mast compliance rather than tracking error: the head follows
                # about 72% of the commanded normal travel, so the residual
                # exceeded a tangential tolerance on waypoints that had already
                # passed the tangential test twenty lines above. Every one of them
                # was then dropped from the coverage denominator, which scored two
                # 37/37 runs at 0.1413 and 0.1803 -- unstable between identical
                # configurations, which is the tell that it measured lag, not sweep.
                self._contact_waypoint_residuals.append(
                    (swept_point, tangential_error_m)
                )
                self.runtime.event_log.emit(
                    EventName.CLEANING_CONTACT_SAMPLE,
                    self.runtime.clock.now_s,
                    {
                        "phase": self.phase,
                        "brush_compression_m": compression_m,
                        "recovery_direction": self._contact_recovery_direction,
                        "release_step": self._contact_release_steps,
                        "swept_pane_x_m": swept_point.x_m,
                        "swept_pane_y_m": swept_point.y_m,
                    },
                )
            # Lock the panel's facade-normal command only once the brush is
            # genuinely seated. Locking on the first *accepted* sample captures
            # whatever depth the mast happened to be at while still flexing, and
            # that shallow normal is then replayed for every remaining waypoint,
            # so compression decays across the panel and never recovers. Waiting
            # for the regulation band keeps the deliberate "do not chase
            # compliant deflection" behaviour while refusing to freeze a depth
            # that is already too shallow to clean at.
            if (
                self._contact_normal_head_m is None
                and compression_m >= self.contact_regulation_minimum_m
            ):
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
        self._pending_correction_pose = self._reachable_correction_pose(
            self._pending_correction_pose, measured_head_m, desired_head_m
        )
        self._pending_correction_head_m = self.window_provider.head_target_for_pose(
            self._pending_correction_pose
        )
        self._contact_tangent_command_offset_m = (
            self._pending_correction_head_m[1] - desired_head_m[1],
            self._pending_correction_head_m[2] - desired_head_m[2],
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
        self._pause(
            code,
            assessment.reason or fallback_detail,
            **cleaning_support.clearance_fault_evidence(assessment, correction_attempt),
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

    def _safe_to_clean(
        self, pose: MastTargetPose, contact_region_id: str | None = None
    ) -> bool:
        selected_region_id = (
            contact_region_id or self._current_stroke().contact_region_id
        )
        assessment = self.safety_gate.evaluate(
            pane_id=selected_region_id,
            target_pose=pose,
            simulation_time_s=self.runtime.clock.now_s,
        )
        reason = cleaning_support.unsafe_stability_reason(assessment, pose)
        if reason is None:
            return True
        self._pause(CleaningFaultCode.SAFETY_GATE_REJECTED, reason)
        return False

    def _reachable_correction_pose(
        self,
        pose: MastTargetPose,
        measured_head_m: HeadPosition,
        desired_head_m: HeadPosition | None = None,
    ) -> MastTargetPose:
        """Clamp a Cartesian correction to one step the clearance gate will pass.

        Compensation adds the whole measured error back into the command --
        `nominal + (desired - measured)` -- so the corrected pose sits roughly one
        lag beyond nominal while the gate measures the step from the *measured*
        head. The commanded step is therefore about twice the lag, and any lag over
        half of `MAXIMUM_MOUNTED_HEAD_STEP_M` is unreachable in a single move by
        construction. On a stiff mast the lag is millimetres and this never shows;
        at 5.8 m of compliant boom the lag was 136 mm, the correction asked for a
        272 mm step against a 250 mm limit, and the upper-storey approach was
        refused three times and paused at 0/37.

        Clamping the *commanded* correction rather than widening the gate keeps the
        guard intact: the head still converges, just over more than one attempt,
        which is what the correction-attempt budget is for.
        """
        corrected_head_m = self.window_provider.head_target_for_pose(pose)
        # Never command the head ABOVE the point the stroke actually wants. Contact
        # compensation adds `desired - measured` on the tangential axes, so a head
        # sagging below its target is corrected upward -- and under an eaves
        # overhang that drives it into the fascia. Measured on the upper storey:
        # recovery stalled at head z 6.2225, which is 39 mm above the contact height
        # of even the topmost row (6.1836) and only 49 mm under a fascia at 6.273,
        # and the gate refused seven successive attempts on `compliant_tool_sweep`
        # while z hovered in a 2 mm band. The correction was converging on a pose the
        # geometry does not allow.
        #
        # Clamping only the upward direction keeps the correction free to pull the
        # head down or sideways, which is where the tangential error usually is.
        if desired_head_m is not None and corrected_head_m[2] > desired_head_m[2]:
            corrected_head_m = (
                corrected_head_m[0],
                corrected_head_m[1],
                desired_head_m[2],
            )
            pose = self.window_provider.pose_for_head_target(corrected_head_m)
        step_m = dist(measured_head_m, corrected_head_m)
        limit_m = MAXIMUM_MOUNTED_HEAD_STEP_M - CORRECTION_STEP_MARGIN_M
        if step_m <= limit_m or step_m <= 0.0:
            return pose
        scale = limit_m / step_m
        clamped_head_m = tuple(
            measured + (corrected - measured) * scale
            for measured, corrected in zip(
                measured_head_m, corrected_head_m, strict=True
            )
        )
        return self.window_provider.pose_for_head_target(clamped_head_m)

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
            self._contact_tangent_command_offset_m = (0.0, 0.0)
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
        # Indexed by strokes *attempted*. Using `confirmed_stroke_count` alone made
        # an unswept stroke repeat forever once confirmation started requiring
        # measured contact.
        return self._required_plan().strokes[
            self.confirmed_stroke_count + self._unswept_stroke_count
        ]

    def _current_waypoint(self) -> PanePoint:
        return cleaning_support.stroke_waypoints(
            self._current_stroke(), self.stroke_waypoint_spacing_m
        )[self._waypoint_index]

    def _required_target(self) -> WindowTarget:
        if self.target is None:
            raise RuntimeError("window-cleaning target is not initialized")
        return self.target

    def _required_plan(self) -> WindowCleaningPathPlan:
        if self.plan is None:
            raise RuntimeError("window-cleaning plan is not initialized")
        return self.plan
