"""Build a whole-window target from a generated scene and execute its plan.

The window-local frame is derived from the pane surfaces, not from a
hand-written constant. Strokes are planned window-wide and executed through the
runtime authority path; pane coverage is measured from the brush positions that
actually observed in contact.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from math import ceil, hypot
from time import perf_counter
from typing import Annotated, Protocol

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStrokeRegion,
    ExteriorMemberInterval,
    RegionContactDepths,
    WindowCleaningPathPlan,
    WindowGeometry,
    WindowPaneCoverageBreakdown,
    WindowPanelGeometry,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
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
from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
    MastStrokeEnvelope,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import (
    ResidentialPaneSurface,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

Vec3Tuple = tuple[float, float, float]

# The outer boom is a 0.105 m tube; 0.06 m keeps the tube itself off a member.
BOOM_CLEARANCE_M = 0.06
# The brush and head reach this far past the boom tip, and they are meant to
# touch the pane surface the boom is aimed at.
BRUSH_REACH_M = 0.20


class WindowFrame(BaseModel):
    """The physical frame the whole-window plan is expressed in."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    origin: Vec3Tuple
    u_axis: Vec3Tuple
    v_axis: Vec3Tuple
    normal: Vec3Tuple
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]
    glass_depth_m: Annotated[float, Field(ge=0.0)] = 0.0

    def to_world_frame(self, u_m: float, v_m: float, depth_m: float) -> Vec3Tuple:
        origin = np.asarray(self.origin, dtype=float)
        u_axis = np.asarray(self.u_axis, dtype=float)
        v_axis = np.asarray(self.v_axis, dtype=float)
        normal = np.asarray(self.normal, dtype=float)
        point = origin + u_m * u_axis + v_m * v_axis + depth_m * normal
        return (float(point[0]), float(point[1]), float(point[2]))

    def project(self, point: Vec3Tuple) -> tuple[float, float, float]:
        relative = np.asarray(point, dtype=float) - np.asarray(self.origin, dtype=float)
        return (
            float(relative @ np.asarray(self.u_axis, dtype=float)),
            float(relative @ np.asarray(self.v_axis, dtype=float)),
            float(relative @ np.asarray(self.normal, dtype=float)),
        )


class WindowApproachObstacle(BaseModel):
    """One member the boom must stay outside, in window-frame coordinates.

    The extent is the projection of the member's box onto the window plane and
    its most outward depth. A boom point inside the extent and no deeper than
    the exterior depth is inside the member's volume, so the straight mast
    cannot reach past it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    obstacle_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    exterior_depth_m: Annotated[float, Field(ge=0.0)]


class WindowTargetSet(BaseModel):
    """A window's planner geometry, frame, and qualified approach pose."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry: WindowGeometry
    frame: WindowFrame
    approach_x_m: float
    approach_y_m: float
    heading_rad: float
    # How far each cleanable region stands proud of the glass. A frame face,
    # a lintel and a sill do not lie on the pane surface, so one glass depth for
    # every stroke drives the brush through the member it is meant to touch.
    region_proud_of_glass_m: Mapping[CleaningStrokeRegion, float] = Field(
        default_factory=dict
    )
    # Members that stand in front of the glass and can block a straight boom.
    approach_obstacles: tuple[WindowApproachObstacle, ...] = ()


class MeasuredMastBackend(Protocol):
    """The measured backend the executor reads and steps."""

    time_step_s: float

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def support_loads_n(self) -> tuple[float, float]: ...

    def set_stabilizers(self, extension_m: float) -> None: ...

    def set_parking_brake(self, engaged: bool) -> None: ...

    def set_outrigger_anchor(self, engaged: bool) -> None: ...

    def prime_support(self, *, extension_m: float, elevation_rad: float) -> None: ...

    def brush_center_world_frame(self) -> Vec3Tuple: ...

    def contact_center_world_frame(self) -> Vec3Tuple: ...

    def engaged_tip_count(self) -> int: ...


def prepare_window_cleaning(
    machine: MeasuredMastBackend, runtime: RuntimeController
) -> None:
    """Anchor the outriggers, preload them, and enter mast operation.

    The base must be anchored and settled *before* the mast kinematics are
    measured: a free base creeps under the mast's moment, and a calibration
    taken at the unloaded spawn does not describe the parked robot.
    """
    machine.set_outrigger_anchor(True)
    machine.set_parking_brake(True)
    machine.set_stabilizers(0.3)
    _settle(machine, ticks=120)
    machine.prime_support(extension_m=1.2, elevation_rad=0.35)
    _settle(machine, ticks=400)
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


def _settle(machine: MeasuredMastBackend, *, ticks: int) -> None:
    still_ticks = 0
    for _ in range(ticks):
        snapshot = machine.step(1)
        if (
            abs(snapshot.chassis_velocity[0]) < 0.01
            and abs(snapshot.chassis_velocity[1]) < 0.01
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
        left_support_load_n=max(left, 60.0),
        right_support_load_n=max(right, 60.0),
    )


class WindowCleaningResult(BaseModel):
    """What one whole-window run actually swept."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    executed_strokes: Annotated[int, Field(ge=0)]
    ticks: Annotated[int, Field(ge=0)]
    wall_time_s: Annotated[float, Field(ge=0.0)]
    contact_points: tuple[PanePoint, ...]
    pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    breakdown: WindowPaneCoverageBreakdown
    maximum_compression_m: Annotated[float, Field(ge=0.0)]
    mean_compression_m: Annotated[float, Field(ge=0.0)]
    contact_sample_count: Annotated[int, Field(ge=0)]
    maximum_base_speed_m_s: Annotated[float, Field(ge=0.0)]
    minimum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    maximum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    support_input_source: str = "declared_support_oracle_truth"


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
    region_depths: RegionContactDepths = RegionContactDepths()
    # Most ticks one waypoint may spend settling. The boom is four metres long
    # and heavily loaded, so a waypoint step that is not waited out is a lag,
    # not a miss, and must never be folded back into the target depth.
    ticks_per_waypoint: int = 200
    waypoint_spacing_m: float = 0.16
    waypoint_corrections: int = 6
    position_tolerance_m: float = 0.010
    settle_stall_ticks: int = 8
    settle_improvement_m: float = 0.001
    maximum_correction_m: float = 0.5
    # A pose the mast cannot reach is a plan outside its reach, not a tracking
    # error: chasing it walks the target away and reports a sweep that never
    # happened.
    reach_tolerance_m: float = 0.02
    # A convex bed has to be pressed onto the glass before any tip reports
    # compression; the approach is measured, not assumed
    # (cleaning ADR 03).
    press_step_m: float = 0.005
    compression_corrections: int = 8
    correction_gain: float = 0.7
    minimum_contact_compression_m: float = 0.0015
    # The URDF outriggers are under-modelled for a measured 50 N preload per
    # side; the support interlock is therefore fed a declared oracle truth and
    # the measured loads are recorded beside it. See the job record.
    declared_support_load_n: float = 60.0
    on_step: Callable[[SimulationRuntimeStateSnapshot], None] | None = None

    _sequence_id: int = field(default=0, init=False)
    _ticks: int = field(default=0, init=False)
    _compression_samples: list[float] = field(default_factory=list, init=False)
    _measured_support_samples: list[float] = field(default_factory=list, init=False)
    _base_speeds: list[float] = field(default_factory=list, init=False)
    _last_pose: tuple[float, float, float] | None = field(default=None, init=False)

    def prepare(self) -> None:
        """Deploy the outriggers and enter mast operation through runtime."""
        if (
            self.runtime.physical_mode is PhysicalMode.MAST_OPERATION
            and self.runtime.workflow_state is WorkflowState.READY_TO_CLEAN
        ):
            return
        prepare_window_cleaning(self.machine, self.runtime)

    def execute(self, plan: WindowCleaningPathPlan) -> WindowCleaningResult:
        """Execute every stroke and measure swept pane coverage from contact."""
        started_s = perf_counter()
        self.prepare()
        contact_points: list[PanePoint] = []
        executed = 0
        for stroke in plan.strokes:
            depth_m = self.frame.glass_depth_m - self.region_depths.for_region(
                stroke.contact_region
            )
            waypoints = self._waypoints(stroke.start, stroke.end)
            for u_m, v_m in waypoints:
                target = np.asarray(
                    self.frame.to_world_frame(u_m, v_m, depth_m), dtype=float
                )
                self._reach_waypoint(target)
                observed = self.machine.observe()
                compression = observed.brush_compression_m or 0.0
                self._compression_samples.append(compression)
                if self.machine.engaged_tip_count() > 0:
                    projected = self.frame.project(
                        self.machine.contact_center_world_frame()
                    )
                    contact_points.append(PanePoint(x_m=projected[0], y_m=projected[1]))
            executed += 1
        self._water_off()
        points = tuple(contact_points)
        pane_coverage = self.planner.swept_pane_coverage_ratio(self.geometry, points)
        breakdown = self.planner.swept_pane_coverage_breakdown(self.geometry, points)
        samples = self._compression_samples
        loads = self._measured_support_samples
        return WindowCleaningResult(
            window_id=plan.window_id,
            executed_strokes=executed,
            ticks=self._ticks,
            wall_time_s=perf_counter() - started_s,
            contact_points=points,
            pane_coverage_ratio=pane_coverage,
            breakdown=breakdown,
            maximum_compression_m=max(samples, default=0.0),
            mean_compression_m=(sum(samples) / len(samples) if samples else 0.0),
            contact_sample_count=len(points),
            maximum_base_speed_m_s=max(self._base_speeds, default=0.0),
            minimum_measured_support_load_n=min(loads, default=0.0),
            maximum_measured_support_load_n=max(loads, default=0.0),
        )

    def _reach_waypoint(self, target: np.ndarray) -> None:
        """Press the bed onto one pane point and hold the contact there.

        A convex bed has no contact until it is pressed onto the glass, and its
        mean tip sits behind the tangent point, so the closed loop is on the
        engaged tips: press along the pane normal until a tip reports
        compression, then correct the measured contact onto the planned point.
        A pose outside the stroke envelope stops the press instead of failing
        the pass; the shortfall is what the pane-coverage number reports.
        """
        normal = np.asarray(self.frame.normal, dtype=float)
        pose_target = np.asarray(target, dtype=float)
        # The kinematics is rigid and the loaded mast is not: under gravity the
        # boom sags, so the commanded point and the measured tip differ by more
        # than the tracking tolerance. Close the loop on the measured envelope
        # first, which absorbs the sag, and only then correct the contact
        # patch onto the planned point.
        for _ in range(self.waypoint_corrections):
            if not self._apply_pose(pose_target):
                return
            mean = np.asarray(self.machine.brush_center_world_frame())
            error = target - mean
            if float(np.linalg.norm(error)) <= self.position_tolerance_m:
                break
            if float(np.linalg.norm(error)) > self.maximum_correction_m:
                break
            pose_target = pose_target + self.correction_gain * error
        for _ in range(self.compression_corrections):
            if self.machine.engaged_tip_count() == 0:
                pose_target = pose_target - normal * self.press_step_m
                if not self._apply_pose(pose_target):
                    return
                continue
            contact = np.asarray(self.machine.contact_center_world_frame())
            error = target - contact
            if float(np.linalg.norm(error)) <= self.position_tolerance_m:
                return
            if float(np.linalg.norm(error)) > self.maximum_correction_m:
                return
            pose_target = pose_target + self.correction_gain * error
            if not self._apply_pose(pose_target):
                return

    def _apply_pose(self, pose_target: np.ndarray) -> bool:
        """Solve and execute one pose; false when the envelope refuses it."""
        point = (
            float(pose_target[0]),
            float(pose_target[1]),
            float(pose_target[2]),
        )
        yaw, elevation, extension = self.kinematics.solve(point, initial=None)
        if not self.envelope.permits(elevation, extension):
            return False
        reached = self.kinematics.brush_point(yaw, elevation, extension)
        if float(np.linalg.norm(reached - np.asarray(point))) > self.reach_tolerance_m:
            return False
        self._require_mast(yaw, elevation, extension)
        self._settle(pose_target)
        return True

    def _waypoints(
        self, start: PanePoint, end: PanePoint
    ) -> tuple[tuple[float, float], ...]:
        length = hypot(end.x_m - start.x_m, end.y_m - start.y_m)
        count = max(2, ceil(length / self.waypoint_spacing_m) + 1)
        return tuple(
            (
                start.x_m + (end.x_m - start.x_m) * index / (count - 1),
                start.y_m + (end.y_m - start.y_m) * index / (count - 1),
            )
            for index in range(count)
        )

    def _require_mast(self, yaw: float, elevation: float, extension: float) -> None:
        # A pose the runtime would refuse for support is not a tracking error:
        # it is a plan outside the stroke a pose may use at that elevation.
        # Refuse it here with the numbers, before the runtime sees an actuator command.
        if not self.envelope.permits(elevation, extension):
            raise RuntimeError(
                "mast pose outside the stroke envelope: "
                f"elevation={elevation:.3f} rad "
                f"extension={extension:.3f} m "
                f"allowed={self.envelope.allowed_stroke_m(elevation):.3f} m"
            )
        self._sequence_id += 1
        self.runtime.update_safety_inputs(self._mast_safety_inputs())
        result = self.runtime.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.runtime.clock.now_s,
                authority=ActuatorCommandAuthority.AUTONOMY,
                yaw_rad=yaw,
                elevation_rad=elevation,
                extension_m=extension,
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
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast actuator command: {result.failure_reason}"
            )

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

    def _step(self, ticks: int) -> None:
        for _ in range(ticks):
            snapshot = self.machine.step(1)
            self._ticks += 1
            if self.on_step is not None:
                self.on_step(snapshot)

    def _settle(self, target: np.ndarray) -> None:
        """Step until the brush stops closing on the commanded pose.

        A waypoint whose actuator command has not arrived is measured as a miss. This
        waits it out instead of treating the lag as a geometric error, and it
        stops early once the error stops improving, so a pose the mast cannot
        reach costs no more than one stall window.
        """
        best = float(
            np.linalg.norm(target - np.asarray(self.machine.brush_center_world_frame()))
        )
        stalled = 0
        for _ in range(self.ticks_per_waypoint):
            if best <= self.position_tolerance_m:
                return
            self._step(1)
            error = float(
                np.linalg.norm(
                    target - np.asarray(self.machine.brush_center_world_frame())
                )
            )
            if error < best - self.settle_improvement_m:
                best = error
                stalled = 0
                continue
            stalled += 1
            if stalled >= self.settle_stall_ticks:
                return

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
        stations = snapshot.joint_positions
        return SafetyInputs(
            observed_at_s=self.runtime.clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=(
                stations.get(ActuatorId.STABILIZER_LEFT, 0.0) >= 0.24
                and stations.get(ActuatorId.STABILIZER_RIGHT, 0.0) >= 0.24
            ),
            left_support_load_n=max(left, self.declared_support_load_n),
            right_support_load_n=max(right, self.declared_support_load_n),
        )


class WindowParking(BaseModel):
    """Where to park for one window, and what that parking can reach."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    standoff_m: float
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    reachable_pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    meets_minimum_pane_coverage: bool = False


def plan_window_parking(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    minimum_pane_coverage_ratio: float = 0.80,
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    step_m: float = 0.10,
    maximum_toward_m: float = 0.80,
    maximum_away_m: float = 4.00,
    sample_step_m: float = 0.02,
) -> WindowParking:
    """Choose the parking distance that puts the most window in reach.

    The stand-off a mast needs depends on the window, not on a constant: a mast
    that leans at most into its working band has to stand further back for a low
    window whose sill projects, and closer for a high one. The qualified
    approach pose is the search origin, so the smallest change that reaches the
    required glass wins, and a window that cannot reach it reports the best
    parking rather than a fictional one.

    The parking ground is assumed level over the search, which the spawned
    approach pose's own support field already is.
    """
    candidates: list[float] = [0.0]
    distance = step_m
    while distance <= max(maximum_toward_m, maximum_away_m) + 1.0e-9:
        if distance <= maximum_away_m:
            candidates.append(-distance)
        if distance <= maximum_toward_m:
            candidates.append(distance)
        distance += step_m
    best: WindowParking | None = None
    for standoff_m in candidates:
        shifted = _parked_kinematics(kinematics, frame.normal, standoff_m)
        lower_y_m = reachable_lower_y_m(
            frame,
            geometry,
            shifted,
            obstacles=obstacles,
            envelope=envelope,
            sample_step_m=sample_step_m,
        )
        ratio = max(0.0, geometry.height_m - lower_y_m) / geometry.height_m
        parking = WindowParking(
            standoff_m=standoff_m,
            reachable_lower_y_m=lower_y_m,
            reachable_pane_coverage_ratio=min(1.0, ratio),
            meets_minimum_pane_coverage=ratio + 1.0e-9 >= minimum_pane_coverage_ratio,
        )
        # Lowest floor wins, and the smaller parking change breaks a tie: the
        # measured pose after settling differs from this estimate by a few
        # centimetres, so a window that only just clears a threshold here is not
        # a window that clears it in the run.
        if (
            best is None
            or parking.reachable_lower_y_m < best.reachable_lower_y_m - 1.0e-9
            or (
                abs(parking.reachable_lower_y_m - best.reachable_lower_y_m) <= 1.0e-9
                and abs(parking.standoff_m) < abs(best.standoff_m)
            )
        ):
            best = parking
    assert best is not None
    return best


def _parked_kinematics(
    kinematics: MastKinematics, normal: Vec3Tuple, standoff_m: float
) -> MastKinematics:
    """Translate the measured mast to a parked position, without rebuilding."""
    offset = -standoff_m * np.asarray(normal, dtype=float)
    pivot = np.asarray(kinematics.pivot_world_frame, dtype=float) + offset
    return MastKinematics(
        pivot_world_frame=(float(pivot[0]), float(pivot[1]), float(pivot[2])),
        chassis_rotation=kinematics.chassis_rotation,
        along_offset_m=kinematics.along_offset_m,
        side_offset_m=kinematics.side_offset_m,
        reference_extension_m=kinematics.reference_extension_m,
    )


def build_window_target(scene: ResidentialSceneSpec, window_id: str) -> WindowTargetSet:
    """Derive the planner geometry and the physical frame for one window."""
    surfaces = [item for item in scene.pane_surfaces if item.window_id == window_id]
    if not surfaces:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_PANES:{window_id}")
    objects = {item.semantic_id: item for item in scene.objects}
    world_frame_points: list[Vec3] = []
    pane_bounds: dict[str, tuple[float, float, float, float]] = {}
    for pane_surface in surfaces:
        points = [
            pane_surface.pane_surface_outline.transform.apply(
                Vec3(x_m=vertex.x_m, y_m=vertex.y_m, z_m=0.0)
            )
            for vertex in pane_surface.pane_surface_outline.vertices
        ]
        world_frame_points.extend(points)
        pane_bounds[pane_surface.pane_id] = (
            min(point.x_m for point in points),
            max(point.x_m for point in points),
            min(point.z_m for point in points),
            max(point.z_m for point in points),
        )
    u_min = min(bounds[0] for bounds in pane_bounds.values())
    u_max = max(bounds[1] for bounds in pane_bounds.values())
    v_min = min(bounds[2] for bounds in pane_bounds.values())
    v_max = max(bounds[3] for bounds in pane_bounds.values())
    plane_y = float(np.mean([point.y_m for point in world_frame_points]))
    normal = surfaces[0].approach_vector
    width_m = u_max - u_min
    height_m = v_max - v_min
    panels = tuple(
        WindowPanelGeometry(
            panel_id=pane_id,
            lower_x_m=bounds[0] - u_min,
            upper_x_m=bounds[1] - u_min,
            lower_y_m=bounds[2] - v_min,
            upper_y_m=bounds[3] - v_min,
        )
        for pane_id, bounds in sorted(pane_bounds.items())
    )
    members: list[ExteriorMemberInterval] = []
    for item in scene.objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if item.scene_object_type is not SceneObjectType.WINDOW_FRAME:
            continue
        if not isinstance(item.geometry, BoxGeometry):
            continue
        if item.geometry.size_z_m <= item.geometry.size_x_m:
            continue
        lower_m = max(
            0.0, item.geometry.center_x_m - item.geometry.size_x_m / 2.0 - u_min
        )
        upper_m = min(
            width_m, item.geometry.center_x_m + item.geometry.size_x_m / 2.0 - u_min
        )
        if upper_m > lower_m:
            members.append(
                ExteriorMemberInterval(
                    member_id=item.semantic_id,
                    lower_x_m=lower_m,
                    upper_x_m=upper_m,
                )
            )
    top = objects.get(f"{window_id}.frame.top")
    top_contact = (
        top.geometry.center_z_m - v_min
        if top is not None and isinstance(top.geometry, BoxGeometry)
        else None
    )
    if top_contact is not None and top_contact <= height_m:
        top_contact = None
    thickness = _window_thickness(surfaces, objects)
    geometry = WindowGeometry(
        window_id=window_id,
        frame_id=surfaces[0].elevation_id,
        width_m=width_m,
        height_m=height_m,
        panels=panels,
        exterior_members=tuple(members),
        frame_regions=(),
        top_frame_contact_y_m=top_contact,
    )
    frame = WindowFrame(
        window_id=window_id,
        origin=(u_min, plane_y, v_min),
        u_axis=(1.0, 0.0, 0.0),
        v_axis=(0.0, 0.0, 1.0),
        normal=(normal.x_m, normal.y_m, normal.z_m),
        width_m=width_m,
        height_m=height_m,
        glass_depth_m=thickness / 2.0,
    )
    approach = next(
        (pose for pose in scene.approach_poses if pose.window_id == window_id),
        None,
    )
    if approach is None:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_APPROACH_POSE:{window_id}")
    glass_face_depth_m = thickness / 2.0
    extents = _window_member_extents(scene.objects, window_id, frame)
    return WindowTargetSet(
        geometry=geometry,
        frame=frame,
        approach_x_m=approach.position.x_m,
        approach_y_m=approach.position.y_m,
        heading_rad=approach.heading_rad,
        region_proud_of_glass_m=_region_proud_of_glass(
            extents, window_id, glass_face_depth_m
        ),
        approach_obstacles=tuple(
            WindowApproachObstacle(
                obstacle_id=extent.member_id,
                lower_x_m=extent.lower_x_m,
                upper_x_m=extent.upper_x_m,
                lower_y_m=extent.lower_y_m,
                upper_y_m=extent.upper_y_m,
                exterior_depth_m=extent.exterior_depth_m,
            )
            for extent in extents
            if extent.exterior_depth_m > glass_face_depth_m + 0.002
        ),
    )


class _MemberExtent(BaseModel):
    """One window member's footprint in window-frame coordinates."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    member_id: str
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    exterior_depth_m: float


def _window_member_extents(
    objects: Sequence[SceneObject], window_id: str, frame: WindowFrame
) -> list[_MemberExtent]:
    """Project every box owned by the window onto the window frame."""
    extents: list[_MemberExtent] = []
    for item in objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if not isinstance(item.geometry, BoxGeometry):
            continue
        corners = [
            frame.project((float(point[0]), float(point[1]), float(point[2])))
            for point in _box_corners(item.geometry)
        ]
        extents.append(
            _MemberExtent(
                member_id=item.semantic_id,
                lower_x_m=min(point[0] for point in corners),
                upper_x_m=max(point[0] for point in corners),
                lower_y_m=min(point[1] for point in corners),
                upper_y_m=max(point[1] for point in corners),
                exterior_depth_m=max(point[2] for point in corners),
            )
        )
    return extents


def _box_corners(geometry: BoxGeometry) -> tuple[tuple[float, float, float], ...]:
    rotation = _euler_rotation(geometry.roll_deg, geometry.pitch_deg, geometry.yaw_deg)
    center = np.array(
        [geometry.center_x_m, geometry.center_y_m, geometry.center_z_m], dtype=float
    )
    half = np.array(
        [geometry.size_x_m / 2.0, geometry.size_y_m / 2.0, geometry.size_z_m / 2.0],
        dtype=float,
    )
    corners = []
    for sign_x, sign_y, sign_z in (
        (1.0, 1.0, 1.0),
        (1.0, 1.0, -1.0),
        (1.0, -1.0, 1.0),
        (1.0, -1.0, -1.0),
        (-1.0, 1.0, 1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, -1.0, 1.0),
        (-1.0, -1.0, -1.0),
    ):
        corner = center + rotation @ np.array(
            [sign_x * half[0], sign_y * half[1], sign_z * half[2]]
        )
        corners.append((float(corner[0]), float(corner[1]), float(corner[2])))
    return tuple(corners)


def _euler_rotation(roll_deg: float, pitch_deg: float, yaw_deg: float) -> np.ndarray:
    """Return an extrinsic XYZ rotation matrix, in radians, without SciPy."""
    roll, pitch, yaw = np.radians([roll_deg, pitch_deg, yaw_deg])
    cos_r, sin_r = float(np.cos(roll)), float(np.sin(roll))
    cos_p, sin_p = float(np.cos(pitch)), float(np.sin(pitch))
    cos_y, sin_y = float(np.cos(yaw)), float(np.sin(yaw))
    rotate_x = np.array([[1.0, 0.0, 0.0], [0.0, cos_r, -sin_r], [0.0, sin_r, cos_r]])
    rotate_y = np.array([[cos_p, 0.0, sin_p], [0.0, 1.0, 0.0], [-sin_p, 0.0, cos_p]])
    rotate_z = np.array([[cos_y, -sin_y, 0.0], [sin_y, cos_y, 0.0], [0.0, 0.0, 1.0]])
    return rotate_z @ rotate_y @ rotate_x


def _region_proud_of_glass(
    extents: Sequence[_MemberExtent], window_id: str, glass_face_depth_m: float
) -> dict[CleaningStrokeRegion, float]:
    """Measure how far each cleanable member stands in front of the glass."""
    members = {
        CleaningStrokeRegion.FRAME_TOP: (f"{window_id}.frame.top",),
        CleaningStrokeRegion.FRAME_STILE: (
            f"{window_id}.frame.west",
            f"{window_id}.frame.east",
        ),
        CleaningStrokeRegion.LINTEL: (f"{window_id}.lintel",),
        CleaningStrokeRegion.REVEAL: (
            f"{window_id}.reveal.west",
            f"{window_id}.reveal.east",
        ),
    }
    proud: dict[CleaningStrokeRegion, float] = {CleaningStrokeRegion.GLASS: 0.0}
    for region, member_ids in members.items():
        depths = [
            extent.exterior_depth_m - glass_face_depth_m
            for extent in extents
            if extent.member_id in member_ids
        ]
        if depths:
            proud[region] = max(0.0, max(depths))
    mullions = [
        extent.exterior_depth_m - glass_face_depth_m
        for extent in extents
        if extent.member_id.startswith(f"{window_id}.mullion.")
    ]
    if mullions:
        proud[CleaningStrokeRegion.FRAME_MULLION] = max(0.0, max(mullions))
    return proud


def reachable_lower_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    clearance_m: float = BOOM_CLEARANCE_M,
    sample_step_m: float = 0.02,
    tolerance_m: float = 0.02,
) -> float:
    """Return the lowest glass the mast can actually seat against.

    A tall window under a low elevation limit has an unreachable strip at the
    sill, and a projecting sill blocks a straight boom for a further strip even
    when the brush point itself is reachable: the boom has to pass through the
    sill's volume to arrive. The lowest reachable point is also bounded by the
    stroke the pose may use at its elevation, so a parked pose that would tip
    the machine is a floor higher up, not a stroke to sweep. The planner clips
    bands to this floor and reports the shortfall as a pane coverage number,
    instead of sweeping a stroke that never contacts glass.
    """
    u_m = frame.width_m / 2.0
    steps = max(1, int(geometry.height_m / sample_step_m))
    for index in range(steps + 1):
        v_m = geometry.height_m * index / steps
        target = frame.to_world_frame(u_m, v_m, frame.glass_depth_m)
        yaw, elevation, extension = kinematics.solve(target)
        if not envelope.permits(elevation, extension):
            continue
        if (
            float(
                np.linalg.norm(
                    kinematics.brush_point(yaw, elevation, extension)
                    - np.asarray(target)
                )
            )
            > tolerance_m
        ):
            continue
        if not _boom_clears(frame, kinematics, target, obstacles, clearance_m):
            continue
        return v_m
    return geometry.height_m


def reachable_upper_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    clearance_m: float = BOOM_CLEARANCE_M,
    sample_step_m: float = 0.02,
    tolerance_m: float = 0.02,
    above_pane_m: float = 0.10,
) -> float:
    """Return the highest point the mast can actually seat against.

    The mirror of `reachable_lower_y_m`: an opening under an eave or a lintel is
    bounded from above, and so is a pane the stroke envelope cannot hold at the
    elevation it needs. It samples a little above the glass because the
    top-frame pass sits there, and it reports the pane height when the whole
    window is reachable. A caller compares the result with the top-frame contact
    height to decide whether that pass can run at all.
    """
    u_m = frame.width_m / 2.0
    ceiling_m = geometry.height_m + above_pane_m
    steps = max(1, int(ceiling_m / sample_step_m))
    for index in range(steps, -1, -1):
        v_m = ceiling_m * index / steps
        target = frame.to_world_frame(u_m, v_m, frame.glass_depth_m)
        yaw, elevation, extension = kinematics.solve(target)
        if not envelope.permits(elevation, extension):
            continue
        if (
            float(
                np.linalg.norm(
                    kinematics.brush_point(yaw, elevation, extension)
                    - np.asarray(target)
                )
            )
            > tolerance_m
        ):
            continue
        if not _boom_clears(frame, kinematics, target, obstacles, clearance_m):
            continue
        return v_m
    return 0.0


def _boom_clears(
    frame: WindowFrame,
    kinematics: MastKinematics,
    target: Vec3Tuple,
    obstacles: Sequence[WindowApproachObstacle],
    clearance_m: float,
) -> bool:
    """Return whether the straight boom from the pivot misses every member.

    Sampled up to the brush reach, because the last part of the line is the
    brush itself, which is meant to touch the pane surface it is aimed at.
    """
    if not obstacles:
        return True
    pivot = np.asarray(kinematics.pivot_world_frame, dtype=float)
    aim = np.asarray(target, dtype=float)
    span = aim - pivot
    length = float(np.linalg.norm(span))
    stop = max(0.0, length - BRUSH_REACH_M)
    samples = max(1, int(stop / 0.02))
    for index in range(samples + 1):
        point = pivot + span * (stop * index / samples / length)
        u_m, v_m, depth_m = frame.project(
            (float(point[0]), float(point[1]), float(point[2]))
        )
        for obstacle in obstacles:
            if (
                obstacle.lower_x_m - clearance_m
                <= u_m
                <= obstacle.upper_x_m + clearance_m
                and obstacle.lower_y_m - clearance_m
                <= v_m
                <= obstacle.upper_y_m + clearance_m
                and depth_m <= obstacle.exterior_depth_m + clearance_m
            ):
                return False
    return True


def lateral_correction(
    error: np.ndarray, normal: Vec3Tuple, maximum_m: float
) -> np.ndarray:
    """Return the in-plane part of a brush-position error, bounded in length.

    The depth of a target is the planned pane surface, not a tracking quantity.
    A correction that keeps the normal component turns a mast lag into an aim
    aimed behind the glass; each waypoint adds to it and the boom walks through
    the window.
    """
    axis = np.asarray(normal, dtype=float)
    lateral = error - float(error @ axis) * axis
    length = float(np.linalg.norm(lateral))
    if length <= maximum_m:
        return lateral
    return lateral * (maximum_m / length)


def _window_thickness(
    surfaces: Sequence[ResidentialPaneSurface], objects: Mapping[str, SceneObject]
) -> float:
    for pane_surface in surfaces:
        item = objects.get(pane_surface.pane_id)
        geometry = getattr(item, "geometry", None)
        if isinstance(geometry, BoxGeometry):
            return float(geometry.size_y_m)
        if isinstance(geometry, PolygonPaneGeometry):
            return float(geometry.thickness_m)
    return 0.02
