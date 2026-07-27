"""Motion-backed Genesis scenario for a top-first multi-panel M8 window."""

from dataclasses import dataclass
from math import ceil
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.contracts.control.events import EventName, RuntimeEvent
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.contracts.jobs.cleaning import WindowTarget
from robot_cleaner.orchestration.jobs.window_cleaning import (
    WindowCleaningPhase,
    WindowCleaningResult,
    WindowCleaningWorkflow,
)
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    CONTACT_MOTION_WAYPOINT_SPACING_M,
)
from robot_cleaner.orchestration.jobs.window_cleaning_support import (
    episode_step_budget,
)
from robot_cleaner.orchestration.scenarios.single_pane import (
    SinglePaneMotionEvidence,
    SinglePaneStabilityInputProvider,
    stability_parameter_path,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedClearanceParameters,
    MountedObstacle,
    PredictiveMountedClearanceGate,
)
from robot_cleaner.policy.cleaning.safety import M4CleaningSafetyGate
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.policy.reference.oracle import WindowTargetProvider
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.runtime.safety.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.simulation.environment.contracts import ActuatorId
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters


class WindowCleaningScenarioManifest(BaseModel):
    """Replay inputs for the deterministic multi-panel episode."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = "m8-window-wide-n-path-genesis-v2"
    seed: int = Field(ge=0)
    safety_parameter_revision: str
    window_id: str
    panel_ids: tuple[str, ...]
    width_m: float = Field(gt=0.0)
    height_m: float = Field(gt=0.0)
    top_sweep_count: int = Field(ge=4, le=6)
    minimum_coverage_ratio: float = Field(ge=0.8, le=1.0)
    episode_step_budget: int = Field(ge=1)


@dataclass(frozen=True)
class WindowCleaningScenarioRun:
    """Completed measured result, runtime trace, and articulation evidence."""

    manifest: WindowCleaningScenarioManifest
    result: WindowCleaningResult
    events: tuple[RuntimeEvent, ...]
    motion_evidence: SinglePaneMotionEvidence


def _last_cleaning_fault(runtime: RuntimeController) -> str:
    """Summarise the most recent cleaning fault so failures stay diagnosable."""
    for event in reversed(runtime.event_log.events):
        if event.event_name is not EventName.CLEANING_FAULT:
            continue
        fields = event.fields
        return f"{fields.get('fault_code')}({fields.get('detail')})"
    return "NONE"


def _dump_contact_trace(runtime: RuntimeController) -> None:
    """Print the tail of the contact/phase trace for offline diagnosis."""
    from sys import stderr

    interesting = {
        EventName.CLEANING_CONTACT_SAMPLE,
        EventName.CLEANING_PHASE,
        EventName.CLEANING_FAULT,
        # Without the commanded pose, a refused target cannot be matched to the
        # move that produced it, which is what made each second-floor failure cost
        # several renders to localise.
        EventName.CLEANING_MAST_SAMPLE,
    }
    tail = [e for e in runtime.event_log.events if e.event_name in interesting][-90:]
    for event in tail:
        print(
            f"M5TRACE {event.simulation_time_s:9.3f} {event.event_name} {event.fields}",
            file=stderr,
        )


def run_window_cleaning_genesis_scenario(
    seed: int,
    *,
    target: WindowTarget,
    provider: WindowTargetProvider,
    planner: TopFirstWindowPlanner,
    static_box_assets: tuple[GenesisStaticBoxAsset, ...],
    camera_spec: GenesisCameraSpec,
    video_path: Path,
    video_fps: int,
    recording_capture_stride_steps: int,
    mounted_obstacles: tuple[MountedObstacle, ...],
    mast_pivot_m: tuple[float, float, float],
    base_approach_m: float = 0.0,
    clearance_parameters: MountedClearanceParameters = MountedClearanceParameters(),
    reachable_lower_y_m: float = 0.0,
    reachable_upper_y_m: float | None = None,
) -> WindowCleaningScenarioRun:
    """Run the real runtime/controller path and retain measured terminal evidence."""
    stability_parameters = load_stability_parameters(stability_parameter_path())
    planned_path = planner.plan(
        target.geometry,
        reachable_lower_y_m=reachable_lower_y_m,
        reachable_upper_y_m=reachable_upper_y_m,
    )
    # Print the plan the run will actually execute. Recomputing it offline with the
    # same inputs produced different stroke endpoints and backoff heights than the
    # render commanded, and three consecutive renders were spent on fixes validated
    # only against that reconstruction. Emit the ground truth once, cheaply.
    from sys import stderr as _plan_stderr

    print(
        f"M5PLAN strokes={len(planned_path.strokes)} "
        f"cov={planned_path.planned_coverage_ratio:.4f} "
        f"floor={reachable_lower_y_m} ceiling={reachable_upper_y_m} "
        f"top_sweep={planned_path.top_sweep_count}",
        file=_plan_stderr,
    )
    for _stroke in planned_path.strokes[:6]:
        print(
            f"M5PLAN   {_stroke.stroke_index} {_stroke.phase.name} "
            f"{_stroke.surface.name} "
            f"({_stroke.start.x_m:.3f},{_stroke.start.y_m:.3f})"
            f"->({_stroke.end.x_m:.3f},{_stroke.end.y_m:.3f})",
            file=_plan_stderr,
        )
    workflow_step_budget = episode_step_budget(
        planned_path,
        stroke_waypoint_spacing_m=0.25,
        contact_motion_waypoint_spacing_m=CONTACT_MOTION_WAYPOINT_SPACING_M,
    )
    manifest = WindowCleaningScenarioManifest(
        seed=seed,
        safety_parameter_revision=stability_parameters.revision,
        window_id=target.geometry.window_id,
        panel_ids=tuple(panel.panel_id for panel in target.geometry.panels),
        width_m=target.geometry.width_m,
        height_m=target.geometry.height_m,
        top_sweep_count=planner.top_sweep_count,
        minimum_coverage_ratio=planner.minimum_coverage_ratio,
        episode_step_budget=workflow_step_budget,
    )
    brush_parameters = BrushParameters(seed=seed)
    environment = GenesisEnvironment(
        seed=seed,
        solver_substeps=5,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        brush_parameters=brush_parameters,
        static_box_assets=static_box_assets,
        camera_spec=camera_spec,
        recording_capture_stride_steps=recording_capture_stride_steps,
        base_approach_m=base_approach_m,
    )
    recording_active = False
    try:
        environment.reset(seed)
        environment.step(
            max(
                1,
                ceil(environment.articulation_settle_time_s / environment.time_step_s),
            )
        )
        runtime = RuntimeController(
            environment=environment,
            clock=environment.clock,
            safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
        )
        runtime.record_run_seed(seed)
        _prepare_for_stabilized_autonomy(runtime)

        def observed_base_pose() -> tuple[
            tuple[float, float, float], tuple[float, float, float, float]
        ]:
            return environment.observe_base_pose()

        workflow = WindowCleaningWorkflow(
            runtime=runtime,
            window_provider=provider,
            safety_gate=M4CleaningSafetyGate(
                evaluator=StabilityEvaluator(stability_parameters),
                input_provider=SinglePaneStabilityInputProvider(stability_parameters),
            ),
            planner=planner,
            reachable_lower_y_m=reachable_lower_y_m,
            contact_compression_provider=environment.observe_brush_compression,
            clearance_gate=PredictiveMountedClearanceGate(
                # Narrow getters: the gate samples these on every authorization,
                # and observe() deep-copies the whole observation on each call.
                pose_provider=environment.observe_cleaning_head_pose,
                mast_geometry_provider=environment.observe_mast_geometry,
                mast_pivot_m=mast_pivot_m,
                obstacles=mounted_obstacles,
                parameters=clearance_parameters,
                base_pose_provider=observed_base_pose,
            ),
        )
        workflow.start(manifest.window_id)
        environment.start_video_recording()
        recording_active = True
        compressions = [environment.observe_brush_compression()]
        for _ in range(workflow_step_budget):
            if workflow.phase is WindowCleaningPhase.COMPLETED:
                break
            current = runtime.safety_inputs
            if current is None:
                raise RuntimeError("GENESIS_WINDOW_SAFETY_INPUTS_MISSING")
            runtime.update_safety_inputs(
                current.model_copy(update={"observed_at_s": environment.clock.now_s})
            )
            workflow.advance()
            compressions.append(environment.observe_brush_compression())
        if workflow.phase is not WindowCleaningPhase.COMPLETED:
            _dump_contact_trace(runtime)
            raise RuntimeError(
                "GENESIS_WINDOW_INCOMPLETE:"
                f"{workflow.phase}:runtime={runtime.workflow_state}:"
                f"physical={runtime.physical_mode}:"
                f"strokes={workflow.confirmed_stroke_count}/{len(planned_path.strokes)}:"
                f"fault={_last_cleaning_fault(runtime)}"
            )
        environment.step(
            round(brush_parameters.recovery_time_s / environment.time_step_s)
        )
        compressions.append(environment.observe_brush_compression())
        observation = environment.observe()
        measured = tuple(value for value in compressions if value is not None)
        if not measured:
            raise RuntimeError("GENESIS_WINDOW_BRUSH_EVIDENCE_MISSING")
        maximum_compression = max(measured)
        recovery_error = abs(measured[-1] - measured[0])
        if not (
            brush_parameters.minimum_compression_m
            <= maximum_compression
            <= brush_parameters.maximum_compression_m
        ):
            raise RuntimeError(
                f"GENESIS_WINDOW_COMPRESSION_OUT_OF_BOUNDS:{maximum_compression}"
            )
        if recovery_error > brush_parameters.maximum_recovery_error_m:
            raise RuntimeError(
                f"GENESIS_WINDOW_RECOVERY_OUT_OF_BOUNDS:{recovery_error}"
            )
        environment.stop_video_recording(video_path, fps=video_fps)
        recording_active = False
        return WindowCleaningScenarioRun(
            manifest=manifest,
            result=workflow.result(),
            events=tuple(runtime.event_log.events),
            motion_evidence=SinglePaneMotionEvidence(
                brush_capability_mode=observation.brush_capability_mode,
                brush_revision=observation.brush_revision or "",
                articulation_controller_revision=(
                    environment.articulation_controller_revision
                ),
                sample_count=len(measured),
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
        if recording_active:
            environment.stop_video_recording(video_path, fps=video_fps)
        environment.close()


def _prepare_for_stabilized_autonomy(runtime: RuntimeController) -> None:
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(
        SafetyInputs(
            observed_at_s=runtime.clock.now_s,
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
