"""Fixed-seed single-pane scenario for M5's simulator-neutral policy workflow."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.cleaning import MastTargetPose, PaneGeometry, PaneTarget
from robot_cleaner.domain.events import EventName, RuntimeEvent
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.proposals import (
    PaneCandidate,
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalAuthorization,
    ProposalSafetyEvidence,
)
from robot_cleaner.domain.state import PhysicalMode, WorkflowState
from robot_cleaner.domain.stability import (
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileKind,
)
from robot_cleaner.policy.cleaning import VerticalPassPlanner
from robot_cleaner.policy.cleaning_safety import M4CleaningSafetyGate
from robot_cleaner.policy.oracle import DeterministicOraclePaneProvider
from robot_cleaner.policy.model_integration import (
    ModelBackedPaneTargetResolver,
    PaneTargetResolution,
)
from robot_cleaner.policy.pane_cleaning import (
    PaneCleaningPhase,
    PaneCleaningResult,
    PaneCleaningWorkflow,
)
from robot_cleaner.policy.proposals import DeterministicProposalGate
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.runtime.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalProvider
from robot_cleaner.simulation.clock import FakeSimulationClock, SimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment
from robot_cleaner.simulation.genesis import (
    GenesisEnvironment,
    GenesisStaticUrdfAsset,
    single_pane_description_path,
)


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


class ModelProposalScenarioManifest(BaseModel):
    """Fixed-seed evidence linking one M9 provider decision to the M5 workflow."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = "model-selected-single-pane-v1"
    seed: int = Field(ge=0)
    provider_id: str
    model_revision: str
    authorization: ProposalAuthorization
    autonomous_job_complete: bool


@dataclass(frozen=True)
class ModelProposalScenarioRun:
    """M9 provider decision plus the full M5 outcome when it is authorized."""

    manifest: ModelProposalScenarioManifest
    resolution: PaneTargetResolution
    result: PaneCleaningResult | None
    events: tuple[RuntimeEvent, ...]


def single_pane_manifest(
    seed: int,
    safety_parameter_revision: str,
    planner: VerticalPassPlanner,
    scenario_id: str = "single-pane-flat-v1",
) -> SinglePaneScenarioManifest:
    """Describe the fixed rectangular target and M4 parameter revision for replay."""
    target = _target()
    return SinglePaneScenarioManifest(
        scenario_id=scenario_id,
        seed=seed,
        safety_parameter_revision=safety_parameter_revision,
        pane_id=target.geometry.pane_id,
        width_m=target.geometry.width_m,
        height_m=target.geometry.height_m,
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


def run_model_selected_single_pane_scenario(
    seed: int, provider: PaneProposalProvider
) -> ModelProposalScenarioRun:
    """Run model selection through M9 before executing the existing M5 workflow."""
    parameters = load_stability_parameters(stability_parameter_path())
    planner = _planner()
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed, command_duration_s=0.01)
    runtime = RuntimeController(
        environment=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.record_run_seed(seed)
    _prepare_for_stabilized_autonomy(runtime, clock)
    target = _target()
    geometry_provider = DeterministicOraclePaneProvider(target)
    safety_gate = M4CleaningSafetyGate(
        evaluator=StabilityEvaluator(parameters),
        input_provider=SinglePaneStabilityInputProvider(parameters),
    )
    candidate = PaneCandidate(
        pane_id=target.geometry.pane_id, window_id="window.front.upstairs.left"
    )
    request = PaneProposalRequest(
        request_id=f"model-selection-{seed}",
        job_id="p0.model-selected-single-pane",
        simulation_time_s=clock.now_s,
        source_observation_id=f"camera.cleaning-head.seed-{seed}",
        source_observed_at_s=clock.now_s,
        planned_target=candidate,
        candidates=(candidate,),
    )
    stability = safety_gate.evaluate(
        pane_id=target.geometry.pane_id,
        target_pose=target.cleaning_start_pose,
        simulation_time_s=clock.now_s,
    )
    resolution = ModelBackedPaneTargetResolver(
        proposal_provider=provider,
        proposal_gate=DeterministicProposalGate(),
        geometry_provider=geometry_provider,
    ).resolve(
        request=request,
        image=CameraFrame(media_type="image/png", data=b"seeded-scenario-image"),
        evidence=ProposalSafetyEvidence(
            visibility_observed_at_s=clock.now_s,
            target_visible=True,
            collision_observed_at_s=clock.now_s,
            collision_free=True,
            boundary_observed_at_s=clock.now_s,
            within_boundary=True,
            stability_observed_at_s=clock.now_s,
            stability_safe=stability.safe_to_clean,
        ),
        simulation_time_s=clock.now_s,
    )
    _emit_model_proposal_events(runtime, resolution)
    result: PaneCleaningResult | None = None
    if resolution.target is not None:
        workflow = PaneCleaningWorkflow(
            runtime=runtime,
            pane_provider=geometry_provider,
            safety_gate=safety_gate,
            planner=planner,
        )
        workflow.start(resolution.target.geometry.pane_id)
        for _ in range(20):
            if workflow.phase is PaneCleaningPhase.COMPLETED:
                break
            workflow.advance()
        if workflow.phase is not PaneCleaningPhase.COMPLETED:
            raise RuntimeError("model-selected single-pane scenario did not complete")
        result = workflow.result()
    provider_id, model_revision = _model_metadata(resolution)
    manifest = ModelProposalScenarioManifest(
        seed=seed,
        provider_id=provider_id,
        model_revision=model_revision,
        authorization=resolution.authorization,
        autonomous_job_complete=result is not None,
    )
    return ModelProposalScenarioRun(
        manifest=manifest,
        resolution=resolution,
        result=result,
        events=tuple(runtime.event_log.events),
    )


def _emit_model_proposal_events(
    runtime: RuntimeController, resolution: PaneTargetResolution
) -> None:
    """Record proposal metadata and safe decision without retaining image bytes."""
    proposal = resolution.evaluation.proposal
    if proposal is not None:
        _emit_received_proposal(runtime, proposal)
    else:
        failure = resolution.evaluation.provider_failure
        if failure is None:
            raise RuntimeError("model resolution did not retain a provider result")
        runtime.event_log.emit(
            EventName.MODEL_PROVIDER_FAILURE,
            runtime.clock.now_s,
            {
                "request_id": failure.request_id,
                "provider_id": failure.provider_id,
                "reason": failure.reason.value,
                "retryable": failure.retryable,
            },
        )
    runtime.event_log.emit(
        EventName.MODEL_PROPOSAL_DECISION,
        runtime.clock.now_s,
        {
            "outcome": resolution.authorization.outcome.value,
            "reasons": ",".join(
                reason.value for reason in resolution.authorization.reasons
            ),
        },
    )


def _emit_received_proposal(
    runtime: RuntimeController, proposal: PaneProposalEnvelope
) -> None:
    """Emit bounded provider metadata that can be compared without the raw image."""
    candidate = proposal.content.candidate
    runtime.event_log.emit(
        EventName.MODEL_PROPOSAL_RECEIVED,
        runtime.clock.now_s,
        {
            "request_id": proposal.request_id,
            "provider_id": proposal.provider_id,
            "model_revision": proposal.model_revision,
            "confidence": proposal.content.confidence,
            "uncertainty": proposal.content.uncertainty,
            "pane_id": candidate.pane_id if candidate is not None else "",
        },
    )


def _model_metadata(resolution: PaneTargetResolution) -> tuple[str, str]:
    """Return provider identity for both a normal response and typed failure."""
    proposal = resolution.evaluation.proposal
    if proposal is not None:
        return proposal.provider_id, proposal.model_revision
    failure = resolution.evaluation.provider_failure
    if failure is None:
        raise RuntimeError("model resolution did not retain a provider result")
    return failure.provider_id, "unavailable"


def run_single_pane_genesis_scenario(seed: int) -> SinglePaneScenarioRun:
    """Run the M4-gated workflow against Genesis with its static pane asset mounted."""
    parameters = load_stability_parameters(stability_parameter_path())
    planner = _planner()
    manifest = single_pane_manifest(
        seed,
        parameters.revision,
        planner,
        scenario_id="single-pane-genesis-v1",
    )
    environment = GenesisEnvironment(
        seed=seed,
        static_urdf_assets=(
            GenesisStaticUrdfAsset(
                path=single_pane_description_path(),
                position_m=(1.8, 0.0, 1.2),
            ),
        ),
    )
    try:
        environment.reset(seed)
        runtime = RuntimeController(
            environment=environment,
            clock=environment.clock,
            safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
        )
        runtime.record_run_seed(seed)
        _prepare_for_stabilized_autonomy(runtime, environment.clock)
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
        for _ in range(20):
            if workflow.phase is PaneCleaningPhase.COMPLETED:
                break
            workflow.advance()
        if workflow.phase is not PaneCleaningPhase.COMPLETED:
            raise RuntimeError("Genesis single-pane scenario did not complete")
        return SinglePaneScenarioRun(
            manifest=manifest,
            result=workflow.result(),
            events=tuple(runtime.event_log.events),
        )
    finally:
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


def _planner() -> VerticalPassPlanner:
    """Keep the recorded scenario planner configuration in one inspectable place."""
    return VerticalPassPlanner(
        brush_width_m=0.3,
        overlap_ratio=0.2,
        include_edge_or_rinse_pass=True,
    )
