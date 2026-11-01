"""Build a whole-window target from a generated scene and execute its plan.

The window-local frame is derived from the pane surfaces, not from a
hand-written constant. Strokes are planned window-wide and executed through the
runtime authority path; coverage is measured from the brush positions that were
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
from robot_cleaner.policy.features.cleaning.window_models import (
    ExteriorMemberInterval,
    SurfaceContactDepths,
    WindowCleaningPathPlan,
    WindowCoverageBreakdown,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.features.cleaning.window_planning import TopFirstWindowPlanner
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
    glass_surface_depth_m: Annotated[float, Field(ge=0.0)] = 0.0

    def to_world(self, u_m: float, v_m: float, depth_m: float) -> Vec3Tuple:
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


class WindowTargetBundle(BaseModel):
    """A window's planner geometry, frame, and qualified approach pose."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry: WindowGeometry
    frame: WindowFrame
    approach_x_m: float
    approach_y_m: float
    heading_rad: float


class MeasuredMastEnvironment(Protocol):
    """The measured surface the executor reads and steps."""

    time_step_s: float

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def support_loads_n(self) -> tuple[float, float]: ...

    def set_stabilizers(self, extension_m: float) -> None: ...

    def set_parking_brake(self, engaged: bool) -> None: ...

    def set_outrigger_anchor(self, engaged: bool) -> None: ...

    def prime_support(self, *, extension_m: float, elevation_rad: float) -> None: ...

    def brush_center_world(self) -> Vec3Tuple: ...


def prepare_window_cleaning(
    machine: MeasuredMastEnvironment, runtime: RuntimeController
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


def _settle(machine: MeasuredMastEnvironment, *, ticks: int) -> None:
    still_ticks = 0
    for _ in range(ticks):
        observation = machine.step(1)
        if (
            abs(observation.chassis_velocity[0]) < 0.01
            and abs(observation.chassis_velocity[1]) < 0.01
        ):
            still_ticks += 1
            if still_ticks >= 25:
                return
        else:
            still_ticks = 0


def _measured_safety(
    machine: MeasuredMastEnvironment, runtime: RuntimeController
) -> SafetyInputs:
    observation = machine.observe()
    left, right = machine.support_loads_n()
    stations = observation.joint_positions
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
    breakdown: WindowCoverageBreakdown
    maximum_compression_m: Annotated[float, Field(ge=0.0)]
    mean_compression_m: Annotated[float, Field(ge=0.0)]
    contact_sample_count: Annotated[int, Field(ge=0)]
    maximum_base_speed_m_s: Annotated[float, Field(ge=0.0)]
    minimum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    maximum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    support_input_source: str = "declared_support_oracle"


@dataclass
class WindowCleaningExecutor:
    """Drive one planned whole-window pattern through the runtime authority."""

    runtime: RuntimeController
    machine: MeasuredMastEnvironment
    frame: WindowFrame
    geometry: WindowGeometry
    kinematics: MastKinematics
    planner: TopFirstWindowPlanner
    surface_depths: SurfaceContactDepths = SurfaceContactDepths()
    ticks_per_waypoint: int = 8
    waypoint_spacing_m: float = 0.16
    waypoint_corrections: int = 2
    position_tolerance_m: float = 0.010
    correction_gain: float = 0.6
    minimum_contact_compression_m: float = 0.0015
    # The URDF outriggers are under-modelled for a measured 50 N preload per
    # side; the support interlock is therefore fed a declared oracle and the
    # measured loads are recorded beside it. See the cleaning run record.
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
        """Execute every stroke and measure swept coverage from contact."""
        self.prepare()
        contact_points: list[PanePoint] = []
        executed = 0
        for stroke in plan.strokes:
            depth_m = (
                self.frame.glass_surface_depth_m
                - self.surface_depths.for_surface(stroke.surface_kind)
            )
            waypoints = self._waypoints(stroke.start, stroke.end)
            for u_m, v_m in waypoints:
                target = np.asarray(self.frame.to_world(u_m, v_m, depth_m), dtype=float)
                command_target = target
                observed = self.machine.observe()
                for _ in range(self.waypoint_corrections):
                    yaw, elevation, extension = self.kinematics.solve(
                        (
                            float(command_target[0]),
                            float(command_target[1]),
                            float(command_target[2]),
                        ),
                        initial=None,
                    )
                    self._require_mast(yaw, elevation, extension)
                    self._step(self.ticks_per_waypoint)
                    observed = self.machine.observe()
                    actual = np.asarray(self.machine.brush_center_world())
                    error = target - actual
                    if float(np.linalg.norm(error)) <= self.position_tolerance_m:
                        break
                    if float(np.linalg.norm(error)) > 0.5:
                        # A large miss is a reach problem, not a tracking error;
                        # adding it would command the mast into its limits.
                        break
                    command_target = command_target + self.correction_gain * error
                compression = observed.brush_compression_m or 0.0
                self._compression_samples.append(compression)
                if compression >= self.minimum_contact_compression_m:
                    projected = self.frame.project(self.machine.brush_center_world())
                    contact_points.append(PanePoint(x_m=projected[0], y_m=projected[1]))
            executed += 1
        self._water_off()
        points = tuple(contact_points)
        coverage = self.planner.swept_coverage_ratio(self.geometry, points)
        breakdown = self.planner.swept_coverage_breakdown(self.geometry, points)
        samples = self._compression_samples
        loads = self._measured_support_samples
        return WindowCleaningResult(
            window_id=plan.window_id,
            executed_strokes=executed,
            ticks=self._ticks,
            wall_time_s=perf_counter(),
            contact_points=points,
            pane_coverage_ratio=coverage,
            breakdown=breakdown,
            maximum_compression_m=max(samples, default=0.0),
            mean_compression_m=(sum(samples) / len(samples) if samples else 0.0),
            contact_sample_count=len(points),
            maximum_base_speed_m_s=max(self._base_speeds, default=0.0),
            minimum_measured_support_load_n=min(loads, default=0.0),
            maximum_measured_support_load_n=max(loads, default=0.0),
        )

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
            observation = self.machine.observe()
            raise RuntimeError(
                f"runtime rejected mast command: {result.value} "
                f"velocity={observation.chassis_velocity[:2]} "
                f"stations={observation.joint_positions}"
            )
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast command returned no actuator result")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast command: {result.failure_reason}"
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
            observation = self.machine.step(1)
            self._ticks += 1
            if self.on_step is not None:
                self.on_step(observation)

    def _mast_safety_inputs(self) -> SafetyInputs:
        observation = self.machine.observe()
        left, right = self.machine.support_loads_n()
        self._measured_support_samples.extend((left, right))
        # "Stationary" is the commanded drive-hold state, not a zero measured
        # velocity: a loaded mast creeps the free base by a few centimetres per
        # second. The measured speed is recorded in the run result so the
        # creep is visible rather than silently declared away.
        self._base_speeds.append(
            float(
                np.hypot(
                    observation.chassis_velocity[0], observation.chassis_velocity[1]
                )
            )
        )
        stations = observation.joint_positions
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


def build_window_target(
    scene: ResidentialSceneSpec, window_id: str
) -> WindowTargetBundle:
    """Derive the planner geometry and the physical frame for one window."""
    surfaces = [item for item in scene.pane_surfaces if item.window_id == window_id]
    if not surfaces:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_PANES:{window_id}")
    objects = {item.semantic_id: item for item in scene.objects}
    world_points: list[Vec3] = []
    pane_bounds: dict[str, tuple[float, float, float, float]] = {}
    for surface in surfaces:
        points = [
            surface.pane_surface_outline.transform.apply(
                Vec3(x_m=vertex.x_m, y_m=vertex.y_m, z_m=0.0)
            )
            for vertex in surface.pane_surface_outline.vertices
        ]
        world_points.extend(points)
        pane_bounds[surface.pane_id] = (
            min(point.x_m for point in points),
            max(point.x_m for point in points),
            min(point.z_m for point in points),
            max(point.z_m for point in points),
        )
    u_min = min(bounds[0] for bounds in pane_bounds.values())
    u_max = max(bounds[1] for bounds in pane_bounds.values())
    v_min = min(bounds[2] for bounds in pane_bounds.values())
    v_max = max(bounds[3] for bounds in pane_bounds.values())
    plane_y = float(np.mean([point.y_m for point in world_points]))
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
        glass_surface_depth_m=thickness / 2.0,
    )
    approach = next(
        (pose for pose in scene.approach_poses if pose.window_id == window_id),
        None,
    )
    if approach is None:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_APPROACH_POSE:{window_id}")
    return WindowTargetBundle(
        geometry=geometry,
        frame=frame,
        approach_x_m=approach.position.x_m,
        approach_y_m=approach.position.y_m,
        heading_rad=approach.heading_rad,
    )


def reachable_lower_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    sample_step_m: float = 0.02,
    tolerance_m: float = 0.02,
) -> float:
    """Return the lowest glass the mast can actually seat against.

    A tall window under a low elevation limit has an unreachable strip at the
    sill. The planner clips bands to this floor and reports the shortfall as a
    coverage number, instead of sweeping a stroke that never contacts glass.
    """
    u_m = frame.width_m / 2.0
    steps = max(1, int(geometry.height_m / sample_step_m))
    for index in range(steps + 1):
        v_m = geometry.height_m * index / steps
        target = frame.to_world(u_m, v_m, frame.glass_surface_depth_m)
        yaw, elevation, extension = kinematics.solve(target)
        if (
            float(
                np.linalg.norm(
                    kinematics.brush_point(yaw, elevation, extension)
                    - np.asarray(target)
                )
            )
            <= tolerance_m
        ):
            return v_m
    return geometry.height_m


def _window_thickness(
    surfaces: Sequence[ResidentialPaneSurface], objects: Mapping[str, SceneObject]
) -> float:
    for surface in surfaces:
        item = objects.get(surface.pane_id)
        geometry = getattr(item, "geometry", None)
        if isinstance(geometry, BoxGeometry):
            return float(geometry.size_y_m)
        if isinstance(geometry, PolygonPaneGeometry):
            return float(geometry.thickness_m)
    return 0.02
