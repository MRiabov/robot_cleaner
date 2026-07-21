"""Genesis 1.2.2 CPU adapter behind simulator-neutral runtime contracts."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import ceil, isfinite, sqrt
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast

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
from robot_cleaner.simulation.genesis.robot.cleaning.runtime import (
    GenesisRuntimeBrush,
    add_runtime_brush,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    GENESIS_CONTROL_TIME_STEP_S,
    GENESIS_SOLVER_SUBSTEPS,
    build_genesis_scene,
    create_genesis_scene,
    release_genesis_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    get_genesis_module as _get_genesis_module,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisSimulationClock,
    GenesisStaticBoxAsset,
    GenesisStaticUrdfAsset,
    JointBinding,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    RuntimeElasticMastObservation,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
        GenesisRuntimeMechanisms,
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
    idx: int
    idx_local: int

    def get_pos(self) -> _TensorLike: ...

    def get_quat(self) -> _TensorLike: ...

    def get_vel(self) -> _TensorLike: ...

    def get_ang(self) -> _TensorLike: ...


class GenesisEntityProtocol(Protocol):
    n_dofs: int
    joints: Sequence[_GenesisJoint]
    links: Sequence[_GenesisLink]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_position(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_links_net_contact_force(self) -> _TensorLike: ...

    def set_pos(
        self,
        position: Sequence[float],
        *,
        zero_velocity: bool = False,
        relative: bool = False,
    ) -> None: ...

    def set_dofs_velocity(
        self, velocity: Sequence[float], dofs_idx_local: Sequence[int]
    ) -> None: ...


class GenesisCameraProtocol(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...

    def start_recording(self) -> None: ...

    def stop_recording(self, *, save_to_filename: str, fps: int) -> None: ...

    def set_dofs_position(
        self,
        position: Sequence[float],
        dofs_idx_local: Sequence[int],
        *,
        zero_velocity: bool = False,
    ) -> None: ...


class GenesisViewerProtocol(Protocol):
    def register_keybinds(self, *keybinds: object, overwrite: bool) -> None: ...


class GenesisSceneProtocol(Protocol):
    viewer: GenesisViewerProtocol

    def add_entity(
        self,
        morph: object,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> GenesisEntityProtocol: ...

    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
    ) -> GenesisCameraProtocol: ...

    def build(self) -> None: ...

    def step(self) -> None: ...

    def reset(self) -> None: ...

    def destroy(self) -> None: ...


class _CameraProtocol(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _OptionsNamespace(Protocol):
    def ViewerOptions(
        self, *, enable_help_text: bool, enable_default_keybinds: bool
    ) -> object: ...

    def SimOptions(
        self,
        *,
        dt: float,
        substeps: int = 1,
        gravity: tuple[float, float, float],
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

    def PBDOptions(
        self,
        *,
        dt: float,
        gravity: tuple[float, float, float],
        particle_size: float,
        max_stretch_solver_iterations: int,
        max_bending_solver_iterations: int,
        max_volume_solver_iterations: int,
        lower_bound: tuple[float, float, float],
        upper_bound: tuple[float, float, float],
    ) -> object: ...


class _MorphsNamespace(Protocol):
    def Plane(self) -> object: ...

    def Box(
        self,
        *,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        euler: tuple[float, float, float] | None = None,
        fixed: bool = False,
        collision: bool = True,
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
        collision: bool = True,
    ) -> object: ...


class _PBDMaterialsNamespace(Protocol):
    def Elastic(self, **kwargs: float) -> object: ...


class _MaterialsNamespace(Protocol):
    PBD: _PBDMaterialsNamespace

    def Kinematic(self) -> object: ...

    def Rigid(
        self,
        *,
        sdf_min_res: int = 32,
        sdf_max_res: int = 128,
    ) -> object: ...


class _SurfacesNamespace(Protocol):
    def Default(
        self,
        *,
        color: tuple[float, float, float],
        opacity: float | None = None,
        double_sided: bool | None = None,
    ) -> object: ...

    def Rough(
        self,
        *,
        color: tuple[float, float, float],
        vis_mode: str | None = None,
    ) -> object: ...


class _IntegratorNamespace(Protocol):
    implicitfast: object


class _GenesisModule(Protocol):
    cpu: object
    integrator: _IntegratorNamespace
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
        pbd_options: object | None = None,
        vis_options: object | None = None,
        viewer_options: object | None = None,
        show_viewer: bool,
    ) -> GenesisSceneProtocol: ...


def get_genesis_module(seed: int) -> _GenesisModule:
    """Return the process-global Genesis module through lifecycle authority."""
    return cast(_GenesisModule, _get_genesis_module(seed))


def release_genesis_review_runtime() -> None:
    """Release Genesis globals after an isolated render pass has destroyed scenes.

    This is intentionally not a general runtime reset.  It is only for review
    renderers that have completed a pass and must bound native terrain/SDF
    resources before starting the next independent diagnostic pass.
    """
    release_genesis_runtime()


@dataclass(frozen=True)
class GenesisPrebuiltAssembly:
    """One already-built scene transferred into the runtime adapter."""

    scene: GenesisSceneProtocol
    ground: GenesisEntityProtocol
    robot: GenesisEntityProtocol
    time_step_s: float
    solver_substeps: int
    reset_settle_time_s: float


@dataclass
class GenesisEnvironment:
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
    mobility_hold_velocity_gain: float = 50.0
    prebuilt_assembly: GenesisPrebuiltAssembly | None = None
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
    _review_cameras: dict[str, _CameraProtocol] = field(
        default_factory=dict, init=False
    )
    _recording_active: bool = field(default=False, init=False)
    _mutable_static_box_entities: dict[str, GenesisEntityProtocol] = field(
        default_factory=dict, init=False
    )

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
        self.clock = GenesisSimulationClock(self.time_step_s)
        if self.prebuilt_assembly is not None:
            self._initialize_prebuilt_assembly()
            return
        gs = get_genesis_module(self.seed)
        self._scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(
                dt=self.time_step_s,
                substeps=self.solver_substeps,
                gravity=(0.0, 0.0, -9.81),
            ),
            rigid_options=gs.options.RigidOptions(
                enable_collision=True,
                enable_self_collision=False,
                **(
                    {}
                    if self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
                    else {"integrator": gs.integrator.implicitfast}
                ),
            ),
            pbd_options=(
                gs.options.PBDOptions(
                    dt=self.time_step_s / self.solver_substeps,
                    gravity=(0.0, 0.0, -9.81),
                    particle_size=self.brush_parameters.particle_size_m,
                    max_stretch_solver_iterations=(
                        self.brush_parameters.stretch_iterations
                    ),
                    max_bending_solver_iterations=(
                        self.brush_parameters.bending_iterations
                    ),
                    max_volume_solver_iterations=(
                        self.brush_parameters.volume_iterations
                    ),
                    lower_bound=(-20.0, -20.0, 0.0),
                    upper_bound=(20.0, 20.0, 12.0),
                )
                if self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
                else None
            ),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.60, 0.60, 0.60),
                shadow=False,
                plane_reflection=False,
            ),
            viewer_options=(
                gs.options.ViewerOptions(
                    enable_help_text=False,
                    enable_default_keybinds=False,
                )
                if self.manual_viewer_controls
                else None
            ),
            show_viewer=self.show_viewer,
        )
        self._ground = self._scene.add_entity(
            gs.morphs.Box(
                pos=(0.0, 0.0, -0.01),
                size=(20.0, 20.0, 0.02),
                fixed=True,
                collision=True,
            ),
            surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
            name="ground",
        )
        for asset in self.static_urdf_assets:
            self._scene.add_entity(
                gs.morphs.URDF(
                    file=str(asset.path),
                    pos=asset.position_m,
                    fixed=True,
                    merge_fixed_links=True,
                    collision=asset.collision,
                ),
                material=None if asset.collision else gs.materials.Kinematic(),
                name=asset.name,
            )
        for asset in self.static_box_assets:
            entity = self._scene.add_entity(
                gs.morphs.Box(
                    pos=asset.center_m,
                    size=asset.size_m,
                    euler=asset.euler_deg,
                    fixed=True,
                    collision=asset.collision,
                ),
                material=None if asset.collision else gs.materials.Kinematic(),
                surface=gs.surfaces.Default(
                    color=asset.colour,
                    opacity=asset.opacity,
                    double_sided=asset.opacity is not None,
                ),
                name=asset.name,
            )
            if asset.runtime_mutable:
                self._mutable_static_box_entities[asset.name] = entity
        self._robot = self._scene.add_entity(
            gs.morphs.URDF(
                file=str(robot_description_path()),
                pos=(0.0, 0.0, 0.155),
                fixed=False,
                merge_fixed_links=False,
            ),
            name="p0_robot",
        )
        brush_entity = (
            add_runtime_brush(
                gs,
                self._scene,
                self.brush_parameters,
                include_contact_fixture=self.include_r4_contact_fixture,
            )
            if self.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
            else None
        )
        selected_camera = self.camera_spec
        if selected_camera is not None:
            self._camera = self._scene.add_camera(
                res=selected_camera.resolution,
                pos=selected_camera.position_m,
                lookat=selected_camera.lookat_m,
                up=selected_camera.up,
                fov=selected_camera.field_of_view_deg,
                GUI=False,
            )
        elif self.camera_resolution is not None:
            self._camera = self._scene.add_camera(
                res=self.camera_resolution,
                pos=(3.2, -3.2, 2.4),
                lookat=(0.0, 0.0, 1.0),
                up=(0.0, 0.0, 1.0),
                fov=42.0,
                GUI=False,
            )
        if self.render_review_frames:
            camera_specs = {
                "overview": ((3.0, -4.0, 2.4), (0.3, 0.0, 0.9), 38.0),
                "mast_base": ((2.0, -2.2, 1.2), (0.2, 0.0, 0.45), 36.0),
                "full_reach": ((8.0, -10.0, 6.5), (1.0, 0.0, 3.2), 50.0),
                "contact": ((-0.2, -1.25, 2.08), (-0.03, 0.0, 1.96), 34.0),
            }
            self._review_cameras = {
                name: self._scene.add_camera(
                    res=(960, 720),
                    pos=position,
                    lookat=lookat,
                    up=(0.0, 0.0, 1.0),
                    fov=fov,
                    GUI=False,
                )
                for name, (position, lookat, fov) in camera_specs.items()
            }
        build_genesis_scene(self._scene)
        self._initialize_runtime(brush_entity)

    def _initialize_prebuilt_assembly(self) -> None:
        if (
            self.static_urdf_assets
            or self.static_box_assets
            or self.camera_resolution is not None
            or self.camera_spec is not None
            or self.brush_capability_mode is not BrushCapabilityMode.VISUAL_ONLY
            or self.include_r4_contact_fixture
            or self.render_review_frames
            or self.show_viewer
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
        self._scene = assembly.scene
        self._ground = assembly.ground
        self._robot = assembly.robot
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
        self._bindings = self._resolve_bindings()
        self._link_indices = self._resolve_link_indices()
        self._cleaning_head_link = self._resolve_cleaning_head_link()
        self._mast_centerline_links = self._resolve_mast_centerline_links()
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
        """Reserve robot keys in the focused viewer and enqueue their actions."""
        if not self.manual_viewer_controls:
            raise RuntimeError("environment was not built for manual viewer controls")

        from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
            register_manual_viewer_controls,
        )

        register_manual_viewer_controls(self._scene.viewer, on_event)

    def reset(self, seed: int | None = None) -> SimulationObservation:
        """Reset Genesis state, simulation time, event revision, water, and faults."""
        if seed is not None:
            if seed < 0:
                raise ValueError("Genesis seed must be non-negative")
            self.seed = seed
            get_genesis_module(seed).set_random_seed(seed)
        self._scene.reset()
        self._restore_mutable_static_boxes()
        self.clock.reset()
        self._sequence_id = 0
        self._water_enabled = False
        self._observation_cache = None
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

    def set_static_box_visible(self, name: str, visible: bool) -> None:
        """Toggle one declared visual-only box without changing scene physics."""
        entity = self._mutable_static_box_entities.get(name)
        if entity is None:
            raise ValueError(f"GENESIS_MUTABLE_STATIC_BOX_UNKNOWN:{name}")
        asset = next(item for item in self.static_box_assets if item.name == name)
        position = asset.center_m if visible else (0.0, 0.0, -10_000.0)
        entity.set_pos(position, zero_velocity=True, relative=False)

    def _restore_mutable_static_boxes(self) -> None:
        for asset in self.static_box_assets:
            if asset.runtime_mutable:
                self._mutable_static_box_entities[asset.name].set_pos(
                    asset.center_m,
                    zero_velocity=True,
                    relative=False,
                )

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
        dof_position = _float_list(self._robot.get_dofs_position())
        dof_velocity = _float_list(self._robot.get_dofs_velocity())
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        elastic_mast = self._mechanisms.observe_elastic_mast(
            simulation_time_s=self.clock.now_s
        )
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
        """Represent the simulator water contract without detailed fluid physics."""
        elastic_mast = self._mechanisms.observe_elastic_mast(
            simulation_time_s=self.clock.now_s
        )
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

    def _step_once(self) -> None:
        self._observation_cache = None
        self._mechanisms.prepare_step(simulation_time_s=self.clock.now_s)
        self._scene.step()
        self.clock.advanced()
        self._sequence_id += 1
        if (
            self._recording_active
            and self.clock.step_count % self.recording_capture_stride_steps == 0
        ):
            self.render_rgb()
        self._reconcile_elastic_mast(
            self._mechanisms.observe_elastic_mast(simulation_time_s=self.clock.now_s)
        )

    def _settle_reset_fixture(self) -> None:
        """Settle the allowed reset fixture before episode time starts."""
        settle_time_s = self._mechanisms.articulation_parameters.settle_time_s
        if self.prebuilt_assembly is not None:
            settle_time_s = max(
                settle_time_s,
                self.prebuilt_assembly.reset_settle_time_s,
            )
        settle_steps = round(settle_time_s / self.time_step_s)
        for _ in range(settle_steps):
            self._mechanisms.prepare_step(simulation_time_s=self.clock.now_s)
            self._scene.step()
            self._reconcile_elastic_mast(
                self._mechanisms.observe_elastic_mast(
                    simulation_time_s=self.clock.now_s
                )
            )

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
        self._brush.record_rest_depth()

    def _brush_compression_m(self, dof_positions: list[float]) -> float | None:
        del dof_positions
        if self._brush is None:
            return None
        return self._brush.compression_m()

    def _semantic_joint_positions(
        self, dof_positions: list[float]
    ) -> dict[ActuatorId, float]:
        return {
            semantic_id: sum(dof_positions[index] for index in binding.dof_indices)
            for semantic_id, binding in self._bindings.items()
        }

    def _resolve_bindings(self) -> dict[ActuatorId, JointBinding]:
        joint_names = {
            ActuatorId.MAST_YAW: ("mast_yaw",),
            ActuatorId.MAST_ELEVATION: ("mast_elevation",),
            ActuatorId.MAST_EXTENSION: MAST_EXTENSION_JOINTS,
            ActuatorId.STABILIZER_LEFT: ("stabilizer_left",),
            ActuatorId.STABILIZER_RIGHT: ("stabilizer_right",),
            ActuatorId.CAMERA_ELEVATED_EXTENSION: ("elevated_camera_extension",),
        }
        joints = {joint.name: joint for joint in self._robot.joints}
        bindings: dict[ActuatorId, JointBinding] = {}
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
            bindings[semantic_id] = JointBinding(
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
            SensorId.WHEEL_FRONT_LEFT_CONTACT: "wheel_front_left",
            SensorId.WHEEL_REAR_LEFT_CONTACT: "wheel_rear_left",
            SensorId.WHEEL_FRONT_RIGHT_CONTACT: "wheel_front_right",
            SensorId.WHEEL_REAR_RIGHT_CONTACT: "wheel_rear_right",
            SensorId.CHASSIS_CONTACT: "chassis",
        }
        model_links = {*required.values(), *required_frames.values()}
        if any(link_name not in links for link_name in model_links):
            raise ValueError("Genesis model contract missing required semantic links")
        return {
            sensor_id: links[link_name] for sensor_id, link_name in required.items()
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


def robot_description_path() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "p0_robot.urdf"


def single_pane_description_path() -> Path:
    """Return M5's fixed rectangular-pane Genesis asset."""
    return Path(__file__).resolve().parents[1] / "assets" / "single_pane.urdf"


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
