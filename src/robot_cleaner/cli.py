"""Scriptable command-line demonstrations for the P0 runtime foundation."""

from pathlib import Path

import typer

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.results import CommandResult
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.simulation.clock import FakeSimulationClock
from robot_cleaner.simulation.fake import FakeEnvironment
from robot_cleaner.simulation.genesis import GenesisEnvironment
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


def main() -> None:
    """Run the Typer application for module and console-script invocation."""
    app()


if __name__ == "__main__":
    main()
