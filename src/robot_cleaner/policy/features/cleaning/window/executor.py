"""Execute a whole-window plan and measure what each stroke actually did.

The press is bounded on the rigid carrier's clearance to the region's pane
surface, never on a bristle reading (cleaning ADR 06). Every waypoint is
recorded with the carrier's pose, the gap it held, and the joint effort against
a free-space baseline taken at the same waypoint, and a stroke is credited only
from those waypoint results (cleaning requirements 8 to 12).

A stroke is executed as a schedule the fast path tracks every mechanism tick,
not as a pose the executor commands and waits out
([runtime architecture](../../../../../docs/runtime/architecture.md)). The
reference is eased through the waypoints, the loop closes on the measured
carrier each tick, and each waypoint spends the slack in its slot settling so
the waypoint is measured at a still head.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import ceil, cos, hypot, radians
from time import perf_counter
from typing import Protocol

import numpy as np
import structlog

from robot_cleaner.policy.features.cleaning.brush_pose.models import (
    BrushPoseEstimate,
)
from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.cleaning import (
    Vec3Tuple,
    WindowFrame,
)
from robot_cleaner.policy.features.cleaning.window.mast_entry import (
    APPROACH_TICK_LIMIT_S,
    DEFAULT_MAST_PATH_STEP,
    MAST_AXIS_LIMITS,
    mast_path_planner_for,
)
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CreditedStrokeSweep,
    FrameRegion,
    RegionContactDepths,
    WindowCleaningPathPlan,
    WindowGeometry,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.records import (
    FrameRegionOutcome,
    MastJointPose,
    StrokeAttempt,
    StrokeCreditRule,
    ToolPoseSource,
    WaypointRefusal,
    WindowCleaningResult,
    WindowStrokeResult,
    WindowWaypointResult,
    reward_sequence,
)
from robot_cleaner.policy.features.cleaning.window.tracking import TrackedLane
from robot_cleaner.policy.features.cleaning.window.wall_returns import (
    member_swept_fraction,
)
from robot_cleaner.policy.features.mast_path_planning.models import MastPathRequest
from robot_cleaner.policy.features.mast_path_planning.planner import MastPathPlanner
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    MastPositionActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutVolumeSet,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BED_HALF_LENGTH_M,
    BrushParameters,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
    MastStrokeEnvelope,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    BrushCarrierPose,
    SimulationRuntimeStateSnapshot,
)

logger = structlog.get_logger(__name__)

# A member counts as complete when its swept union covers this much of it.
_MEMBER_COMPLETE_FRACTION = 0.99

_MAST_AXES = (ActuatorId.MAST_YAW, ActuatorId.MAST_ELEVATION, ActuatorId.MAST_EXTENSION)


class MeasuredMastBackend(Protocol):
    """The measured backend the executor reads and steps."""

    time_step_s: float

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def observe_joint_positions(self) -> dict[ActuatorId, float]: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def support_loads_n(self) -> tuple[float, float]: ...

    def set_stabilizers(self, extension_m: float) -> None: ...

    def mast_setpoint_reached(self) -> bool: ...

    def set_parking_brake(self, engaged: bool) -> None: ...

    def set_outrigger_anchor(self, engaged: bool) -> None: ...

    def set_mast_pose(self, *, extension_m: float, elevation_rad: float) -> None: ...

    def brush_center_world_frame(self) -> Vec3Tuple: ...

    def brush_carrier_pose(self) -> BrushCarrierPose: ...

    def brush_carrier_pose_from_channel(self) -> BrushCarrierPose | None: ...

    def brush_pose_estimate(self) -> BrushPoseEstimate | None: ...

    def engaged_tip_count(self) -> int: ...

    def wall_return_contacts(self, ids: Sequence[str]) -> tuple[str, ...]: ...


def prepare_window_cleaning(
    machine: MeasuredMastBackend, runtime: RuntimeController
) -> None:
    """Anchor the outriggers, settle the base, and enter mast operation.

    The base must be anchored and settled *before* the mast kinematics are
    measured: a free base creeps under the mast's moment, and a calibration
    taken at the unloaded spawn does not describe the parked robot.

    The mast is left at the pose its joints report. The executor asks the mast
    path planner for the move to the first cleaning waypoint; it no longer
    installs a constant entry pose, because the joint-space ramp to that pose is
    exactly what crossed the lintel on seed 801 ([mast path planning ADR
    01](../../../../../docs/policy/features/mast-path-planning/ADR.md#01-the-masts-route-is-planned-on-the-estimated-map)).
    """
    machine.set_outrigger_anchor(True)
    machine.set_parking_brake(True)
    machine.set_stabilizers(0.3)
    _settle_base(machine, ticks=120)
    if runtime.physical_mode is PhysicalMode.TRANSPORT:
        runtime.update_safety_inputs(
            SafetyInputs(
                observed_at_s=runtime.clock.now_s,
                mast_head_mobility_safe=True,
                stabilizers_retracted=False,
                chassis_stationary=True,
            )
        )
        runtime.transition_physical_mode(PhysicalMode.MOBILITY)
    if runtime.physical_mode is PhysicalMode.MOBILITY:
        runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(_measured_safety(machine, runtime))
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
    runtime.select_operator(ActuatorCommandAuthority.AUTONOMY)
    runtime.transition_workflow(WorkflowState.ASSISTED)
    runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)


def _settle_base(machine: MeasuredMastBackend, *, ticks: int) -> None:
    """Step until the base is still and the commanded pose has been reached.

    Velocity alone is not enough while the base is anchored: the weld holds the
    chassis at zero velocity from the first tick, so an early return would leave
    the mast part-way to its commanded pose and the kinematics would describe a
    pose the machine never reached.
    """
    still_ticks = 0
    for _ in range(ticks):
        snapshot = machine.step(1)
        if (
            abs(snapshot.chassis_velocity[0]) < 0.01
            and abs(snapshot.chassis_velocity[1]) < 0.01
            and machine.mast_setpoint_reached()
        ):
            still_ticks += 1
            if still_ticks >= 25:
                return
        else:
            still_ticks = 0


def _measured_safety(
    machine: MeasuredMastBackend, runtime: RuntimeController
) -> SafetyInputs:
    snapshot = machine.observe()
    left, right = machine.support_loads_n()
    stations = snapshot.joint_positions
    tilt = snapshot.chassis_tilt
    return SafetyInputs(
        observed_at_s=runtime.clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=(
            stations.get(ActuatorId.STABILIZER_LEFT, 0.0) >= 0.24
            and stations.get(ActuatorId.STABILIZER_RIGHT, 0.0) >= 0.24
        ),
        left_support_load_n=left,
        right_support_load_n=right,
        tilt_roll_rad=0.0 if tilt is None else tilt.roll_rad,
        tilt_pitch_rad=0.0 if tilt is None else tilt.pitch_rad,
        tilt_observed_at_s=None if tilt is None else tilt.observed_at_s,
    )


@dataclass
class _Sent:
    """The pose one tick asked the mast for, or why it could not be asked."""

    pose: MastJointPose | None
    refusal: WaypointRefusal | None


@dataclass
class _Measured:
    """What the head actually did, on the two channels the press is judged on.

    `in_plane_m` is the reference minus the measured mean tip, so it carries no
    normal component. `normal_m` is the desired carrier gap minus the measured
    clearance: positive when the head is too deep, negative when it is short.
    """

    in_plane_m: np.ndarray
    normal_m: float
    clearance_m: float


@dataclass
class _Arrival:
    """Where tracking one waypoint left the mast, and what it measured.

    `presentation_rad` is the angle between the bed's face and the pane normal
    there. The tips stand radially off the carrier, so the press gap that holds
    a compression scales with that angle (cleaning ADR 06).
    """

    pose: MastJointPose | None
    refusal: WaypointRefusal | None
    snapshot: SimulationRuntimeStateSnapshot
    presentation_rad: float


# One waypoint's slot: long enough for the reference to travel through it at
# the sweep speed and for the head to settle and be corrected afterwards.
DEFAULT_WAYPOINT_SLOT_S = 14.0


@dataclass
class WindowCleaningExecutor:
    """Drive one planned whole-window pattern through the runtime authority."""

    runtime: RuntimeController
    machine: MeasuredMastBackend
    frame: WindowFrame
    geometry: WindowGeometry
    kinematics: MastKinematics
    planner: TopFirstWindowPlanner
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE
    region_depths: RegionContactDepths = field(default_factory=RegionContactDepths)
    brush: BrushParameters = field(default_factory=BrushParameters)
    credit_rule: StrokeCreditRule = field(default_factory=StrokeCreditRule)
    # One waypoint's slot. The reference travels through it and the rest is
    # spent settling and correcting, which is where the head is still enough to
    # be measured (cleaning requirement 9). Time is not the constraint: a
    # waypoint that travels in two seconds and settles in one does not use the
    # rest of its slot.
    waypoint_slot_s: float = DEFAULT_WAYPOINT_SLOT_S
    waypoint_corrections: int = 8
    sweep_speed_m_s: float = 0.06
    # The free lane only has to carry the head past each waypoint, so it runs
    # faster and corrects less.
    free_lane_speed_m_s: float = 0.10
    free_lane_slot_s: float = 6.0
    free_lane_corrections: int = 3
    # The loaded boom answers an actuator command over about a second and a half, and the
    # joints come to rest well before that. A correction taken on a head that
    # has only stopped, not arrived, stacks onto the unfinished one and the
    # offset winds up.
    correction_interval_s: float = 2.0
    correction_gain: float = 0.8
    minimum_segment_s: float = 0.25
    waypoint_spacing_m: float = 0.16
    # A joint that moves less than this in one tick has stopped (radians or
    # metres): `0.01 rad/s` or `0.01 m/s` at the 10 ms tick.
    joint_tolerance: float = 1.0e-4
    settle_stall_ticks: int = 10
    position_tolerance_m: float = 0.010
    gap_tolerance_m: float = 0.002
    # A pose the rigid kinematics cannot put within this of its target is
    # outside the joint travel, not a tracking error.
    reach_tolerance_m: float = 0.02
    # The free-space baseline stands this far past first bristle contact: far
    # enough that no tuft touches, near enough that the boom's own weight
    # loads the joints as it does at the press.
    baseline_clearance_m: float = 0.02
    # Near the pane surface: the most one correction presses toward it, and the
    # most it slides across it.
    press_step_m: float = 0.010
    maximum_slide_step_m: float = 0.08
    # The most the carried offset may grow to. The feedback is the measured
    # head, so a jammed head cannot wind the estimate up without bound.
    maximum_offset_m: float = 0.30
    # A waypoint is refused when the optical channel cannot measure the head.
    # The channel is the pose source, so a run that cannot see the head must
    # not keep pressing on a remembered offset
    # ([brush pose](../../../../../docs/hardware/brush-pose.md#the-channel-state)).
    pose_channel_required: bool = True
    on_step: Callable[[SimulationRuntimeStateSnapshot], None] | None = None
    on_stroke: Callable[[WindowStrokeResult], None] | None = None
    # The mast guardrail keep-out volume set the map adapter built for this
    # window. With it the executor plans each stroke's entry with the mast path
    # planner; without it the legacy lane tracking runs unchanged.
    keep_out: MastGuardrailKeepOutVolumeSet | None = None
    path_step: np.ndarray = field(default_factory=lambda: DEFAULT_MAST_PATH_STEP.copy())
    approach_tick_limit_s: float = APPROACH_TICK_LIMIT_S

    _sequence_id: int = field(default=0, init=False)
    _ticks: int = field(default=0, init=False)
    _pose: MastJointPose | None = field(default=None, init=False)
    # The last point the rigid kinematics was asked for. A lane starts here and not
    # at the measured carrier: the measured carrier sits behind the prediction
    # by the boom's own deflection, and a lane that started there would ask the
    # rigid kinematics for a point it cannot produce.
    _reference: np.ndarray | None = field(default=None, init=False)
    # Where the head goes against where it was asked to go: the loaded boom, the
    # base settling, and the rigid kinematics' own geometric offset. Carried between
    # waypoints, so no waypoint re-learns it from zero.
    _offset: np.ndarray = field(
        default_factory=lambda: np.zeros(3, dtype=float), init=False
    )
    _compression_total_m: float = field(default=0.0, init=False)
    _compression_count: int = field(default=0, init=False)
    _compression_maximum_m: float = field(default=0.0, init=False)
    _support_load_minimum_n: float | None = field(default=None, init=False)
    _support_load_maximum_n: float | None = field(default=None, init=False)
    _base_speed_maximum_m_s: float = field(default=0.0, init=False)
    _tool_pose_source: ToolPoseSource = field(
        default=ToolPoseSource.SIMULATOR_CARRIER_ORACLE_TRUTH, init=False
    )
    _path_planner: MastPathPlanner | None = field(default=None, init=False)
    # Set by a refused mast path; every later tick of the stroke sends nothing
    # until the next stroke clears it.
    _blocked: WaypointRefusal | None = field(default=None, init=False)

    def prepare(self) -> None:
        """Deploy the outriggers and enter mast operation through runtime."""
        if (
            self.runtime.physical_mode is PhysicalMode.MAST_OPERATION
            and self.runtime.workflow_state is WorkflowState.READY_TO_CLEAN
        ):
            return
        prepare_window_cleaning(self.machine, self.runtime)

    def execute(self, plan: WindowCleaningPathPlan) -> WindowCleaningResult:
        """Run every stroke, judge each on its waypoint results, and credit the pane."""
        started_s = perf_counter()
        self.prepare()
        started_simulation_s = self.machine.observe().simulation_time_s
        strokes = [self._run_stroke(stroke) for stroke in plan.strokes]
        self._water_off()
        sweeps = tuple(
            result.sweep(stroke)
            for stroke, result in zip(plan.strokes, strokes, strict=True)
        )
        frame_regions = tuple(
            self._frame_region_outcome(region, plan, strokes)
            for region in self.geometry.frame_regions
        )
        mean_compression_m = (
            self._compression_total_m / self._compression_count
            if self._compression_count
            else 0.0
        )
        result = WindowCleaningResult(
            window_id=plan.window_id,
            executed_strokes=len(strokes),
            ticks=self._ticks,
            simulation_time_s=self.machine.observe().simulation_time_s
            - started_simulation_s,
            wall_time_s=perf_counter() - started_s,
            strokes=tuple(strokes),
            reward_sequence=reward_sequence(
                [
                    StrokeAttempt(
                        stroke_index=item.stroke_index, credited=item.credited
                    )
                    for item in strokes
                ]
            ),
            pane_coverage_ratio=self.planner.credited_pane_coverage_ratio(
                self.geometry, sweeps
            ),
            breakdown=self.planner.credited_pane_coverage_breakdown(
                self.geometry, sweeps
            ),
            frame_regions=frame_regions,
            frame_pass_complete=all(item.complete for item in frame_regions),
            maximum_compression_m=self._compression_maximum_m,
            mean_compression_m=mean_compression_m,
            contact_sample_count=sum(item.contact_waypoint_count for item in strokes),
            maximum_base_speed_m_s=self._base_speed_maximum_m_s,
            minimum_measured_support_load_n=self._support_load_minimum_n or 0.0,
            maximum_measured_support_load_n=self._support_load_maximum_n or 0.0,
            tool_pose_source=self._tool_pose_source,
        )
        logger.info(
            "cleaning.window_run_finished",
            window_id=plan.window_id,
            executed_strokes=result.executed_strokes,
            credited_strokes=sum(1 for item in strokes if item.credited),
            reward_sequence=result.reward_sequence,
            pane_coverage_ratio=result.pane_coverage_ratio,
        )
        return result

    def _frame_region_outcome(
        self,
        region: FrameRegion,
        plan: WindowCleaningPathPlan,
        strokes: Sequence[WindowStrokeResult],
    ) -> FrameRegionOutcome:
        """Judge one frame region from the footprints its credited strokes left."""
        segments = tuple(
            segment
            for stroke, result in zip(plan.strokes, strokes, strict=True)
            if stroke.contact_region_id == region.region_id and result.credited
            for segment in result.segments
        )
        swept_fraction = member_swept_fraction(
            region,
            segments,
            brush_span_m=2.0 * (BED_HALF_LENGTH_M + self.brush.bristle_length_m),
            brush_height_m=self.planner.brush_height_m,
        )
        return FrameRegionOutcome(
            region_id=region.region_id,
            contact_region=region.contact_region,
            planned_strokes=sum(
                1
                for stroke in plan.strokes
                if stroke.contact_region_id == region.region_id
            ),
            credited_strokes=sum(
                1
                for stroke, result in zip(plan.strokes, strokes, strict=True)
                if stroke.contact_region_id == region.region_id and result.credited
            ),
            swept_fraction=swept_fraction,
            complete=swept_fraction >= _MEMBER_COMPLETE_FRACTION,
        )

    def _run_stroke(self, stroke: CleaningStroke) -> WindowStrokeResult:
        """Track the free lane up the stroke, then press the way down.

        The free lane reads the joint effort at each waypoint with no tuft
        touching and ends where the pressed lane starts, so a stroke costs one
        pass off the glass and one pass on it rather than a return trip. The
        pressed lane tracks the same points at the design compression and waits
        at each until the head has settled, which is where the waypoint is
        measured. A stroke then lifts off at its last waypoint, so the next
        stroke never starts under load.
        """
        pane_surface_depth_m = self.frame.glass_depth_m + stroke.proud_of_glass_m
        free_gap_m = self.brush.bristle_length_m + self.baseline_clearance_m
        waypoints = self._waypoints(stroke.start, stroke.end)
        free = tuple(
            self._point_world_frame(point, pane_surface_depth_m, free_gap_m)
            for point in waypoints
        )
        plane_point = self._point_world_frame(waypoints[0], pane_surface_depth_m, 0.0)
        order = tuple(range(len(waypoints) - 1, -1, -1))
        self._blocked = None
        free_arrivals = self._track_lane(
            tuple(free[index] for index in order),
            plane_point=plane_point,
            speed_m_s=self.free_lane_speed_m_s,
            slot_s=self.free_lane_slot_s,
            corrections=self.free_lane_corrections,
            compression_m=None,
            plan_entry=True,
        )
        baselines = {
            order[position]: arrival.snapshot.joint_efforts
            for position, arrival in enumerate(free_arrivals)
            if arrival.refusal is None
        }
        # The press gap depends on how square the bed meets the pane, and the
        # free lane has just visited every waypoint, so the presentation it
        # measured places the pressed points.
        presentations: list[float] = []
        previous = 0.0
        for position in range(len(waypoints)):
            arrival = free_arrivals[order.index(position)]
            if arrival.refusal is None:
                previous = arrival.presentation_rad
            presentations.append(previous)
        compression_m = self.region_depths.compression_m(stroke.contact_region)
        pressed = tuple(
            self._point_world_frame(
                point,
                pane_surface_depth_m,
                self._gap_for_compression(compression_m, angle),
            )
            for point, angle in zip(waypoints, presentations, strict=True)
        )
        records: list[WindowWaypointResult] = []
        for index, point in enumerate(waypoints):
            arrival = self._track_lane(
                (pressed[index],),
                plane_point=plane_point,
                speed_m_s=self.sweep_speed_m_s,
                slot_s=self.waypoint_slot_s,
                corrections=self.waypoint_corrections,
                compression_m=compression_m,
            )[0]
            records.append(
                self._measure_waypoint(
                    stroke,
                    index,
                    point,
                    pane_surface_depth_m,
                    arrival,
                    baselines.get(index),
                )
            )
            if arrival.refusal is WaypointRefusal.WALL_RETURN_CONTACT:
                # A wall touch is a stroke failure, not a waypoint to continue
                # past. Stop pressing and lift at the next stroke's free lane.
                break
        segments = self.credit_rule.credited_segments(records)
        result = WindowStrokeResult.judge(
            stroke,
            records,
            self.credit_rule,
            self.planner.stroke_credit_ratio(
                CreditedStrokeSweep(stroke=stroke, segments=segments)
            ),
            segments,
        )
        logger.info(
            "cleaning.stroke_finished",
            stroke_index=stroke.stroke_index,
            accepted=result.accepted_waypoint_count,
            attempted=result.attempted_waypoint_count,
            contact=result.contact_waypoint_count,
            failed_predicates=result.failed_predicates,
            credit_ratio=result.credited_pane_coverage_ratio,
        )
        if self.on_stroke is not None:
            self.on_stroke(result)
        return result

    def _track_lane(
        self,
        destinations: Sequence[np.ndarray],
        *,
        plane_point: np.ndarray,
        speed_m_s: float,
        slot_s: float,
        corrections: int,
        compression_m: float | None,
        plan_entry: bool = False,
    ) -> tuple[_Arrival, ...]:
        """Track every destination in order, holding at each before moving on.

        `plan_entry` asks the mast path planner for the move from the measured
        mast pose to the first destination before the reference is tracked.
        """
        if plan_entry and destinations:
            self._plan_approach(destinations[0], plane_point)
        return tuple(
            self._follow(
                self._reference_point(),
                destination,
                plane_point=plane_point,
                speed_m_s=speed_m_s,
                slot_s=slot_s,
                corrections=corrections,
                compression_m=compression_m,
            )
            for destination in destinations
        )

    def _plan_approach(self, destination: np.ndarray, plane_point: np.ndarray) -> None:
        """Plan and execute the move from the measured mast pose to a lane entry.

        The planner reads the mast guardrail keep-out volume set the map
        adapter built for this window. It publishes mast poses, not actuator
        commands; each pose still goes through the runtime's authority like a
        waypoint. A refused path leaves the stroke stopped at the measured mast
        pose and records why.
        """
        planner = self._mast_path_planner()
        keep_out = self.keep_out
        if planner is None or keep_out is None:
            return
        joints = self.machine.observe_joint_positions()
        measured = np.array(
            [
                joints.get(ActuatorId.MAST_YAW, 0.0),
                joints.get(ActuatorId.MAST_ELEVATION, 0.0),
                joints.get(ActuatorId.MAST_EXTENSION, 0.0),
            ],
            dtype=float,
        )
        target = self.kinematics.solve(
            self._vector(destination),
            initial=(float(measured[0]), float(measured[1]), float(measured[2])),
        )
        if (
            float(
                np.linalg.norm(
                    self.kinematics.brush_point(target[0], target[1], target[2])
                    - destination
                )
            )
            > self.reach_tolerance_m
        ):
            self._blocked = WaypointRefusal.OUTSIDE_JOINT_TRAVEL
            return
        if not self.envelope.permits(target[0], target[1], target[2]):
            self._blocked = WaypointRefusal.OUTSIDE_STROKE_ENVELOPE
            return
        decision = planner.plan(
            MastPathRequest(
                measured_pose=measured,
                target_pose=np.asarray(target, dtype=float),
                keep_out=keep_out,
                axis_limits=MAST_AXIS_LIMITS,
                now_s=self.machine.observe().simulation_time_s,
            )
        )
        logger.info(
            "cleaning.mast_path",
            window_id=self.geometry.window_id,
            refusal=None if decision.refusal is None else decision.refusal.value,
            blocking_scene_object_ids=decision.blocking_scene_object_ids,
            expanded_nodes=decision.expanded_nodes,
            nodes=0 if decision.path is None else len(decision.path.nodes),
            joint_cost=0.0 if decision.path is None else decision.path.joint_cost,
            minimum_clearance_m=(
                None if decision.path is None else decision.path.minimum_clearance_m
            ),
        )
        if decision.path is None:
            self._blocked = WaypointRefusal.MAST_PATH_REFUSED
            return
        limit = ceil(self.approach_tick_limit_s / self.machine.time_step_s)
        for node in decision.path.nodes[1:]:
            pose = MastJointPose(
                yaw_rad=float(node.pose[0]),
                elevation_rad=float(node.pose[1]),
                extension_m=float(node.pose[2]),
            )
            if not self._send_actuator_command(pose):
                self._blocked = WaypointRefusal.MECHANISM_REJECTED
                return
            self._pose = pose
            for _ in range(limit):
                self._step()
                if self.machine.wall_return_contacts(self.wall_return_ids):
                    self._blocked = WaypointRefusal.WALL_RETURN_CONTACT
                    return
                if self.machine.mast_setpoint_reached():
                    break
        # The lane starts from the measured mast, not from the reference it
        # held before the path moved it.
        self._reference = None

    def _mast_path_planner(self) -> MastPathPlanner | None:
        """Return the planner for this run, or `None` when no keep-out is set."""
        if self.keep_out is None:
            return None
        if self._path_planner is None:
            self._path_planner = mast_path_planner_for(
                self.kinematics, self.keep_out, self.path_step
            )
        return self._path_planner

    def _follow(
        self,
        start: np.ndarray,
        end: np.ndarray,
        *,
        plane_point: np.ndarray,
        speed_m_s: float,
        slot_s: float,
        corrections: int,
        compression_m: float | None,
    ) -> _Arrival:
        """Track one segment, then hold its end and correct until it is settled.

        The reference is sent every tick, so the head follows a moving target
        instead of a pose that is stepped at and waited out. The offset is only
        corrected while the reference is at rest and the head has stopped: a
        correction taken on a head still moving to the previous one stacks onto
        an unfinished move, which is what turned every waypoint into a ramp.
        """
        lane = TrackedLane.between(
            (self._vector(start), self._vector(end)),
            speed_m_s=speed_m_s,
            minimum_segment_s=self.minimum_segment_s,
        )
        endpoint = np.asarray(lane.points[-1], dtype=float)
        tick_s = self.machine.time_step_s
        budget = max(1, ceil(slot_s / tick_s))
        spent = 0
        sent = _Sent(self._pose, None)
        for tick in range(max(1, ceil(lane.duration_s / tick_s)) + 1):
            sent = self._track_tick(lane.position_at(tick * tick_s), plane_point)
            if sent.refusal is not None:
                return _Arrival(
                    sent.pose,
                    sent.refusal,
                    self.machine.observe(),
                    self._presentation(),
                )
            self._step()
            spent += 1
        minimum = 0
        for _ in range(corrections):
            if spent >= budget:
                break
            spent += self._hold(
                endpoint,
                plane_point,
                minimum_ticks=minimum,
                maximum_ticks=budget - spent,
            )
            measured = self._tracking_error(endpoint, plane_point, compression_m)
            if (
                float(np.linalg.norm(measured.in_plane_m)) <= self.position_tolerance_m
                and abs(measured.normal_m) <= self.gap_tolerance_m
            ):
                break
            self._apply_correction(measured)
            minimum = ceil(self.correction_interval_s / tick_s)
        return _Arrival(sent.pose, None, self.machine.observe(), self._presentation())

    def _hold(
        self,
        reference: np.ndarray,
        plane_point: np.ndarray,
        *,
        minimum_ticks: int,
        maximum_ticks: int,
    ) -> int:
        """Hold one reference until the head stops; return the ticks spent."""
        previous: dict[ActuatorId, float] | None = None
        still = 0
        for spent in range(max(minimum_ticks, 1), max(maximum_ticks, minimum_ticks)):
            sent = self._track_tick(reference, plane_point)
            if sent.refusal is not None:
                return spent + 1
            snapshot = self._step()
            joints = {
                axis: snapshot.joint_positions.get(axis, 0.0) for axis in _MAST_AXES
            }
            stopped = previous is not None and all(
                abs(joints[axis] - previous[axis]) <= self.joint_tolerance
                for axis in _MAST_AXES
            )
            previous = joints
            speed = snapshot.elastic_mast_head_speed_m_s
            if (
                stopped
                and speed is not None
                and speed <= self.credit_rule.settled_head_speed_m_s
            ):
                still += 1
                if still >= self.settle_stall_ticks:
                    return spent + 1
            else:
                still = 0
        return max(maximum_ticks, minimum_ticks)

    def _track_tick(self, reference: np.ndarray, plane_point: np.ndarray) -> _Sent:
        """Send the reference plus the carried offset for one tick.

        The offset is what the rigid kinematics does not know: the boom's
        deflection, the base settling, and the difference between the modelled
        brush point and the measured one. It is carried between waypoints, so a
        waypoint starts where the last one ended instead of re-walking the same
        approach ramp.
        """
        if self._blocked is not None:
            # The stroke's entry path was refused; the machine stays where it
            # is measured until the next stroke asks for its own path.
            return _Sent(self._pose, self._blocked)
        if self.machine.wall_return_contacts(self.wall_return_ids):
            # The measured head is already in a wall return. A wall touch is a
            # failure, so no further motion is requested.
            return _Sent(self._pose, WaypointRefusal.WALL_RETURN_CONTACT)
        if self.pose_channel_required and not self._channel_available():
            # The loop closes on a measured carrier. Without the channel the
            # carried offset is the only thing left, and it is not a measurement.
            return _Sent(self._pose, WaypointRefusal.BRUSH_POSE_CHANNEL_UNAVAILABLE)
        normal = np.asarray(self.frame.normal, dtype=float)
        _, clearance = self._head(plane_point)
        minimum_m = self.brush.minimum_carrier_clearance_m
        if clearance <= minimum_m:
            # The measured carrier is at the hard bound: the press is over, not
            # a tracking error. Back off the bound and refuse the waypoint.
            carrier, _ = self._carrier(plane_point)
            self._send_point(
                np.asarray(carrier, dtype=float)
                + normal * (minimum_m - clearance + 0.01)
            )
            return _Sent(self._pose, WaypointRefusal.CARRIER_CLEARANCE_BOUND)
        sent = self._send_point(reference + self._offset)
        if sent.refusal is None:
            self._reference = np.asarray(reference, dtype=float)
        return sent

    def _tracking_error(
        self,
        reference: np.ndarray,
        plane_point: np.ndarray,
        compression_m: float | None,
    ) -> _Measured:
        """Return the in-plane and depth error of the measured head.

        The depth target is the compression, not a fixed gap: the same
        compression sits at a different carrier gap as the bed's presentation
        changes along the stroke, so the gap is derived from the angle measured
        here rather than fixed when the lane was built.
        """
        normal = np.asarray(self.frame.normal, dtype=float)
        target = np.asarray(reference, dtype=float)
        tip, clearance = self._head(plane_point)
        error = target - tip
        in_plane = error - float(error @ normal) * normal
        gap = (
            float((target - np.asarray(plane_point, dtype=float)) @ normal)
            if compression_m is None
            else self._gap_for_compression(compression_m, self._presentation())
        )
        return _Measured(
            in_plane_m=in_plane, normal_m=gap - clearance, clearance_m=clearance
        )

    def _apply_correction(self, measured: _Measured) -> None:
        """Fold one settled measurement into the carried offset.

        The correction is the measured error itself, which is what makes it
        deadbeat: the arm is asked for the point the head would have to be
        commanded for the head to land on the reference. Only the step toward
        the pane is bounded, so a shallower press approaches at `press_step_m`
        and a deeper one backs off at once.
        """
        normal = np.asarray(self.frame.normal, dtype=float)
        in_plane = np.asarray(measured.in_plane_m, dtype=float)
        length = float(np.linalg.norm(in_plane))
        if length > self.maximum_slide_step_m:
            in_plane *= self.maximum_slide_step_m / length
        step = in_plane + normal * max(
            self.correction_gain * measured.normal_m, -self.press_step_m
        )
        minimum_m = self.brush.minimum_carrier_clearance_m
        if measured.clearance_m - float(step @ normal) < minimum_m:
            step = step + normal * (
                minimum_m - (measured.clearance_m - float(step @ normal))
            )
        offset = self._offset + step
        length = float(np.linalg.norm(offset))
        if length > self.maximum_offset_m:
            offset *= self.maximum_offset_m / length
        self._offset = offset

    def _send_point(self, point: np.ndarray) -> _Sent:
        """Send the actuator command that puts the brush point on `point`."""
        seed = (
            None
            if self._pose is None
            else (
                self._pose.yaw_rad,
                self._pose.elevation_rad,
                self._pose.extension_m,
            )
        )
        target = np.asarray(point, dtype=float)
        yaw, elevation, extension = self.kinematics.solve(
            (float(target[0]), float(target[1]), float(target[2])), initial=seed
        )
        if (
            float(
                np.linalg.norm(
                    self.kinematics.brush_point(yaw, elevation, extension) - target
                )
            )
            > self.reach_tolerance_m
        ):
            return _Sent(self._pose, WaypointRefusal.OUTSIDE_JOINT_TRAVEL)
        if not self.envelope.permits(yaw, elevation, extension):
            return _Sent(self._pose, WaypointRefusal.OUTSIDE_STROKE_ENVELOPE)
        pose = MastJointPose(
            yaw_rad=yaw, elevation_rad=elevation, extension_m=extension
        )
        if not self._send_actuator_command(pose):
            return _Sent(self._pose, WaypointRefusal.MECHANISM_REJECTED)
        self._pose = pose
        return _Sent(pose, None)

    def _reference_point(self) -> np.ndarray:
        """Where the rigid kinematics puts the brush point for the pose it holds."""
        if self._reference is None:
            joints = self.machine.observe().joint_positions
            self._reference = self.kinematics.brush_point(
                joints.get(ActuatorId.MAST_YAW, 0.0),
                joints.get(ActuatorId.MAST_ELEVATION, 0.0),
                joints.get(ActuatorId.MAST_EXTENSION, 0.0),
            )
        return self._reference

    def _channel_available(self) -> bool:
        """Whether the optical channel has a usable estimate at this step."""
        estimate = self.machine.brush_pose_estimate()
        return estimate is not None and estimate.channel_state is ChannelState.AVAILABLE

    def _carrier_pose(self) -> BrushCarrierPose:
        """Return the carrier sector the loop closes on.

        The optical channel is the pose source while it is usable. The oracle-truth
        fallback exists for a run without the channel and is recorded, so a
        result never claims a measurement it did not spend.
        """
        if self._channel_available():
            measured = self.machine.brush_carrier_pose_from_channel()
            if measured is not None:
                self._tool_pose_source = ToolPoseSource.BRUSH_POSE_CHANNEL
                return measured
        self._tool_pose_source = ToolPoseSource.SIMULATOR_CARRIER_ORACLE_TRUTH
        return self.machine.brush_carrier_pose()

    def _presentation(self) -> float:
        """Return the angle between the bed's face and the pane normal."""
        face = np.asarray(self._carrier_pose().face_direction, dtype=float)
        normal = np.asarray(self.frame.normal, dtype=float)
        return float(np.arccos(min(1.0, abs(float(face @ normal)))))

    def _contact_angle(self, presentation_rad: float) -> float:
        """Clamp a presentation to the arc the bed actually meets the pane on."""
        return min(presentation_rad, radians(self.brush.carrier_arc_deg) / 2.0)

    def _gap_for_compression(
        self, compression_m: float, presentation_rad: float
    ) -> float:
        """Return the carrier gap that holds a compression at this angle.

        The tips stand radially off the carrier, so the tangent point moves round
        the bed's arc as the mast pitches and the gap scales with the cosine of
        the presentation, clamped to the bed's half arc where the end tufts take
        over (cleaning ADR 06).
        """
        return (self.brush.bristle_length_m - compression_m) * cos(
            self._contact_angle(presentation_rad)
        )

    def _compression_for_gap(
        self, clearance_m: float, presentation_rad: float
    ) -> float:
        """Return the radial compression a carrier gap holds at this angle."""
        return max(
            0.0,
            self.brush.bristle_length_m
            - clearance_m / cos(self._contact_angle(presentation_rad)),
        )

    def _head(self, plane_point: np.ndarray) -> tuple[np.ndarray, float]:
        """Return the measured mean tip and the carrier's clearance.

        The carrier is the optical channel's when it is usable, and the
        simulator's pose only for the recorded fallback. The tip is the bed's
        own measured centre: the channel never claims a bristle quantity.
        """
        tip = np.asarray(self.machine.brush_center_world_frame(), dtype=float)
        _, clearance = self._carrier_pose().closest_point_to_plane(
            (float(plane_point[0]), float(plane_point[1]), float(plane_point[2])),
            self.frame.normal,
        )
        return tip, clearance

    def _carrier(self, surface: np.ndarray) -> tuple[np.ndarray, float]:
        point, clearance = self._carrier_pose().closest_point_to_plane(
            (float(surface[0]), float(surface[1]), float(surface[2])),
            self.frame.normal,
        )
        return np.asarray(point, dtype=float), clearance

    def _measure_waypoint(
        self,
        stroke: CleaningStroke,
        index: int,
        planned: PanePoint,
        pane_surface_depth_m: float,
        arrival: _Arrival,
        baseline: dict[ActuatorId, float] | None,
    ) -> WindowWaypointResult:
        snapshot = arrival.snapshot
        surface = np.asarray(
            self.frame.to_world_frame(planned.x_m, planned.y_m, pane_surface_depth_m),
            dtype=float,
        )
        # The swath centre is where the brush is, not the sector's nearest
        # corner: the closest point to a plane sits at the bed's end whenever the
        # face is not square to it, and crediting that would offset the sweep.
        tip_centre, clearance = self._head(surface)
        projected = self.frame.project(
            (float(tip_centre[0]), float(tip_centre[1]), float(tip_centre[2]))
        )
        carrier_point = PanePoint(x_m=projected[0], y_m=projected[1])
        held_compression_m = self._compression_for_gap(clearance, self._presentation())
        compression = snapshot.brush_compression_m
        estimate = self.machine.brush_pose_estimate()
        if arrival.refusal is None and compression is not None:
            self._compression_total_m += compression
            self._compression_count += 1
            self._compression_maximum_m = max(self._compression_maximum_m, compression)
        return WindowWaypointResult(
            stroke_index=stroke.stroke_index,
            waypoint_index=index,
            planned=planned,
            simulation_time_s=snapshot.simulation_time_s,
            commanded_pose=arrival.pose,
            carrier_point=carrier_point,
            carrier_gap_m=clearance,
            held_compression_m=held_compression_m,
            engaged_width_m=self.brush.engaged_width_m(held_compression_m),
            in_plane_error_m=hypot(
                carrier_point.x_m - planned.x_m, carrier_point.y_m - planned.y_m
            ),
            engaged_tip_count=self.machine.engaged_tip_count(),
            tuft_compression_m=compression,
            effort_residual=(
                {}
                if baseline is None
                else {
                    axis: snapshot.joint_efforts[axis] - baseline[axis]
                    for axis in _MAST_AXES
                    if axis in snapshot.joint_efforts and axis in baseline
                }
            ),
            head_speed_m_s=snapshot.elastic_mast_head_speed_m_s,
            wall_return_contacts=self.machine.wall_return_contacts(
                self.wall_return_ids
            ),
            pose_channel_state=(None if estimate is None else estimate.channel_state),
            measured_deflection_m=(
                None
                if estimate is None or estimate.tip_deflection_robot_m is None
                else float(np.linalg.norm(estimate.tip_deflection_robot_m))
            ),
            accepted=arrival.refusal is None,
            refusal=arrival.refusal,
        )

    @property
    def wall_return_ids(self) -> tuple[str, ...]:
        """The scene ids of the wall returns this window owns."""
        return tuple(item.return_id for item in self.geometry.wall_returns)

    def _point_world_frame(
        self, point: PanePoint, pane_surface_depth_m: float, gap_m: float
    ) -> np.ndarray:
        """Return the world-frame point a carrier gap over one pane point sits at."""
        surface = np.asarray(
            self.frame.to_world_frame(point.x_m, point.y_m, pane_surface_depth_m),
            dtype=float,
        )
        return surface + np.asarray(self.frame.normal, dtype=float) * gap_m

    @staticmethod
    def _vector(point: np.ndarray) -> Vec3Tuple:
        values = np.asarray(point, dtype=float)
        return (float(values[0]), float(values[1]), float(values[2]))

    def _waypoints(self, start: PanePoint, end: PanePoint) -> tuple[PanePoint, ...]:
        length = hypot(end.x_m - start.x_m, end.y_m - start.y_m)
        count = max(2, ceil(length / self.waypoint_spacing_m) + 1)
        return tuple(
            PanePoint(
                x_m=start.x_m + (end.x_m - start.x_m) * index / (count - 1),
                y_m=start.y_m + (end.y_m - start.y_m) * index / (count - 1),
            )
            for index in range(count)
        )

    def _send_actuator_command(self, pose: MastJointPose) -> bool:
        """Send one mast pose; false when the backend's mechanism refuses it.

        A runtime rejection is a safety outcome, not a property of the plan, so
        it still stops the run.
        """
        self._sequence_id += 1
        self.runtime.update_safety_inputs(self._mast_safety_inputs())
        result = self.runtime.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                yaw_rad=pose.yaw_rad,
                elevation_rad=pose.elevation_rad,
                extension_m=pose.extension_m,
            )
        )
        if isinstance(result, CommandRejectionReason):
            snapshot = self.machine.observe()
            raise RuntimeError(
                f"runtime rejected mast actuator command: {result.value} "
                f"velocity={snapshot.chassis_velocity[:2]} "
                f"stations={snapshot.joint_positions}"
            )
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast actuator command returned no actuator result")
        return result.status is ActuatorCommandResultStatus.SUCCEEDED

    def _water_off(self) -> None:
        self._sequence_id += 1
        self.runtime.execute_water(
            WaterSetActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                enabled=False,
            )
        )

    def _step(self) -> SimulationRuntimeStateSnapshot:
        snapshot = self.machine.step(1)
        self._ticks += 1
        if self.on_step is not None:
            self.on_step(snapshot)
        return snapshot

    def _mast_safety_inputs(self) -> SafetyInputs:
        snapshot = self.machine.observe()
        left, right = self.machine.support_loads_n()
        self._support_load_minimum_n = (
            min(left, right)
            if self._support_load_minimum_n is None
            else min(self._support_load_minimum_n, left, right)
        )
        self._support_load_maximum_n = (
            max(left, right)
            if self._support_load_maximum_n is None
            else max(self._support_load_maximum_n, left, right)
        )
        # "Stationary" is the commanded drive-hold value, not a zero measured
        # velocity: a loaded mast creeps the free base by a few centimetres per
        # second. The measured speed is recorded in the run result so the
        # creep is visible rather than silently declared away.
        self._base_speed_maximum_m_s = max(
            self._base_speed_maximum_m_s,
            float(np.hypot(snapshot.chassis_velocity[0], snapshot.chassis_velocity[1])),
        )
        return _measured_safety(self.machine, self.runtime)
