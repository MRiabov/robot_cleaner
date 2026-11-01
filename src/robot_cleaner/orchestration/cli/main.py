"""Scriptable CLI demonstrations for the P0 runtime foundation."""

from hashlib import sha256
from json import dumps
from pathlib import Path

import typer

from robot_cleaner.evaluation.features.policy_qualification.procedural_scene_evaluator import (
    M8PolicyQualificationSuiteName,
    evaluate_procedural_environments,
)
from robot_cleaner.orchestration.scenarios.single_pane import (
    SinglePaneScenarioRun,
    run_single_pane_scenario,
)
from robot_cleaner.orchestration.scenarios.site_navigation import (
    JobSiteNavigationScenarioRun,
    run_job_site_navigation_scenario,
)
from robot_cleaner.policy.features.window_order.models import (
    CleaningJob,
    JobPane,
    JobWindow,
    PaneJobStatus,
)
from robot_cleaner.policy.features.window_order.sequencing import JobWorkflow
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    DriveActuatorCommandResult,
)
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
    SupportLoad,
    WindProfile,
    WindProfileType,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock
from robot_cleaner.simulation.infrastructure.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    export_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    ResidentialGenerationProfile,
)
from robot_cleaner.simulation.scene.infrastructure.review.data_model_review import (
    render_m8_review_unit,
    write_fixture_review,
)
from robot_cleaner.simulation.scene.infrastructure.review.procedural_review import (
    write_feature_tag_report,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)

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
        help="Fixed simulation seed recorded in the runtime event stream.",
    ),
    events_path: Path | None = typer.Option(
        None,
        "--events-path",
        help="Destination for the structured runtime event stream; defaults to logs/.",
    ),
) -> None:
    """Boot, enable mobility, drive, stop, and persist repeatable events."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "runtime-events.jsonl"
    clock = FakeSimulationClock()
    simulator_backend = FakeSimulatorBackend(clock=clock, seed=seed)
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )

    runtime.persist_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    drive_result = runtime.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    stop_result = runtime.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    if not isinstance(drive_result, DriveActuatorCommandResult) or not isinstance(
        stop_result, DriveActuatorCommandResult
    ):
        msg = (
            "runtime demonstration unexpectedly rejected an authorized actuator command"
        )
        raise RuntimeError(msg)
    runtime.event_log.write_jsonl(output_path)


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
    """Evaluate one repeatable, fully instrumented P0 feasibility snapshot."""
    parameters = load_stability_parameters(parameter_path)
    now_s = 0.0
    result = StabilityEvaluator(parameters).evaluate(
        StabilityInput(
            evaluated_at_s=now_s,
            mast_case=mast_case,
            extension_m=1.0,
            yaw_rad=0.0,
            elevation_rad=0.55,
            tank_fill_fraction=0.5,
            support_observed_at_s=now_s,
            support_loads=tuple(
                SupportLoad(support_id=support.support_id, load_n=100.0)
                for support in parameters.support_points
            ),
            wind=WindProfile(
                wind_profile_type=WindProfileType.MEAN,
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
    """Run the fixed-seed M4-gated workflow against the fake simulator backend and write the measurement."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    output_path = events_path or context.obj / "single-pane-events.jsonl"
    run = run_single_pane_scenario(seed)
    _write_single_pane_artifacts(run, output_path)
    typer.echo(
        f"completed the single-pane demo with {run.result.pane_coverage_ratio:.3f} "
        f"pane coverage; wrote {len(run.events)} events to {output_path}"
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
    """Run a fixed-seed multi-window job and write the job record and event stream."""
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
        workflow.persist_result(
            pane.pane_id,
            PaneJobStatus.COMPLETE,
            simulation_time_s,
            "PANE_COVERAGE_MET",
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


@app.command("job-site-navigation-demo")
def job_site_navigation_demo(
    context: typer.Context,
    seed: int = typer.Option(23, "--seed", min=0, help="Fixed job site scenario seed."),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="Directory for the navigation event streams and the job summary; defaults to logs/.",
    ),
) -> None:
    """Run M7's fixed-seed two-window navigation within the job site edge."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    scene_artifacts_dir = output_dir or context.obj
    run = run_job_site_navigation_scenario(seed)
    _write_job_site_navigation_outputs(run, scene_artifacts_dir)
    typer.echo(
        f"completed site navigation: visited {len(run.visited_windows) - 1} "
        f"window approaches, completed {run.summary.completed_panes} panes, and "
        f"parked at ({run.final_position.x_m:.1f}, {run.final_position.y_m:.1f}); "
        f"wrote artifacts to {scene_artifacts_dir}"
    )


@app.command("residential-scene-demo")
def residential_scene_demo(
    context: typer.Context,
    seed: int = typer.Option(101, "--seed", min=0, help="Fixed generator seed."),
    profile: str = typer.Option(
        "dublin-raised-basement-terrace",
        "--profile",
        help="Fixed compositional residential profile identifier.",
    ),
    profile_spec: Path | None = typer.Option(
        None,
        "--profile-spec",
        exists=True,
        readable=True,
        help="JSON ResidentialGenerationProfile; overrides --profile.",
    ),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="Directory for the M8 scene manifest, validation, feature-tag report, and overview render.",
    ),
) -> None:
    """Generate, validate, and render one seeded M8 residential scene."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    artifacts = output_dir or context.obj
    try:
        selected_profile = (
            ResidentialGenerationProfile.model_validate_json(
                profile_spec.read_text(encoding="utf-8")
            )
            if profile_spec is not None
            else profile
        )
        scene = ResidentialSceneGenerator().generate(seed, selected_profile)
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
    write_feature_tag_report(artifacts / "residential-feature-tags.csv")
    typer.echo(
        f"generated {scene.profile_id} with {len(scene.objects)} semantic objects; "
        f"wrote manifest, validation, coverage, and overview to {artifacts}"
    )


@app.command("evaluate-procedural-environments")
def evaluate_m8_procedural_environments(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8"),
        "--output-dir",
        help="Directory for the fixed-seed M8 policy qualification results.",
    ),
    policy_qualification_suite: M8PolicyQualificationSuiteName | None = typer.Option(
        None,
        "--policy-qualification-suite",
        help="One development policy qualification suite; omit to run all required policy qualification suites.",
    ),
    scene_artifacts_dir: Path = typer.Option(
        Path("artifacts/milestone-8/final-policy-qualification"),
        "--audit-dir",
        help="Directory holding the exact corpus and the reservation audit.",
    ),
) -> None:
    """Run the M8 policy qualification suites and return the explicit job completion decision."""
    report, exit_code = evaluate_procedural_environments(
        output_dir, policy_qualification_suite, scene_artifacts_dir=scene_artifacts_dir
    )
    typer.echo(report.model_dump_json(indent=2))
    raise typer.Exit(code=int(exit_code))


@app.command("render-m8-review-unit")
def render_m8_review(
    fixture_id: str = typer.Argument(
        help="Fixture review unit: box, sloped-gable, imported-mesh-proxy, or complete-scene."
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/review-unit"),
        "--output-dir",
        help="Directory for canonical review views and camera manifest.",
    ),
) -> None:
    """Render repeatable canonical views for one M8 review unit."""
    unit = render_m8_review_unit(fixture_id, output_dir / fixture_id)
    typer.echo(unit.model_dump_json(indent=2))


@app.command("export-m8-p2-usd-fixture")
def export_m8_p2_usd_fixture(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/p2-usd-fixture"),
        "--output-dir",
        help="Directory for the generated P2 OpenUSD fixture file and its sidecar.",
    ),
) -> None:
    """Export repeatable P1 fixture geometry to USDA and a sidecar mapping."""
    typer.echo(export_fixture_openusd_stage(output_dir).model_dump_json(indent=2))


@app.command("prepare-m8-runtime-asset")
def prepare_m8_runtime_asset(
    source_glb: Path = typer.Argument(
        help="Local source glTF or GLB; keep it under data/ when retained."
    ),
    asset_id: str = typer.Option("fixture.runtime-asset", "--asset-id"),
    target_triangles: int = typer.Option(1000, "--target-triangles", min=1),
    license_id: str = typer.Option("CC0-1.0", "--license-id"),
    source_uri: str = typer.Option(..., "--source-uri"),
    source_revision: str = typer.Option(..., "--source-revision"),
    up_axis: str = typer.Option(
        "Z",
        "--up-axis",
        case_sensitive=False,
        help="Declared source GLB up axis: Y or Z.",
    ),
    output_dir: Path = typer.Option(
        Path("data/m8-runtime-assets/prepared"), "--output-dir"
    ),
) -> None:
    """Prepare one local glTF/GLB source and derive its reusable USD layer deterministically."""
    if not source_glb.is_file():
        raise typer.BadParameter(
            "source glTF/GLB does not exist", param_hint="source_glb"
        )
    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id=asset_id,
            source_glb=source_glb,
            source_sha256=sha256(source_glb.read_bytes()).hexdigest(),
            license_id=license_id,
            source_uri=source_uri,
            source_revision=source_revision,
            target_triangles=target_triangles,
            texture_max_px=1024,
            up_axis=up_axis.upper(),
        ),
        output_dir,
    )
    manifest_path = output_dir / f"{asset_id}.prepared.json"
    manifest_path.write_text(
        prepared.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    output = prepared.model_dump(mode="json")
    output["prepared_manifest"] = str(manifest_path)
    typer.echo(dumps(output, indent=2, sort_keys=True))


@app.command("create-m8-runtime-asset-fixture")
def create_m8_runtime_asset_fixture(
    output_path: Path = typer.Option(
        Path("data/m8-runtime-assets/fixture-source.glb"), "--output-path"
    ),
) -> None:
    """Create P4's tiny project-owned textured GLB under the owner-visible data path."""
    source_sha256 = write_tiny_project_owned_runtime_fixture(output_path)
    typer.echo(
        dumps(
            {"source_glb": str(output_path), "source_sha256": source_sha256},
            indent=2,
            sort_keys=True,
        )
    )


@app.command("write-m8-fixture-review")
def write_m8_fixture_review(
    fixture_id: str = typer.Argument(help="Previously rendered fixture review unit."),
    scene_artifacts_dir: Path = typer.Option(
        Path("artifacts/reviews/contact-sheets"),
        "--contact-sheet-dir",
    ),
    visual_review_dir: Path = typer.Option(
        Path("artifacts/reviews/visual-reviews"),
        "--visual-review-dir",
    ),
) -> None:
    """Write a completed inspection of a canonical fixture portfolio as a visual review."""
    unit = render_m8_review_unit(fixture_id, scene_artifacts_dir / fixture_id)
    entry = write_fixture_review(
        unit,
        scene_artifacts_dir / fixture_id,
        visual_review_dir / f"fixture-{fixture_id}.json",
        "codex-m8-site3-v7-original-detail",
    )
    typer.echo(entry.model_dump_json(indent=2))


def _demo_job() -> CleaningJob:
    """Return a static job that makes the M6 output reproducible without a simulator."""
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


def _write_single_pane_artifacts(run: SinglePaneScenarioRun, output_path: Path) -> None:
    """Write the repeatable event stream and the motion measurement."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(event.model_dump_json() + "\n" for event in run.events),
        encoding="utf-8",
    )


def _write_job_site_navigation_outputs(
    run: JobSiteNavigationScenarioRun, output_dir: Path
) -> None:
    """Write M7's separated append-only navigation/job streams and summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "job-site-navigation-events.jsonl").write_text(
        run.navigation_events_jsonl, encoding="utf-8"
    )
    (output_dir / "job-site-navigation-job-events.jsonl").write_text(
        run.job_events_jsonl, encoding="utf-8"
    )
    (output_dir / "job-site-navigation-summary.json").write_text(
        run.summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Run the Typer application for module and console-script invocation."""
    app()


if __name__ == "__main__":
    main()
