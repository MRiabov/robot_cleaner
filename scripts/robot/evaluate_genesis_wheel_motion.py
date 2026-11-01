"""Run and render the complete fixed-seed M3 R2 wheel-motion review."""

from pathlib import Path

import typer

from robot_cleaner.simulation.genesis.robot.locomotion.review import (
    render_wheel_motion_review,
)


def main(
    output_dir: Path = typer.Option(
        Path("/tmp/m3-r2-wheel-motion"),
        "--output-dir",
        help="Directory for the manifest and sixteen ordered PNG frames.",
    ),
) -> None:
    """Write scalar and visual measurements from the full articulated robot."""
    typer.echo(render_wheel_motion_review(output_dir))


if __name__ == "__main__":
    typer.run(main)
