"""Generate checked-in, fixed-seed Milestone 4 stability review artifacts."""

from pathlib import Path

import typer

from robot_cleaner.runtime.safety.review import (
    load_review_manifest,
    write_stability_review_artifacts,
)
from robot_cleaner.runtime.safety.stability import load_stability_parameters


def main(
    parameters: Path = typer.Option(
        Path("config/stability/p0-feasibility-v2.json"), "--parameters", exists=True
    ),
    scenarios: Path = typer.Option(
        Path("config/stability/p0-review-scenarios-v1.json"), "--scenarios", exists=True
    ),
    output_dir: Path = typer.Option(
        Path("docs/evaluations/milestone-4-stability"), "--output-dir"
    ),
) -> None:
    """Write review PNGs, a margin plot, and their machine-readable summaries."""
    artifacts = write_stability_review_artifacts(
        load_stability_parameters(parameters),
        load_review_manifest(scenarios),
        output_dir,
    )
    for path in (
        *artifacts.scenario_images,
        artifacts.margin_plot,
        artifacts.summary_csv,
        artifacts.summary_json,
    ):
        typer.echo(path)


if __name__ == "__main__":
    typer.run(main)
