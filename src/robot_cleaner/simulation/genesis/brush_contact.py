"""Focused Genesis proof for the one coarse attached PBD cleaning brush."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import asin, atan2, cos, degrees, isfinite, pi, sin, sqrt
from statistics import fmean
from typing import Protocol, cast

from robot_cleaner.simulation.genesis.articulation_motion import (
    ArticulationParameters,
    move_towards,
)
from robot_cleaner.simulation.genesis.environment import (
    _float_list,
    _float_matrix,
    _TensorLike,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.wheel_motion import WHEEL_JOINT_NAMES


class BrushCapabilityMode(StrEnum):
    """Whether the scene carries cleaning-contact physics."""

    VISUAL_ONLY = "visual_only"
    SOFT_CONTACT = "soft_contact"


@dataclass(frozen=True)
class BrushParameters:
    """Versioned R4 geometry, PBD, contact, timing, and acceptance inputs."""

    revision: str = "m3-r4-pbd-brush-v1"
    seed: int = 41
    timestep_s: float = 0.01
    particle_size_m: float = 0.025
    brush_size_m: tuple[float, float, float] = (0.060, 0.380, 0.120)
    brush_center_in_head_m: tuple[float, float, float] = (0.135, 0.0, 0.0)
    backing_layer_thickness_m: float = 0.015
    density_kg_m3: float = 115.0
    static_friction: float = 0.45
    kinetic_friction: float = 0.35
    stretch_compliance_m_n: float = 2.0e-5
    bending_compliance_rad_n: float = 2.0e-5
    volume_compliance_m3_n: float = 2.0e-5
    stretch_relaxation: float = 0.2
    bending_relaxation: float = 0.2
    volume_relaxation: float = 0.2
    stretch_iterations: int = 4
    bending_iterations: int = 1
    volume_iterations: int = 2
    rest_elevation_rad: float = 0.08
    contact_elevation_rad: float = 0.09
    approach_velocity_rad_s: float = 0.01
    pane_gap_at_rest_m: float = 0.006
    pane_thickness_m: float = 0.020
    pane_size_yz_m: tuple[float, float] = (0.60, 0.50)
    settle_time_s: float = 0.5
    hold_time_s: float = 0.5
    recovery_time_s: float = 1.0
    minimum_compression_m: float = 0.002
    maximum_compression_m: float = 0.020
    minimum_carrier_clearance_m: float = 0.002
    maximum_recovery_error_m: float = 0.002
    maximum_attachment_error_m: float = 0.001
    maximum_particles: int = 500
    maximum_base_drift_m: float = 0.02
    maximum_tilt_rad: float = 0.08726646259971647

    def __post_init__(self) -> None:
        positive = (
            self.timestep_s,
            self.particle_size_m,
            *self.brush_size_m,
            self.backing_layer_thickness_m,
            self.density_kg_m3,
            self.static_friction,
            self.kinetic_friction,
            self.stretch_compliance_m_n,
            self.bending_compliance_rad_n,
            self.volume_compliance_m3_n,
            self.stretch_relaxation,
            self.bending_relaxation,
            self.volume_relaxation,
            self.approach_velocity_rad_s,
            self.pane_gap_at_rest_m,
            self.pane_thickness_m,
            *self.pane_size_yz_m,
            self.settle_time_s,
            self.hold_time_s,
            self.recovery_time_s,
            self.minimum_compression_m,
            self.maximum_compression_m,
            self.minimum_carrier_clearance_m,
            self.maximum_recovery_error_m,
            self.maximum_attachment_error_m,
            self.maximum_base_drift_m,
            self.maximum_tilt_rad,
        )
        if (
            self.seed < 0
            or any(not isfinite(value) or value <= 0.0 for value in positive)
            or self.particle_size_m < 0.015
            or self.backing_layer_thickness_m >= self.brush_size_m[0]
            or not 0.0 <= self.rest_elevation_rad < self.contact_elevation_rad <= 0.61
            or self.minimum_compression_m >= self.maximum_compression_m
            or self.maximum_particles <= 0
            or min(
                self.stretch_iterations,
                self.bending_iterations,
                self.volume_iterations,
            )
            <= 0
        ):
            raise ValueError("invalid R4 brush parameters")


@dataclass(frozen=True)
class BrushSample:
    """Measured complete-robot and PBD state at one simulation time."""

    simulation_time_s: float
    elevation_rad: float
    base_position_m: tuple[float, float, float]
    base_quaternion_wxyz: tuple[float, float, float, float]
    mean_brush_depth_m: float
    mean_exposed_position_m: float
    maximum_particle_x_m: float
    carrier_clearance_m: float
    maximum_backing_attachment_error_m: float
    finite_state: bool


@dataclass(frozen=True)
class BrushContactResult:
    """Ordered rest, approach, hold, retreat, and recovery evidence."""

    particle_count: int
    attached_particle_indices: tuple[int, ...]
    exposed_particle_indices: tuple[int, ...]
    rest: BrushSample
    approach: tuple[BrushSample, ...]
    hold: tuple[BrushSample, ...]
    retreat: tuple[BrushSample, ...]
    recovery: tuple[BrushSample, ...]

    @property
    def maximum_compression_m(self) -> float:
        return self.rest.mean_brush_depth_m - min(
            sample.mean_brush_depth_m for sample in (*self.approach, *self.hold)
        )

    @property
    def recovery_error_m(self) -> float:
        return abs(
            self.recovery[-1].mean_exposed_position_m
            - self.rest.mean_exposed_position_m
        )


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _Link(Protocol):
    name: str
    idx: int

    def get_pos(self) -> _TensorLike: ...

    def get_quat(self) -> _TensorLike: ...

    def get_AABB(self) -> _TensorLike: ...


class _Robot(Protocol):
    joints: tuple[_Joint, ...] | list[_Joint]
    links: tuple[_Link, ...] | list[_Link]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_position(self) -> _TensorLike: ...

    def set_dofs_position(
        self,
        position: list[float],
        dofs_idx_local: list[int],
        *,
        zero_velocity: bool,
    ) -> None: ...

    def set_dofs_kp(self, kp: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_kv(self, kv: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_force_range(
        self, lower: list[float], upper: list[float], dofs_idx_local: list[int]
    ) -> None: ...

    def control_dofs_position(
        self, position: list[float], dofs_idx_local: list[int]
    ) -> None: ...

    def control_dofs_velocity(
        self, velocity: list[float], dofs_idx_local: list[int]
    ) -> None: ...


class _BrushEntity(Protocol):
    n_particles: int

    def get_particles_pos(self) -> _TensorLike: ...

    def fix_particles_to_link(
        self, link_idx: int, particles_idx_local: list[int]
    ) -> None: ...


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(Protocol):
    def add_entity(
        self,
        morph: object,
        *,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> object: ...

    def add_camera(self, **kwargs: object) -> _Camera: ...

    def build(self) -> None: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...

    def draw_debug_points(
        self,
        poss: list[list[float]],
        colors: tuple[float, float, float, float],
    ) -> object: ...

    def clear_debug_objects(self) -> None: ...


class GenesisBrushContactEvaluator:
    """One complete-robot full-physics R4 brush-contact scene."""

    def __init__(
        self,
        parameters: BrushParameters | None = None,
        *,
        capability_mode: BrushCapabilityMode = BrushCapabilityMode.SOFT_CONTACT,
        render_frames: bool = False,
    ) -> None:
        self.parameters = parameters or BrushParameters()
        self.capability_mode = capability_mode
        self._articulation = ArticulationParameters()
        gs = get_genesis_module(self.parameters.seed)
        self._scene = cast(
            _Scene,
            gs.Scene(
                sim_options=gs.options.SimOptions(
                    dt=self.parameters.timestep_s, gravity=(0.0, 0.0, -9.81)
                ),
                pbd_options=gs.options.PBDOptions(
                    dt=self.parameters.timestep_s,
                    gravity=(0.0, 0.0, -9.81),
                    particle_size=self.parameters.particle_size_m,
                    max_stretch_solver_iterations=(self.parameters.stretch_iterations),
                    max_bending_solver_iterations=(self.parameters.bending_iterations),
                    max_volume_solver_iterations=self.parameters.volume_iterations,
                    lower_bound=(-2.0, -2.0, 0.0),
                    upper_bound=(2.0, 2.0, 4.0),
                ),
                vis_options=gs.options.VisOptions(
                    background_color=(0.82, 0.88, 0.94),
                    ambient_light=(0.60, 0.60, 0.60),
                    shadow=False,
                    plane_reflection=False,
                ),
                show_viewer=False,
            ),
        )
        self._scene.add_entity(
            gs.morphs.Box(pos=(0.0, 0.0, -0.01), size=(20.0, 20.0, 0.02), fixed=True),
            surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
            name="ground",
        )
        self._robot = cast(
            _Robot,
            self._scene.add_entity(
                gs.morphs.URDF(
                    file=str(robot_description_path()),
                    pos=(0.0, 0.0, self._articulation.initial_height_m),
                    fixed=False,
                    merge_fixed_links=False,
                ),
                name="p0_robot",
            ),
        )
        pane_front_x = _rest_brush_front_x(self.parameters)
        pane_front_x += self.parameters.pane_gap_at_rest_m
        self._pane_front_x = pane_front_x
        pane_y, pane_z = self.parameters.pane_size_yz_m
        self._scene.add_entity(
            gs.morphs.Box(
                pos=(
                    pane_front_x + self.parameters.pane_thickness_m / 2.0,
                    0.0,
                    _head_origin(self.parameters.rest_elevation_rad)[1],
                ),
                size=(self.parameters.pane_thickness_m, pane_y, pane_z),
                fixed=True,
            ),
            surface=gs.surfaces.Plastic(
                color=(0.62, 0.78, 0.90), opacity=0.35, roughness=0.25
            ),
            name="fixed_pane",
        )
        self._brush = None
        if capability_mode is BrushCapabilityMode.SOFT_CONTACT:
            center = _brush_world_center(self.parameters)
            self._brush = cast(
                _BrushEntity,
                self._scene.add_entity(
                    gs.morphs.Box(
                        pos=center,
                        euler=(0.0, degrees(self.parameters.rest_elevation_rad), 0.0),
                        size=self.parameters.brush_size_m,
                    ),
                    material=gs.materials.PBD.Elastic(
                        rho=self.parameters.density_kg_m3,
                        static_friction=self.parameters.static_friction,
                        kinetic_friction=self.parameters.kinetic_friction,
                        stretch_compliance=(self.parameters.stretch_compliance_m_n),
                        bending_compliance=(self.parameters.bending_compliance_rad_n),
                        volume_compliance=(self.parameters.volume_compliance_m3_n),
                        stretch_relaxation=self.parameters.stretch_relaxation,
                        bending_relaxation=self.parameters.bending_relaxation,
                        volume_relaxation=self.parameters.volume_relaxation,
                    ),
                    surface=gs.surfaces.Rough(
                        color=(0.05, 0.82, 0.67), vis_mode="visual"
                    ),
                    name="coarse_elastic_brush",
                ),
            )
        self._camera = (
            self._scene.add_camera(
                res=(960, 720),
                pos=(-0.20, -1.25, 2.08),
                lookat=(-0.03, 0.0, 1.96),
                up=(0.0, 0.0, 1.0),
                fov=34.0,
                GUI=False,
            )
            if render_frames
            else None
        )
        self._scene.build()
        self._joints = {joint.name: joint for joint in self._robot.joints}
        self._links = {link.name: link for link in self._robot.links}
        self._head = self._links["cleaning_head"]
        self._simulation_time_s = 0.0
        self._set_reset_pose()
        self._configure_controllers()
        self._attached_indices: tuple[int, ...] = ()
        self._exposed_indices: tuple[int, ...] = ()
        self._backing_local_offsets: tuple[tuple[float, float, float], ...] = ()
        if self._brush is not None:
            self._attach_backing_layer()
        self._step_count(self.parameters.settle_time_s)

    @property
    def particle_count(self) -> int:
        return 0 if self._brush is None else self._brush.n_particles

    @property
    def soft_entity_count(self) -> int:
        """Return the number of PBD brush entities intentionally materialized."""
        return 0 if self._brush is None else 1

    def close(self) -> None:
        self._scene.destroy()

    def step_benchmark(self, steps: int) -> None:
        """Step the already-built mode for focused benchmark measurement."""
        if steps <= 0:
            raise ValueError("benchmark step count must be positive")
        for _ in range(steps):
            self._step_once()

    def capture_particle_overlay(
        self, phase: str, frame_handler: Callable[[str, object], None]
    ) -> None:
        """Render measured backing/exposed layers over the actual PBD particles."""
        if self._brush is None:
            raise ValueError("particle overlay requires soft_contact capability")
        positions = _float_matrix(self._brush.get_particles_pos())
        self._scene.draw_debug_points(
            [positions[index] for index in self._attached_indices],
            colors=(0.95, 0.10, 0.10, 1.0),
        )
        self._scene.draw_debug_points(
            [positions[index] for index in self._exposed_indices],
            colors=(1.0, 0.90, 0.05, 1.0),
        )
        try:
            self._capture(phase, frame_handler)
        finally:
            self._scene.clear_debug_objects()

    def run_contact_case(
        self,
        frame_handler: Callable[[str, object], None] | None = None,
    ) -> BrushContactResult:
        if self._brush is None:
            raise ValueError("brush contact requires soft_contact capability")
        rest = self.sample()
        self._capture("rest", frame_handler)
        approach = self._move_elevation(
            self.parameters.contact_elevation_rad, frame_handler, "approach"
        )
        hold = self._hold(self.parameters.hold_time_s, frame_handler, "hold")
        retreat = self._move_elevation(
            self.parameters.rest_elevation_rad, frame_handler, "retreat"
        )
        recovery = self._hold(
            self.parameters.recovery_time_s, frame_handler, "recovery"
        )
        return BrushContactResult(
            particle_count=self.particle_count,
            attached_particle_indices=self._attached_indices,
            exposed_particle_indices=self._exposed_indices,
            rest=rest,
            approach=approach,
            hold=hold,
            retreat=retreat,
            recovery=recovery,
        )

    def sample(self) -> BrushSample:
        if self._brush is None:
            raise ValueError("particle sampling requires soft_contact capability")
        particle_positions = _float_matrix(self._brush.get_particles_pos())
        backing = [particle_positions[index] for index in self._attached_indices]
        exposed = [particle_positions[index] for index in self._exposed_indices]
        backing_mean_x = fmean(item[0] for item in backing)
        exposed_mean_x = fmean(item[0] for item in exposed)
        qpos = _float_list(self._robot.get_qpos())
        dof_positions = _float_list(self._robot.get_dofs_position())
        elevation = dof_positions[self._single_dof_index("mast_elevation")]
        aabb = _float_matrix(self._head.get_AABB())
        attachment_error = self._maximum_attachment_error(backing)
        values = (
            self._simulation_time_s,
            elevation,
            *qpos[:7],
            *(value for position in particle_positions for value in position),
            attachment_error,
        )
        return BrushSample(
            simulation_time_s=self._simulation_time_s,
            elevation_rad=elevation,
            base_position_m=(qpos[0], qpos[1], qpos[2]),
            base_quaternion_wxyz=(qpos[3], qpos[4], qpos[5], qpos[6]),
            mean_brush_depth_m=exposed_mean_x - backing_mean_x,
            mean_exposed_position_m=exposed_mean_x,
            maximum_particle_x_m=max(item[0] for item in particle_positions),
            carrier_clearance_m=self._pane_front_x - aabb[1][0],
            maximum_backing_attachment_error_m=attachment_error,
            finite_state=all(isfinite(value) for value in values),
        )

    def _set_reset_pose(self) -> None:
        targets = {
            "mast_yaw": 0.0,
            "mast_elevation": self.parameters.rest_elevation_rad,
            "mast_extension": 0.0,
            "mast_extension_stage_2": 0.0,
            "mast_extension_stage_3": 0.0,
            "mast_extension_stage_4": 0.0,
            "stabilizer_left": self._articulation.stabilizer_support_target_m,
            "stabilizer_right": self._articulation.stabilizer_support_target_m,
            "elevated_camera_extension": 0.0,
        }
        for name, target in targets.items():
            index = self._single_dof_index(name)
            self._robot.set_dofs_position([target], [index], zero_velocity=True)
        self._robot.control_dofs_velocity(
            [0.0] * len(WHEEL_JOINT_NAMES),
            dofs_idx_local=[self._single_dof_index(name) for name in WHEEL_JOINT_NAMES],
        )

    def _configure_controllers(self) -> None:
        for axis in self._articulation.axes:
            indices = [self._single_dof_index(name) for name in axis.joint_names]
            self._robot.set_dofs_kp(
                [axis.position_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_kv(
                [axis.velocity_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_force_range(
                [-limit for limit in axis.force_limits],
                list(axis.force_limits),
                dofs_idx_local=indices,
            )
        self._command_elevation(self.parameters.rest_elevation_rad)
        for name in ("stabilizer_left", "stabilizer_right"):
            self._robot.control_dofs_position(
                [self._articulation.stabilizer_support_target_m],
                dofs_idx_local=[self._single_dof_index(name)],
            )

    def _attach_backing_layer(self) -> None:
        if self._brush is None:
            raise RuntimeError("soft brush entity is absent")
        positions = _float_matrix(self._brush.get_particles_pos())
        normal = (
            cos(self.parameters.rest_elevation_rad),
            0.0,
            -sin(self.parameters.rest_elevation_rad),
        )
        projections = [_dot(tuple(position), normal) for position in positions]
        minimum = min(projections)
        maximum = max(projections)
        attached = tuple(
            index
            for index, projection in enumerate(projections)
            if projection <= minimum + self.parameters.backing_layer_thickness_m
        )
        exposed = tuple(
            index
            for index, projection in enumerate(projections)
            if projection >= maximum - self.parameters.particle_size_m * 0.6
        )
        if not attached or not exposed or len(attached) >= len(positions):
            raise RuntimeError(
                "brush sampling did not resolve backing and exposed layers"
            )
        self._attached_indices = attached
        self._exposed_indices = exposed
        head_position = _vector3(self._head.get_pos())
        head_quaternion = _quaternion(self._head.get_quat())
        self._backing_local_offsets = tuple(
            _rotate_vector_inverse(
                head_quaternion,
                _subtract(tuple(positions[index]), head_position),
            )
            for index in attached
        )
        self._brush.fix_particles_to_link(self._head.idx, list(attached))

    def _maximum_attachment_error(self, backing: list[list[float]]) -> float:
        head_position = _vector3(self._head.get_pos())
        head_quaternion = _quaternion(self._head.get_quat())
        expected = (
            _add(head_position, _rotate_vector(head_quaternion, local_offset))
            for local_offset in self._backing_local_offsets
        )
        return max(
            _distance(tuple(actual), target)
            for actual, target in zip(backing, expected, strict=True)
        )

    def _move_elevation(
        self,
        target: float,
        frame_handler: Callable[[str, object], None] | None,
        phase: str,
    ) -> tuple[BrushSample, ...]:
        current = self.sample().elevation_rad
        samples: list[BrushSample] = []
        while abs(current - target) > 1.0e-9:
            current = move_towards(
                current,
                target,
                self.parameters.approach_velocity_rad_s * self.parameters.timestep_s,
            )
            self._command_elevation(current)
            self._step_once()
            samples.append(self.sample())
        self._capture(phase, frame_handler)
        return tuple(samples)

    def _hold(
        self,
        duration_s: float,
        frame_handler: Callable[[str, object], None] | None,
        phase: str,
    ) -> tuple[BrushSample, ...]:
        samples = []
        for _ in range(round(duration_s / self.parameters.timestep_s)):
            self._step_once()
            samples.append(self.sample())
        self._capture(phase, frame_handler)
        return tuple(samples)

    def _command_elevation(self, target: float) -> None:
        self._robot.control_dofs_position(
            [target], dofs_idx_local=[self._single_dof_index("mast_elevation")]
        )

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]

    def _capture(
        self, phase: str, frame_handler: Callable[[str, object], None] | None
    ) -> None:
        if frame_handler is None:
            return
        if self._camera is None:
            raise ValueError("frame capture requires render_frames=True")
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis brush camera did not return RGB")
        frame_handler(phase, rgb)

    def _step_once(self) -> None:
        self._scene.step()
        self._simulation_time_s += self.parameters.timestep_s

    def _step_count(self, duration_s: float) -> None:
        for _ in range(round(duration_s / self.parameters.timestep_s)):
            self._step_once()


def brush_contact_passes(
    result: BrushContactResult, parameters: BrushParameters
) -> bool:
    """Evaluate the frozen R4 numeric contact and recovery predicates."""
    samples = (
        result.rest,
        *result.approach,
        *result.hold,
        *result.retreat,
        *result.recovery,
    )
    start = result.rest
    max_drift = max(_planar_drift(start, sample) for sample in samples)
    max_roll, max_pitch = _maximum_tilt(samples)
    return (
        0 < len(result.attached_particle_indices) < result.particle_count
        and 0 < len(result.exposed_particle_indices) < result.particle_count
        and result.particle_count <= parameters.maximum_particles
        and parameters.minimum_compression_m
        <= result.maximum_compression_m
        <= parameters.maximum_compression_m
        and min(sample.carrier_clearance_m for sample in samples)
        >= parameters.minimum_carrier_clearance_m
        and max(sample.maximum_particle_x_m for sample in samples)
        <= _pane_front_x(parameters) + 1.0e-6
        and all(sample.finite_state for sample in samples)
        and max(sample.maximum_backing_attachment_error_m for sample in samples)
        <= parameters.maximum_attachment_error_m
        and result.recovery_error_m <= parameters.maximum_recovery_error_m
        and max_drift < parameters.maximum_base_drift_m
        and max_roll < parameters.maximum_tilt_rad
        and max_pitch < parameters.maximum_tilt_rad
    )


def _head_origin(elevation: float) -> tuple[float, float]:
    pivot_x = -0.27
    pivot_z = 0.155 + 0.075 + 0.060 + 0.180
    head_distance = 0.05 + 1.45
    return (
        pivot_x + sin(elevation) * head_distance,
        pivot_z + cos(elevation) * head_distance,
    )


def _brush_world_center(parameters: BrushParameters) -> tuple[float, float, float]:
    elevation = parameters.rest_elevation_rad
    head_x, head_z = _head_origin(elevation)
    local_x, local_y, local_z = parameters.brush_center_in_head_m
    return (
        head_x + cos(elevation) * local_x + sin(elevation) * local_z,
        local_y,
        head_z - sin(elevation) * local_x + cos(elevation) * local_z,
    )


def _rest_brush_front_x(parameters: BrushParameters) -> float:
    elevation = parameters.rest_elevation_rad
    center_x = _brush_world_center(parameters)[0]
    half_x = parameters.brush_size_m[0] / 2.0
    half_z = parameters.brush_size_m[2] / 2.0
    return center_x + cos(elevation) * half_x + sin(elevation) * half_z


def _pane_front_x(parameters: BrushParameters) -> float:
    return _rest_brush_front_x(parameters) + parameters.pane_gap_at_rest_m


def _vector3(value: _TensorLike) -> tuple[float, float, float]:
    items = _float_list(value)
    return (items[0], items[1], items[2])


def _quaternion(value: _TensorLike) -> tuple[float, float, float, float]:
    items = _float_list(value)
    return (items[0], items[1], items[2], items[3])


def _dot(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))


def _add(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> tuple[float, float, float]:
    return cast(
        tuple[float, float, float],
        tuple(a + b for a, b in zip(first, second, strict=True)),
    )


def _subtract(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> tuple[float, float, float]:
    return cast(
        tuple[float, float, float],
        tuple(a - b for a, b in zip(first, second, strict=True)),
    )


def _rotate_vector(
    quaternion: tuple[float, float, float, float],
    vector: tuple[float, float, float],
) -> tuple[float, float, float]:
    w, x, y, z = quaternion
    vx, vy, vz = vector
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (
        vx + w * tx + y * tz - z * ty,
        vy + w * ty + z * tx - x * tz,
        vz + w * tz + x * ty - y * tx,
    )


def _rotate_vector_inverse(
    quaternion: tuple[float, float, float, float],
    vector: tuple[float, float, float],
) -> tuple[float, float, float]:
    w, x, y, z = quaternion
    return _rotate_vector((w, -x, -y, -z), vector)


def _distance(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> float:
    delta = _subtract(first, second)
    return sqrt(sum(value * value for value in delta))


def _planar_drift(first: BrushSample, last: BrushSample) -> float:
    dx = last.base_position_m[0] - first.base_position_m[0]
    dy = last.base_position_m[1] - first.base_position_m[1]
    return sqrt(dx * dx + dy * dy)


def _maximum_tilt(samples: tuple[BrushSample, ...]) -> tuple[float, float]:
    tilts = [_roll_pitch(sample.base_quaternion_wxyz) for sample in samples]
    return max(abs(item[0]) for item in tilts), max(abs(item[1]) for item in tilts)


def _roll_pitch(
    quaternion: tuple[float, float, float, float],
) -> tuple[float, float]:
    w, x, y, z = quaternion
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_sine = 2.0 * (w * y - z * x)
    pitch = (
        (pi / 2.0 if pitch_sine >= 0.0 else -pi / 2.0)
        if abs(pitch_sine) >= 1.0
        else asin(pitch_sine)
    )
    return roll, pitch
