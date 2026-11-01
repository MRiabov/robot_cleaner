"""Run and render the complete fixed-seed M3 R3 articulation review."""

from pathlib import Path

import typer

from robot_cleaner.simulation.genesis.robot.manipulation.review import (
    render_articulation_motion_review,
)


def main(
    output_dir: Path = typer.Option(
        Path("/tmp/m3-r3-articulation-motion"),
        "--output-dir",
        help="Directory for the R3 manifest and ordered wide/detail PNG frames.",
    ),
) -> None:
    """Write scalar and visual measurements from one full-physics robot scene."""
    typer.echo(render_articulation_motion_review(output_dir))


if __name__ == "__main__":
    typer.run(main)
