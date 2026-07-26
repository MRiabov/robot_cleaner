"""Genesis 1.2.2 CPU adapter behind simulator-neutral runtime contracts."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import ceil, isfinite, sqrt
from pathlib import Path
from typing import TYPE_CHECKING, cast

import structlog

from robot_cleaner.contracts.control.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.manual import ManualInputEvent
from robot_cleaner.contracts.control.observations import (
    MastGeometryFaultCode,
    MeasuredMastGeometry,
    MeasuredToolPose,
    ToolPoseFaultCode,
)
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.control.stability import WindProfile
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
    GenesisStepProfiler,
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
    genesis_compute_backend,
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
    _GenesisLink,
    _GenesisModule,
)
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    ElasticSafetySampleScheduler,
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.scene import (
    GenesisPrebuiltAssembly,
    GenesisRuntimeSceneConfig,
    build_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.step_loop import GenesisStepLoop
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisSimulationClock,
    GenesisStaticBoxAsset,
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


# Solver slack allowed when fitting a measured joint into a commanded pose model.
# Wide enough for the observed 0.18 mm settle past a hard limit, far too narrow
# to absorb a real out-of-range joint.
_MEASURED_JOINT_TOLERANCE = 1.0e-3


def _clamped_measurement(value: float, lower: float, upper: float) -> float:
    """Fit a measured joint into its commandable range, or fail loudly."""
    if value < lower - _MEASURED_JOINT_TOLERANCE:
        raise ValueError(f"MEASURED_JOINT_BELOW_RANGE:{value}<{lower}")
    if value > upper + _MEASURED_JOINT_TOLERANCE:
        raise ValueError(f"MEASURED_JOINT_ABOVE_RANGE:{value}>{upper}")
    return min(upper, max(lower, value))


@dataclass
class GenesisEnvironment(GenesisStepLoop, GenesisBenchmarkDiagnostics):
    """CPU Genesis environment implementing runtime command contracts."""

    seed: int = 0
    time_step_s: float = GENESIS_CONTROL_TIME_STEP_S
    solver_substeps: int = GENESIS_SOLVER_SUBSTEPS
    static_urdf_assets: tuple[GenesisStaticUrdfAsset, ...] = ()
    static_box_assets: tuple[GenesisStaticBoxAsset, ...] = ()
    camera_resolution: tuple[int, int] | None = None
    camera_spec: GenesisCameraSpec | None = None
    recording_capture_stride_steps: int = 100
    brush_capability_mode: BrushCapabilityMode = BrushCapabilityMode.VISUAL_ONLY
    brush_parameters: BrushParameters = field(default_factory=BrushParameters)
    include_r4_contact_fixture: bool = False
    render_review_frames: bool = False
    show_viewer: bool = False
    manual_viewer_controls: bool = False
    execution_profile: GenesisExecutionProfile = GenesisExecutionProfile.DEVELOPMENT
    mobility_hold_velocity_gain: float = 50.0
    prebuilt_assembly: GenesisPrebuiltAssembly | None = None
    # Height added under the chassis for an elevated-base configuration. Must
    # match the lift applied to the cleaning mapping's mast pivot.
    base_lift_m: float = 0.0
    # Signed chassis shift toward the facade; must match the mapping pivot.
    base_approach_m: float = 0.0
    tool_pose_position_error_bound_m: float = 0.0
    tool_pose_orientation_error_bound_rad: float = 0.0
    clock: GenesisSimulationClock = field(init=False)
    _scene: GenesisSceneProtocol = field(init=False)
    _ground: GenesisEntityProtocol = field(init=False)
    _robot: GenesisEntityProtocol = field(init=False)
    _brush: GenesisRuntimeBrush | None = field(default=None, init=False)
    _camera: GenesisCameraProtocol | None = field(default=None, init=False)
    _mechanisms: "GenesisRuntimeMechanisms" = field(init=False)
    _bindings: dict[ActuatorId, JointBinding] = field(init=False)
    _link_indices: dict[SensorId, int] = field(init=False)
    _cleaning_head_link: _GenesisLink = field(init=False)
    _mast_centerline_links: tuple[_GenesisLink, ...] = field(init=False)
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
    _step_profiler: GenesisStepProfiler | None = field(default=None, init=False)
    _recording_active: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if self.seed < 0:
            raise ValueError("Genesis seed must be non-negative")
        if self.time_step_s <= 0.0:
            raise ValueError("Genesis time step must be positive")
        if self.solver_substeps <= 0:
            raise ValueError("Genesis solver substeps must be positive")
        if self.mobility_hold_velocity_gain <= 0.0:
            raise ValueError("Genesis mobility hold velocity gain must be positive")
        if (
            not isfinite(self.tool_pose_position_error_bound_m)
            or self.tool_pose_position_error_bound_m < 0.0
            or not isfinite(self.tool_pose_orientation_error_bound_rad)
            or self.tool_pose_orientation_error_bound_rad < 0.0
        ):
            raise ValueError("tool pose error bounds must be finite and non-negative")
        if self.camera_resolution is not None and any(
            dimension <= 0 for dimension in self.camera_resolution
        ):
            raise ValueError("Genesis camera resolution must be positive")
        if self.camera_resolution is not None and self.camera_spec is not None:
            raise ValueError("GENESIS_CAMERA_CONFIGURATION_CONFLICT")
        if self.recording_capture_stride_steps <= 0:
            raise ValueError("GENESIS_RECORDING_CAPTURE_STRIDE_INVALID")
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
            GenesisRuntimeSceneConfig(
                time_step_s=self.time_step_s,
                solver_substeps=self.solver_substeps,
                static_urdf_assets=self.static_urdf_assets,
                static_box_assets=self.static_box_assets,
                camera_resolution=self.camera_resolution,
                camera_spec=self.camera_spec,
                brush_capability_mode=self.brush_capability_mode,
                brush_parameters=self.brush_parameters,
                include_r4_contact_fixture=self.include_r4_contact_fixture,
                render_review_frames=self.render_review_frames,
                show_viewer=self.show_viewer,
                manual_viewer_controls=self.manual_viewer_controls,
                base_lift_m=self.base_lift_m,
                base_approach_m=self.base_approach_m,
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
            or self.static_box_assets
            or self.camera_resolution is not None
            or self.camera_spec is not None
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
        self._cleaning_head_link = self._resolve_cleaning_head_link()
        self._mast_centerline_links = self._resolve_mast_centerline_links()
        self._settle_reset_fixture()
        self._record_brush_rest_depth()
        logger.info(
            "simulation.environment_ready",
            backend=genesis_compute_backend().value,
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
    def articulation_settle_time_s(self) -> float:
        """Expose the controller's measured-state settling interval."""
        return self._mechanisms.articulation_parameters.settle_time_s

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

    def set_wind_profile(self, profile: WindProfile | None) -> None:
        """Apply a deterministic M4 wind profile to the elastic mast dynamics."""
        self._mechanisms.set_wind_profile(profile)
        self._observation_cache = None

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
        self._set_water_flow(enabled=False)
        self._observation_cache = None
        self._mechanism_observation_cache = None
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

    def start_video_recording(self) -> None:
        """Begin deterministic capture from the configured runtime review camera."""
        if self._camera is None:
            raise RuntimeError("GENESIS_ENVIRONMENT_CAMERA_NOT_CONFIGURED")
        if self._recording_active:
            raise RuntimeError("GENESIS_ENVIRONMENT_RECORDING_ALREADY_ACTIVE")
        self._camera.start_recording()
        self._recording_active = True
        self.render_rgb()

    def stop_video_recording(self, output_path: Path, *, fps: int) -> None:
        """Encode all captured review frames and end the active recording."""
        if self._camera is None or not self._recording_active:
            raise RuntimeError("GENESIS_ENVIRONMENT_RECORDING_NOT_ACTIVE")
        if fps <= 0:
            raise ValueError("GENESIS_ENVIRONMENT_RECORDING_FPS_INVALID")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.render_rgb()
        self._camera.stop_recording(save_to_filename=str(output_path), fps=fps)
        self._recording_active = False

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
            measured_cleaning_head_pose=self._measure_cleaning_head_pose(),
            measured_mast_geometry=self._measure_mast_geometry(
                elastic_state_valid=elastic_mast.state_valid
            ),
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
            elastic_mast_wind_force_robot_n=(elastic_mast.applied_wind_force_robot_n),
            elastic_mast_wind_force_mast_n=(elastic_mast.applied_wind_force_mast_n),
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
        """Read only the measured mast joints for command-arrival confirmation.

        `MastTargetPose` bounds a *commanded* pose, so its limits are exact. A
        measured joint can sit a hair outside them without anything being wrong:
        retracting to the 0.02 m home position settled the extension at
        -0.000178 m, a 0.18 mm undershoot of a hard 0.0 lower bound, and reading
        it raised a validation error that aborted the run after every stroke had
        already been cleaned. Clamp the measurement into the commandable domain
        rather than widening the command contract, and only within the solver
        tolerance -- a genuinely out-of-range joint still surfaces.
        """
        positions = self.observe_joint_positions()
        return MastTargetPose(
            yaw_rad=_clamped_measurement(positions[ActuatorId.MAST_YAW], -3.14, 3.14),
            elevation_rad=_clamped_measurement(
                positions[ActuatorId.MAST_ELEVATION], 0.0, 1.57
            ),
            extension_m=_clamped_measurement(
                positions[ActuatorId.MAST_EXTENSION], 0.0, 6.0
            ),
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

    def observe_cleaning_head_pose(self) -> MeasuredToolPose:
        """Read only the tool pose the clearance gate authorizes against.

        The gate samples this once per authorization, so going through
        `observe()` would deep-copy the whole observation twice per check just
        to read two fields.
        """
        if self._observation_cache is not None:
            return self._observation_cache.measured_cleaning_head_pose
        return self._measure_cleaning_head_pose()

    def observe_mast_geometry(self) -> MeasuredMastGeometry:
        """Read only the measured mast centerline for clearance authorization."""
        if self._observation_cache is not None:
            return self._observation_cache.measured_mast_geometry
        return self._measure_mast_geometry(
            elastic_state_valid=self._mechanism_observation().elastic_mast.state_valid
        )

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
            measured_mast_pose=self._measured_mast_pose(),
        )

    def _measured_mast_pose(self) -> MastTargetPose:
        return self.observe_mast_pose()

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
        """Represent the simulator water contract without detailed fluid physics.

        Supply state stays a boolean, but the nozzle reaction is real: the
        command carries flow rate and nozzle area, and `F = rho * Q^2 / A` is
        applied as a constant external force at the cleaning head along the
        spray axis for as long as water flows. No CFD is involved. Rejected and
        halted commands leave the thrust cleared.
        """
        elastic_mast = self._mechanism_observation().elastic_mast
        if command.enabled and not elastic_mast.state_valid:
            self._reconcile_elastic_mast(elastic_mast)
            self._mechanisms.halt()
            self._set_water_flow(enabled=False)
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
        self._set_water_flow(
            enabled=command.enabled, thrust_n=command.reaction_thrust_n
        )
        self._sequence_id += 1
        self._observation_cache = None
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            command_type="water_set",
        )

    def _set_water_flow(self, *, enabled: bool, thrust_n: float = 0.0) -> None:
        """Keep supply state and the applied nozzle reaction in lockstep."""
        self._water_enabled = enabled
        self._mechanisms.set_water_thrust(thrust_n if enabled else 0.0)

    def halt_motion(self) -> None:
        """Zero wheel targets and hold measured mast positions without stepping."""
        self._mechanisms.halt()
        self._set_water_flow(enabled=False)
        self._sequence_id += 1
        self._observation_cache = None

    def close(self) -> None:
        """Release the Genesis scene owned by this adapter."""
        if self._recording_active:
            raise RuntimeError("GENESIS_ENVIRONMENT_RECORDING_MUST_BE_STOPPED")
        self._scene.destroy()
        logger.info(
            "simulation.environment_closed",
            seed=self.seed,
            simulation_time_s=self.clock.now_s,
        )

    def _capture_recording_frame_if_due(self) -> None:
        """Capture review video outside the fixed-rate safety sample path."""
        if (
            self._recording_active
            and self.clock.step_count % self.recording_capture_stride_steps == 0
        ):
            self.render_rgb()

    def _reconcile_elastic_mast(
        self,
        observation: RuntimeElasticMastObservation,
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
        active = set(observation.faults)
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
                        f"{observation.deflection_magnitude_m:.6f} m, curvature="
                        f"{observation.maximum_reduced_curvature_rad_m:.6f} rad/m"
                    ),
                )
            )
            self._elastic_faults_seen.add(fault)
        self._mechanisms.halt()
        self._set_water_flow(enabled=False)

    def _record_brush_rest_depth(self) -> None:
        if self._brush is None:
            return
        self._brush.record_rest_depth()

    def _brush_compression_m(self, dof_positions: Sequence[float]) -> float | None:
        del dof_positions
        if self._brush is None:
            return None
        return self._brush.compression_m()

    def _semantic_joint_positions(
        self, dof_positions: Sequence[float]
    ) -> dict[ActuatorId, float]:
        return {
            semantic_id: sum(dof_positions[index] for index in binding.dof_indices)
            for semantic_id, binding in self._bindings.items()
        }

    def _resolve_cleaning_head_link(self) -> _GenesisLink:
        links = {link.name: link for link in self._robot.links}
        cleaning_head = links.get("cleaning_head")
        if cleaning_head is None:
            raise ValueError("Genesis model contract missing cleaning_head link")
        return cleaning_head

    def _resolve_mast_centerline_links(self) -> tuple[_GenesisLink, ...]:
        """Resolve ordered physical bend stations plus the descendant tool link."""
        links = {link.name: link for link in self._robot.links}
        names = tuple(f"mast_elastic_y_{index}" for index in range(5))
        resolved = tuple(links.get(name) for name in names)
        if any(link is None for link in resolved):
            raise ValueError("Genesis model contract missing mast centerline link")
        return (*cast(tuple[_GenesisLink, ...], resolved), self._cleaning_head_link)

    def _measure_cleaning_head_pose(self) -> MeasuredToolPose:
        position = tuple(_float_list(self._cleaning_head_link.get_pos()))
        quaternion = tuple(_float_list(self._cleaning_head_link.get_quat()))
        linear_velocity = tuple(_float_list(self._cleaning_head_link.get_vel()))
        angular_velocity = tuple(_float_list(self._cleaning_head_link.get_ang()))
        values = (*position, *quaternion, *linear_velocity, *angular_velocity)
        faults: list[ToolPoseFaultCode] = []
        if (
            len(position) != 3
            or len(quaternion) != 4
            or len(linear_velocity) != 3
            or len(angular_velocity) != 3
            or any(not isfinite(value) for value in values)
        ):
            faults.append(ToolPoseFaultCode.NON_FINITE)
        quaternion_norm = (
            sqrt(sum(component * component for component in quaternion))
            if len(quaternion) == 4
            and all(isfinite(component) for component in quaternion)
            else 0.0
        )
        if abs(quaternion_norm - 1.0) > 1.0e-3:
            faults.append(ToolPoseFaultCode.INVALID_QUATERNION)
        if faults:
            return MeasuredToolPose(
                reference_frame="simulation.world",
                observed_at_s=self.clock.now_s,
                position_m=None,
                quaternion_wxyz=None,
                linear_velocity_m_s=None,
                angular_velocity_rad_s=None,
                position_error_bound_m=self.tool_pose_position_error_bound_m,
                orientation_error_bound_rad=(
                    self.tool_pose_orientation_error_bound_rad
                ),
                state_valid=False,
                faults=tuple(faults),
            )
        return MeasuredToolPose(
            reference_frame="simulation.world",
            observed_at_s=self.clock.now_s,
            position_m=cast(tuple[float, float, float], position),
            quaternion_wxyz=cast(tuple[float, float, float, float], quaternion),
            linear_velocity_m_s=cast(tuple[float, float, float], linear_velocity),
            angular_velocity_rad_s=cast(tuple[float, float, float], angular_velocity),
            position_error_bound_m=self.tool_pose_position_error_bound_m,
            orientation_error_bound_rad=self.tool_pose_orientation_error_bound_rad,
            state_valid=True,
        )

    def _measure_mast_geometry(
        self, *, elastic_state_valid: bool
    ) -> MeasuredMastGeometry:
        """Measure the wind-deflected centerline from physical Genesis links."""
        centerline = tuple(
            tuple(_float_list(link.get_pos())) for link in self._mast_centerline_links
        )
        finite = all(
            len(position) == 3 and all(isfinite(value) for value in position)
            for position in centerline
        )
        faults: list[MastGeometryFaultCode] = []
        if not finite:
            faults.append(MastGeometryFaultCode.NON_FINITE)
        if not elastic_state_valid:
            faults.append(MastGeometryFaultCode.ELASTIC_STATE_INVALID)
        return MeasuredMastGeometry(
            reference_frame="simulation.world",
            observed_at_s=self.clock.now_s,
            centerline_positions_m=(
                cast(tuple[tuple[float, float, float], ...], centerline)
                if finite
                else None
            ),
            position_error_bound_m=self.tool_pose_position_error_bound_m,
            state_valid=finite and elastic_state_valid,
            faults=tuple(faults),
        )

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
