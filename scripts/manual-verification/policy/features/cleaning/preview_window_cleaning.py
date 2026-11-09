#!/usr/bin/env python3
"""Animate the whole-window cleaning order for one generated window.

The brush is drawn to scale in window-local coordinates and walks the plan the
MuJoCo executor runs: the top-frame pass first, then pane coverage bands that
cross the whole window, then the corner scrubs. The moving rectangle is what
makes a stroke order legible; the static plot is in `plot_window_plan.py`.

The run repeats from the same seed and parameters. Its output is regenerated on
request, not kept as a checked-in document.
"""

from __future__ import annotations

from argparse import ArgumentParser
from math import ceil, hypot
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.animation as animation  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from robot_cleaner.policy.features.cleaning.window.cleaning import (  # noqa: E402
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.models import (  # noqa: E402
    CleaningStroke,
)
from robot_cleaner.policy.features.cleaning.window.planning import (  # noqa: E402
    TopFirstWindowPlanner,
)
from robot_cleaner.policy.features.cleaning.window.presentation import (  # noqa: E402
    STROKE_PHASE_COLOURS,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushParameters,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (  # noqa: E402
    ResidentialSceneGenerator,
)

_COLOURS = STROKE_PHASE_COLOURS


def _waypoints(
    stroke: CleaningStroke, spacing_m: float
) -> tuple[tuple[float, float], ...]:
    dx = stroke.end.x_m - stroke.start.x_m
    dy = stroke.end.y_m - stroke.start.y_m
    count = max(2, ceil(hypot(dx, dy) / spacing_m) + 1)
    return tuple(
        (
            stroke.start.x_m + dx * index / (count - 1),
            stroke.start.y_m + dy * index / (count - 1),
        )
        for index in range(count)
    )


def main() -> int:
    arguments = _parser().parse_args()
    scene = ResidentialSceneGenerator().generate(arguments.seed, arguments.profile)
    window_id = arguments.window or scene.approach_poses[0].window_id
    target = build_window_target(scene, window_id)
    planner = TopFirstWindowPlanner(
        brush_width_m=arguments.brush_width,
        brush_height_m=arguments.brush_height,
        overlap_ratio=arguments.overlap,
        pane_coverage_width_fraction=arguments.pane_coverage_width_fraction,
    )
    plan = planner.plan(target.geometry, reachable_lower_y_m=arguments.reachable_lower)

    # One frame per interpolated waypoint, held for `--hold` frames so a slow
    # stroke still reads as motion rather than a jump.
    timeline: list[tuple[int, tuple[float, float]]] = []
    for stroke in plan.strokes:
        for point in _waypoints(stroke, arguments.waypoint_spacing):
            timeline.extend((stroke.stroke_index, point) for _ in range(arguments.hold))
    if not timeline:
        raise SystemExit("the plan emitted no strokes")

    figure, axis = plt.subplots(figsize=(7.5, 8.0), dpi=arguments.dpi)
    axis.set_facecolor("#e9eef2")
    for panel in target.geometry.panels:
        axis.add_patch(
            Rectangle(
                (panel.lower_x_m, panel.lower_y_m),
                panel.width_m,
                panel.height_m,
                facecolor="#d7ecf7",
                edgecolor="#34495e",
                linewidth=1.0,
                zorder=1,
            )
        )
    for member in target.geometry.exterior_members:
        axis.add_patch(
            Rectangle(
                (member.lower_x_m, 0.0),
                member.upper_x_m - member.lower_x_m,
                target.geometry.height_m,
                facecolor="#5d6d7e",
                edgecolor="none",
                zorder=2,
            )
        )
    for stroke in plan.strokes:
        axis.plot(
            (stroke.start.x_m, stroke.end.x_m),
            (stroke.start.y_m, stroke.end.y_m),
            color=_COLOURS[stroke.phase],
            linewidth=0.7,
            alpha=0.30,
            zorder=3,
        )
    (trail,) = axis.plot([], [], color="#111111", linewidth=1.6, alpha=0.65, zorder=4)
    brush = Rectangle(
        (0.0, 0.0),
        arguments.brush_width,
        arguments.brush_height,
        facecolor="#e74c3c",
        edgecolor="#7b241c",
        linewidth=1.0,
        alpha=0.75,
        zorder=5,
    )
    axis.add_patch(brush)
    title = axis.set_title("")
    axis.set_xlim(-0.05, target.geometry.width_m + 0.05)
    axis.set_ylim(-0.05, target.geometry.height_m + 0.10)
    axis.set_aspect("equal")
    axis.set_xlabel("window-local x (m)")
    axis.set_ylabel("window-local y (m)")

    visited: list[tuple[float, float]] = []

    def update(frame: int) -> tuple[Rectangle,]:
        stroke_index, (u_m, v_m) = timeline[frame]
        visited.append((u_m, v_m))
        trail.set_data([point[0] for point in visited], [point[1] for point in visited])
        brush.set_xy(
            (u_m - arguments.brush_width / 2.0, v_m - arguments.brush_height / 2.0)
        )
        stroke = plan.strokes[stroke_index]
        title.set_text(
            f"{window_id}  stroke {stroke_index + 1}/{len(plan.strokes)}  "
            f"{stroke.phase.value}"
        )
        return (brush,)

    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    writer = _writer(output, arguments.fps)
    movie = animation.FuncAnimation(
        figure,
        update,
        frames=len(timeline),
        interval=1000.0 / arguments.fps,
        blit=False,
    )
    movie.save(output, writer=writer)
    plt.close(figure)
    print(f"wrote {output} ({len(plan.strokes)} strokes, {len(timeline)} frames)")
    return 0


def _writer(output: Path, fps: int) -> animation.AbstractMovieWriter:
    if output.suffix.lower() == ".gif":
        return animation.PillowWriter(fps=fps)
    if output.suffix.lower() in {".mp4", ".webm"}:
        # matplotlib's default encoder name is `h264`, which is a decoder name
        # in most builds; name the encoder the build actually ships.
        codec = "libvpx-vp9" if output.suffix.lower() == ".webm" else "libx264"
        return animation.FFMpegWriter(fps=fps, codec=codec)
    raise SystemExit("write a .gif, .mp4, or .webm file")


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="dublin-operable-windows")
    parser.add_argument("--seed", type=int, default=801)
    parser.add_argument("--window", default="")
    parser.add_argument("--output", default="artifacts/verification/window-plan.gif")
    parser.add_argument(
        "--brush-width", type=float, default=BrushParameters().design_swath_width_m
    )
    parser.add_argument(
        "--brush-height", type=float, default=BrushParameters().design_swath_height_m
    )
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--pane-coverage-width-fraction", type=float, default=0.90)
    parser.add_argument("--reachable-lower", type=float, default=0.0)
    parser.add_argument("--waypoint-spacing", type=float, default=0.10)
    parser.add_argument("--hold", type=int, default=2)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--dpi", type=int, default=100)
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
