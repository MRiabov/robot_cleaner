"""Fixed-seed single-pane scenario for M5's simulator-neutral policy workflow."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import structlog
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.models import (
    MastTargetPose,
    PaneGeometry,
    PaneTarget,
)
from robot_cleaner.policy.features.cleaning.oracle_reference_policy import (
    OracleTruthPaneTargetSource,
)
from robot_cleaner.policy.features.cleaning.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningResult,
    PaneCleaningWorkflow,
)
from robot_cleaner.policy.features.cleaning.planning import VerticalPassPlanner
from robot_cleaner.policy.features.cleaning.safety import M4CleaningSafetyGate
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.features.stability.evaluator import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.runtime.features.stability.models import (
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileType,
)
from robot_cleaner.runtime.models import RuntimeEvent
from robot_cleaner.simulation.genesis.robot.cleaning.geometry import (
    head_origin,
    pane_front_x,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisBackend,
    GenesisStaticUrdfAsset,
    single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushCapabilityMode,
    BrushParameters,
)
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock
from robot_cleaner.simulation.models import ActuatorId

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class SinglePaneScenarioRun:
    """The result against the fake simulator backend and its repeatable event stream."""

    result: PaneCleaningResult
    events: tuple[RuntimeEvent, ...]
    motion_measurement: "SinglePaneMotionMeasurement | None" = None


class SinglePaneMotionMeasurement(BaseModel):
    """Measured R6 controller and contact values from the Genesis episode."""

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


def run_single_pane_scenario(seed: int) -> SinglePaneScenarioRun:
    """Complete one pane using only simulation time and M4's stability gate."""
    parameters = load_stability_parameters(stability_parameter_path())
    planner = _planner()
    target = _target()
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(
        clock=clock, seed=seed, actuator_command_duration_s=0.01
    )
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.persist_run_seed(seed)
    _prepare_for_stabilized_autonomy(runtime, clock)
    workflow = PaneCleaningWorkflow(
        runtime=runtime,
        pane_target_source=OracleTruthPaneTargetSource(target),
        safety_gate=M4CleaningSafetyGate(
            evaluator=StabilityEvaluator(parameters),
            stability_input_source=SinglePaneStabilityInputSource(parameters),
        ),
        planner=planner,
    )
    workflow.start(target.geometry.pane_id)
    for _ in range(20):
        if workflow.phase is PaneCleaningPhase.COMPLETED:
            break
        workflow.advance()
    if workflow.phase is not PaneCleaningPhase.COMPLETED:
        raise RuntimeError(
            "single-pane scenario did not complete within its step bound"
        )
    return SinglePaneScenarioRun(
        result=workflow.result(),
        events=tuple(runtime.event_log.events),
    )


def run_single_pane_genesis_scenario(seed: int) -> SinglePaneScenarioRun:
    """Run the M4-gated workflow against Genesis with its static pane asset mounted."""
    total_started_at = perf_counter()
    parameters = load_stability_parameters(stability_parameter_path())
    planner = _planner()
    pane_id = _target().geometry.pane_id
    brush_parameters = BrushParameters(seed=seed)
    pane_x = pane_front_x(brush_parameters) + brush_parameters.pane_thickness_m / 2
    pane_base_z = head_origin(brush_parameters.rest_elevation_rad)[1] - 0.5
    scene_build_started_at = perf_counter()
    simulator_backend = GenesisBackend(
        seed=seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        solver_substeps=5,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        brush_parameters=brush_parameters,
        static_urdf_assets=(
            GenesisStaticUrdfAsset(
                path=single_pane_description_path(),
                position_m=(pane_x, 0.0, pane_base_z),
                name="single_pane",
            ),
        ),
    )
    scene_build_duration_s = perf_counter() - scene_build_started_at
    try:
        reset_started_at = perf_counter()
        simulator_backend.reset(seed)
        reset_duration_s = perf_counter() - reset_started_at
        runtime = RuntimeController(
            simulator_backend=simulator_backend,
            clock=simulator_backend.clock,
            safety_inputs=SafetyInputs(observed_at_s=simulator_backend.clock.now_s),
        )
        runtime.persist_run_seed(seed)
        _prepare_for_stabilized_autonomy(runtime, simulator_backend.clock)
        prediction_origin = OracleTruthPaneTargetSource(
            _genesis_target(brush_parameters),
            yaw_span_rad=0.18,
            elevation_span_rad=0.0,
            extension_span_m=0.20,
        )
        workflow = PaneCleaningWorkflow(
            runtime=runtime,
            pane_target_source=prediction_origin,
            safety_gate=M4CleaningSafetyGate(
                evaluator=StabilityEvaluator(parameters),
                stability_input_source=SinglePaneStabilityInputSource(parameters),
            ),
            planner=planner,
        )
        workflow.start(pane_id)
        compressions = [simulator_backend.observe_brush_compression()]
        workflow_started_at = perf_counter()
        for _ in range(20):
            if workflow.phase is PaneCleaningPhase.COMPLETED:
                break
            current_safety_inputs = runtime.safety_inputs
            if current_safety_inputs is None:
                raise RuntimeError("GENESIS_SINGLE_PANE_SAFETY_INPUTS_MISSING")
            runtime.update_safety_inputs(
                current_safety_inputs.model_copy(
                    update={"observed_at_s": simulator_backend.clock.now_s}
                )
            )
            workflow.advance()
            compressions.append(simulator_backend.observe_brush_compression())
        workflow_duration_s = perf_counter() - workflow_started_at
        if workflow.phase is not PaneCleaningPhase.COMPLETED:
            raise RuntimeError(
                "GENESIS_SINGLE_PANE_INCOMPLETE:"
                f"{workflow.phase}:runtime={runtime.workflow_state}:"
                f"physical={runtime.physical_mode}"
            )
        recovery_started_at = perf_counter()
        simulator_backend.step(
            round(brush_parameters.recovery_time_s / simulator_backend.time_step_s)
        )
        compressions.append(simulator_backend.observe_brush_compression())
        recovery_duration_s = perf_counter() - recovery_started_at
        runtime_snapshot = simulator_backend.observe()
        measured_compressions = tuple(
            value for value in compressions if value is not None
        )
        if not measured_compressions:
            raise RuntimeError("GENESIS_SINGLE_PANE_BRUSH_MEASUREMENT_MISSING")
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
        logger.info(
            "simulation.single_pane_performance",
            scene_build_duration_s=scene_build_duration_s,
            reset_duration_s=reset_duration_s,
            workflow_duration_s=workflow_duration_s,
            recovery_duration_s=recovery_duration_s,
            total_duration_s=perf_counter() - total_started_at,
            simulation_time_s=simulator_backend.clock.now_s,
            step_count=simulator_backend.clock.step_count,
            recorded_frame_count=0,
        )
        return SinglePaneScenarioRun(
            result=workflow.result(),
            events=tuple(runtime.event_log.events),
            motion_measurement=SinglePaneMotionMeasurement(
                brush_capability_mode=runtime_snapshot.brush_capability_mode,
                brush_revision=runtime_snapshot.brush_revision or "",
                articulation_controller_revision=(
                    simulator_backend.articulation_controller_revision
                ),
                sample_count=len(measured_compressions),
                maximum_compression_m=maximum_compression,
                recovery_error_m=recovery_error,
                final_yaw_rad=runtime_snapshot.joint_positions[ActuatorId.MAST_YAW],
                final_elevation_rad=runtime_snapshot.joint_positions[
                    ActuatorId.MAST_ELEVATION
                ],
                final_extension_m=runtime_snapshot.joint_positions[
                    ActuatorId.MAST_EXTENSION
                ],
            ),
        )
    finally:
        simulator_backend.close()


@dataclass(frozen=True)
class SinglePaneStabilityInputSource:
    """Exact scenario inputs supplied to M4; M5 never derives stability itself."""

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
                wind_profile_type=WindProfileType.MEAN,
                observed_at_s=simulation_time_s,
                started_at_s=simulation_time_s,
                mean_force_n=0.0,
            ),
        )


def stability_parameter_path() -> Path:
    """Return M4's checked-in feasibility configuration without CWD dependence."""
    return Path(__file__).parents[4] / "config/stability/p0-feasibility-v1.json"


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
    """Map M5 pane coverage onto the accepted R4 front-elevation contact fixture."""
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
