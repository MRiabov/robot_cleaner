"""Bounded Genesis joint-control proof for the complete robot articulation."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import asin, atan2, copysign, isfinite, pi, sqrt
from typing import Protocol, cast

from robot_cleaner.simulation.genesis.robot.locomotion.motion import WHEEL_JOINT_NAMES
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
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import _ArrayLike, _TensorLike

EXTENSION_JOINT_NAMES = (
    "mast_extension",
    "mast_extension_stage_2",
    "mast_extension_stage_3",
    "mast_extension_stage_4",
)
STABILIZER_JOINT_NAMES = ("stabilizer_left", "stabilizer_right")
STABILIZER_FOOT_LINK_NAMES = ("stabilizer_left_foot", "stabilizer_right_foot")


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _Link(Protocol):
    name: str
    idx_local: int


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


class MotionStatus(StrEnum):
    """Terminal reason for one bounded articulation command."""

    COMPLETED = "completed"
    STOPPED = "stopped"
    TIMED_OUT = "timed_out"
    REJECTED = "rejected"


@dataclass(frozen=True)
class AxisParameters:
    """Controller and semantic-coordinate limits for one axis group."""

    name: str
    joint_names: tuple[str, ...]
    lower: float
    upper: float
    home: float
    maximum_velocity: float
    position_gain: float
    velocity_gain: float
    force_limits: tuple[float, ...]
    tolerance: float
    residual_speed: float
    timeout_s: float
    actuated_joint_names: tuple[str, ...] | None = None
    distribution: str = "single"
    lower_target_margin: float | None = None
    upper_target_margin: float | None = None

    def __post_init__(self) -> None:
        lower_margin = (
            self.tolerance / 2.0
            if self.lower_target_margin is None
            else self.lower_target_margin
        )
        upper_margin = (
            self.tolerance / 2.0
            if self.upper_target_margin is None
            else self.upper_target_margin
        )
        positive = (
            self.maximum_velocity,
            self.position_gain,
            self.velocity_gain,
            self.tolerance,
            self.residual_speed,
            self.timeout_s,
            *self.force_limits,
        )
        if (
            not self.joint_names
            or len(self.force_limits) != len(self.actuator_joint_names)
            or self.distribution not in {"single", "equal", "mirrored"}
            or not isfinite(self.lower)
            or not isfinite(self.upper)
            or self.lower >= self.upper
            or not self.lower <= self.home <= self.upper
            or (
                self.lower_target_margin is not None
                and (
                    not isfinite(self.lower_target_margin)
                    or self.lower_target_margin < 0.0
                )
            )
            or (
                self.upper_target_margin is not None
                and (
                    not isfinite(self.upper_target_margin)
                    or self.upper_target_margin < 0.0
                )
            )
            or any(not isfinite(value) or value <= 0.0 for value in positive)
            or lower_margin + upper_margin >= self.upper - self.lower
        ):
            raise ValueError(f"invalid controller parameters for {self.name}")
        if self.distribution == "single" and len(self.joint_names) != 1:
            raise ValueError("single-axis distribution requires exactly one joint")
        if (
            not self.actuator_joint_names
            or len(set(self.joint_names)) != len(self.joint_names)
            or len(set(self.actuator_joint_names)) != len(self.actuator_joint_names)
            or any(name not in self.joint_names for name in self.actuator_joint_names)
        ):
            raise ValueError("actuated joints must be a unique subset of joint names")

    @property
    def actuator_joint_names(self) -> tuple[str, ...]:
        """Return only joints that receive independent controller authority."""
        return (
            self.joint_names
            if self.actuated_joint_names is None
            else self.actuated_joint_names
        )

    def physical_targets(self, semantic_target: float) -> tuple[float, ...]:
        """Map one public coordinate to every represented joint position."""
        if self.distribution == "equal":
            per_joint = semantic_target / len(self.joint_names)
            return (per_joint,) * len(self.joint_names)
        return (semantic_target,) * len(self.joint_names)

    def actuator_targets(self, semantic_target: float) -> tuple[float, ...]:
        """Map one public coordinate to independently commanded joint targets."""
        by_name = dict(
            zip(self.joint_names, self.physical_targets(semantic_target), strict=True)
        )
        return tuple(by_name[name] for name in self.actuator_joint_names)

    def measured_actuator_targets(
        self, physical_positions: tuple[float, ...]
    ) -> tuple[float, ...]:
        """Select independent hold targets from a complete measured joint state."""
        if len(physical_positions) != len(self.joint_names):
            raise ValueError(
                "physical position count does not match represented joints"
            )
        by_name = dict(zip(self.joint_names, physical_positions, strict=True))
        return tuple(by_name[name] for name in self.actuator_joint_names)

    @property
    def physical_limits(self) -> tuple[tuple[float, float], ...]:
        """Return the hard limit represented by each controlled URDF joint."""
        if self.distribution == "equal":
            count = len(self.joint_names)
            return ((self.lower / count, self.upper / count),) * count
        return ((self.lower, self.upper),) * len(self.joint_names)

    def physical_positions_inside_limits(
        self, physical_positions: tuple[float, ...]
    ) -> bool:
        """Check every represented joint, not only the grouped coordinate."""
        return len(physical_positions) == len(self.joint_names) and all(
            isfinite(position) and lower <= position <= upper
            for position, (lower, upper) in zip(
                physical_positions, self.physical_limits, strict=True
            )
        )

    def physical_target_reached(
        self,
        physical_positions: tuple[float, ...],
        semantic_target: float,
    ) -> bool:
        """Require every represented coordinate to meet the semantic tolerance."""
        if len(physical_positions) != len(self.joint_names):
            return False
        physical_tolerance = (
            self.tolerance / len(self.joint_names)
            if self.distribution == "equal"
            else self.tolerance
        )
        return all(
            abs(measured - target) <= physical_tolerance
            for measured, target in zip(
                physical_positions,
                self.physical_targets(semantic_target),
                strict=True,
            )
        )

    def controller_target(self, requested_target: float) -> float:
        """Inset hard-limit requests by the declared solver-safety margins."""
        lower_margin = (
            self.tolerance / 2.0
            if self.lower_target_margin is None
            else self.lower_target_margin
        )
        upper_margin = (
            self.tolerance / 2.0
            if self.upper_target_margin is None
            else self.upper_target_margin
        )
        return min(
            max(requested_target, self.lower + lower_margin),
            self.upper - upper_margin,
        )

    def semantic_position(self, physical_positions: tuple[float, ...]) -> float:
        """Map measured Genesis joints back to the public coordinate."""
        if self.distribution == "equal":
            return sum(physical_positions)
        if self.distribution == "mirrored":
            return sum(physical_positions) / len(physical_positions)
        return physical_positions[0]

    def semantic_speed(self, physical_speeds: tuple[float, ...]) -> float:
        """Return a conservative speed in the public coordinate."""
        if self.distribution == "equal":
            return sum(abs(speed) for speed in physical_speeds)
        return max(abs(speed) for speed in physical_speeds)


@dataclass(frozen=True)
class ArticulationParameters:
    """Versioned R3 controller, geometry, stability, and timing inputs."""

    revision: str = "m3-r3-articulation-v9"
    seed: int = 41
    timestep_s: float = 0.002
    initial_height_m: float = 0.155
    settle_time_s: float = 1.0
    stop_settle_time_s: float = 0.5
    maximum_base_drift_m: float = 0.02
    maximum_tilt_rad: float = 0.08726646259971647
    yaw: AxisParameters = AxisParameters(
        name="yaw",
        joint_names=("mast_yaw",),
        lower=-1.57,
        upper=1.57,
        home=0.0,
        maximum_velocity=0.30,
        position_gain=500.0,
        velocity_gain=50.0,
        force_limits=(100.0,),
        tolerance=0.01,
        residual_speed=0.02,
        timeout_s=6.0,
    )
    elevation: AxisParameters = AxisParameters(
        name="elevation",
        joint_names=("mast_elevation",),
        lower=0.0,
        upper=0.61,
        home=0.0,
        maximum_velocity=0.20,
        position_gain=10000.0,
        velocity_gain=500.0,
        force_limits=(100.0,),
        tolerance=0.01,
        residual_speed=0.02,
        timeout_s=5.0,
    )
    extension: AxisParameters = AxisParameters(
        name="extension",
        joint_names=EXTENSION_JOINT_NAMES,
        lower=0.0,
        upper=5.0,
        home=0.02,
        maximum_velocity=0.60,
        # 142 N / (1.90 mm - 0.11 mm required correction) ~= 79.3 kN/m.
        # Keep margin below the rejected 150 kN/m saturated/oscillatory trial.
        position_gain=80000.0,
        velocity_gain=1000.0,
        force_limits=(200.0,),
        tolerance=0.01,
        residual_speed=0.03,
        # The coupled followers were 0.05--0.10 mm outside their 2.5 mm
        # component bands at 10.0 s while still converging at 0.49 mm/s.
        # Preserve gain, force, margin, and tolerance; bound settling at 10.5 s.
        timeout_s=10.5,
        actuated_joint_names=("mast_extension",),
        distribution="equal",
        lower_target_margin=0.01,
        upper_target_margin=0.001,
    )
    stabilizers: AxisParameters = AxisParameters(
        name="stabilizers",
        joint_names=STABILIZER_JOINT_NAMES,
        lower=0.0,
        upper=0.30,
        home=0.0,
        maximum_velocity=0.12,
        # Loaded left support held 25.46 N at 5.092 mm error; 5.092 kN/m is
        # the measured lower bound for the unchanged 5 mm component band.
        position_gain=5150.0,
        velocity_gain=500.0,
        force_limits=(300.0, 300.0),
        tolerance=0.005,
        residual_speed=0.01,
        timeout_s=5.0,
        distribution="mirrored",
        lower_target_margin=0.0,
    )
    stabilizer_support_target_m: float = 0.285

    def __post_init__(self) -> None:
        positive = (
            self.timestep_s,
            self.initial_height_m,
            self.settle_time_s,
            self.stop_settle_time_s,
            self.maximum_base_drift_m,
            self.maximum_tilt_rad,
            self.stabilizer_support_target_m,
        )
        if self.seed < 0 or any(
            not isfinite(value) or value <= 0.0 for value in positive
        ):
            raise ValueError("articulation parameters must be finite and positive")
        if not (
            self.stabilizers.lower
            <= self.stabilizer_support_target_m
            <= self.stabilizers.upper
        ):
            raise ValueError("stabilizer support target exceeds the joint limits")

    @property
    def axes(self) -> tuple[AxisParameters, ...]:
        return (self.yaw, self.elevation, self.extension, self.stabilizers)


@dataclass(frozen=True)
class ArticulationSample:
    simulation_time_s: float
    base_position_m: tuple[float, float, float]
    base_quaternion_wxyz: tuple[float, float, float, float]
    base_velocity_mps_radps: tuple[float, float, float, float, float, float]
    semantic_positions: dict[str, float]
    semantic_speeds: dict[str, float]
    physical_positions: dict[str, tuple[float, ...]]
    stabilizer_foot_contacts: tuple[bool, bool]

    def has_finite_state(self) -> bool:
        """Return whether every sampled numeric Genesis value is finite."""
        values = (
            *self.base_position_m,
            *self.base_quaternion_wxyz,
            *self.base_velocity_mps_radps,
            *self.semantic_positions.values(),
            *self.semantic_speeds.values(),
            *(
                value
                for positions in self.physical_positions.values()
                for value in positions
            ),
        )
        return isfinite(self.simulation_time_s) and all(
            isfinite(value) for value in values
        )

    def remains_inside_limits(self, parameters: ArticulationParameters) -> bool:
        """Check grouped coordinates and every underlying URDF joint limit."""
        return all(
            axis.name in self.semantic_positions
            and axis.name in self.physical_positions
            and axis.lower <= self.semantic_positions[axis.name] <= axis.upper
            and axis.physical_positions_inside_limits(
                self.physical_positions[axis.name]
            )
            for axis in parameters.axes
        )


@dataclass(frozen=True)
class ArticulationMotionResult:
    axis: str
    requested_target: float
    status: MotionStatus
    samples: tuple[ArticulationSample, ...]
    commanded_targets: tuple[float, ...]
    rejected_reason: str | None = None
    terminal_hold_positions: dict[str, tuple[float, ...]] | None = None

    @property
    def final_position(self) -> float:
        return self.samples[-1].semantic_positions[self.axis]

    @property
    def final_speed(self) -> float:
        return self.samples[-1].semantic_speeds[self.axis]

    @property
    def nonterminal_progress_samples(self) -> int:
        tolerance = 1.0e-8
        start = self.samples[0].semantic_positions[self.axis]
        direction = copysign(1.0, self.requested_target - start)
        return sum(
            1
            for sample in self.samples[1:-1]
            if direction * (sample.semantic_positions[self.axis] - start) > tolerance
            and abs(sample.semantic_positions[self.axis] - self.requested_target)
            > tolerance
        )

    @property
    def monotonically_progresses(self) -> bool:
        start = self.samples[0].semantic_positions[self.axis]
        direction = copysign(1.0, self.requested_target - start)
        positions = [sample.semantic_positions[self.axis] for sample in self.samples]
        return all(
            direction * (current - previous) >= -1.0e-3
            for previous, current in zip(positions, positions[1:])
        )


@dataclass(frozen=True)
class ArticulationSequenceResult:
    """Ordered nominal R3 deployment, work pose, and retraction evidence."""

    start: ArticulationSample
    commands: tuple[ArticulationMotionResult, ...]

    @property
    def samples(self) -> tuple[ArticulationSample, ...]:
        return (
            self.start,
            *(sample for item in self.commands for sample in item.samples),
        )


class GenesisArticulationEvaluator:
    """One reusable full-physics scene for all direct R3 motion cases."""

    def __init__(
        self,
        parameters: ArticulationParameters | None = None,
        *,
        render_frames: bool = False,
    ) -> None:
        self.parameters = parameters or ArticulationParameters()
        gs = get_genesis_module(self.parameters.seed)
        self._scene = cast(
            _Scene,
            create_genesis_scene(
                gs,
                sim_options=gs.options.SimOptions(
                    dt=self.parameters.timestep_s, gravity=(0.0, 0.0, -9.81)
                ),
                rigid_options=gs.options.RigidOptions(
                    enable_collision=True,
                    enable_self_collision=False,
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
                pos=(8.0, -8.0, 5.0),
                lookat=(0.0, 0.0, 3.0),
                up=(0.0, 0.0, 1.0),
                fov=50.0,
                GUI=False,
            )
            if render_frames
            else None
        )
        self._detail_camera = (
            self._scene.add_camera(
                res=(960, 720),
                pos=(-1.8, -2.2, 1.2),
                lookat=(-0.10, 0.0, 0.38),
                up=(0.0, 0.0, 1.0),
                fov=35.0,
                GUI=False,
            )
            if render_frames
            else None
        )
        self._support_camera = (
            self._scene.add_camera(
                res=(960, 720),
                pos=(1.3, 0.0, 0.28),
                lookat=(0.0, 0.0, 0.08),
                up=(0.0, 0.0, 1.0),
                fov=38.0,
                GUI=False,
            )
            if render_frames
            else None
        )
        build_genesis_scene(self._scene)
        self._joints = {joint.name: joint for joint in self._robot.joints}
        self._links = {link.name: link for link in self._robot.links}
        self._indices = {
            axis.name: [self._single_dof_index(name) for name in axis.joint_names]
            for axis in self.parameters.axes
        }
        self._actuator_indices = {
            axis.name: [
                self._single_dof_index(name) for name in axis.actuator_joint_names
            ]
            for axis in self.parameters.axes
        }
        self._wheel_indices = [
            self._single_dof_index(name) for name in WHEEL_JOINT_NAMES
        ]
        self._foot_link_indices = [
            self._links[name].idx_local for name in STABILIZER_FOOT_LINK_NAMES
        ]
        self._targets = {
            axis.name: axis.controller_target(axis.home)
            for axis in self.parameters.axes
        }
        self._simulation_time_s = 0.0
        self._configure_controllers()
        self._elastic_mast = GenesisRuntimeElasticMast(self._robot)

    def close(self) -> None:
        self._scene.destroy()

    def reset(self) -> ArticulationSample:
        """Reset, apply neutral controller targets, and physically settle."""
        self._scene.reset()
        self._simulation_time_s = 0.0
        self._targets = {
            axis.name: axis.controller_target(axis.home)
            for axis in self.parameters.axes
        }
        self._command_all_targets()
        self._robot.control_dofs_velocity(
            [0.0] * len(self._wheel_indices), dofs_idx_local=self._wheel_indices
        )
        self._step_count(self.parameters.settle_time_s)
        return self.sample()

    def command(
        self,
        axis_name: str,
        target: float,
        *,
        timeout_s: float | None = None,
        stop_after_s: float | None = None,
        frame_handler: Callable[[str, object], None] | None = None,
    ) -> ArticulationMotionResult:
        """Run one bounded persistent target and return its sampled trajectory."""
        axis = self._axis(axis_name)
        start = self.sample()
        if not isfinite(target) or target < axis.lower or target > axis.upper:
            terminal_hold_positions = self._hold_measured_positions()
            self._step_count(self.parameters.stop_settle_time_s)
            return ArticulationMotionResult(
                axis=axis.name,
                requested_target=target,
                status=MotionStatus.REJECTED,
                samples=(start, self.sample()),
                commanded_targets=(),
                rejected_reason=(
                    f"target {target!r} is outside [{axis.lower}, {axis.upper}]"
                ),
                terminal_hold_positions=terminal_hold_positions,
            )

        selected_timeout = axis.timeout_s if timeout_s is None else timeout_s
        if not isfinite(selected_timeout) or selected_timeout <= 0.0:
            raise ValueError("timeout must be finite and positive")
        if stop_after_s is not None and (
            not isfinite(stop_after_s) or stop_after_s <= 0.0
        ):
            raise ValueError("stop time must be finite and positive")

        samples = [start]
        commanded_targets: list[float] = []
        effective_target = axis.controller_target(target)
        setpoint = start.semantic_positions[axis.name]
        midpoint = (setpoint + effective_target) / 2.0
        midpoint_captured = False
        self._capture_frame("start", frame_handler)
        status = MotionStatus.TIMED_OUT
        for step_index in range(self._steps(selected_timeout)):
            elapsed = step_index * self.parameters.timestep_s
            if stop_after_s is not None and elapsed >= stop_after_s:
                status = MotionStatus.STOPPED
                break
            setpoint = move_towards(
                setpoint,
                effective_target,
                axis.maximum_velocity * self.parameters.timestep_s,
            )
            self._targets[axis.name] = setpoint
            self._command_all_targets()
            commanded_targets.append(setpoint)
            self._step_once()
            samples.append(self.sample())
            if len(samples) == 2:
                self._capture_frame("first_step", frame_handler)
            if not midpoint_captured and (
                (
                    effective_target >= start.semantic_positions[axis.name]
                    and setpoint >= midpoint
                )
                or (
                    effective_target < start.semantic_positions[axis.name]
                    and setpoint <= midpoint
                )
            ):
                self._capture_frame("midpoint", frame_handler)
                midpoint_captured = True
            if (
                abs(samples[-1].semantic_positions[axis.name] - target)
                <= axis.tolerance
                and axis.physical_target_reached(
                    samples[-1].physical_positions[axis.name], target
                )
                and samples[-1].semantic_speeds[axis.name] <= axis.residual_speed
                and setpoint == effective_target
            ):
                status = MotionStatus.COMPLETED
                break

        terminal_hold_positions = None
        if status is not MotionStatus.COMPLETED:
            terminal_hold_positions = self._hold_measured_positions()
            self._step_count(self.parameters.stop_settle_time_s)
            samples.append(self.sample())
        self._capture_frame(status.value, frame_handler)
        return ArticulationMotionResult(
            axis=axis.name,
            requested_target=target,
            status=status,
            samples=tuple(samples),
            commanded_targets=tuple(commanded_targets),
            terminal_hold_positions=terminal_hold_positions,
        )

    def sample(self) -> ArticulationSample:
        qpos = _float_list(self._robot.get_qpos())
        dof_positions = _float_list(self._robot.get_dofs_position())
        dof_velocities = _float_list(self._robot.get_dofs_velocity())
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        physical_positions = {
            axis.name: tuple(dof_positions[index] for index in self._indices[axis.name])
            for axis in self.parameters.axes
        }
        semantic_positions = {
            axis.name: axis.semantic_position(physical_positions[axis.name])
            for axis in self.parameters.axes
        }
        semantic_speeds = {
            axis.name: axis.semantic_speed(
                tuple(dof_velocities[index] for index in self._indices[axis.name])
            )
            for axis in self.parameters.axes
        }
        return ArticulationSample(
            simulation_time_s=self._simulation_time_s,
            base_position_m=(qpos[0], qpos[1], qpos[2]),
            base_quaternion_wxyz=(qpos[3], qpos[4], qpos[5], qpos[6]),
            base_velocity_mps_radps=cast(
                tuple[float, float, float, float, float, float],
                tuple(dof_velocities[:6]),
            ),
            semantic_positions=semantic_positions,
            semantic_speeds=semantic_speeds,
            physical_positions=physical_positions,
            stabilizer_foot_contacts=cast(
                tuple[bool, bool],
                tuple(
                    _has_contact(contact_forces[index])
                    for index in self._foot_link_indices
                ),
            ),
        )

    def capture_frame(
        self, phase: str, frame_handler: Callable[[str, object], None]
    ) -> None:
        self._capture_frame(phase, frame_handler)

    def capture_detail_frame(
        self, phase: str, frame_handler: Callable[[str, object], None]
    ) -> None:
        """Capture the fixed close view of supports and mast mechanisms."""
        if self._detail_camera is None:
            raise ValueError("detail capture requires render_frames=True")
        rgb, _, _, _ = self._detail_camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis detail camera did not return an RGB frame")
        frame_handler(phase, rgb)

    def capture_support_frame(
        self, phase: str, frame_handler: Callable[[str, object], None]
    ) -> None:
        """Capture the low fixed view of both stabilizer legs and feet."""
        if self._support_camera is None:
            raise ValueError("support capture requires render_frames=True")
        rgb, _, _, _ = self._support_camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis support camera did not return an RGB frame")
        frame_handler(phase, rgb)

    def _configure_controllers(self) -> None:
        for axis in self.parameters.axes:
            indices = self._actuator_indices[axis.name]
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

    def _command_all_targets(self) -> None:
        for axis in self.parameters.axes:
            self._robot.control_dofs_position(
                list(axis.actuator_targets(self._targets[axis.name])),
                dofs_idx_local=self._actuator_indices[axis.name],
            )

    def _hold_measured_positions(self) -> dict[str, tuple[float, ...]]:
        """Replace every persistent target with the current measured pose."""
        positions = _float_list(self._robot.get_dofs_position())
        held: dict[str, tuple[float, ...]] = {}
        for axis in self.parameters.axes:
            indices = self._indices[axis.name]
            measured = tuple(positions[index] for index in indices)
            self._targets[axis.name] = axis.semantic_position(measured)
            self._robot.control_dofs_position(
                list(axis.measured_actuator_targets(measured)),
                dofs_idx_local=self._actuator_indices[axis.name],
            )
            held[axis.name] = measured
        return held

    def _axis(self, name: str) -> AxisParameters:
        for axis in self.parameters.axes:
            if axis.name == name:
                return axis
        raise ValueError(f"unknown articulation axis: {name}")

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]

    def _step_once(self) -> None:
        self._elastic_mast.prepare_step(
            self._measured_semantic_position(self.parameters.extension)
        )
        self._scene.step()
        self._simulation_time_s += self.parameters.timestep_s

    def _measured_semantic_position(self, axis: AxisParameters) -> float:
        positions = _float_list(self._robot.get_dofs_position())
        return axis.semantic_position(
            tuple(positions[index] for index in self._indices[axis.name])
        )

    def _step_count(self, duration_s: float) -> None:
        for _ in range(self._steps(duration_s)):
            self._step_once()

    def _steps(self, duration_s: float) -> int:
        steps = round(duration_s / self.parameters.timestep_s)
        if abs(steps * self.parameters.timestep_s - duration_s) > 1.0e-9:
            raise ValueError("duration must be an exact multiple of the timestep")
        return steps

    def _capture_frame(
        self,
        phase: str,
        frame_handler: Callable[[str, object], None] | None,
    ) -> None:
        if frame_handler is None:
            return
        if self._camera is None:
            raise ValueError("frame capture requires render_frames=True")
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis camera did not return an RGB frame")
        frame_handler(phase, rgb)


def move_towards(current: float, target: float, maximum_delta: float) -> float:
    """Advance one finite setpoint step without overshooting its target."""
    if not all(isfinite(value) for value in (current, target, maximum_delta)):
        raise ValueError("profile values must be finite")
    if maximum_delta <= 0.0:
        raise ValueError("maximum delta must be positive")
    delta = target - current
    if abs(delta) <= maximum_delta:
        return target
    return current + copysign(maximum_delta, delta)


def run_nominal_sequence(
    evaluator: GenesisArticulationEvaluator,
    *,
    extension_target_m: float = 5.0,
    frame_handler_factory: Callable[[str], Callable[[str, object], None] | None]
    | None = None,
) -> ArticulationSequenceResult:
    """Deploy, articulate to a work pose, and return every mechanism home."""
    start = evaluator.reset()
    commands = (
        ("stabilizers", evaluator.parameters.stabilizer_support_target_m),
        ("yaw", 0.60),
        ("elevation", 0.30),
        ("extension", extension_target_m),
        ("extension", 0.0),
        ("elevation", 0.0),
        ("yaw", 0.0),
        ("stabilizers", 0.0),
    )
    results = tuple(
        evaluator.command(
            axis,
            target,
            frame_handler=(
                frame_handler_factory(f"{index:02d}-{axis}")
                if frame_handler_factory is not None
                else None
            ),
        )
        for index, (axis, target) in enumerate(commands, start=1)
    )
    return ArticulationSequenceResult(start=start, commands=results)


def planar_drift_m(first: ArticulationSample, last: ArticulationSample) -> float:
    dx = last.base_position_m[0] - first.base_position_m[0]
    dy = last.base_position_m[1] - first.base_position_m[1]
    return sqrt(dx * dx + dy * dy)


def roll_pitch_rad(sample: ArticulationSample) -> tuple[float, float]:
    w, x, y, z = sample.base_quaternion_wxyz
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_sine = 2.0 * (w * y - z * x)
    pitch = (
        copysign(pi / 2.0, pitch_sine) if abs(pitch_sine) >= 1.0 else asin(pitch_sine)
    )
    return roll, pitch


def _has_contact(force: list[float]) -> bool:
    return sum(component * component for component in force) > 1.0e-8
