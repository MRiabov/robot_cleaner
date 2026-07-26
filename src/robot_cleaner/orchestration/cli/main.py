"""Scriptable command-line demonstrations for the P0 runtime foundation."""

from hashlib import sha256
from json import dumps
from pathlib import Path

import typer

from robot_cleaner.contracts.control.commands import DriveVelocityCommand
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.results import CommandResult
from robot_cleaner.contracts.control.stability import (
    MastMassCase,
    StabilityInput,
    SupportLoad,
    WindProfile,
    WindProfileKind,
)
from robot_cleaner.contracts.jobs.job import (
    CleaningJob,
    JobPane,
    JobWindow,
    PaneJobStatus,
)
from robot_cleaner.orchestration.jobs.sequencing import JobWorkflow
from robot_cleaner.orchestration.qualification.procedural_environment import (
    M8SuiteName,
    evaluate_procedural_environments,
)
from robot_cleaner.orchestration.qualification.residential_cleaning import (
    render_m5_residential_cleaning_review,
)
from robot_cleaner.orchestration.scenarios.single_pane import (
    SinglePaneScenarioRun,
    run_single_pane_genesis_scenario,
    run_single_pane_scenario,
)
from robot_cleaner.orchestration.scenarios.site_navigation import (
    SiteNavigationScenarioRun,
    run_site_navigation_genesis_scenario,
    run_site_navigation_scenario,
)
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.runtime.safety.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.scene.model.residential.environment import (
    ResidentialGenerationProfile,
)
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock
from robot_cleaner.simulation.adapters.fake import FakeEnvironment
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.validation import (
    SceneValidator,
)
from robot_cleaner.simulation.environment.residential.textures import (
    load_prepared_texture_catalog,
)
from robot_cleaner.simulation.evaluation.model_review import (
    render_m8_model_review,
    write_fixture_review_record,
)
from robot_cleaner.simulation.evaluation.procedural_review import write_coverage_report
from robot_cleaner.simulation.genesis.environment.assets.review import (
    render_prepared_runtime_asset_review,
    render_runtime_asset_evidence,
)
from robot_cleaner.simulation.genesis.environment.procedural import (
    render_procedural_scene,
)
from robot_cleaner.simulation.genesis.environment.review.backyard_access import (
    render_o6_backyard_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    render_o2_house_structural,
    render_o2_rigid_collision_review,
    write_o2_structural_form_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.complex_glazing import (
    render_o4_complex_glazing,
    render_o4_operable_motion,
)
from robot_cleaner.simulation.genesis.environment.review.defects import (
    render_runtime_review_defect_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.front_garden_access import (
    render_o5_front_garden_access_review,
)
from robot_cleaner.simulation.genesis.environment.review.opening_assemblies import (
    render_o3_doors_windows,
)
from robot_cleaner.simulation.genesis.environment.review.ordinary_assets import (
    render_o8_imported_development_assets,
    render_o8_local_asset_fixtures,
)
from robot_cleaner.simulation.genesis.environment.review.runtime import (
    render_runtime_fixture_review,
)
from robot_cleaner.simulation.genesis.environment.review.spawn_qualification import (
    render_o5_rigid_spawn_qualification,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    render_o1_rigid_collision_review,
    render_o1_street_base,
    render_o1_terrain_case_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.vegetation import (
    render_o7_vegetation_review,
)
from robot_cleaner.simulation.genesis.geometry.fixture import render_p1_fixture
from robot_cleaner.simulation.genesis.geometry.parity import (
    verify_p2_fixture_parity,
)
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.openusd.stage import (
    export_fixture_stage,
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
    environment = GenesisEnvironment(
        seed=seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
    )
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
        Path("config/stability/p0-feasibility-v2.json"),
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


@app.command("render-m5-residential-cleaning")
def render_m5_residential_cleaning(
    seed: int = typer.Option(701, "--seed", min=0),
    profile: str = typer.Option("dublin-zero-setback-bay", "--profile"),
    pane_id: str = typer.Option("house.window.front.left.pane", "--pane-id"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-5/residential-cleaning-review"), "--output-dir"
    ),
    capture_stride_steps: int = typer.Option(
        50,
        "--capture-stride-steps",
        min=1,
        help=(
            "Simulation steps between captured video frames. Raising this "
            "trades review-video smoothness for wall time and never changes "
            "the physics; use it when iterating on policy behaviour."
        ),
    ),
    capture_width: int = typer.Option(
        1200, "--capture-width", min=160, help="Review video width in pixels."
    ),
    base_lift_m: float = typer.Option(
        0.0,
        "--base-lift-m",
        min=0.0,
        help=(
            "Height added under the chassis for an elevated-base configuration. "
            "Zero is the ground-standing machine. Probing the clearance gate puts "
            "the upper-storey threshold at 2.0 m."
        ),
    ),
    base_approach_m: float = typer.Option(
        0.0,
        "--base-approach-m",
        help=(
            "Signed change to the base standoff; negative stands closer to the "
            "facade. Required alongside --base-lift-m for the upper storey: at a "
            "2.0 m lift the nominal standoff still leaves the leftmost column "
            "unreachable, while -0.4 reaches 82% and -0.6 reaches 88%."
        ),
    ),
    capture_height: int = typer.Option(
        720, "--capture-height", min=90, help="Review video height in pixels."
    ),
) -> None:
    """Record M5 full-physics motion against one exact M8 window assembly."""
    manifest_path = render_m5_residential_cleaning_review(
        seed,
        profile,
        output_dir,
        pane_id=pane_id,
        resolution=(capture_width, capture_height),
        capture_stride_steps=capture_stride_steps,
        base_lift_m=base_lift_m,
        base_approach_m=base_approach_m,
    )
    typer.echo(f"wrote M5 residential cleaning review to {manifest_path}")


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
    environment: str = typer.Option(
        "fake", "--environment", help="Execution environment: fake or genesis."
    ),
) -> None:
    """Run M7's fixed-seed two-window site-bounded navigation scenario."""
    if not isinstance(context.obj, Path):
        msg = "persistent log directory was not configured"
        raise RuntimeError(msg)
    artifact_dir = output_dir or context.obj
    if environment == "genesis":
        run = run_site_navigation_genesis_scenario(seed)
    elif environment == "fake":
        run = run_site_navigation_scenario(seed)
    else:
        raise typer.BadParameter("environment must be 'fake' or 'genesis'")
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
        help="Directory for M8 manifest, validation, coverage, and review artifacts.",
    ),
) -> None:
    """Generate, validate, and render one seeded M8 residential environment."""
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
    render_procedural_scene(scene, artifacts / "residential-scene-overview.png")
    write_coverage_report(artifacts / "residential-coverage.csv")
    typer.echo(
        f"generated {scene.profile_id} with {len(scene.objects)} semantic objects; "
        f"wrote manifest, validation, coverage, and overview to {artifacts}"
    )


@app.command("evaluate-procedural-environments")
def evaluate_m8_procedural_environments(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8"),
        "--output-dir",
        help="Directory for deterministic M8 qualification artifacts.",
    ),
    suite: M8SuiteName | None = typer.Option(
        None,
        "--suite",
        help="One development suite; omit to run all required suites.",
    ),
    evidence_dir: Path = typer.Option(
        Path("artifacts/milestone-8/final-qualification"),
        "--evidence-dir",
        help="Directory containing the exact corpus and reservation evidence.",
    ),
) -> None:
    """Run M8 qualification suites and return explicit completion truth."""
    report, exit_code = evaluate_procedural_environments(
        output_dir, suite, evidence_dir=evidence_dir
    )
    typer.echo(report.model_dump_json(indent=2))
    raise typer.Exit(code=int(exit_code))


@app.command("render-m8-model-review")
def render_m8_review(
    model_id: str = typer.Argument(
        help="Fixture review unit: box, sloped-gable, imported-mesh-proxy, or complete-scene."
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/model-review"),
        "--output-dir",
        help="Directory for canonical review views and camera manifest.",
    ),
) -> None:
    """Render deterministic canonical views for one M8 review unit."""
    unit = render_m8_model_review(model_id, output_dir / model_id)
    typer.echo(unit.model_dump_json(indent=2))


@app.command("render-m8-p1-fixture")
def render_m8_p1_fixture(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/p1-fixture"),
        "--output-dir",
        help="Directory for the real Genesis P1 geometry fixture.",
    ),
) -> None:
    """Render the P1 shared-geometry fixture through Genesis."""
    typer.echo(render_p1_fixture(output_dir))


@app.command("export-m8-p2-usd-fixture")
def export_m8_p2_usd_fixture(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/p2-usd-fixture"),
        "--output-dir",
        help="Directory for generated P2 OpenUSD fixture evidence.",
    ),
) -> None:
    """Export deterministic P1 fixture geometry to USDA and a sidecar mapping."""
    typer.echo(export_fixture_stage(output_dir).model_dump_json(indent=2))


@app.command("check-m8-p2-usd-parity")
def check_m8_p2_usd_parity(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/p2-usd-parity"),
        "--output-dir",
        help="Directory for deterministic P2 USD parity evidence.",
    ),
) -> None:
    """Verify deterministic USD and observed Genesis P2 fixture parity."""
    typer.echo(verify_p2_fixture_parity(output_dir).model_dump_json(indent=2))


@app.command("render-m8-runtime-review")
def render_m8_runtime_review(
    scene_id: str = typer.Argument(
        "p1-fixture", help="Runtime review scene ID; P3 currently supports p1-fixture."
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/runtime-review"),
        "--output-dir",
        help="Directory for actual Genesis runtime-mesh review images.",
    ),
) -> None:
    """Render the P2 USD fixture through Genesis with diagnostic runtime passes."""
    typer.echo(render_runtime_fixture_review(output_dir, scene_id=scene_id))


@app.command("render-m8-runtime-review-defects")
def render_m8_runtime_review_defects(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/runtime-review-defects"),
        "--output-dir",
        help="Directory for actual Genesis P3 adversarial review renders.",
    ),
) -> None:
    """Render real Genesis defect cases that must receive failed review verdicts."""
    typer.echo(render_runtime_review_defect_portfolio(output_dir))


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


@app.command("render-m8-runtime-asset")
def render_m8_runtime_asset(
    prepared_manifest: Path = typer.Argument(
        help="PreparedRuntimeAsset JSON written by prepare-m8-runtime-asset."
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/p4-runtime-asset"), "--output-dir"
    ),
    include_rigid_collision_evidence: bool = typer.Option(
        False,
        "--include-rigid-collision-evidence",
        help="Also run the separate slow rigid collision-evidence tier; visual review stays Kinematic.",
    ),
) -> None:
    """Render Kinematic visual review; rigid collision evidence is an explicit separate tier."""
    if not prepared_manifest.is_file():
        raise typer.BadParameter(
            "prepared runtime asset manifest does not exist",
            param_hint="prepared_manifest",
        )
    prepared = PreparedRuntimeAsset.model_validate_json(
        prepared_manifest.read_text(encoding="utf-8")
    )
    review = render_prepared_runtime_asset_review(prepared, output_dir / "review")
    direct: Path | None = None
    referenced: Path | None = None
    if include_rigid_collision_evidence:
        direct, referenced = render_runtime_asset_evidence(prepared, output_dir)
    typer.echo(
        dumps(
            {
                "direct_glb": str(direct) if direct is not None else None,
                "referenced_usd": str(referenced) if referenced is not None else None,
                "review": str(review),
            },
            indent=2,
            sort_keys=True,
        )
    )


@app.command("render-m8-o1-street-base")
def render_m8_o1_street_base(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    frontage_grade_deg: float | None = typer.Option(
        None,
        "--frontage-grade-deg",
        min=-30.0,
        max=30.0,
        help="Explicit signed road-to-house local grade for a fixed O1 review.",
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o1-street-base"), "--output-dir"
    ),
) -> None:
    """Render native terrain with the USD-compiled O1 road and lot base."""
    typer.echo(
        render_o1_street_base(
            seed,
            profile,
            output_dir,
            frontage_grade_deg=frontage_grade_deg,
        )
    )


@app.command("render-m8-o1-terrain-cases")
def render_m8_o1_terrain_cases(
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o1-terrain-cases"), "--output-dir"
    ),
) -> None:
    """Render every fixed O1 terrain condition through the Genesis review path."""
    typer.echo(render_o1_terrain_case_portfolio(profile, output_dir))


@app.command("render-m8-o1-rigid-collision")
def render_m8_o1_rigid_collision(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    frontage_grade_deg: float | None = typer.Option(
        None,
        "--frontage-grade-deg",
        min=-30.0,
        max=30.0,
        help="Explicit signed grade for one isolated rigid collision review.",
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o1-rigid-collision"), "--output-dir"
    ),
) -> None:
    """Render one O1 case through actual Genesis rigid collision entities."""
    typer.echo(
        render_o1_rigid_collision_review(
            seed,
            profile,
            output_dir,
            frontage_grade_deg=frontage_grade_deg,
        )
    )


@app.command("render-m8-o2-house-structural")
def render_m8_o2_house_structural(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o2-house-structural"), "--output-dir"
    ),
    texture_catalog: Path | None = typer.Option(
        None,
        "--texture-catalog",
        exists=True,
        readable=True,
        help="Prepared Poly Haven catalog for the existing shaded review pass.",
    ),
) -> None:
    """Render O2's compiled structural house through the Genesis review path."""
    prepared = (
        load_prepared_texture_catalog(texture_catalog)
        if texture_catalog is not None
        else None
    )
    typer.echo(
        render_o2_house_structural(seed, profile, output_dir, texture_catalog=prepared)
    )


@app.command("render-m8-o2-rigid-collision")
def render_m8_o2_rigid_collision(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o2-rigid-collision"), "--output-dir"
    ),
) -> None:
    """Render O2 structure through actual Genesis rigid collision entities."""
    typer.echo(render_o2_rigid_collision_review(seed, profile, output_dir))


@app.command("index-m8-o2-structural-forms")
def index_m8_o2_structural_forms(
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o2-structural-forms"), "--output-dir"
    ),
) -> None:
    """Index digest-validated O2 form reviews rendered in isolated processes."""
    typer.echo(write_o2_structural_form_portfolio(output_dir))


@app.command("render-m8-o3-doors-windows")
def render_m8_o3_doors_windows(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o3-doors-windows"), "--output-dir"
    ),
) -> None:
    """Render O3's compiled door and rectangular-window assemblies in Genesis."""
    typer.echo(render_o3_doors_windows(seed, profile, output_dir))


@app.command("render-m8-o4-complex-glazing")
def render_m8_o4_complex_glazing(
    seed: int = typer.Option(101, "--seed", min=0),
    profile: str = typer.Option("tralee-multi-glazed-bungalow", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o4-complex-glazing"), "--output-dir"
    ),
) -> None:
    """Render O4's compiled complex glazing through Genesis."""
    typer.echo(render_o4_complex_glazing(seed, profile, output_dir))


@app.command("render-m8-o4-operable-motion")
def render_m8_o4_operable_motion(
    seed: int = typer.Option(801, "--seed", min=0),
    profile: str = typer.Option("dublin-operable-windows", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o4-operable-motion"), "--output-dir"
    ),
) -> None:
    """Record O4 side-hung, top-hung, and vertical-sash motion in Genesis."""
    typer.echo(render_o4_operable_motion(seed, profile, output_dir))


@app.command("render-m8-o5-front-garden-access")
def render_m8_o5_front_garden_access(
    seed: int = typer.Option(0, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o5-front-garden-access"), "--output-dir"
    ),
) -> None:
    """Render O5 front-garden and access assemblies through actual Genesis."""
    typer.echo(render_o5_front_garden_access_review(seed, profile, output_dir))


@app.command("qualify-m8-o5-rigid-spawn")
def qualify_m8_o5_rigid_spawn(
    seed: int = typer.Option(0, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o5-rigid-spawn"), "--output-dir"
    ),
) -> None:
    """Qualify O5's full articulated-robot reset on exact collision terrain."""
    typer.echo(render_o5_rigid_spawn_qualification(seed, profile, output_dir))


@app.command("render-m8-o6-backyard-access")
def render_m8_o6_backyard_access(
    seed: int = typer.Option(2, "--seed", min=0),
    profile: str = typer.Option("dublin-raised-basement-terrace", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o6-backyard-access"), "--output-dir"
    ),
) -> None:
    """Render O6 side/rear access and backyard assemblies in actual Genesis."""
    typer.echo(render_o6_backyard_access_review(seed, profile, output_dir))


@app.command("render-m8-o7-vegetation")
def render_m8_o7_vegetation(
    seed: int = typer.Option(3, "--seed", min=0),
    profile: str = typer.Option("tralee-reference-12", "--profile"),
    asset_root: Path = typer.Option(
        Path("artifacts/milestone-8/o7-imported-vegetation-catalog"),
        "--asset-root",
        help="Prepared pinned Poly Haven bush/vine catalog.",
    ),
    include_tree_model: bool = typer.Option(
        True,
        "--include-tree-model/--skip-tree-model",
        help="Also regenerate the unchanged isolated tree portfolio.",
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o7-vegetation"), "--output-dir"
    ),
) -> None:
    """Render O7 vegetation assemblies and task-role diagnostics in Genesis."""
    typer.echo(
        render_o7_vegetation_review(
            seed,
            profile,
            output_dir,
            asset_root=asset_root,
            include_tree_model=include_tree_model,
        )
    )


@app.command("render-m8-o8-local-fixtures")
def render_m8_o8_local_fixtures(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("rear-family-clutter", "--profile"),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o8-local-fixtures"), "--output-dir"
    ),
) -> None:
    """Render lightweight O8 fixtures as non-acceptance pipeline diagnostics."""
    typer.echo(render_o8_local_asset_fixtures(seed, profile, output_dir))


@app.command("render-m8-o8-imported-development")
def render_m8_o8_imported_development(
    seed: int = typer.Option(202, "--seed", min=0),
    profile: str = typer.Option("rear-family-clutter", "--profile"),
    asset_root: Path = typer.Option(
        Path("artifacts/milestone-8/o8-imported-catalog"), "--asset-root"
    ),
    output_dir: Path = typer.Option(
        Path("artifacts/milestone-8/o8-imported-development"), "--output-dir"
    ),
) -> None:
    """Render a prepared mixed-provider O8 catalog in actual Genesis."""
    typer.echo(
        render_o8_imported_development_assets(
            seed, profile, output_dir, asset_root=asset_root
        )
    )


@app.command("record-m8-fixture-review")
def record_m8_fixture_review(
    model_id: str = typer.Argument(help="Previously rendered fixture review unit."),
    artifact_dir: Path = typer.Option(
        Path("docs/evaluations/milestone-8/current/contact-sheets"),
        "--artifact-dir",
    ),
    record_dir: Path = typer.Option(
        Path("docs/evaluations/milestone-8/current/visual-reviews"),
        "--record-dir",
    ),
) -> None:
    """Record a completed inspection of a canonical fixture portfolio."""
    unit = render_m8_model_review(model_id, artifact_dir / model_id)
    record = write_fixture_review_record(
        unit,
        artifact_dir / model_id,
        record_dir / f"fixture-{model_id}.json",
        "codex-m8-site3-v7-original-detail",
    )
    typer.echo(record.model_dump_json(indent=2))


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
    if run.motion_evidence is not None:
        evidence_path = output_path.with_suffix(".motion.json")
        evidence_path.write_text(
            run.motion_evidence.model_dump_json(indent=2) + "\n", encoding="utf-8"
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
    if run.motion_evidence is not None:
        (output_dir / "site-navigation-motion.json").write_text(
            run.motion_evidence.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )


def main() -> None:
    """Run the Typer application for module and console-script invocation."""
    app()


if __name__ == "__main__":
    main()
