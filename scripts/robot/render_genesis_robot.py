"""Render the checked-in P0 robot URDF through the Genesis CPU backend."""

from pathlib import Path

import typer

from robot_cleaner.simulation.genesis.robot.data_model.rendering import (
    render_robot_preview,
    render_robot_review,
)


def main(
    output: Path = typer.Option(
        Path("/tmp/p0-robot-genesis-render.png"),
        "--output",
        help="PNG output path.",
    ),
    width: int = typer.Option(1200, "--width", min=1),
    height: int = typer.Option(900, "--height", min=1),
    seed: int = typer.Option(0, "--seed", min=0),
    show_cameras: bool = typer.Option(
        False, "--show-cameras", help="Show mounted camera frustums in the preview."
    ),
    camera_views_dir: Path | None = typer.Option(
        None, "--camera-views-dir", help="Write one PNG from each mounted camera."
    ),
    review_dir: Path | None = typer.Option(
        None,
        "--review-dir",
        help="Write the complete R1 canonical, articulation, and diagnostic portfolio.",
    ),
) -> None:
    """Create a repeatable three-quarter robot preview."""
    path = render_robot_preview(
        output,
        seed=seed,
        resolution=(width, height),
        show_mounted_cameras=show_cameras,
        mounted_camera_output_dir=camera_views_dir,
    )
    typer.echo(path)
    if review_dir is not None:
        manifest_path = render_robot_review(
            review_dir,
            seed=seed,
            resolution=(width, height),
        )
        typer.echo(manifest_path)


if __name__ == "__main__":
    typer.run(main)
