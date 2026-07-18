"""Fixed-seed single-pane scenario for M5's simulator-neutral policy workflow."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import structlog
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.contracts.control.events import RuntimeEvent
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.stability import (
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileKind,
)
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.contracts.jobs.cleaning import (
    MastTargetPose,
    PaneGeometry,
    PaneTarget,
)
from robot_cleaner.orchestration.jobs.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningResult,
    PaneCleaningWorkflow,
)
from robot_cleaner.policy.cleaning.planning import VerticalPassPlanner
from robot_cleaner.policy.cleaning.safety import M4CleaningSafetyGate
from robot_cleaner.policy.reference.oracle import (
    DeterministicOraclePaneProvider,
    PaneTargetProvider,
)
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.runtime.ports.clock import SimulationClock
from robot_cleaner.runtime.safety.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock
from robot_cleaner.simulation.adapters.fake import FakeEnvironment
from robot_cleaner.simulation.environment.contracts import ActuatorId
from robot_cleaner.simulation.genesis.robot.cleaning.geometry import (
    head_origin,
    pane_front_x,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisEnvironment,
    GenesisStaticUrdfAsset,
    single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters

logger = structlog.get_logger(__name__)


class SinglePaneScenarioManifest(BaseModel):
    """Replay metadata retained with the M5 evaluation artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = "single-pane-flat-v1"
    seed: int = Field(ge=0)
    pane_geometry_revision: str = "single-pane-geometry-v1"
    planner_revision: str = "vertical-pass-edge-rinse-v1"
    safety_parameter_revision: str
    pane_id: str
    width_m: float = Field(gt=0.0)
    height_m: float = Field(gt=0.0)
    brush_width_m: float = Field(gt=0.0)
    overlap_ratio: float = Field(ge=0.0, lt=1.0)
    edge_or_rinse_pass_enabled: bool


@dataclass(frozen=True)
class SinglePaneScenarioRun:
    """The replayable fake-environment result and deterministic event stream."""

    manifest: SinglePaneScenarioManifest
    result: PaneCleaningResult
    events: tuple[RuntimeEvent, ...]
    motion_evidence: "SinglePaneMotionEvidence | None" = None


class SinglePaneMotionEvidence(BaseModel):
    """Measured R6 controller/contact evidence from the Genesis episode."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    brush_capability_mode: BrushCapabilityMode
    brush_revision: str
    articulation_controller_revision: str
    sample_count: int = Field(gt=0)
    maximum_compression_m: float = Field(ge=0.0)
    recovery_error_m: float = Field(ge=0.0)
    final_yaw_rad: float
    final_elevation_rad: float
    final_extension_m: float


def single_pane_manifest(
    seed: int,
    safety_parameter_revision: str,
    planner: VerticalPassPlanner,
    scenario_id: str = "single-pane-flat-v1",
    target: PaneTarget | None = None,
) -> SinglePaneScenarioManifest:
    """Describe the fixed rectangular target and M4 parameter revision for replay."""
    selected_target = target or _target()
    return SinglePaneScenarioManifest(
        scenario_id=scenario_id,
        seed=seed,
        safety_parameter_revision=safety_parameter_revision,
        pane_id=selected_target.geometry.pane_id,
        width_m=selected_target.geometry.width_m,
        height_m=selected_target.geometry.height_m,
        brush_width_m=planner.brush_width_m,
        overlap_ratio=planner.overlap_ratio,
        edge_or_rinse_pass_enabled=planner.include_edge_or_rinse_pass,
    )


def run_single_pane_scenario(seed: int) -> SinglePaneScenarioRun:
    """Complete one pane using only simulation time and M4's stability gate."""
    parameters = load_stability_parameters(stability_parameter_path())
    planner = _planner()
    manifest = single_pane_manifest(seed, parameters.revision, planner)
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed, command_duration_s=0.01)
    runtime = RuntimeController(
        environment=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.record_run_seed(seed)
    _prepare_for_stabilized_autonomy(runtime, clock)
    workflow = PaneCleaningWorkflow(
        runtime=runtime,
        pane_provider=DeterministicOraclePaneProvider(_target()),
        safety_gate=M4CleaningSafetyGate(
            evaluator=StabilityEvaluator(parameters),
            input_provider=SinglePaneStabilityInputProvider(parameters),
        ),
        planner=planner,
    )
    workflow.start(manifest.pane_id)
    for _ in range(96):
        if workflow.phase is PaneCleaningPhase.COMPLETED:
            break
        workflow.advance()
    if workflow.phase is not PaneCleaningPhase.COMPLETED:
        raise RuntimeError(
            "single-pane scenario did not complete within its step bound"
        )
    return SinglePaneScenarioRun(
        manifest=manifest,
        result=workflow.result(),
        events=tuple(runtime.event_log.events),
    )


def run_single_pane_genesis_scenario(
    seed: int,
    *,
    target_override: PaneTarget | None = None,
    static_box_assets: tuple[GenesisStaticBoxAsset, ...] = (),
    camera_spec: GenesisCameraSpec | None = None,
    video_path: Path | None = None,
    video_fps: int = 20,
    recording_capture_stride_steps: int = 100,
    pane_provider_override: PaneTargetProvider | None = None,
    planner_override: VerticalPassPlanner | None = None,
) -> SinglePaneScenarioRun:
    """Run the M4-gated workflow against Genesis with its static pane asset mounted."""
    total_started_at = perf_counter()
    if video_path is not None and camera_spec is None:
        raise ValueError("GENESIS_SINGLE_PANE_VIDEO_REQUIRES_CAMERA")
    if video_fps <= 0:
        raise ValueError("GENESIS_SINGLE_PANE_VIDEO_FPS_INVALID")
    parameters = load_stability_parameters(stability_parameter_path())
    planner = planner_override or _planner()
    brush_parameters = BrushParameters(seed=seed)
    selected_target = target_override or _genesis_target(brush_parameters)
    manifest = single_pane_manifest(
        seed,
        parameters.revision,
        planner,
        scenario_id="single-pane-genesis-v1",
        target=selected_target,
    )
    pane_x = pane_front_x(brush_parameters) + brush_parameters.pane_thickness_m / 2
    pane_base_z = head_origin(brush_parameters.rest_elevation_rad)[1] - 0.5
    scene_build_started_at = perf_counter()
    environment = GenesisEnvironment(
        seed=seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        solver_substeps=5,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        brush_parameters=brush_parameters,
        static_urdf_assets=(
            ()
            if target_override is not None
            else (
                GenesisStaticUrdfAsset(
                    path=single_pane_description_path(),
                    position_m=(pane_x, 0.0, pane_base_z),
                    name="single_pane",
                ),
            )
        ),
        static_box_assets=static_box_assets,
        camera_spec=camera_spec,
        recording_capture_stride_steps=recording_capture_stride_steps,
    )
    scene_build_duration_s = perf_counter() - scene_build_started_at
    recording_active = False
    recording_started_step: int | None = None
    try:
        reset_started_at = perf_counter()
        environment.reset(seed)
        reset_duration_s = perf_counter() - reset_started_at
        runtime = RuntimeController(
            environment=environment,
            clock=environment.clock,
            safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
        )
        runtime.record_run_seed(seed)
        _prepare_for_stabilized_autonomy(runtime, environment.clock)
        provider = pane_provider_override or DeterministicOraclePaneProvider(
            selected_target,
            yaw_span_rad=0.18,
            elevation_span_rad=0.0,
            extension_span_m=0.20,
        )
        workflow = PaneCleaningWorkflow(
            runtime=runtime,
            pane_provider=provider,
            safety_gate=M4CleaningSafetyGate(
                evaluator=StabilityEvaluator(parameters),
                input_provider=SinglePaneStabilityInputProvider(parameters),
            ),
            planner=planner,
        )
        workflow.start(manifest.pane_id)
        if video_path is not None:
            environment.start_video_recording()
            recording_active = True
            recording_started_step = environment.clock.step_count
        compressions = [environment.observe_brush_compression()]
        workflow_started_at = perf_counter()
        for _ in range(96):
            if workflow.phase is PaneCleaningPhase.COMPLETED:
                break
            current_safety_inputs = runtime.safety_inputs
            if current_safety_inputs is None:
                raise RuntimeError("GENESIS_SINGLE_PANE_SAFETY_INPUTS_MISSING")
            runtime.update_safety_inputs(
                current_safety_inputs.model_copy(
                    update={"observed_at_s": environment.clock.now_s}
                )
            )
            workflow.advance()
            compressions.append(environment.observe_brush_compression())
        workflow_duration_s = perf_counter() - workflow_started_at
        if workflow.phase is not PaneCleaningPhase.COMPLETED:
            raise RuntimeError(
                "GENESIS_SINGLE_PANE_INCOMPLETE:"
                f"{workflow.phase}:runtime={runtime.workflow_state}:"
                f"physical={runtime.physical_mode}"
            )
        recovery_started_at = perf_counter()
        environment.step(
            round(brush_parameters.recovery_time_s / environment.time_step_s)
        )
        compressions.append(environment.observe_brush_compression())
        recovery_duration_s = perf_counter() - recovery_started_at
        observation = environment.observe()
        measured_compressions = tuple(
            value for value in compressions if value is not None
        )
        if not measured_compressions:
            raise RuntimeError("GENESIS_SINGLE_PANE_BRUSH_EVIDENCE_MISSING")
        maximum_compression = max(measured_compressions)
        recovery_error = abs(measured_compressions[-1] - measured_compressions[0])
        if not (
            brush_parameters.minimum_compression_m
            <= maximum_compression
            <= brush_parameters.maximum_compression_m
        ):
            raise RuntimeError(
                f"GENESIS_SINGLE_PANE_COMPRESSION_OUT_OF_BOUNDS:{maximum_compression}"
            )
        if recovery_error > brush_parameters.maximum_recovery_error_m:
            raise RuntimeError(
                f"GENESIS_SINGLE_PANE_RECOVERY_OUT_OF_BOUNDS:{recovery_error}"
            )
        recorded_frame_count = 0
        if video_path is not None:
            environment.stop_video_recording(video_path, fps=video_fps)
            recording_active = False
            if recording_started_step is not None:
                recorded_frame_count = (
                    2
                    + environment.clock.step_count // recording_capture_stride_steps
                    - recording_started_step // recording_capture_stride_steps
                )
        logger.info(
            "simulation.single_pane_performance",
            scene_build_duration_s=scene_build_duration_s,
            reset_duration_s=reset_duration_s,
            workflow_duration_s=workflow_duration_s,
            recovery_duration_s=recovery_duration_s,
            total_duration_s=perf_counter() - total_started_at,
            simulation_time_s=environment.clock.now_s,
            step_count=environment.clock.step_count,
            recorded_frame_count=recorded_frame_count,
        )
        return SinglePaneScenarioRun(
            manifest=manifest,
            result=workflow.result(),
            events=tuple(runtime.event_log.events),
            motion_evidence=SinglePaneMotionEvidence(
                brush_capability_mode=observation.brush_capability_mode,
                brush_revision=observation.brush_revision or "",
                articulation_controller_revision=(
                    environment.articulation_controller_revision
                ),
                sample_count=len(measured_compressions),
                maximum_compression_m=maximum_compression,
                recovery_error_m=recovery_error,
                final_yaw_rad=observation.joint_positions[ActuatorId.MAST_YAW],
                final_elevation_rad=observation.joint_positions[
                    ActuatorId.MAST_ELEVATION
                ],
                final_extension_m=observation.joint_positions[
                    ActuatorId.MAST_EXTENSION
                ],
            ),
        )
    finally:
        if recording_active and video_path is not None:
            environment.stop_video_recording(video_path, fps=video_fps)
        environment.close()


@dataclass(frozen=True)
class SinglePaneStabilityInputProvider:
    """Exact scenario state supplied to M4; M5 never derives stability itself."""

    parameters: StabilityParameters
    mast_case: MastMassCase = MastMassCase.NOMINAL

    def stability_input_for(
        self,
        *,
        pane_id: str,
        target_pose: MastTargetPose,
        simulation_time_s: float,
    ) -> StabilityInput:
        del pane_id
        return StabilityInput(
            evaluated_at_s=simulation_time_s,
            mast_case=self.mast_case,
            extension_m=target_pose.extension_m,
            yaw_rad=target_pose.yaw_rad,
            elevation_rad=target_pose.elevation_rad,
            tank_fill_fraction=0.5,
            support_observed_at_s=simulation_time_s,
            support_loads=tuple(
                SupportLoad(
                    support_id=support.support_id,
                    load_n=max(
                        support.minimum_load_n,
                        self.parameters.minimum_support_load_n,
                    )
                    + 50.0,
                )
                for support in self.parameters.support_points
            ),
            wind=WindProfile(
                kind=WindProfileKind.MEAN,
                observed_at_s=simulation_time_s,
                started_at_s=simulation_time_s,
                mean_force_n=0.0,
            ),
        )


def stability_parameter_path() -> Path:
    """Return M4's checked-in feasibility configuration without CWD dependence."""
    return Path(__file__).parents[4] / "config/stability/p0-feasibility-v2.json"


def _prepare_for_stabilized_autonomy(
    runtime: RuntimeController, clock: SimulationClock
) -> None:
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(
        SafetyInputs(
            observed_at_s=clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=60.0,
            right_support_load_n=60.0,
        )
    )
    runtime.transition_workflow(WorkflowState.ASSISTED)


def _target() -> PaneTarget:
    return PaneTarget(
        geometry=PaneGeometry(
            pane_id="pane.front.upstairs.left",
            frame_id="pane.front.upstairs.left.frame",
            width_m=1.2,
            height_m=1.0,
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.4, extension_m=1.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )


def _genesis_target(parameters: BrushParameters) -> PaneTarget:
    """Map M5 coverage onto the accepted R4 facade-contact fixture."""
    target = _target()
    return target.model_copy(
        update={
            "cleaning_start_pose": MastTargetPose(
                yaw_rad=0.0,
                elevation_rad=parameters.contact_elevation_rad,
                extension_m=0.10,
            ),
            "retracted_pose": MastTargetPose(
                yaw_rad=0.0,
                elevation_rad=parameters.rest_elevation_rad,
                extension_m=0.0,
            ),
        }
    )


def _planner() -> VerticalPassPlanner:
    """Keep the recorded scenario planner configuration in one inspectable place."""
    return VerticalPassPlanner(
        brush_width_m=0.3,
        overlap_ratio=0.2,
        include_edge_or_rinse_pass=True,
    )
