"""Generate the direct-Genesis R3E numeric and visual review package."""

from pathlib import Path

import typer

from robot_cleaner.simulation.genesis.robot.manipulation.elastic_review import (
    render_elastic_mast_review,
)


def main(
    output_dir: Path = typer.Option(
        Path("/tmp/m3-r3e-elastic-mast"),
        "--output-dir",
        help="Directory for the R3E manifest and ordered full-reach PNG frames.",
    ),
) -> None:
    """Write fixed-seed measurements for contracted, intermediate, and full reach."""
    typer.echo(render_elastic_mast_review(output_dir))


if __name__ == "__main__":
    typer.run(main)
