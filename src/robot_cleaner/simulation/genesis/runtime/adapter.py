"""Genesis 1.2.2 CPU adapter behind simulator-neutral runtime contracts."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import ceil
from typing import TYPE_CHECKING, cast

import structlog

from robot_cleaner.policy.features.cleaning.models import MastTargetPose
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.control_loop.models.manual import ManualInputEvent
from robot_cleaner.simulation.genesis.robot.cleaning.runtime import GenesisRuntimeBrush
from robot_cleaner.simulation.genesis.runtime.assets import (
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.assets import (
    single_pane_description_path as single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.benchmarking import (
    GenesisBenchmarkDiagnostics,
    GenesisStepProfiler,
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
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    ElasticSafetySampleScheduler,
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.scene import (
    GenesisPrebuiltAssembly,
    GenesisRuntimeSceneConfiguration,
    build_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.step_loop import GenesisStepLoop
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisSimulationClock,
    GenesisStaticUrdfAsset,
    JointBinding,
)
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    register_scene_manual_viewer_controls,
    set_manual_viewer_visible,
)
from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    MANUAL_VIEWER_REFRESH_RATE_HZ,
    ManualViewerUpdateScheduler,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushCapabilityMode,
    BrushParameters,
)
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    RuntimeElasticMastMeasurement,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    EpisodeReplayResult,
    SensorId,
    SimulationFault,
    SimulationFaultCode,
    SimulationRuntimeStateSnapshot,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
        GenesisMechanismSample,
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
class GenesisBackend(GenesisStepLoop, GenesisBenchmarkDiagnostics):
    """CPU Genesis simulator backend implementing runtime actuator command contracts."""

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
    execution_profile: GenesisExecutionProfile = GenesisExecutionProfile.DEVELOPMENT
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
    _runtime_snapshot_cache: SimulationRuntimeStateSnapshot | None = field(
        default=None, init=False
    )
    _mechanism_sample_cache: "GenesisMechanismSample | None" = field(
        default=None, init=False
    )
    _viewer_presentation_deferred: bool = field(default=False, init=False)
    _review_cameras: dict[str, _CameraProtocol] = field(
        default_factory=dict, init=False
    )
    _step_profiler: GenesisStepProfiler | None = field(default=None, init=False)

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
        if not isinstance(self.execution_profile, GenesisExecutionProfile):
            raise ValueError("Genesis execution profile must be explicit")
        self._viewer_update_scheduler = ManualViewerUpdateScheduler(
            time_step_s=self.time_step_s,
            refresh_rate_hz=MANUAL_VIEWER_REFRESH_RATE_HZ,
            enabled=self.manual_viewer_controls,
        )
        self._safety_sample_scheduler = ElasticSafetySampleScheduler(
            time_step_s=self.time_step_s,
            sample_rate_hz=self.execution_profile.elastic_safety_rate_hz,
        )
        self.clock = GenesisSimulationClock(self.time_step_s)
        if self.prebuilt_assembly is not None:
            self._initialize_prebuilt_assembly()
            return
        built = build_runtime_scene(
            get_genesis_module(self.seed),
            GenesisRuntimeSceneConfiguration(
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
        self._viewer_presentation_deferred = assembly.viewer_presentation_deferred
        self._initialize_runtime(None)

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
        self._capture_brush_rest_depth()
        logger.info(
            "simulation.scene_ready",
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
        """Expose bounded adapter measurements without leaking particle identities."""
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
        """Apply a bounded R5E measured load without assigning elastic coordinates."""
        self._mechanisms.set_elastic_reference_load(load_case)
        self._runtime_snapshot_cache = None
        self._mechanism_sample_cache = None
        self._viewer_update_scheduler.reset()

    def capture_review_frame(self, view: str) -> object:
        """Render one configured R5E measurement camera at the current physics snapshot."""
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
        register_scene_manual_viewer_controls(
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

    def reset(self, seed: int | None = None) -> SimulationRuntimeStateSnapshot:
        """Reset the Genesis snapshot, simulation time, event revision, water, and faults."""
        if seed is not None:
            if seed < 0:
                raise ValueError("Genesis seed must be non-negative")
            self.seed = seed
            get_genesis_module(seed).set_random_seed(seed)
        self._scene.reset()
        self.clock.reset()
        self._sequence_id = 0
        self._water_enabled = False
        self._runtime_snapshot_cache = None
        self._mechanism_sample_cache = None
        self._faults.clear()
        self._elastic_faults_seen.clear()
        self._elastic_fault_counts.clear()
        self._safety_sample_scheduler.reset()
        self._mechanisms.reset(
            cleaning_pose=(
                self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
            )
        )
        self._settle_reset_fixture()
        self._capture_brush_rest_depth()
        logger.info("simulation.scene_reset", seed=self.seed)
        return self.observe()

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot:
        """Advance Genesis and simulation time by an explicit number of steps."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._step_once()
        return self.observe()

    def render_rgb(self) -> object:
        """Render the optional shared CI camera without constructing another scene."""
        if self._camera is None:
            raise RuntimeError("GENESIS_BACKEND_CAMERA_NOT_CONFIGURED")
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("GENESIS_BACKEND_CAMERA_RGB_MISSING")
        return rgb

    def observe(self) -> SimulationRuntimeStateSnapshot:
        """Map Genesis tensors into stable simulator-neutral semantic fields."""
        if self._runtime_snapshot_cache is not None:
            return self._runtime_snapshot_cache.model_copy(deep=True)
        qpos = _float_list(self._robot.get_qpos())
        mechanism_sample = self._mechanism_sample()
        dof_position = mechanism_sample.dof_positions
        dof_velocity = mechanism_sample.dof_velocities
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        elastic_mast = mechanism_sample.elastic_mast
        runtime_snapshot = SimulationRuntimeStateSnapshot(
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
            elastic_mast_measurement_valid=elastic_mast.measurement_valid,
            elastic_mast_faults=elastic_mast.faults,
        )
        self._runtime_snapshot_cache = runtime_snapshot
        return runtime_snapshot.model_copy(deep=True)

    def observe_joint_positions(self) -> dict[ActuatorId, float]:
        """Read semantic joint positions without materializing unrelated sensors."""
        if self._runtime_snapshot_cache is not None:
            return dict(self._runtime_snapshot_cache.joint_positions)
        if self._mechanism_sample_cache is not None:
            return self._semantic_joint_positions(
                self._mechanism_sample_cache.dof_positions
            )
        return self._semantic_joint_positions(
            _float_list(self._robot.get_dofs_position())
        )

    def observe_mast_pose(self) -> MastTargetPose:
        """Read only the measured mast joints for actuator command arrival confirmation."""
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
        if self._runtime_snapshot_cache is not None:
            return (
                self._runtime_snapshot_cache.chassis_position_m,
                self._runtime_snapshot_cache.chassis_quaternion_wxyz,
            )
        qpos = _float_list(self._robot.get_qpos())
        return (qpos[0], qpos[1], qpos[2]), (qpos[3], qpos[4], qpos[5], qpos[6])

    def observe_brush_compression(self) -> float | None:
        """Read compliant-brush compression without collecting a full snapshot."""
        if self._runtime_snapshot_cache is not None:
            return self._runtime_snapshot_cache.brush_compression_m
        if self._mechanism_sample_cache is not None:
            return self._brush_compression_m(self._mechanism_sample_cache.dof_positions)
        return self._brush_compression_m(_float_list(self._robot.get_dofs_position()))

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        """Persist wheel-derived controller targets and advance one Genesis step."""
        try:
            self._mechanisms.set_drive_target(
                linear_velocity_mps=actuator_command.linear_velocity_mps,
                angular_velocity_rad_s=actuator_command.angular_velocity_radps,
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
                "simulation.actuator_command_rejected",
                actuator_command_sequence_id=actuator_command.sequence_id,
                actuator_command_type="drive",
                fault_code=failure.code.value,
                semantic_id=failure.semantic_id.value,
                detail=failure.detail,
            )
            return DriveActuatorCommandResult(
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                applied_linear_velocity_mps=0.0,
                applied_angular_velocity_radps=0.0,
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        self.step()
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=actuator_command.linear_velocity_mps,
            applied_angular_velocity_radps=actuator_command.angular_velocity_radps,
        )

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        """Apply bounded mast positions or return a typed joint-limit rejection."""
        targets = {
            ActuatorId.MAST_YAW: actuator_command.yaw_rad,
            ActuatorId.MAST_ELEVATION: actuator_command.elevation_rad,
            ActuatorId.MAST_EXTENSION: actuator_command.extension_m,
        }
        failure = self._first_limit_failure(targets)
        if failure is not None:
            self._faults.append(failure)
            logger.warning(
                "simulation.actuator_command_rejected",
                actuator_command_sequence_id=actuator_command.sequence_id,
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
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="mast_position",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        outcome = self._mechanisms.execute_mast(
            yaw_rad=actuator_command.yaw_rad,
            elevation_rad=actuator_command.elevation_rad,
            extension_m=actuator_command.extension_m,
            step_once=self._step_once,
        )
        if not outcome.completed:
            failure = SimulationFault(
                code=SimulationFaultCode.MECHANISM_CONTRACT,
                simulation_time_s=self.clock.now_s,
                detail=outcome.failure_reason or "mast controller failed",
            )
            self._faults.append(failure)
            return ActuatorCommandResult(
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="mast_position",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.detail,
            )
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="mast_position",
        )

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        """Install a bounded persistent mast velocity and advance one step."""
        try:
            self._mechanisms.set_mast_velocity_target(
                yaw_velocity_rad_s=actuator_command.yaw_velocity_radps,
                elevation_velocity_rad_s=actuator_command.elevation_velocity_radps,
                extension_velocity_m_s=actuator_command.extension_velocity_mps,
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
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="mast_velocity",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        self.step()
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="mast_velocity",
        )

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        """Represent the simulator water contract without detailed fluid physics."""
        elastic_mast = self._mechanism_sample().elastic_mast
        if actuator_command.enabled and not elastic_mast.measurement_valid:
            self._reconcile_elastic_mast(elastic_mast)
            self._mechanisms.halt()
            self._water_enabled = False
            return ActuatorCommandResult(
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="water_set",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=(
                    elastic_mast.faults[0].value
                    if elastic_mast.faults
                    else ElasticMastFaultCode.INVALID_MECHANICS.value
                ),
            )
        self._water_enabled = actuator_command.enabled
        self._sequence_id += 1
        self._runtime_snapshot_cache = None
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="water_set",
        )

    def halt_motion(self) -> None:
        """Zero wheel targets and hold measured mast positions without stepping."""
        self._mechanisms.halt()
        self._water_enabled = False
        self._sequence_id += 1
        self._runtime_snapshot_cache = None

    def close(self) -> None:
        """Release the Genesis scene owned by this adapter."""
        self._scene.destroy()
        logger.info(
            "simulation.scene_closed",
            seed=self.seed,
            simulation_time_s=self.clock.now_s,
        )

    def _reconcile_elastic_mast(
        self,
        runtime_snapshot: RuntimeElasticMastMeasurement,
        *,
        sample_period_s: float | None = None,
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
        active = set(runtime_snapshot.faults)
        for fault in ElasticMastFaultCode:
            self._elastic_fault_counts[fault] = (
                self._elastic_fault_counts.get(fault, 0) + 1 if fault in active else 0
            )
        confirmation_steps = ceil(
            self._mechanisms.elastic_fault_confirmation_s
            / (sample_period_s or self.time_step_s)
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
                        f"{runtime_snapshot.deflection_magnitude_m:.6f} m, curvature="
                        f"{runtime_snapshot.maximum_reduced_curvature_rad_m:.6f} rad/m"
                    ),
                )
            )
            self._elastic_faults_seen.add(fault)
        self._mechanisms.halt()
        self._water_enabled = False

    def _capture_brush_rest_depth(self) -> None:
        if self._brush is None:
            return
        positions = _float_list(self._robot.get_dofs_position())
        elevation = sum(
            positions[index]
            for index in self._bindings[ActuatorId.MAST_ELEVATION].dof_indices
        )
        self._brush.persist_rest_depth(elevation)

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
    simulator_backend: GenesisBackend, *, seed: int, steps: int = 8
) -> EpisodeReplayResult:
    """Run a short fixed-seed drive/stop scenario using simulation time only."""
    if steps < 2:
        raise ValueError("smoke episode replay requires at least two steps")
    simulator_backend.reset(seed)
    simulator_backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=simulator_backend.clock.now_s,
            linear_velocity_mps=0.1,
            angular_velocity_radps=0.05,
        )
    )
    if steps > 2:
        simulator_backend.step(steps - 2)
    simulator_backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=simulator_backend.clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    return EpisodeReplayResult(
        seed=seed,
        steps=steps,
        final_runtime_snapshot=simulator_backend.observe(),
        faults=simulator_backend.faults,
    )
