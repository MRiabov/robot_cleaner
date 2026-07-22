"""Genesis 1.2.2 CPU adapter behind simulator-neutral runtime contracts."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import ceil
from typing import TYPE_CHECKING, cast

import structlog

from robot_cleaner.contracts.control.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.manual import ManualInputEvent
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.jobs.cleaning import MastTargetPose
from robot_cleaner.simulation.environment.contracts import (
    ActuatorId,
    ReplayResult,
    SensorId,
    SimulationFault,
    SimulationFaultCode,
    SimulationObservation,
)
from robot_cleaner.simulation.genesis.robot.cleaning.runtime import GenesisRuntimeBrush
from robot_cleaner.simulation.genesis.runtime.assets import (
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.assets import (
    single_pane_description_path as single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.benchmarking import (
    GenesisBenchmarkDiagnostics,
)
from robot_cleaner.simulation.genesis.runtime.bindings import (
    MAST_EXTENSION_JOINTS as MAST_EXTENSION_JOINTS,
)
from robot_cleaner.simulation.genesis.runtime.bindings import (
    resolve_contact_link_indices,
    resolve_joint_bindings,
)
from robot_cleaner.simulation.genesis.runtime.conversions import (
    float_list as _float_list,
)
from robot_cleaner.simulation.genesis.runtime.conversions import (
    float_matrix as _float_matrix,
)
from robot_cleaner.simulation.genesis.runtime.conversions import (
    has_contact as _has_contact,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    GENESIS_CONTROL_TIME_STEP_S,
    GENESIS_SOLVER_SUBSTEPS,
    release_genesis_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    get_genesis_module as _get_genesis_module,
)
from robot_cleaner.simulation.genesis.runtime.protocols import (
    GenesisCameraProtocol,
    GenesisEntityProtocol,
    GenesisSceneProtocol,
    _CameraProtocol,
    _GenesisModule,
)
from robot_cleaner.simulation.genesis.runtime.scene import (
    GenesisPrebuiltAssembly,
    GenesisRuntimeSceneConfig,
    build_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisSimulationClock,
    GenesisStaticUrdfAsset,
    JointBinding,
)
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    register_environment_manual_viewer_controls,
    set_manual_viewer_visible,
)
from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    MANUAL_VIEWER_REFRESH_RATE_HZ,
    ManualViewerUpdateScheduler,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    RuntimeElasticMastObservation,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
        GenesisMechanismObservation,
        GenesisRuntimeMechanisms,
    )

logger = structlog.get_logger(__name__)


def get_genesis_module(seed: int) -> _GenesisModule:
    """Return the process-global Genesis module through lifecycle authority."""
    return cast(_GenesisModule, _get_genesis_module(seed))


def release_genesis_review_runtime() -> None:
    """Release Genesis globals after an isolated render pass has destroyed scenes.

    This is not a general runtime reset. It only bounds native terrain/SDF
    resources between completed review passes.
    """
    release_genesis_runtime()


@dataclass
class GenesisEnvironment(GenesisBenchmarkDiagnostics):
    """CPU Genesis environment implementing runtime command contracts."""

    seed: int = 0
    time_step_s: float = GENESIS_CONTROL_TIME_STEP_S
    solver_substeps: int = GENESIS_SOLVER_SUBSTEPS
    static_urdf_assets: tuple[GenesisStaticUrdfAsset, ...] = ()
    camera_resolution: tuple[int, int] | None = None
    brush_capability_mode: BrushCapabilityMode = BrushCapabilityMode.VISUAL_ONLY
    brush_parameters: BrushParameters = field(default_factory=BrushParameters)
    include_r4_contact_fixture: bool = False
    render_review_frames: bool = False
    show_viewer: bool = False
    manual_viewer_controls: bool = False
    mobility_hold_velocity_gain: float = 50.0
    prebuilt_assembly: GenesisPrebuiltAssembly | None = None
    clock: GenesisSimulationClock = field(init=False)
    _scene: GenesisSceneProtocol = field(init=False)
    _ground: GenesisEntityProtocol = field(init=False)
    _robot: GenesisEntityProtocol = field(init=False)
    _brush: GenesisRuntimeBrush | None = field(default=None, init=False)
    _camera: GenesisCameraProtocol | None = field(default=None, init=False)
    _mechanisms: "GenesisRuntimeMechanisms" = field(init=False)
    _bindings: dict[ActuatorId, JointBinding] = field(init=False)
    _link_indices: dict[SensorId, int] = field(init=False)
    _faults: list[SimulationFault] = field(default_factory=list, init=False)
    _elastic_faults_seen: set[ElasticMastFaultCode] = field(
        default_factory=set, init=False
    )
    _elastic_fault_counts: dict[ElasticMastFaultCode, int] = field(
        default_factory=dict, init=False
    )
    _sequence_id: int = field(default=0, init=False)
    _water_enabled: bool = field(default=False, init=False)
    _observation_cache: SimulationObservation | None = field(default=None, init=False)
    _mechanism_observation_cache: "GenesisMechanismObservation | None" = field(
        default=None, init=False
    )
    _viewer_presentation_deferred: bool = field(default=False, init=False)
    _review_cameras: dict[str, _CameraProtocol] = field(
        default_factory=dict, init=False
    )
    _runtime_entities: dict[str, object] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.seed < 0:
            raise ValueError("Genesis seed must be non-negative")
        if self.time_step_s <= 0.0:
            raise ValueError("Genesis time step must be positive")
        if self.solver_substeps <= 0:
            raise ValueError("Genesis solver substeps must be positive")
        if self.mobility_hold_velocity_gain <= 0.0:
            raise ValueError("Genesis mobility hold velocity gain must be positive")
        if self.camera_resolution is not None and any(
            dimension <= 0 for dimension in self.camera_resolution
        ):
            raise ValueError("Genesis camera resolution must be positive")
        if (
            self.include_r4_contact_fixture
            and self.brush_capability_mode is not BrushCapabilityMode.SOFT_CONTACT
        ):
            raise ValueError("R4 contact fixture requires soft_contact capability")
        if self.manual_viewer_controls and not self.show_viewer:
            raise ValueError("manual viewer controls require show_viewer=True")
        self._viewer_update_scheduler = ManualViewerUpdateScheduler(
            time_step_s=self.time_step_s,
            refresh_rate_hz=MANUAL_VIEWER_REFRESH_RATE_HZ,
            enabled=self.manual_viewer_controls,
        )
        self.clock = GenesisSimulationClock(self.time_step_s)
        if self.prebuilt_assembly is not None:
            self._initialize_prebuilt_assembly()
            return
        built = build_runtime_scene(
            get_genesis_module(self.seed),
            GenesisRuntimeSceneConfig(
                time_step_s=self.time_step_s,
                solver_substeps=self.solver_substeps,
                static_urdf_assets=self.static_urdf_assets,
                camera_resolution=self.camera_resolution,
                brush_capability_mode=self.brush_capability_mode,
                brush_parameters=self.brush_parameters,
                include_r4_contact_fixture=self.include_r4_contact_fixture,
                render_review_frames=self.render_review_frames,
                show_viewer=self.show_viewer,
                manual_viewer_controls=self.manual_viewer_controls,
            ),
        )
        self._scene = built.scene
        self._ground = built.ground
        self._robot = built.robot
        self._camera = built.camera
        self._review_cameras = built.review_cameras
        self._initialize_runtime(built.brush_entity)

    def _initialize_prebuilt_assembly(self) -> None:
        if (
            self.static_urdf_assets
            or self.camera_resolution is not None
            or self.brush_capability_mode is not BrushCapabilityMode.VISUAL_ONLY
            or self.include_r4_contact_fixture
            or self.render_review_frames
        ):
            raise ValueError("GENESIS_PREBUILT_ASSEMBLY_OPTION_CONFLICT")
        assembly = self.prebuilt_assembly
        if assembly is None:
            raise RuntimeError("GENESIS_PREBUILT_ASSEMBLY_MISSING")
        if (
            assembly.time_step_s != self.time_step_s
            or assembly.solver_substeps != self.solver_substeps
        ):
            raise ValueError("GENESIS_PREBUILT_ASSEMBLY_TIMING_MISMATCH")
        if assembly.show_viewer != self.show_viewer:
            raise ValueError("GENESIS_PREBUILT_ASSEMBLY_VIEWER_MISMATCH")
        if assembly.viewer_presentation_deferred and not self.manual_viewer_controls:
            raise ValueError("GENESIS_DEFERRED_VIEWER_REQUIRES_MANUAL_CONTROLS")
        self._scene = assembly.scene
        self._ground = assembly.ground
        self._robot = assembly.robot
        self._runtime_entities = dict(assembly.runtime_entities)
        self._viewer_presentation_deferred = assembly.viewer_presentation_deferred
        self._initialize_runtime(None)

    def relocate_runtime_entity(
        self, semantic_id: str, target_xy_m: tuple[float, float]
    ) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """Move one retained runtime entity without changing semantic identity."""
        entity = self._runtime_entities.get(semantic_id)
        if entity is None:
            raise KeyError(f"GENESIS_RUNTIME_ENTITY_UNKNOWN:{semantic_id}")
        get_pos = getattr(entity, "get_pos", None)
        set_pos = getattr(entity, "set_pos", None)
        get_bounds = getattr(entity, "get_AABB", None)
        if get_pos is None or set_pos is None or get_bounds is None:
            raise TypeError(f"GENESIS_RUNTIME_ENTITY_NOT_MOVABLE:{semantic_id}")
        original_name = str(getattr(entity, "name", ""))
        position = _float_list(get_pos())
        if len(position) < 3:
            raise RuntimeError(f"GENESIS_RUNTIME_ENTITY_POSITION_INVALID:{semantic_id}")
        set_pos(
            (target_xy_m[0], target_xy_m[1], position[2]),
            zero_velocity=True,
            relative=False,
        )
        if str(getattr(entity, "name", "")) != original_name:
            raise RuntimeError(f"GENESIS_RUNTIME_ENTITY_IDENTITY_CHANGED:{semantic_id}")
        bounds = _float_matrix(get_bounds())
        if len(bounds) != 2 or any(len(row) < 3 for row in bounds):
            raise RuntimeError(f"GENESIS_RUNTIME_ENTITY_AABB_INVALID:{semantic_id}")
        self._observation_cache = None
        return (
            (bounds[0][0], bounds[0][1], bounds[0][2]),
            (bounds[1][0], bounds[1][1], bounds[1][2]),
        )

    def _initialize_runtime(self, brush_entity: object | None) -> None:
        from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
            GenesisRuntimeMechanisms,
        )

        self._mechanisms = GenesisRuntimeMechanisms(
            cast(object, self._robot),
            cast(object, self._ground),
            time_step_s=self.time_step_s,
            mobility_hold_velocity_gain=self.mobility_hold_velocity_gain,
        )
        self._mechanisms.reset(
            cleaning_pose=(
                self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
            )
        )
        if brush_entity is not None:
            self._brush = GenesisRuntimeBrush(
                brush_entity, self._robot, self.brush_parameters
            )
        self._bindings = resolve_joint_bindings(self._robot)
        self._link_indices = resolve_contact_link_indices(self._robot)
        self._settle_reset_fixture()
        self._record_brush_rest_depth()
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

    @property
    def brush_particle_count(self) -> int:
        """Expose bounded adapter evidence without leaking particle identities."""
        return 0 if self._brush is None else self._brush.particle_count

    @property
    def drive_controller_revision(self) -> str:
        return self._mechanisms.drive_revision

    @property
    def articulation_controller_revision(self) -> str:
        return self._mechanisms.articulation_revision

    @property
    def elastic_mast_revision(self) -> str:
        return self._mechanisms.elastic_mast_revision

    @property
    def elastic_mast_dof_count(self) -> int:
        return self._mechanisms.elastic_mast_dof_count

    @property
    def desired_wheel_targets_rad_s(self) -> tuple[float, float, float, float]:
        return self._mechanisms.desired_wheel_targets

    def set_elastic_mast_diagnostic_load(
        self, load_case: ElasticMastLoadCase | None
    ) -> None:
        """Apply a bounded R5E evidence load without assigning elastic state."""
        self._mechanisms.set_elastic_reference_load(load_case)
        self._observation_cache = None
        self._mechanism_observation_cache = None
        self._viewer_update_scheduler.reset()

    def capture_review_frame(self, view: str) -> object:
        """Render one configured R5E evidence camera at the current physics state."""
        camera = self._review_cameras.get(view)
        if camera is None:
            raise ValueError(f"R5E review camera is unavailable: {view}")
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError(f"R5E review camera returned no RGB frame: {view}")
        return rgb

    def register_manual_viewer_controls(
        self, on_event: Callable[[ManualInputEvent], None]
    ) -> None:
        register_environment_manual_viewer_controls(
            self._scene.viewer,
            on_event,
            enabled=self.manual_viewer_controls,
            show_viewer=self.show_viewer,
        )

    def present_manual_viewer(self) -> None:
        """Reveal a deferred manual viewer after reset settlement has completed."""
        if not self._viewer_presentation_deferred:
            return
        set_manual_viewer_visible(self._scene.viewer, visible=True)
        self._viewer_presentation_deferred = False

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
        self._observation_cache = None
        self._mechanism_observation_cache = None
        self._faults.clear()
        self._elastic_faults_seen.clear()
        self._elastic_fault_counts.clear()
        self._mechanisms.reset(
            cleaning_pose=(
                self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
            )
        )
        self._settle_reset_fixture()
        self._record_brush_rest_depth()
        logger.info("simulation.environment_reset", seed=self.seed)
        return self.observe()

    def step(self, steps: int = 1) -> SimulationObservation:
        """Advance Genesis and simulation time by an explicit number of steps."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._step_once()
        return self.observe()

    def render_rgb(self) -> object:
        """Render the optional shared CI camera without constructing another scene."""
        if self._camera is None:
            raise RuntimeError("GENESIS_ENVIRONMENT_CAMERA_NOT_CONFIGURED")
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("GENESIS_ENVIRONMENT_CAMERA_RGB_MISSING")
        return rgb

    def observe(self) -> SimulationObservation:
        """Map Genesis tensors into stable simulator-neutral semantic fields."""
        if self._observation_cache is not None:
            return self._observation_cache.model_copy(deep=True)
        qpos = _float_list(self._robot.get_qpos())
        mechanism_observation = self._mechanism_observation()
        dof_position = mechanism_observation.dof_positions
        dof_velocity = mechanism_observation.dof_velocities
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        elastic_mast = mechanism_observation.elastic_mast
        observation = SimulationObservation(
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
            joint_positions=self._semantic_joint_positions(dof_position),
            joint_limits={
                semantic_id: binding.limits
                for semantic_id, binding in self._bindings.items()
            },
            contacts={
                sensor_id: _has_contact(contact_forces[link_index])
                for sensor_id, link_index in self._link_indices.items()
            },
            water_enabled=self._water_enabled,
            brush_capability_mode=self.brush_capability_mode,
            brush_revision=self.brush_parameters.revision,
            brush_compression_m=self._brush_compression_m(dof_position),
            elastic_mast_revision=elastic_mast.revision,
            elastic_mast_deflection_m=(elastic_mast.deflection_from_rigid_axis_m),
            elastic_mast_deflection_magnitude_m=(elastic_mast.deflection_magnitude_m),
            elastic_mast_maximum_curvature_rad_m=(
                elastic_mast.maximum_reduced_curvature_rad_m
            ),
            elastic_mast_head_speed_m_s=elastic_mast.estimated_head_speed_m_s,
            elastic_mast_state_valid=elastic_mast.state_valid,
            elastic_mast_faults=elastic_mast.faults,
        )
        self._observation_cache = observation
        return observation.model_copy(deep=True)

    def observe_joint_positions(self) -> dict[ActuatorId, float]:
        """Read semantic joint positions without materializing unrelated sensors."""
        if self._observation_cache is not None:
            return dict(self._observation_cache.joint_positions)
        if self._mechanism_observation_cache is not None:
            return self._semantic_joint_positions(
                self._mechanism_observation_cache.dof_positions
            )
        return self._semantic_joint_positions(
            _float_list(self._robot.get_dofs_position())
        )

    def observe_mast_pose(self) -> MastTargetPose:
        """Read only the measured mast joints for command-arrival confirmation."""
        positions = self.observe_joint_positions()
        return MastTargetPose(
            yaw_rad=positions[ActuatorId.MAST_YAW],
            elevation_rad=positions[ActuatorId.MAST_ELEVATION],
            extension_m=positions[ActuatorId.MAST_EXTENSION],
        )

    def observe_base_pose(
        self,
    ) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
        """Read only the free-base pose for geometry authorization."""
        if self._observation_cache is not None:
            return (
                self._observation_cache.chassis_position_m,
                self._observation_cache.chassis_quaternion_wxyz,
            )
        qpos = _float_list(self._robot.get_qpos())
        return (qpos[0], qpos[1], qpos[2]), (qpos[3], qpos[4], qpos[5], qpos[6])

    def observe_brush_compression(self) -> float | None:
        """Read compliant-brush compression without collecting a full snapshot."""
        if self._observation_cache is not None:
            return self._observation_cache.brush_compression_m
        if self._mechanism_observation_cache is not None:
            return self._brush_compression_m(
                self._mechanism_observation_cache.dof_positions
            )
        return self._brush_compression_m(_float_list(self._robot.get_dofs_position()))

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Persist wheel-derived controller targets and advance one Genesis step."""
        try:
            self._mechanisms.set_drive_target(
                linear_velocity_mps=command.linear_velocity_mps,
                angular_velocity_rad_s=command.angular_velocity_radps,
            )
        except ValueError as error:
            self._mechanisms.halt()
            failure = SimulationFault(
                code=SimulationFaultCode.ACTUATOR_LIMIT,
                simulation_time_s=self.clock.now_s,
                semantic_id=ActuatorId.CHASSIS_LINEAR,
                detail=str(error),
            )
            self._faults.append(failure)
            logger.warning(
                "simulation.command_rejected",
                command_sequence_id=command.sequence_id,
                command_type="drive",
                fault_code=failure.code.value,
                semantic_id=failure.semantic_id.value,
                detail=failure.detail,
            )
            return CommandResult(
                command_sequence_id=command.sequence_id,
                completed_at_s=self.clock.now_s,
                applied_linear_velocity_mps=0.0,
                applied_angular_velocity_radps=0.0,
                status=CommandResultStatus.REJECTED,
                failure_reason=failure.code,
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
        outcome = self._mechanisms.execute_mast(
            yaw_rad=command.yaw_rad,
            elevation_rad=command.elevation_rad,
            extension_m=command.extension_m,
            step_once=self._step_once,
        )
        if not outcome.completed:
            failure = SimulationFault(
                code=SimulationFaultCode.MODEL_CONTRACT,
                simulation_time_s=self.clock.now_s,
                detail=outcome.failure_reason or "mast controller failed",
            )
            self._faults.append(failure)
            return ActuatorCommandResult(
                command_sequence_id=command.sequence_id,
                completed_at_s=self.clock.now_s,
                command_type="mast_position",
                status=CommandResultStatus.REJECTED,
                failure_reason=failure.detail,
            )
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="mast_position",
        )

    def execute_mast_velocity(
        self, command: MastVelocityCommand
    ) -> ActuatorCommandResult:
        """Install a bounded persistent mast velocity and advance one step."""
        try:
            self._mechanisms.set_mast_velocity_target(
                yaw_velocity_rad_s=command.yaw_velocity_radps,
                elevation_velocity_rad_s=command.elevation_velocity_radps,
                extension_velocity_m_s=command.extension_velocity_mps,
            )
        except ValueError as error:
            self._mechanisms.halt()
            failure = SimulationFault(
                code=SimulationFaultCode.ACTUATOR_LIMIT,
                simulation_time_s=self.clock.now_s,
                detail=str(error),
            )
            self._faults.append(failure)
            return ActuatorCommandResult(
                command_sequence_id=command.sequence_id,
                completed_at_s=self.clock.now_s,
                command_type="mast_velocity",
                status=CommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        self.step()
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="mast_velocity",
        )

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        """Represent the simulator water contract without detailed fluid physics."""
        elastic_mast = self._mechanism_observation().elastic_mast
        if command.enabled and not elastic_mast.state_valid:
            self._reconcile_elastic_mast(elastic_mast)
            self._mechanisms.halt()
            self._water_enabled = False
            return ActuatorCommandResult(
                command_sequence_id=command.sequence_id,
                completed_at_s=self.clock.now_s,
                command_type="water_set",
                status=CommandResultStatus.REJECTED,
                failure_reason=(
                    elastic_mast.faults[0].value
                    if elastic_mast.faults
                    else ElasticMastFaultCode.INVALID_MECHANICS.value
                ),
            )
        self._water_enabled = command.enabled
        self._sequence_id += 1
        self._observation_cache = None
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="water_set",
        )

    def halt_motion(self) -> None:
        """Zero wheel targets and hold measured mast positions without stepping."""
        self._mechanisms.halt()
        self._water_enabled = False
        self._sequence_id += 1
        self._observation_cache = None

    def restore_mobility_hold(self) -> None:
        """Command parked assemblies to their canonical controlled-recovery pose."""
        self._mechanisms.restore_mobility_hold()
        self._sequence_id += 1
        self._observation_cache = None
        self._mechanism_observation_cache = None

    @property
    def mobility_hold_ready(self) -> bool:
        """Expose measured convergence without weakening drive-command checks."""
        return self._mechanisms.mobility_hold_ready

    def close(self) -> None:
        """Release the Genesis scene owned by this adapter."""
        self._scene.destroy()
        logger.info(
            "simulation.environment_closed",
            seed=self.seed,
            simulation_time_s=self.clock.now_s,
        )

    def _step_once(self, *, update_visualizer: bool | None = None) -> None:
        self._observation_cache = None
        self._mechanism_observation_cache = None
        self._mechanisms.prepare_step()
        should_update_viewer = self._viewer_update_scheduler.resolve(update_visualizer)
        if should_update_viewer:
            self._scene.step(refresh_visualizer=not self.manual_viewer_controls)
        else:
            self._scene.step(
                update_visualizer=False,
                refresh_visualizer=False,
            )
        self.clock.advanced()
        self._sequence_id += 1
        mechanism_observation = self._mechanisms.observe_state(
            simulation_time_s=self.clock.now_s
        )
        self._mechanism_observation_cache = mechanism_observation
        self._reconcile_elastic_mast(mechanism_observation.elastic_mast)

    def _mechanism_observation(self) -> "GenesisMechanismObservation":
        if self._mechanism_observation_cache is None:
            self._mechanism_observation_cache = self._mechanisms.observe_state(
                simulation_time_s=self.clock.now_s
            )
        return self._mechanism_observation_cache

    def _settle_reset_fixture(self) -> None:
        """Settle the allowed reset fixture before episode time starts."""
        if (
            self.prebuilt_assembly is not None
            and not self.prebuilt_assembly.settle_on_reset
        ):
            return
        settle_time_s = self._mechanisms.articulation_parameters.settle_time_s
        if self.prebuilt_assembly is not None:
            settle_time_s = max(
                settle_time_s,
                self.prebuilt_assembly.reset_settle_time_s,
            )
        settle_steps = round(settle_time_s / self.time_step_s)
        for _ in range(settle_steps):
            self._mechanisms.prepare_step()
            self._scene.step()
            mechanism_observation = self._mechanisms.observe_state(
                simulation_time_s=self.clock.now_s
            )
            self._mechanism_observation_cache = mechanism_observation
            self._reconcile_elastic_mast(mechanism_observation.elastic_mast)

    def _reconcile_elastic_mast(
        self, observation: RuntimeElasticMastObservation
    ) -> None:
        mapping = {
            ElasticMastFaultCode.EXCESSIVE_DEFLECTION: (
                SimulationFaultCode.ELASTIC_MAST_EXCESSIVE_DEFLECTION
            ),
            ElasticMastFaultCode.INVALID_MECHANICS: (
                SimulationFaultCode.ELASTIC_MAST_INVALID_MECHANICS
            ),
            ElasticMastFaultCode.NON_RECOVERY: (
                SimulationFaultCode.ELASTIC_MAST_NON_RECOVERY
            ),
        }
        active = set(observation.faults)
        for fault in ElasticMastFaultCode:
            self._elastic_fault_counts[fault] = (
                self._elastic_fault_counts.get(fault, 0) + 1 if fault in active else 0
            )
        confirmation_steps = ceil(
            self._mechanisms.elastic_fault_confirmation_s / self.time_step_s
        )
        confirmed = {
            fault
            for fault in active
            if fault is not ElasticMastFaultCode.EXCESSIVE_DEFLECTION
            or self._elastic_fault_counts[fault] >= confirmation_steps
        }
        new_faults = [
            fault for fault in confirmed if fault not in self._elastic_faults_seen
        ]
        if not new_faults:
            return
        for fault in new_faults:
            self._faults.append(
                SimulationFault(
                    code=mapping[fault],
                    simulation_time_s=self.clock.now_s,
                    semantic_id=ActuatorId.MAST_EXTENSION,
                    detail=(
                        f"R5E {fault.value}: deflection="
                        f"{observation.deflection_magnitude_m:.6f} m, curvature="
                        f"{observation.maximum_reduced_curvature_rad_m:.6f} rad/m"
                    ),
                )
            )
            self._elastic_faults_seen.add(fault)
        self._mechanisms.halt()
        self._water_enabled = False

    def _record_brush_rest_depth(self) -> None:
        if self._brush is None:
            return
        positions = _float_list(self._robot.get_dofs_position())
        elevation = sum(
            positions[index]
            for index in self._bindings[ActuatorId.MAST_ELEVATION].dof_indices
        )
        self._brush.record_rest_depth(elevation)

    def _brush_compression_m(self, dof_positions: Sequence[float]) -> float | None:
        if self._brush is None:
            return None
        elevation = sum(
            dof_positions[index]
            for index in self._bindings[ActuatorId.MAST_ELEVATION].dof_indices
        )
        return self._brush.compression_m(elevation)

    def _semantic_joint_positions(
        self, dof_positions: Sequence[float]
    ) -> dict[ActuatorId, float]:
        return {
            semantic_id: sum(dof_positions[index] for index in binding.dof_indices)
            for semantic_id, binding in self._bindings.items()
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
