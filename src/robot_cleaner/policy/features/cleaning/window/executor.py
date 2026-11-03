"""Execute a whole-window plan and measure what each stroke actually did.

The press is bounded on the rigid carrier's clearance to the region's pane
surface, never on a bristle reading (cleaning ADR 06). Every waypoint is
recorded with the carrier's pose, the gap it held, and the joint effort against
a free-space baseline taken at the same waypoint, and a stroke is credited only
from those waypoint results (cleaning requirements 8 to 12).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from math import ceil, hypot
from time import perf_counter
from typing import Protocol

import numpy as np
import structlog

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.cleaning import (
    Vec3Tuple,
    WindowFrame,
)
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CreditedStrokeSweep,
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
    WaypointRefusal,
    WindowCleaningResult,
    WindowStrokeResult,
    WindowWaypointResult,
    reward_sequence,
)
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
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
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

_MAST_AXES = (ActuatorId.MAST_YAW, ActuatorId.MAST_ELEVATION, ActuatorId.MAST_EXTENSION)
# The pose a pass opens from: inside the working envelope, so the first stroke
# starts from where the plan re-measures the mast. It is not a support preload;
# the deployed stance carries the pad load.
CLEANING_START_EXTENSION_M = 1.2
CLEANING_START_ELEVATION_RAD = 0.35


class MeasuredMastBackend(Protocol):
    """The measured backend the executor reads and steps."""

    time_step_s: float

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def support_loads_n(self) -> tuple[float, float]: ...

    def set_stabilizers(self, extension_m: float) -> None: ...

    def mast_setpoint_reached(self) -> bool: ...

    def set_parking_brake(self, engaged: bool) -> None: ...

    def set_outrigger_anchor(self, engaged: bool) -> None: ...

    def set_mast_pose(self, *, extension_m: float, elevation_rad: float) -> None: ...

    def brush_center_world_frame(self) -> Vec3Tuple: ...

    def brush_carrier_pose(self) -> BrushCarrierPose: ...

    def engaged_tip_count(self) -> int: ...


def prepare_window_cleaning(
    machine: MeasuredMastBackend, runtime: RuntimeController
) -> None:
    """Anchor the outriggers, open at the pass's starting pose, and enter mast operation.

    The base must be anchored and settled *before* the mast kinematics are
    measured: a free base creeps under the mast's moment, and a calibration
    taken at the unloaded spawn does not describe the parked robot. The starting
    pose puts the mast inside the working envelope so the first stroke begins
    from a pose the plan re-measures. It is not a pad preload: the support load
    comes from the deployed stance, not from a mast pose chosen to make the
    number.
    """
    machine.set_outrigger_anchor(True)
    machine.set_parking_brake(True)
    machine.set_stabilizers(0.3)
    _settle_base(machine, ticks=120)
    machine.set_mast_pose(
        extension_m=CLEANING_START_EXTENSION_M,
        elevation_rad=CLEANING_START_ELEVATION_RAD,
    )
    _settle_base(machine, ticks=400)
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
    runtime.select_control_source(ActuatorCommandAuthority.AUTONOMY)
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
class _Hold:
    """Where one hold left the mast, and whether it was refused."""

    pose: MastJointPose | None
    refusal: WaypointRefusal | None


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
    # Most ticks one correction may spend settling. The boom is four metres long
    # and heavily loaded, so a waypoint step that is not waited out is a lag,
    # not a miss, and must never be folded back into the target depth.
    ticks_per_waypoint: int = 300
    waypoint_spacing_m: float = 0.16
    waypoint_corrections: int = 6
    position_tolerance_m: float = 0.010
    gap_tolerance_m: float = 0.003
    # A joint that moves less than this in one tick has stopped (radians or
    # metres): `0.01 rad/s` or `0.01 m/s` at the 10 ms tick.
    joint_tolerance: float = 1.0e-4
    correction_gain: float = 0.8
    # Near the pane surface: the most one correction presses toward it, and the
    # most it slides across it.
    press_step_m: float = 0.010
    maximum_slide_step_m: float = 0.08
    settle_stall_ticks: int = 10
    # A pose the rigid kinematics cannot put within this of its target is
    # outside the joint travel, not a tracking error.
    reach_tolerance_m: float = 0.02
    # The free-space baseline stands this far past first bristle contact: far
    # enough that no tuft touches, near enough that the boom's own weight
    # loads the joints as it does at the press.
    baseline_clearance_m: float = 0.02
    on_step: Callable[[SimulationRuntimeStateSnapshot], None] | None = None
    on_stroke: Callable[[WindowStrokeResult], None] | None = None

    _sequence_id: int = field(default=0, init=False)
    _ticks: int = field(default=0, init=False)
    _pose: MastJointPose | None = field(default=None, init=False)
    _compression_samples: list[float] = field(default_factory=list, init=False)
    _measured_support_samples: list[float] = field(default_factory=list, init=False)
    _base_speeds: list[float] = field(default_factory=list, init=False)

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
            FrameRegionOutcome(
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
                complete=any(
                    result.credited
                    for stroke, result in zip(plan.strokes, strokes, strict=True)
                    if stroke.contact_region_id == region.region_id
                ),
            )
            for region in self.geometry.frame_regions
        )
        samples = self._compression_samples
        loads = self._measured_support_samples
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
            maximum_compression_m=max(samples, default=0.0),
            mean_compression_m=(sum(samples) / len(samples) if samples else 0.0),
            contact_sample_count=sum(item.contact_waypoint_count for item in strokes),
            maximum_base_speed_m_s=max(self._base_speeds, default=0.0),
            minimum_measured_support_load_n=min(loads, default=0.0),
            maximum_measured_support_load_n=max(loads, default=0.0),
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

    def _run_stroke(self, stroke: CleaningStroke) -> WindowStrokeResult:
        """Baseline the stroke in free space, then press it end to end.

        The baseline pass runs the waypoints in reverse at a clearance past
        first contact, so the pressed pass starts where it ends and every
        pressed waypoint has a free-space effort at nearly the same pose. The
        stroke then lifts off at its last waypoint, so the next stroke never
        starts under load.
        """
        pane_surface_depth_m = self.frame.glass_depth_m + stroke.proud_of_glass_m
        press_gap_m = self.brush.bristle_length_m - self.region_depths.compression_m(
            stroke.contact_region
        )
        free_gap_m = self.brush.bristle_length_m + self.baseline_clearance_m
        waypoints = self._waypoints(stroke.start, stroke.end)
        baselines: dict[int, dict[ActuatorId, float]] = {}
        for index in reversed(range(len(waypoints))):
            held = self._hold(waypoints[index], pane_surface_depth_m, free_gap_m)
            if held.refusal is None:
                baselines[index] = self.machine.observe().joint_efforts
        records: list[WindowWaypointResult] = []
        for index, point in enumerate(waypoints):
            held = self._hold(point, pane_surface_depth_m, press_gap_m)
            records.append(
                self._measure_waypoint(
                    stroke,
                    index,
                    point,
                    pane_surface_depth_m,
                    held,
                    baselines.get(index),
                )
            )
        self._hold(waypoints[-1], pane_surface_depth_m, free_gap_m)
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

    def _hold(
        self, point: PanePoint, pane_surface_depth_m: float, gap_m: float
    ) -> _Hold:
        """Hold the carrier at a gap over one pane point, closed on its pose.

        The error is the carrier's own: its closest point to the region's pane
        surface against the planned point lifted by the gap. Each correction is
        solved from the pose already commanded, never re-seeded.

        The loaded boom sits up to `0.2 m` off the rigid prediction, and that
        offset changes with the pose and with contact, so a full correction
        overshoots. Near the pane surface each correction is therefore bounded:
        toward the pane surface by `press_step_m`, across it by
        `maximum_slide_step_m`, and never so far that the rigid prediction puts
        the carrier closer than `minimum_carrier_clearance_m`. Away from the
        pane surface it is not bounded.
        """
        normal = np.asarray(self.frame.normal, dtype=float)
        surface = np.asarray(
            self.frame.to_world_frame(point.x_m, point.y_m, pane_surface_depth_m),
            dtype=float,
        )
        desired = surface + normal * gap_m
        minimum_m = self.brush.minimum_carrier_clearance_m
        near_m = self.brush.bristle_length_m + self.baseline_clearance_m + 0.01
        for attempt in range(self.waypoint_corrections + 1):
            carrier, clearance = self._carrier(surface)
            if clearance < minimum_m:
                self._move_by(normal * (minimum_m - clearance + gap_m))
                return _Hold(self._pose, WaypointRefusal.CARRIER_CLEARANCE_BOUND)
            error = desired - carrier
            normal_error = float(error @ normal)
            in_plane = error - normal_error * normal
            converged = (
                float(np.linalg.norm(in_plane)) <= self.position_tolerance_m
                and abs(normal_error) <= self.gap_tolerance_m
            )
            if (attempt > 0 and converged) or attempt == self.waypoint_corrections:
                break
            step_normal = self.correction_gain * normal_error
            step_in_plane = self.correction_gain * in_plane
            if clearance + step_normal < near_m:
                step_normal = max(
                    step_normal,
                    -self.press_step_m,
                    minimum_m - clearance,
                )
                length = float(np.linalg.norm(step_in_plane))
                if length > self.maximum_slide_step_m:
                    step_in_plane *= self.maximum_slide_step_m / length
            refusal = self._move_by(step_in_plane + step_normal * normal)
            if refusal is not None:
                return _Hold(self._pose, refusal)
        return _Hold(self._pose, None)

    def _move_by(self, error: np.ndarray) -> WaypointRefusal | None:
        """Move the commanded brush point by `error`, solved locally."""
        if self._pose is None:
            base = np.asarray(self.machine.brush_center_world_frame(), dtype=float)
            seed = None
        else:
            seed = (
                self._pose.yaw_rad,
                self._pose.elevation_rad,
                self._pose.extension_m,
            )
            base = self.kinematics.brush_point(*seed)
        target = base + error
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
            return WaypointRefusal.OUTSIDE_JOINT_TRAVEL
        if not self.envelope.permits(yaw, elevation, extension):
            return WaypointRefusal.OUTSIDE_STROKE_ENVELOPE
        pose = MastJointPose(
            yaw_rad=yaw, elevation_rad=elevation, extension_m=extension
        )
        if not self._send_actuator_command(pose):
            return WaypointRefusal.MECHANISM_REJECTED
        self._pose = pose
        self._settle()
        return None

    def _carrier(self, surface: np.ndarray) -> tuple[np.ndarray, float]:
        point, clearance = self.machine.brush_carrier_pose().closest_point_to_plane(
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
        held: _Hold,
        baseline: dict[ActuatorId, float] | None,
    ) -> WindowWaypointResult:
        snapshot = self.machine.observe()
        surface = np.asarray(
            self.frame.to_world_frame(planned.x_m, planned.y_m, pane_surface_depth_m),
            dtype=float,
        )
        carrier, clearance = self._carrier(surface)
        projected = self.frame.project(
            (float(carrier[0]), float(carrier[1]), float(carrier[2]))
        )
        carrier_point = PanePoint(x_m=projected[0], y_m=projected[1])
        held_compression_m = max(0.0, self.brush.bristle_length_m - clearance)
        compression = snapshot.brush_compression_m
        if held.refusal is None and compression is not None:
            self._compression_samples.append(compression)
        return WindowWaypointResult(
            stroke_index=stroke.stroke_index,
            waypoint_index=index,
            planned=planned,
            simulation_time_s=snapshot.simulation_time_s,
            commanded_pose=held.pose,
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
            accepted=held.refusal is None,
            refusal=held.refusal,
        )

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

    def _settle(self) -> None:
        """Step until the joints stop moving and the head is still.

        A pose whose actuator command has not arrived is measured as a miss,
        and a correction taken on it stacks onto the unfinished move. So the
        settle waits on the measured joints, not on the brush closing on a
        rigid target a sagging boom never reaches. A loaded position servo
        holds short of its actuator command by the load over its gain, so the joints
        are settled when they stop moving, not when they reach the actuator command;
        then the head must stay still for `settle_stall_ticks`.
        """
        previous: dict[ActuatorId, float] | None = None
        still = 0
        for _ in range(self.ticks_per_waypoint):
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
                    return
            else:
                still = 0

    def _mast_safety_inputs(self) -> SafetyInputs:
        snapshot = self.machine.observe()
        left, right = self.machine.support_loads_n()
        self._measured_support_samples.extend((left, right))
        # "Stationary" is the commanded drive-hold value, not a zero measured
        # velocity: a loaded mast creeps the free base by a few centimetres per
        # second. The measured speed is recorded in the run result so the
        # creep is visible rather than silently declared away.
        self._base_speeds.append(
            float(np.hypot(snapshot.chassis_velocity[0], snapshot.chassis_velocity[1]))
        )
        return _measured_safety(self.machine, self.runtime)
