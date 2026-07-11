"""Scriptable command-line demonstrations for the P0 runtime foundation."""

from pathlib import Path

import typer

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.observations import SafetyInputs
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
from robot_cleaner.simulation.clock import FakeSimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.scenarios.single_pane import (
    SinglePaneScenarioRun,
    run_single_pane_genesis_scenario,
    run_single_pane_scenario,
)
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


def main() -> None:
    """Run the Typer application for module and console-script invocation."""
    app()


if __name__ == "__main__":
    main()
