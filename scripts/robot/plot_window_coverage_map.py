"""Render a face-on coverage map of a planned window path.

The 3D preview shows motion but is a poor coverage judge: a perspective
projection makes swept density depend on viewing angle, so bands can look
uncovered when they are not. This draws the swept brush footprint directly in
window-local coordinates, at true scale, which is what actually decides whether
glass is cleaned.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import robot_cleaner.orchestration.qualification.residential_cleaning as rc  # noqa: E402
from robot_cleaner.contracts.jobs.cleaning import (  # noqa: E402
    CleaningStrokeSurface,
)
from robot_cleaner.policy.cleaning.window_coverage import (  # noqa: E402
    TopFirstWindowPlanner,
)
from robot_cleaner.simulation.robot.brush import BrushParameters  # noqa: E402

REACHABLE_LOWER_Y_M = 0.286
PANE_ID = "house.window.front.left.pane"
PROFILE_ID = "dublin-zero-setback-bay"
ALL_FRAME_SURFACES = frozenset(
    (
        CleaningStrokeSurface.FRAME_STILE,
        CleaningStrokeSurface.FRAME_MULLION,
        CleaningStrokeSurface.REVEAL,
        CleaningStrokeSurface.LINTEL,
    )
)
GRID = 420


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=701)
    parser.add_argument("--out", type=Path, default=Path("coverage-map.png"))
    parser.add_argument("--all-frames", action="store_true")
    args = parser.parse_args()

    review = rc.build_m5_residential_review_scene(args.seed, PROFILE_ID, PANE_ID)
    geometry = review.target.geometry
    brush = BrushParameters(seed=args.seed)
    planner = TopFirstWindowPlanner(
        brush_width_m=brush.brush_size_m[1],
        brush_height_m=brush.brush_size_m[2],
        frame_surfaces=(
            ALL_FRAME_SURFACES if args.all_frames else rc.M5_REVIEW_SWEPT_FRAME_SURFACES
        ),
    )
    plan = planner.plan(geometry, reachable_lower_y_m=REACHABLE_LOWER_Y_M)

    swept = tuple(
        (stroke.start, stroke.end)
        for stroke in plan.strokes
        if stroke.coverage_credit and stroke.surface is CleaningStrokeSurface.GLASS
    )
    xs = np.linspace(0.0, geometry.width_m, GRID)
    ys = np.linspace(0.0, geometry.height_m, GRID)
    covered = np.zeros((GRID, GRID), dtype=bool)
    for row, y_m in enumerate(ys):
        for column, x_m in enumerate(xs):
            covered[row, column] = any(
                planner._point_within_stroke(x_m, y_m, start, end)
                for start, end in swept
            )

    figure, axes = plt.subplots(figsize=(8, 8 * geometry.height_m / geometry.width_m))
    axes.imshow(
        covered,
        origin="lower",
        extent=(0.0, geometry.width_m, 0.0, geometry.height_m),
        cmap="Greens",
        vmin=0.0,
        vmax=1.4,
        interpolation="nearest",
    )
    for panel in geometry.panels:
        axes.add_patch(
            patches.Rectangle(
                (panel.lower_x_m, panel.lower_y_m),
                panel.width_m,
                panel.height_m,
                fill=False,
                edgecolor="#1b4f72",
                linewidth=1.6,
            )
        )
    axes.axhline(REACHABLE_LOWER_Y_M, color="#c0392b", linestyle="--", linewidth=1.8)
    reachable = covered[ys >= REACHABLE_LOWER_Y_M]
    ratio = reachable.mean() if reachable.size else 0.0
    axes.set_title(
        f"Swept glass footprint — seed {args.seed}\n"
        f"{len(plan.strokes)} strokes, reachable coverage {ratio:.3f}",
        fontsize=11,
    )
    axes.set_xlabel("window x (m)")
    axes.set_ylabel("window y (m)")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(args.out, dpi=110)
    print(f"wrote {args.out}  reachable coverage {ratio:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
