"""Genesis 1.2.2 CPU adapter behind simulator-neutral runtime contracts."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

import structlog

from robot_cleaner.domain.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.domain.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.simulation.contracts import (
    ActuatorId,
    ReplayResult,
    SensorId,
    SimulationFault,
    SimulationFaultCode,
    SimulationObservation,
)

logger = structlog.get_logger(__name__)

MAST_EXTENSION_JOINTS: tuple[str, ...] = (
    "mast_extension",
    "mast_extension_stage_2",
    "mast_extension_stage_3",
    "mast_extension_stage_4",
)


class _ArrayLike(Protocol):
    def tolist(self) -> object: ...


class _TensorLike(Protocol):
    def detach(self) -> "_TensorLike": ...

    def cpu(self) -> "_TensorLike": ...

    def tolist(self) -> object: ...


class _GenesisJoint(Protocol):
    name: str
    dofs_idx_local: Sequence[int]
    dofs_limit: _ArrayLike


class _GenesisLink(Protocol):
    name: str
    idx_local: int


class GenesisEntityProtocol(Protocol):
    n_dofs: int
    joints: Sequence[_GenesisJoint]
    links: Sequence[_GenesisLink]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_position(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_links_net_contact_force(self) -> _TensorLike: ...

    def set_dofs_velocity(
        self, velocity: Sequence[float], dofs_idx_local: Sequence[int]
    ) -> None: ...

    def set_dofs_position(
        self,
        position: Sequence[float],
        dofs_idx_local: Sequence[int],
        *,
        zero_velocity: bool = False,
    ) -> None: ...


class GenesisSceneProtocol(Protocol):
    def add_entity(
        self,
        morph: object,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> GenesisEntityProtocol: ...

    def build(self) -> None: ...

    def step(self) -> None: ...

    def reset(self) -> None: ...

    def destroy(self) -> None: ...


class _OptionsNamespace(Protocol):
    def SimOptions(
        self, *, dt: float, gravity: tuple[float, float, float]
    ) -> object: ...

    def VisOptions(
        self,
        *,
        background_color: tuple[float, float, float],
        ambient_light: tuple[float, float, float],
        shadow: bool,
        plane_reflection: bool,
        show_cameras: bool = False,
        segmentation_level: str = "entity",
    ) -> object: ...


class _MorphsNamespace(Protocol):
    def Plane(self) -> object: ...

    def Box(
        self,
        *,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        euler: tuple[float, float, float] | None = None,
        fixed: bool,
        collision: bool,
    ) -> object: ...

    def Terrain(
        self,
        *,
        height_field: object,
        horizontal_scale: float,
        vertical_scale: float,
        pos: tuple[float, float, float],
    ) -> object: ...

    def Mesh(
        self,
        *,
        file: str,
        fixed: bool,
        collision: bool,
        visualization: bool = True,
        pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
        euler: tuple[float, float, float] | None = None,
    ) -> object: ...

    def USD(
        self, *, file: str, fixed: bool, collision: bool, prim_path: str | None = None
    ) -> object: ...

    def URDF(
        self,
        *,
        file: str,
        pos: tuple[float, float, float],
        fixed: bool,
        merge_fixed_links: bool,
    ) -> object: ...


class _MaterialsNamespace(Protocol):
    def Kinematic(self) -> object: ...


class _SurfacesNamespace(Protocol):
    def Default(
        self,
        *,
        color: tuple[float, float, float],
        opacity: float | None = None,
        double_sided: bool | None = None,
    ) -> object: ...


class _GenesisModule(Protocol):
    cpu: object
    options: _OptionsNamespace
    morphs: _MorphsNamespace
    materials: _MaterialsNamespace
    surfaces: _SurfacesNamespace

    def init(
        self,
        *,
        backend: object,
        seed: int,
        logging_level: str,
        performance_mode: bool,
    ) -> None: ...

    def set_random_seed(self, seed: int) -> None: ...

    def destroy(self) -> None: ...

    def Scene(
        self,
        *,
        sim_options: object,
        vis_options: object | None = None,
        show_viewer: bool,
    ) -> GenesisSceneProtocol: ...


_genesis_module: _GenesisModule | None = None


def get_genesis_module(seed: int) -> _GenesisModule:
    global _genesis_module
    if _genesis_module is None:
        module = cast(_GenesisModule, import_module("genesis"))
        module.init(
            backend=module.cpu,
            seed=seed,
            logging_level="warning",
            performance_mode=False,
        )
        _genesis_module = module
        logger.info("simulation.genesis_initialized", backend="cpu", seed=seed)
    else:
        _genesis_module.set_random_seed(seed)
    return _genesis_module


def release_genesis_review_runtime() -> None:
    """Release Genesis globals after an isolated render pass has destroyed scenes.

    This is intentionally not a general runtime reset.  It is only for review
    renderers that have completed a pass and must bound native terrain/SDF
    resources before starting the next independent diagnostic pass.
    """
    global _genesis_module
    if _genesis_module is None:
        return
    _genesis_module.destroy()
    _genesis_module = None


@dataclass
class GenesisSimulationClock:
    """Simulation time advanced exclusively by Genesis scene steps."""

    time_step_s: float
    step_count: int = 0

    @property
    def now_s(self) -> float:
        return self.step_count * self.time_step_s

    def advanced(self) -> None:
        self.step_count += 1

    def reset(self) -> None:
        self.step_count = 0


@dataclass(frozen=True)
class GenesisStaticUrdfAsset:
    """A fixed static URDF asset owned exclusively by the Genesis boundary."""

    path: Path
    position_m: tuple[float, float, float]


@dataclass(frozen=True)
class _JointBinding:
    dof_indices: tuple[int, ...]
    component_limits: tuple[tuple[float, float], ...]

    @property
    def limits(self) -> tuple[float, float]:
        """Return the aggregate simulator-neutral actuator limits."""
        return (
            sum(lower for lower, _ in self.component_limits),
            sum(upper for _, upper in self.component_limits),
        )

    def component_targets(self, target: float) -> tuple[float, ...]:
        """Distribute one semantic target proportionally across physical joints."""
        lower, upper = self.limits
        if upper <= lower:
            raise ValueError("Genesis model contract has a degenerate joint range")
        fraction = (target - lower) / (upper - lower)
        return tuple(
            component_lower + fraction * (component_upper - component_lower)
            for component_lower, component_upper in self.component_limits
        )


@dataclass
class GenesisEnvironment:
    """Headless CPU Genesis environment implementing runtime command contracts."""

    seed: int = 0
    time_step_s: float = 0.01
    static_urdf_assets: tuple[GenesisStaticUrdfAsset, ...] = ()
    clock: GenesisSimulationClock = field(init=False)
    _scene: GenesisSceneProtocol = field(init=False)
    _robot: GenesisEntityProtocol = field(init=False)
    _bindings: dict[ActuatorId, _JointBinding] = field(init=False)
    _link_indices: dict[SensorId, int] = field(init=False)
    _faults: list[SimulationFault] = field(default_factory=list, init=False)
    _sequence_id: int = field(default=0, init=False)
    _water_enabled: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if self.seed < 0:
            raise ValueError("Genesis seed must be non-negative")
        if self.time_step_s <= 0.0:
            raise ValueError("Genesis time step must be positive")
        self.clock = GenesisSimulationClock(self.time_step_s)
        gs = get_genesis_module(self.seed)
        self._scene = gs.Scene(
            sim_options=gs.options.SimOptions(
                dt=self.time_step_s, gravity=(0.0, 0.0, -9.81)
            ),
            show_viewer=False,
        )
        self._scene.add_entity(gs.morphs.Plane())
        for asset in self.static_urdf_assets:
            self._scene.add_entity(
                gs.morphs.URDF(
                    file=str(asset.path),
                    pos=asset.position_m,
                    fixed=True,
                    merge_fixed_links=True,
                )
            )
        self._robot = self._scene.add_entity(
            gs.morphs.URDF(
                file=str(robot_description_path()),
                pos=(0.0, 0.0, 0.2),
                fixed=False,
                merge_fixed_links=False,
            )
        )
        self._scene.build()
        self._bindings = self._resolve_bindings()
        self._link_indices = self._resolve_link_indices()
        logger.info(
            "simulation.environment_ready",
            backend="cpu",
            seed=self.seed,
            time_step_s=self.time_step_s,
            robot_description=str(robot_description_path()),
        )

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        return tuple(self._faults)

    def reset(self, seed: int | None = None) -> SimulationObservation:
        """Reset Genesis state, simulation time, event revision, water, and faults."""
        if seed is not None:
            if seed < 0:
                raise ValueError("Genesis seed must be non-negative")
            self.seed = seed
            get_genesis_module(seed).set_random_seed(seed)
        self._scene.reset()
        self.clock.reset()
        self._sequence_id = 0
        self._water_enabled = False
        self._faults.clear()
        logger.info("simulation.environment_reset", seed=self.seed)
        return self.observe()

    def step(self, steps: int = 1) -> SimulationObservation:
        """Advance Genesis and simulation time by an explicit number of steps."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._scene.step()
            self.clock.advanced()
            self._sequence_id += 1
        return self.observe()

    def observe(self) -> SimulationObservation:
        """Map Genesis tensors into stable simulator-neutral semantic fields."""
        qpos = _float_list(self._robot.get_qpos())
        dof_position = _float_list(self._robot.get_dofs_position())
        dof_velocity = _float_list(self._robot.get_dofs_velocity())
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        return SimulationObservation(
            sequence_id=self._sequence_id,
            simulation_time_s=self.clock.now_s,
            chassis_position_m=(qpos[0], qpos[1], qpos[2]),
            chassis_quaternion_wxyz=(qpos[3], qpos[4], qpos[5], qpos[6]),
            chassis_velocity=(
                dof_velocity[0],
                dof_velocity[1],
                dof_velocity[2],
                dof_velocity[3],
                dof_velocity[4],
                dof_velocity[5],
            ),
            joint_positions={
                semantic_id: sum(
                    dof_position[dof_index] for dof_index in binding.dof_indices
                )
                for semantic_id, binding in self._bindings.items()
            },
            joint_limits={
                semantic_id: binding.limits
                for semantic_id, binding in self._bindings.items()
            },
            contacts={
                sensor_id: _has_contact(contact_forces[link_index])
                for sensor_id, link_index in self._link_indices.items()
            },
            water_enabled=self._water_enabled,
        )

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Map semantic planar velocity to the free chassis DOFs and step once."""
        self._robot.set_dofs_velocity(
            [
                command.linear_velocity_mps,
                0.0,
                0.0,
                0.0,
                0.0,
                command.angular_velocity_radps,
            ],
            dofs_idx_local=[0, 1, 2, 3, 4, 5],
        )
        self.step()
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        """Apply bounded mast positions or return a typed joint-limit rejection."""
        targets = {
            ActuatorId.MAST_YAW: command.yaw_rad,
            ActuatorId.MAST_ELEVATION: command.elevation_rad,
            ActuatorId.MAST_EXTENSION: command.extension_m,
        }
        failure = self._first_limit_failure(targets)
        if failure is not None:
            self._faults.append(failure)
            logger.warning(
                "simulation.command_rejected",
                command_sequence_id=command.sequence_id,
                fault_code=failure.code.value,
                semantic_id=(
                    failure.semantic_id.value
                    if failure.semantic_id is not None
                    else None
                ),
                simulation_time_s=failure.simulation_time_s,
                detail=failure.detail,
            )
            return ActuatorCommandResult(
                command_sequence_id=command.sequence_id,
                completed_at_s=self.clock.now_s,
                command_type="mast_position",
                status=CommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        physical_targets: list[float] = []
        physical_dof_indices: list[int] = []
        for semantic_id, target in targets.items():
            binding = self._bindings[semantic_id]
            physical_targets.extend(binding.component_targets(target))
            physical_dof_indices.extend(binding.dof_indices)
        self._robot.set_dofs_position(
            physical_targets,
            dofs_idx_local=physical_dof_indices,
            zero_velocity=True,
        )
        self.step()
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="mast_position",
        )

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        """Represent the simulator water contract without detailed fluid physics."""
        self._water_enabled = command.enabled
        self._sequence_id += 1
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="water_set",
        )

    def halt_motion(self) -> None:
        """Stop free-base velocity and water without advancing simulation time."""
        self._robot.set_dofs_velocity(
            [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            dofs_idx_local=[0, 1, 2, 3, 4, 5],
        )
        self._water_enabled = False
        self._sequence_id += 1

    def close(self) -> None:
        """Release the Genesis scene owned by this adapter."""
        self._scene.destroy()
        logger.info(
            "simulation.environment_closed",
            seed=self.seed,
            simulation_time_s=self.clock.now_s,
        )

    def _resolve_bindings(self) -> dict[ActuatorId, _JointBinding]:
        joint_names = {
            ActuatorId.MAST_YAW: ("mast_yaw",),
            ActuatorId.MAST_ELEVATION: ("mast_elevation",),
            ActuatorId.MAST_EXTENSION: MAST_EXTENSION_JOINTS,
            ActuatorId.STABILIZER_LEFT: ("stabilizer_left",),
            ActuatorId.STABILIZER_RIGHT: ("stabilizer_right",),
            ActuatorId.CAMERA_ELEVATED_EXTENSION: ("elevated_camera_extension",),
        }
        joints = {joint.name: joint for joint in self._robot.joints}
        bindings: dict[ActuatorId, _JointBinding] = {}
        for semantic_id, physical_joint_names in joint_names.items():
            physical_joints = tuple(joints.get(name) for name in physical_joint_names)
            if any(
                joint is None or len(joint.dofs_idx_local) != 1
                for joint in physical_joints
            ):
                raise ValueError(
                    "Genesis model contract missing single-DOF joint(s) "
                    + ",".join(physical_joint_names)
                )
            resolved_joints = cast(tuple[_GenesisJoint, ...], physical_joints)
            bindings[semantic_id] = _JointBinding(
                dof_indices=tuple(joint.dofs_idx_local[0] for joint in resolved_joints),
                component_limits=tuple(
                    (
                        _float_matrix(joint.dofs_limit)[0][0],
                        _float_matrix(joint.dofs_limit)[0][1],
                    )
                    for joint in resolved_joints
                ),
            )
        return bindings

    def _resolve_link_indices(self) -> dict[SensorId, int]:
        links = {link.name: link.idx_local for link in self._robot.links}
        required_frames = {
            SensorId.CAMERA_FRONT_FRAME: "front_chassis_camera",
            SensorId.CAMERA_REAR_FRAME: "rear_chassis_camera",
            SensorId.CAMERA_ELEVATED_FRAME: "elevated_camera",
            SensorId.CAMERA_CLEANING_HEAD_FRAME: "cleaning_head_camera",
        }
        required = {
            SensorId.STABILIZER_LEFT_CONTACT: "stabilizer_left_foot",
            SensorId.STABILIZER_RIGHT_CONTACT: "stabilizer_right_foot",
        }
        model_links = {*required.values(), *required_frames.values()}
        if any(link_name not in links for link_name in model_links):
            raise ValueError("Genesis model contract missing required semantic links")
        return {
            sensor_id: links[link_name] for sensor_id, link_name in required.items()
        }

    def _first_limit_failure(
        self, targets: dict[ActuatorId, float]
    ) -> SimulationFault | None:
        for semantic_id, target in targets.items():
            lower, upper = self._bindings[semantic_id].limits
            if target < lower or target > upper:
                return SimulationFault(
                    code=SimulationFaultCode.JOINT_LIMIT,
                    simulation_time_s=self.clock.now_s,
                    semantic_id=semantic_id,
                    detail=f"target {target} outside [{lower}, {upper}]",
                )
        return None


def run_fixed_seed_smoke(
    environment: GenesisEnvironment, *, seed: int, steps: int = 8
) -> ReplayResult:
    """Run a short deterministic drive/stop scenario using simulation time only."""
    if steps < 2:
        raise ValueError("smoke replay requires at least two steps")
    environment.reset(seed)
    environment.execute_drive(
        DriveVelocityCommand(
            sequence_id=1,
            issued_at_s=environment.clock.now_s,
            linear_velocity_mps=0.1,
            angular_velocity_radps=0.05,
        )
    )
    if steps > 2:
        environment.step(steps - 2)
    environment.execute_drive(
        DriveVelocityCommand(
            sequence_id=2,
            issued_at_s=environment.clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    return ReplayResult(
        seed=seed,
        steps=steps,
        final_observation=environment.observe(),
        faults=environment.faults,
    )


def robot_description_path() -> Path:
    return Path(__file__).with_name("assets") / "p0_robot.urdf"


def single_pane_description_path() -> Path:
    """Return M5's fixed rectangular-pane Genesis asset."""
    return Path(__file__).with_name("assets") / "single_pane.urdf"


def _float_list(value: _TensorLike) -> list[float]:
    raw = value.detach().cpu().tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis tensor did not produce a list")
    return [_as_float(item) for item in cast(list[object], raw)]


def _float_matrix(value: _TensorLike | _ArrayLike) -> list[list[float]]:
    raw = value.tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis array did not produce a matrix")
    matrix: list[list[float]] = []
    for row in cast(list[object], raw):
        if not isinstance(row, list):
            raise TypeError("Genesis array row is not a list")
        matrix.append([_as_float(item) for item in cast(list[object], row)])
    return matrix


def _as_float(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError("Genesis numeric output contains a non-number")
    return float(value)


def _has_contact(force: Sequence[float]) -> bool:
    return sum(component * component for component in force) > 1.0e-8
