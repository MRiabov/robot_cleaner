"""Direct Genesis proof of wheel-ground propulsion for the complete R1 robot."""

from collections.abc import Callable
from dataclasses import dataclass
from math import asin, atan2, ceil, copysign, cos, isfinite, pi, sin, sqrt
from typing import Protocol, cast

from robot_cleaner.simulation.genesis.robot.manipulation.elastic_runtime import (
    GenesisRuntimeElasticMast,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    _float_list,
    _float_matrix,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    GENESIS_SOLVER_SUBSTEPS,
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import _ArrayLike, _TensorLike

WHEEL_JOINT_NAMES = (
    "wheel_front_left",
    "wheel_rear_left",
    "wheel_front_right",
    "wheel_rear_right",
)
LEFT_WHEEL_JOINT_NAMES = WHEEL_JOINT_NAMES[:2]
RIGHT_WHEEL_JOINT_NAMES = WHEEL_JOINT_NAMES[2:]
MOBILITY_HOLD_TARGETS = (
    ("mast_yaw", 0.0),
    ("mast_elevation", 0.26),
    ("mast_extension", 0.0),
    ("mast_extension_tube_2", 0.0),
    ("mast_extension_tube_3", 0.0),
    ("mast_extension_tube_4", 0.0),
    ("stabilizer_left", 0.0),
    ("stabilizer_right", 0.0),
    ("elevated_camera_extension", 0.0),
)


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _Geom(Protocol):
    def set_friction(self, friction: float) -> None: ...


class _Link(Protocol):
    name: str
    idx_local: int
    geoms: tuple[_Geom, ...] | list[_Geom]

    def get_pos(self) -> _TensorLike: ...


class _Robot(Protocol):
    joints: tuple[_Joint, ...] | list[_Joint]
    links: tuple[_Link, ...] | list[_Link]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_position(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_links_net_contact_force(self) -> _TensorLike | _ArrayLike: ...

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

    def set_dofs_stiffness(
        self, stiffness: list[float], *, dofs_idx_local: list[int]
    ) -> None: ...

    def set_dofs_damping(
        self, damping: list[float], *, dofs_idx_local: list[int]
    ) -> None: ...

    def control_dofs_force(
        self, force: list[float], *, dofs_idx_local: list[int]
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
        surface: object | None = None,
        name: str | None = None,
    ) -> object: ...

    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
    ) -> _Camera: ...

    def build(self) -> None: ...

    def reset(self) -> None: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...


@dataclass(frozen=True)
class WheelDriveParameters:
    """One versioned set of R2 geometry, controller, contact, and timing inputs."""

    revision: str = "m3-r2-wheel-v2"
    seed: int = 41
    timestep_s: float = 0.01
    wheel_radius_m: float = 0.10
    track_width_m: float = 0.55
    wheel_friction: float = 0.30
    ground_friction: float = 0.30
    skid_steer_yaw_gain: float = 1.50
    wheel_velocity_gain: float = 20.0
    wheel_torque_limit_nm: float = 35.0
    maximum_wheel_speed_rad_s: float = 4.0
    maximum_wheel_acceleration_rad_s2: float = 10.0
    wheel_support_tolerance_m: float = 0.002
    hold_position_gain: float = 500.0
    hold_velocity_gain: float = 50.0
    settle_time_s: float = 1.0
    actuator_command_time_s: float = 2.0
    stop_time_s: float = 1.0
    initial_height_m: float = 0.155

    def __post_init__(self) -> None:
        positive = (
            self.timestep_s,
            self.wheel_radius_m,
            self.track_width_m,
            self.wheel_friction,
            self.ground_friction,
            self.skid_steer_yaw_gain,
            self.wheel_velocity_gain,
            self.wheel_torque_limit_nm,
            self.maximum_wheel_speed_rad_s,
            self.maximum_wheel_acceleration_rad_s2,
            self.wheel_support_tolerance_m,
            self.hold_position_gain,
            self.hold_velocity_gain,
            self.settle_time_s,
            self.actuator_command_time_s,
            self.stop_time_s,
            self.initial_height_m,
        )
        if self.seed < 0 or any(
            not isfinite(value) or value <= 0.0 for value in positive
        ):
            raise ValueError("wheel-motion parameters must be finite and positive")

    def wheel_targets(
        self, *, linear_velocity_mps: float, angular_velocity_rad_s: float
    ) -> tuple[float, float, float, float]:
        """Convert planar intent through the versioned skid-steer calibration."""
        half_track = self.track_width_m / 2.0
        corrected_yaw = angular_velocity_rad_s * self.skid_steer_yaw_gain
        left = (linear_velocity_mps - corrected_yaw * half_track) / self.wheel_radius_m
        right = (linear_velocity_mps + corrected_yaw * half_track) / self.wheel_radius_m
        if max(abs(left), abs(right)) > self.maximum_wheel_speed_rad_s:
            raise ValueError("wheel target exceeds the configured speed limit")
        return (left, left, right, right)


@dataclass(frozen=True)
class WheelMotionSample:
    simulation_time_s: float
    position_m: tuple[float, float, float]
    quaternion_wxyz: tuple[float, float, float, float]
    velocity_mps_radps: tuple[float, float, float, float, float, float]
    wheel_positions_rad: tuple[float, float, float, float]
    wheel_velocities_rad_s: tuple[float, float, float, float]
    wheel_center_heights_m: tuple[float, float, float, float]
    wheel_supports: tuple[bool, bool, bool, bool]
    wheel_contacts: tuple[bool, bool, bool, bool]
    chassis_contact: bool


@dataclass(frozen=True)
class WheelMotionResult:
    case: str
    seed: int
    parameters_revision: str
    target_linear_velocity_mps: float
    target_angular_velocity_rad_s: float
    start: WheelMotionSample
    actuator_command_release: WheelMotionSample
    settled: WheelMotionSample
    minimum_wheels_in_contact: int
    wheels_observed_in_contact: tuple[bool, bool, bool, bool]
    chassis_contact_observed: bool
    maximum_abs_roll_rad: float
    maximum_abs_pitch_rad: float
    minimum_wheel_bottom_height_m: float

    @property
    def longitudinal_displacement_m(self) -> float:
        dx = self.settled.position_m[0] - self.start.position_m[0]
        dy = self.settled.position_m[1] - self.start.position_m[1]
        yaw = _roll_pitch_yaw(self.start.quaternion_wxyz)[2]
        return dx * cos(yaw) + dy * sin(yaw)

    @property
    def lateral_displacement_m(self) -> float:
        dx = self.settled.position_m[0] - self.start.position_m[0]
        dy = self.settled.position_m[1] - self.start.position_m[1]
        yaw = _roll_pitch_yaw(self.start.quaternion_wxyz)[2]
        return -dx * sin(yaw) + dy * cos(yaw)

    @property
    def yaw_change_rad(self) -> float:
        start_yaw = _roll_pitch_yaw(self.start.quaternion_wxyz)[2]
        settled_yaw = _roll_pitch_yaw(self.settled.quaternion_wxyz)[2]
        return _wrap_angle(settled_yaw - start_yaw)

    @property
    def planar_displacement_m(self) -> float:
        return sqrt(
            self.longitudinal_displacement_m**2 + self.lateral_displacement_m**2
        )

    @property
    def settled_planar_speed_mps(self) -> float:
        return sqrt(
            self.settled.velocity_mps_radps[0] ** 2
            + self.settled.velocity_mps_radps[1] ** 2
        )

    @property
    def post_release_travel_m(self) -> float:
        dx = self.settled.position_m[0] - self.actuator_command_release.position_m[0]
        dy = self.settled.position_m[1] - self.actuator_command_release.position_m[1]
        return sqrt(dx**2 + dy**2)

    @property
    def settled_height_change_m(self) -> float:
        return self.settled.position_m[2] - self.start.position_m[2]


class GenesisWheelMotionEvaluator:
    """One reusable full-physics scene for the four direct R2 motion cases."""

    def __init__(
        self,
        parameters: WheelDriveParameters | None = None,
        *,
        render_frames: bool = False,
    ) -> None:
        self.parameters = parameters or WheelDriveParameters()
        gs = get_genesis_module(self.parameters.seed)
        self._scene = cast(
            _Scene,
            create_genesis_scene(
                gs,
                sim_options=gs.options.SimOptions(
                    dt=self.parameters.timestep_s,
                    substeps=GENESIS_SOLVER_SUBSTEPS,
                    gravity=(0.0, 0.0, -9.81),
                ),
                rigid_options=gs.options.RigidOptions(
                    enable_collision=True,
                    enable_self_collision=False,
                    integrator=gs.integrator.implicitfast,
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
        self._plane = cast(
            _Robot,
            self._scene.add_entity(
                gs.morphs.Box(
                    pos=(0.0, 0.0, -0.01),
                    size=(20.0, 20.0, 0.02),
                    fixed=True,
                ),
                surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
                name="ground",
            ),
        )
        self._robot = cast(
            _Robot,
            self._scene.add_entity(
                gs.morphs.URDF(
                    file=str(robot_description_path()),
                    pos=(0.0, 0.0, self.parameters.initial_height_m),
                    fixed=False,
                    merge_fixed_links=False,
                ),
                name="p0_robot",
            ),
        )
        self._camera = (
            self._scene.add_camera(
                res=(960, 720),
                pos=(2.8, -3.0, 1.7),
                lookat=(0.0, 0.0, 0.75),
                up=(0.0, 0.0, 1.0),
                fov=44.0,
                GUI=False,
            )
            if render_frames
            else None
        )
        build_genesis_scene(self._scene)
        self._joints = {joint.name: joint for joint in self._robot.joints}
        self._links = {link.name: link for link in self._robot.links}
        self._wheel_indices = [
            self._single_dof_index(name) for name in WHEEL_JOINT_NAMES
        ]
        self._hold_indices = [
            self._single_dof_index(name) for name, _ in MOBILITY_HOLD_TARGETS
        ]
        self._hold_positions = [target for _, target in MOBILITY_HOLD_TARGETS]
        self._wheel_link_indices = [
            self._links[name].idx_local for name in WHEEL_JOINT_NAMES
        ]
        self._chassis_link_index = self._links["chassis"].idx_local
        self._configure_mechanics()
        self._elastic_mast = GenesisRuntimeElasticMast(self._robot)

    def close(self) -> None:
        self._scene.destroy()

    def run_case(
        self,
        case: str,
        *,
        linear_velocity_mps: float,
        angular_velocity_rad_s: float,
        frame_writer: Callable[[str, object], None] | None = None,
    ) -> WheelMotionResult:
        """Settle, drive through wheel contact, send rest, and measure the outcome."""
        self._scene.reset()
        self._initialize_mobility_pose()
        self._write_wheel_targets((0.0, 0.0, 0.0, 0.0))
        self._step_count(self.parameters.settle_time_s)
        start = self._sample(self.parameters.settle_time_s)
        self._capture_frame("start", frame_writer)

        targets = self.wheel_targets(
            linear_velocity_mps=linear_velocity_mps,
            angular_velocity_rad_s=angular_velocity_rad_s,
        )
        samples: list[WheelMotionSample] = [start]
        current_targets = (0.0, 0.0, 0.0, 0.0)
        actuator_command_steps = self._steps(self.parameters.actuator_command_time_s)
        for step_index in range(actuator_command_steps):
            current_targets = tuple(
                _move_towards(
                    current,
                    target,
                    self.parameters.maximum_wheel_acceleration_rad_s2
                    * self.parameters.timestep_s,
                )
                for current, target in zip(current_targets, targets, strict=True)
            )
            self._write_wheel_targets(current_targets)
            self._step_once()
            samples.append(
                self._sample(
                    self.parameters.settle_time_s
                    + (step_index + 1) * self.parameters.timestep_s
                )
            )
            if step_index + 1 == actuator_command_steps // 2:
                self._capture_frame("intermediate", frame_writer)
        actuator_command_release = samples[-1]
        self._capture_frame("actuator_command_release", frame_writer)
        ramp_steps = ceil(
            max(abs(target) for target in targets)
            / self.parameters.maximum_wheel_acceleration_rad_s2
            / self.parameters.timestep_s
        )
        steady_samples = samples[1 + ramp_steps : actuator_command_steps + 1]
        if not steady_samples:
            raise ValueError(
                "actuator command duration must include steady wheel travel"
            )

        stop_steps = self._steps(self.parameters.stop_time_s)
        for step_index in range(stop_steps):
            current_targets = tuple(
                _move_towards(
                    current,
                    0.0,
                    self.parameters.maximum_wheel_acceleration_rad_s2
                    * self.parameters.timestep_s,
                )
                for current in current_targets
            )
            self._write_wheel_targets(current_targets)
            self._step_once()
            samples.append(
                self._sample(
                    self.parameters.settle_time_s
                    + self.parameters.actuator_command_time_s
                    + (step_index + 1) * self.parameters.timestep_s
                )
            )
        self._capture_frame("settled", frame_writer)

        rolls_pitches = [
            _roll_pitch_yaw(sample.quaternion_wxyz)[:2] for sample in samples
        ]
        return WheelMotionResult(
            case=case,
            seed=self.parameters.seed,
            parameters_revision=self.parameters.revision,
            target_linear_velocity_mps=linear_velocity_mps,
            target_angular_velocity_rad_s=angular_velocity_rad_s,
            start=start,
            actuator_command_release=actuator_command_release,
            settled=samples[-1],
            minimum_wheels_in_contact=min(
                sum(sample.wheel_supports) for sample in steady_samples
            ),
            wheels_observed_in_contact=tuple(
                any(sample.wheel_contacts[index] for sample in samples)
                for index in range(4)
            ),
            chassis_contact_observed=any(sample.chassis_contact for sample in samples),
            maximum_abs_roll_rad=max(abs(item[0]) for item in rolls_pitches),
            maximum_abs_pitch_rad=max(abs(item[1]) for item in rolls_pitches),
            minimum_wheel_bottom_height_m=min(
                height - self.parameters.wheel_radius_m
                for sample in samples
                for height in sample.wheel_center_heights_m
            ),
        )

    def wheel_targets(
        self, *, linear_velocity_mps: float, angular_velocity_rad_s: float
    ) -> tuple[float, float, float, float]:
        return self.parameters.wheel_targets(
            linear_velocity_mps=linear_velocity_mps,
            angular_velocity_rad_s=angular_velocity_rad_s,
        )

    def _configure_mechanics(self) -> None:
        count = len(self._wheel_indices)
        self._robot.set_dofs_kv(
            [self.parameters.wheel_velocity_gain] * count,
            dofs_idx_local=self._wheel_indices,
        )
        self._robot.set_dofs_force_range(
            [-self.parameters.wheel_torque_limit_nm] * count,
            [self.parameters.wheel_torque_limit_nm] * count,
            dofs_idx_local=self._wheel_indices,
        )
        self._robot.set_dofs_kp(
            [self.parameters.hold_position_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        self._robot.set_dofs_kv(
            [self.parameters.hold_velocity_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        for wheel_name in WHEEL_JOINT_NAMES:
            for geom in self._links[wheel_name].geoms:
                geom.set_friction(self.parameters.wheel_friction)
        for link in self._plane.links:
            for geom in link.geoms:
                geom.set_friction(self.parameters.ground_friction)

    def _initialize_mobility_pose(self) -> None:
        self._robot.control_dofs_position(
            self._hold_positions, dofs_idx_local=self._hold_indices
        )

    def _write_wheel_targets(self, targets: tuple[float, float, float, float]) -> None:
        self._robot.control_dofs_velocity(
            list(targets), dofs_idx_local=self._wheel_indices
        )

    def _step_count(self, duration_s: float) -> None:
        for _ in range(self._steps(duration_s)):
            self._step_once()

    def _step_once(self) -> None:
        self._elastic_mast.prepare_step(0.0)
        self._scene.step()

    def _steps(self, duration_s: float) -> int:
        steps = round(duration_s / self.parameters.timestep_s)
        if abs(steps * self.parameters.timestep_s - duration_s) > 1.0e-9:
            raise ValueError("duration must be an exact multiple of the timestep")
        return steps

    def _sample(self, simulation_time_s: float) -> WheelMotionSample:
        qpos = _float_list(self._robot.get_qpos())
        dof_positions = _float_list(self._robot.get_dofs_position())
        dof_velocities = _float_list(self._robot.get_dofs_velocity())
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        wheel_center_heights = cast(
            tuple[float, float, float, float],
            tuple(
                _float_list(self._links[name].get_pos())[2]
                for name in WHEEL_JOINT_NAMES
            ),
        )
        return WheelMotionSample(
            simulation_time_s=simulation_time_s,
            position_m=(qpos[0], qpos[1], qpos[2]),
            quaternion_wxyz=(qpos[3], qpos[4], qpos[5], qpos[6]),
            velocity_mps_radps=cast(
                tuple[float, float, float, float, float, float],
                tuple(dof_velocities[:6]),
            ),
            wheel_positions_rad=cast(
                tuple[float, float, float, float],
                tuple(dof_positions[index] for index in self._wheel_indices),
            ),
            wheel_velocities_rad_s=cast(
                tuple[float, float, float, float],
                tuple(dof_velocities[index] for index in self._wheel_indices),
            ),
            wheel_center_heights_m=wheel_center_heights,
            wheel_supports=cast(
                tuple[bool, bool, bool, bool],
                tuple(
                    height - self.parameters.wheel_radius_m
                    <= self.parameters.wheel_support_tolerance_m
                    for height in wheel_center_heights
                ),
            ),
            wheel_contacts=cast(
                tuple[bool, bool, bool, bool],
                tuple(
                    _has_contact(contact_forces[index])
                    for index in self._wheel_link_indices
                ),
            ),
            chassis_contact=_has_contact(contact_forces[self._chassis_link_index]),
        )

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]

    def _capture_frame(
        self,
        phase: str,
        frame_writer: Callable[[str, object], None] | None,
    ) -> None:
        if frame_writer is None:
            return
        if self._camera is None:
            raise ValueError("frame capture requires render_frames=True")
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis camera did not return an RGB frame")
        frame_writer(phase, rgb)


def run_r2_wheel_cases(
    parameters: WheelDriveParameters | None = None,
) -> dict[str, WheelMotionResult]:
    """Run the complete fixed-seed R2 matrix in one built Genesis scene."""
    evaluator = GenesisWheelMotionEvaluator(parameters)
    cases = (
        ("forward", 0.20, 0.0),
        ("reverse", -0.20, 0.0),
        ("left_curve", 0.15, 0.30),
        ("right_curve", 0.15, -0.30),
    )
    try:
        return {
            name: evaluator.run_case(
                name,
                linear_velocity_mps=linear,
                angular_velocity_rad_s=angular,
            )
            for name, linear, angular in cases
        }
    finally:
        evaluator.close()


def _roll_pitch_yaw(
    quaternion_wxyz: tuple[float, float, float, float],
) -> tuple[float, float, float]:
    w, x, y, z = quaternion_wxyz
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_sine = 2.0 * (w * y - z * x)
    pitch = (
        copysign(pi / 2.0, pitch_sine) if abs(pitch_sine) >= 1.0 else asin(pitch_sine)
    )
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return roll, pitch, yaw


def _wrap_angle(value: float) -> float:
    return (value + pi) % (2.0 * pi) - pi


def _move_towards(current: float, target: float, maximum_delta: float) -> float:
    delta = target - current
    if abs(delta) <= maximum_delta:
        return target
    return current + copysign(maximum_delta, delta)


def _has_contact(force: list[float]) -> bool:
    return sum(component * component for component in force) > 1.0e-8
