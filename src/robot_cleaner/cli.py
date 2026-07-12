"""Scriptable command-line demonstrations for the P0 runtime foundation."""

from pathlib import Path
from sys import executable

import typer

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.job import CleaningJob, JobPane, JobWindow, PaneJobStatus
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.proposals import PaneProposalRequest, ProposalSafetyEvidence
from robot_cleaner.models.evaluation import evaluate_pane_proposal
from robot_cleaner.models.openrouter import (
    OpenRouterPaneProposalProvider,
    OpenRouterSettings,
)
from robot_cleaner.models.protocol import CameraFrame, ImageMediaType
from robot_cleaner.models.worker import SubprocessPaneProposalProvider
from robot_cleaner.policy.procedural_environment import (
    ResidentialSceneGenerator,
    SceneValidator,
)
from robot_cleaner.policy.proposals import DeterministicProposalGate
from robot_cleaner.domain.results import CommandResult
from robot_cleaner.domain.stability import (
    MastMassCase,
    StabilityInput,
    SupportLoad,
    WindProfile,
    WindProfileKind,
)
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.runtime.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.policy.job import JobWorkflow
from robot_cleaner.simulation.clock import FakeSimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.genesis.procedural import render_procedural_scene
from robot_cleaner.simulation.scenarios.single_pane import (
    ModelProposalScenarioRun,
    SinglePaneScenarioRun,
    run_model_selected_single_pane_scenario,
    run_single_pane_genesis_scenario,
    run_single_pane_scenario,
)
from robot_cleaner.simulation.scenarios.site_navigation import (
    SiteNavigationScenarioRun,
    run_site_navigation_scenario,
)
from robot_cleaner.simulation.procedural_review import write_coverage_report
from robot_cleaner.telemetry.logger import configure_logging

app = typer.Typer(no_args_is_help=True)


@app.callback()
def root(
    context: typer.Context,
    logs_dir: Path = typer.Option(
        Path("logs"),
        "--logs-dir",
        help="Directory for persistent JSONL application and runtime-event logs.",
    ),
) -> None:
    """Run the P0 runtime demonstrations."""
    configure_logging(logs_dir / "application.jsonl")
    context.obj = logs_dir


@app.command()
def demo(
    context: typer.Context,
    seed: int = typer.Option(
        0,
        "--seed",
        min=0,
        help="Fixed simulation seed recorded in the event artifact.",
    ),
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Destination for the structured runtime event stream; defaults to logs/.",
    ),
) -> None:
    """Boot, enable mobility, drive, stop, and persist deterministic events."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "runtime-events.jsonl"
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, seed=seed)
    runtime = RuntimeController(
        environment=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )

    runtime.record_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    drive_result = runtime.execute_drive(
        DriveVelocityCommand(
            sequence_id=1,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.3,
            angular_velocity_radps=0.0,
        )
    )
    stop_result = runtime.execute_drive(
        DriveVelocityCommand(
            sequence_id=2,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    if not isinstance(drive_result, CommandResult) or not isinstance(
        stop_result, CommandResult
    ):
        msg = "runtime demonstration unexpectedly rejected an authorized command"
        raise RuntimeError(msg)
    runtime.event_log.write_jsonl(output_path)


@app.command("genesis-demo")
def genesis_demo(
    context: typer.Context,
    seed: int = typer.Option(0, "--seed", min=0, help="Fixed Genesis seed."),
    steps: int = typer.Option(8, "--steps", min=2, help="Total Genesis steps."),
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Genesis event stream destination; defaults to logs/.",
    ),
) -> None:
    """Run the bounded runtime drive/stop lifecycle against headless CPU Genesis."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "genesis-runtime-events.jsonl"
    environment = GenesisEnvironment(seed=seed)
    try:
        environment.reset(seed)
        runtime = RuntimeController(
            environment=environment,
            clock=environment.clock,
            safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
        )
        runtime.record_run_seed(seed)
        runtime.boot_complete()
        runtime.enable_manual()
        runtime.enter_mobility()
        drive_result = runtime.execute_drive(
            DriveVelocityCommand(
                sequence_id=1,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.1,
                angular_velocity_radps=0.05,
            )
        )
        if steps > 2:
            environment.step(steps - 2)
        runtime.update_safety_inputs(
            SafetyInputs(observed_at_s=environment.clock.now_s)
        )
        stop_result = runtime.execute_drive(
            DriveVelocityCommand(
                sequence_id=2,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        if not isinstance(drive_result, CommandResult) or not isinstance(
            stop_result, CommandResult
        ):
            raise RuntimeError("Genesis runtime demonstration rejected a safe command")
        runtime.event_log.write_jsonl(output_path)
        typer.echo(
            f"completed {steps} Genesis CPU steps at simulation time "
            f"{environment.clock.now_s:.3f}s; wrote {len(runtime.event_log.events)} events "
            f"to {output_path}"
        )
    finally:
        environment.close()


@app.command("stability-demo")
def stability_demo(
    parameter_path: Path = typer.Option(
        Path("config/stability/p0-feasibility-v1.json"),
        "--parameters",
        exists=True,
        readable=True,
        help="Versioned stability feasibility parameter set.",
    ),
    mast_case: MastMassCase = typer.Option(MastMassCase.NOMINAL, "--mast-case"),
    wind_force_n: float = typer.Option(0.0, "--wind-force-n", min=0.0),
) -> None:
    """Evaluate one deterministic, fully instrumented P0 feasibility snapshot."""
    parameters = load_stability_parameters(parameter_path)
    now_s = 0.0
    result = StabilityEvaluator(parameters).evaluate(
        StabilityInput(
            evaluated_at_s=now_s,
            mast_case=mast_case,
            extension_m=1.0,
            yaw_rad=0.0,
            elevation_rad=0.9,
            tank_fill_fraction=0.5,
            support_observed_at_s=now_s,
            support_loads=tuple(
                SupportLoad(support_id=support.support_id, load_n=100.0)
                for support in parameters.support_points
            ),
            wind=WindProfile(
                kind=WindProfileKind.MEAN,
                observed_at_s=now_s,
                started_at_s=now_s,
                mean_force_n=wind_force_n,
                direction_rad=1.5708,
            ),
        )
    )
    typer.echo(result.model_dump_json(indent=2))


@app.command("single-pane-demo")
def single_pane_demo(
    context: typer.Context,
    seed: int = typer.Option(
        0, "--seed", min=0, help="Fixed single-pane scenario seed."
    ),
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Single-pane event stream destination; defaults to logs/.",
    ),
) -> None:
    """Run the deterministic M4-gated fake-environment workflow and write evidence."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "single-pane-events.jsonl"
    run = run_single_pane_scenario(seed)
    _write_single_pane_artifacts(run, output_path)
    typer.echo(
        f"completed {run.manifest.scenario_id} with {run.result.coverage_ratio:.3f} "
        f"coverage; wrote {len(run.events)} events to {output_path} and manifest to "
        f"{output_path.with_suffix('.manifest.json')}"
    )


@app.command("genesis-single-pane-demo")
def genesis_single_pane_demo(
    context: typer.Context,
    seed: int = typer.Option(0, "--seed", min=0, help="Fixed Genesis scenario seed."),
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Genesis single-pane event stream destination; defaults to logs/.",
    ),
) -> None:
    """Run the M4-gated single-pane workflow against the mounted Genesis pane asset."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "genesis-single-pane-events.jsonl"
    run = run_single_pane_genesis_scenario(seed)
    _write_single_pane_artifacts(run, output_path)
    typer.echo(
        f"completed {run.manifest.scenario_id} with {run.result.coverage_ratio:.3f} "
        f"coverage; wrote {len(run.events)} events to {output_path} and manifest to "
        f"{output_path.with_suffix('.manifest.json')}"
    )


@app.command("job-demo")
def job_demo(
    context: typer.Context,
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Multi-window job event stream destination; defaults to logs/.",
    ),
    summary_path: Path | None = typer.Option(
        None,
        "--summary-path",
        help="Machine-readable job summary destination; defaults to logs/.",
    ),
) -> None:
    """Run a deterministic multi-window job and write replayable evidence."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_events = events_path or context.obj / "job-events.jsonl"
    output_summary = summary_path or context.obj / "job-summary.json"
    workflow = JobWorkflow(_demo_job())
    simulation_time_s = 0.0
    workflow.start(simulation_time_s)
    pane = workflow.next_pane(simulation_time_s + 1.0)
    while pane is not None:
        simulation_time_s += 2.0
        workflow.record_result(
            pane.pane_id,
            PaneJobStatus.COMPLETE,
            simulation_time_s,
            "COVERAGE_MET",
        )
        pane = workflow.next_pane(simulation_time_s + 1.0)
        simulation_time_s += 1.0
    workflow.event_log.write_jsonl(output_events)
    workflow.write_summary(output_summary)
    summary = workflow.summary()
    typer.echo(
        f"completed {summary.job_id}: {summary.completed_panes} panes complete, "
        f"{summary.skipped_panes} skipped; wrote {len(workflow.event_log.events)} "
        f"events to {output_events} and summary to {output_summary}"
    )


@app.command("site-navigation-demo")
def site_navigation_demo(
    context: typer.Context,
    seed: int = typer.Option(23, "--seed", min=0, help="Fixed site scenario seed."),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="Directory for M7 event, summary, and manifest artifacts; defaults to logs/.",
    ),
) -> None:
    """Run M7's fixed-seed two-window site-bounded navigation scenario."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    artifact_dir = output_dir or context.obj
    run = run_site_navigation_scenario(seed)
    _write_site_navigation_artifacts(run, artifact_dir)
    typer.echo(
        f"completed {run.manifest.scenario_id}: visited {len(run.visited_windows) - 1} "
        f"window approaches, completed {run.summary.completed_panes} panes, and "
        f"parked at ({run.final_position.x_m:.1f}, {run.final_position.y_m:.1f}); "
        f"wrote artifacts to {artifact_dir}"
    )


@app.command("residential-environment-demo")
def residential_environment_demo(
    context: typer.Context,
    seed: int = typer.Option(101, "--seed", min=0, help="Fixed generator seed."),
    profile: str = typer.Option(
        "dublin-raised-basement-terrace",
        "--profile",
        help="Fixed compositional residential profile identifier.",
    ),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="Directory for M8 manifest, validation, coverage, and review artifacts.",
    ),
) -> None:
    """Generate, validate, and render one seeded M8 residential environment."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    artifacts = output_dir or context.obj
    try:
        scene = ResidentialSceneGenerator().generate(seed, profile)
    except StopIteration as error:
        raise typer.BadParameter(f"unknown procedural profile: {profile}") from error
    report = SceneValidator().validate(scene)
    if not report.valid:
        raise RuntimeError(f"generated scene failed validation: {report.reasons}")
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / "residential-scene-manifest.json").write_text(
        scene.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (artifacts / "residential-scene-validation.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    render_procedural_scene(scene, artifacts / "residential-scene-overview.png")
    write_coverage_report(artifacts / "residential-coverage.csv")
    typer.echo(
        f"generated {scene.profile_id} with {len(scene.objects)} semantic objects; "
        f"wrote manifest, validation, coverage, and overview to {artifacts}"
    )


@app.command("pane-proposal-eval")
def pane_proposal_eval(
    context: typer.Context,
    request_path: Path = typer.Option(
        ...,
        "--request",
        exists=True,
        readable=True,
        help="PaneProposalRequest JSON with bounded job and source-observation context.",
    ),
    evidence_path: Path = typer.Option(
        ...,
        "--evidence",
        exists=True,
        readable=True,
        help="Trusted ProposalSafetyEvidence JSON from deterministic checks.",
    ),
    image_path: Path = typer.Option(
        ...,
        "--image",
        exists=True,
        readable=True,
        help="Transient PNG, JPEG, or WebP camera image sent to the configured model.",
    ),
    output_path: Path | None = typer.Option(
        None,
        "--output",
        help="Evaluation-record destination; defaults to logs/.",
    ),
) -> None:
    """Evaluate one OpenRouter pane proposal without issuing any robot command."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    try:
        request = PaneProposalRequest.model_validate_json(
            request_path.read_text(encoding="utf-8")
        )
        evidence = ProposalSafetyEvidence.model_validate_json(
            evidence_path.read_text(encoding="utf-8")
        )
        settings = OpenRouterSettings.from_environment()
    except ValueError as error:
        raise typer.BadParameter(
            "request, evidence, or OpenRouter environment configuration is invalid"
        ) from error
    result = OpenRouterPaneProposalProvider(settings).propose(
        request,
        CameraFrame(
            media_type=_image_media_type(image_path), data=image_path.read_bytes()
        ),
    )
    authorization = DeterministicProposalGate().authorize(
        result, request, evidence, request.simulation_time_s
    )
    record = evaluate_pane_proposal(
        request=request,
        oracle_target=request.planned_target,
        result=result,
        authorization=authorization,
    )
    destination = output_path or context.obj / "pane-proposal-evaluation.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    typer.echo(
        f"recorded {authorization.outcome} for {request.request_id} at {destination}"
    )


@app.command("model-integration-demo")
def model_integration_demo(
    context: typer.Context,
    seed: int = typer.Option(
        31, "--seed", min=0, help="Fixed model-integration scenario seed."
    ),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="M9 event, manifest, and evaluation-record directory; defaults to logs/.",
    ),
) -> None:
    """Run an isolated stub worker through the M9 gate and M5 cleaning workflow."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    artifacts = output_dir or context.obj
    run = run_model_selected_single_pane_scenario(
        seed,
        SubprocessPaneProposalProvider(
            (executable, "-m", "robot_cleaner.models.stub_worker")
        ),
    )
    _write_model_proposal_artifacts(run, artifacts)
    typer.echo(
        f"completed {run.manifest.scenario_id}: {run.manifest.authorization.outcome}; "
        f"autonomous_job_complete={run.manifest.autonomous_job_complete}; "
        f"wrote artifacts to {artifacts}"
    )


def _demo_job() -> CleaningJob:
    """Return a static job that makes the M6 output reproducible without Genesis."""
    return CleaningJob(
        job_id="p0.multi-window-demo",
        windows=(
            JobWindow(window_id="window.north", pane_ids=("pane.north.1",)),
            JobWindow(window_id="window.south", pane_ids=("pane.south.1",)),
            JobWindow(window_id="window.blocked", pane_ids=("pane.blocked.1",)),
        ),
        panes=(
            JobPane(
                pane_id="pane.north.1",
                window_id="window.north",
                reachable=True,
                priority=2,
                travel_cost_m=2.0,
                mast_reposition_cost=1.0,
                estimated_execution_s=18.0,
                estimated_water_l=0.8,
                estimated_battery_wh=6.0,
            ),
            JobPane(
                pane_id="pane.south.1",
                window_id="window.south",
                reachable=True,
                priority=1,
                travel_cost_m=1.0,
                mast_reposition_cost=2.0,
                estimated_execution_s=16.0,
                estimated_water_l=0.7,
                estimated_battery_wh=5.0,
            ),
            JobPane(
                pane_id="pane.blocked.1",
                window_id="window.blocked",
                reachable=False,
                priority=3,
                travel_cost_m=0.0,
                mast_reposition_cost=0.0,
                estimated_execution_s=14.0,
                estimated_water_l=0.7,
                estimated_battery_wh=5.0,
            ),
        ),
    )


def _image_media_type(path: Path) -> ImageMediaType:
    """Map supported camera-file extensions to the OpenRouter image MIME value."""
    media_type_by_suffix: dict[str, ImageMediaType] = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    try:
        return media_type_by_suffix[path.suffix.lower()]
    except KeyError as error:
        raise typer.BadParameter(
            "image must be a PNG, JPEG, or WebP file", param_hint="--image"
        ) from error


def _write_single_pane_artifacts(run: SinglePaneScenarioRun, output_path: Path) -> None:
    """Write the deterministic event stream alongside the scenario manifest."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(event.model_dump_json() + "\n" for event in run.events),
        encoding="utf-8",
    )
    manifest_path = output_path.with_suffix(".manifest.json")
    manifest_path.write_text(
        run.manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )


def _write_model_proposal_artifacts(
    run: ModelProposalScenarioRun, output_dir: Path
) -> None:
    """Write M9 evidence without including the transient image or API credentials."""
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "model-proposal-events.jsonl").write_text(
        "".join(event.model_dump_json() + "\n" for event in run.events),
        encoding="utf-8",
    )
    (output_dir / "model-proposal-manifest.json").write_text(
        run.manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "model-proposal-evaluation.json").write_text(
        run.resolution.evaluation.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )


def _write_site_navigation_artifacts(
    run: SiteNavigationScenarioRun, output_dir: Path
) -> None:
    """Write M7's separated append-only navigation/job streams and summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "site-navigation-events.jsonl").write_text(
        run.navigation_events_jsonl, encoding="utf-8"
    )
    (output_dir / "site-navigation-job-events.jsonl").write_text(
        run.job_events_jsonl, encoding="utf-8"
    )
    (output_dir / "site-navigation-summary.json").write_text(
        run.summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "site-navigation-manifest.json").write_text(
        run.manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Run the Typer application for module and console-script invocation."""
    app()


if __name__ == "__main__":
    main()
