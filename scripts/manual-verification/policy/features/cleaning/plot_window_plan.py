#!/usr/bin/env python3
"""Plot the whole-window cleaning order for one generated window.

The image is the review view of the plan: the top-frame pass comes first,
then upper/middle/lower pane coverage bands that cross the whole window, then
repeated corner scrubs. It uses the same planner the MuJoCo executor runs.
"""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from robot_cleaner.policy.features.cleaning.window.cleaning import build_window_target  # noqa: E402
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
    figure, axis = plt.subplots(figsize=(7.5, 8.0), dpi=150)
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
    for region in target.geometry.frame_regions:
        axis.add_patch(
            Rectangle(
                (region.lower_x_m, region.lower_y_m),
                region.upper_x_m - region.lower_x_m,
                region.upper_y_m - region.lower_y_m,
                facecolor="#efe7d8",
                edgecolor="#8d6e63",
                linewidth=0.8,
                zorder=2,
            )
        )
    for stroke in plan.strokes:
        colour = _COLOURS[stroke.phase]
        axis.annotate(
            "",
            xy=(stroke.end.x_m, stroke.end.y_m),
            xytext=(stroke.start.x_m, stroke.start.y_m),
            arrowprops={
                "arrowstyle": "-|>",
                "color": colour,
                "lw": 1.4 if stroke.pane_coverage_credit else 1.2,
                "alpha": 0.95 if stroke.pane_coverage_credit else 0.90,
            },
            zorder=3,
        )
        axis.text(
            stroke.start.x_m,
            stroke.start.y_m,
            str(stroke.stroke_index),
            fontsize=5,
            color=colour,
            zorder=4,
        )
    lower_x_m = min(
        [0.0, *(region.lower_x_m for region in target.geometry.frame_regions)]
    )
    upper_x_m = max(
        [
            target.geometry.width_m,
            *(region.upper_x_m for region in target.geometry.frame_regions),
        ]
    )
    lower_y_m = min(
        [0.0, *(region.lower_y_m for region in target.geometry.frame_regions)]
    )
    upper_y_m = max(
        [
            target.geometry.height_m,
            *(region.upper_y_m for region in target.geometry.frame_regions),
        ]
    )
    axis.set_xlim(lower_x_m - 0.05, upper_x_m + 0.05)
    axis.set_ylim(lower_y_m - 0.05, upper_y_m + 0.10)
    axis.set_aspect("equal")
    axis.set_xlabel("window-local x (m)")
    axis.set_ylabel("window-local y (m)")
    axis.set_title(
        f"{window_id}\n{len(plan.strokes)} strokes, "
        f"{len(target.geometry.frame_regions)} frame regions, "
        f"planned pane coverage {plan.planned_pane_coverage_ratio:.3f}"
    )
    handles = [
        plt.Line2D([0], [0], color=colour, lw=2, label=phase.value)
        for phase, colour in _COLOURS.items()
        if any(stroke.phase is phase for stroke in plan.strokes)
    ]
    axis.legend(handles=handles, loc="upper right", fontsize=7, framealpha=0.9)
    figure.tight_layout()
    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output)
    print(f"wrote {output} ({len(plan.strokes)} strokes)")
    return 0


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="dublin-operable-windows")
    parser.add_argument("--seed", type=int, default=801)
    parser.add_argument("--window", default="")
    parser.add_argument("--output", default="artifacts/verification/window-plan.png")
    parser.add_argument(
        "--brush-width", type=float, default=BrushParameters().design_swath_width_m
    )
    parser.add_argument(
        "--brush-height", type=float, default=BrushParameters().design_swath_height_m
    )
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--pane-coverage-width-fraction", type=float, default=0.90)
    parser.add_argument("--reachable-lower", type=float, default=0.0)
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
