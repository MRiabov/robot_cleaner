"""Fixed-seed single-pane scenario for M5's simulator-neutral policy workflow."""

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.cleaning import MastTargetPose, PaneGeometry, PaneTarget
from robot_cleaner.domain.events import RuntimeEvent
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.state import PhysicalMode, WorkflowState
from robot_cleaner.policy.cleaning import VerticalPassPlanner
from robot_cleaner.policy.cleaning_safety import FakeCleaningSafetyGate
from robot_cleaner.policy.oracle import DeterministicOraclePaneProvider
from robot_cleaner.policy.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningResult,
    PaneCleaningWorkflow,
)
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.simulation.clock import FakeSimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment


class SinglePaneScenarioManifest(BaseModel):
    """Replay metadata retained with the M5 evaluation artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = "single-pane-flat-v1"
    seed: int = Field(ge=0)
    pane_geometry_revision: str = "single-pane-geometry-v1"
    planner_revision: str = "vertical-pass-v1"
    safety_parameter_revision: str = "m4-pending-fake-v1"
    pane_id: str
    width_m: float = Field(gt=0.0)
    height_m: float = Field(gt=0.0)


@dataclass(frozen=True)
class SinglePaneScenarioRun:
    """The replayable fake-environment result and deterministic event stream."""

    manifest: SinglePaneScenarioManifest
    result: PaneCleaningResult
    events: tuple[RuntimeEvent, ...]


def single_pane_manifest(seed: int) -> SinglePaneScenarioManifest:
    """Describe the fixed rectangular target and fake M4 dependency used for replay."""
    target = _target()
    return SinglePaneScenarioManifest(
        seed=seed,
        pane_id=target.geometry.pane_id,
        width_m=target.geometry.width_m,
        height_m=target.geometry.height_m,
    )


def run_single_pane_scenario(seed: int) -> SinglePaneScenarioRun:
    """Complete one pane using only simulation time and deterministic fake boundaries."""
    manifest = single_pane_manifest(seed)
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
        safety_gate=FakeCleaningSafetyGate(),
        planner=VerticalPassPlanner(brush_width_m=0.3, overlap_ratio=0.2),
    )
    workflow.start(manifest.pane_id)
    for _ in range(20):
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


def _prepare_for_stabilized_autonomy(
    runtime: RuntimeController, clock: FakeSimulationClock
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
            yaw_rad=0.0, elevation_rad=0.8, extension_m=1.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
