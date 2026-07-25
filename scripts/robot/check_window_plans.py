"""Plan-shape smoke check across 2-, 4-, and irregular 9-panel windows.

For a visual check use `plot_window_coverage_map.py`, which draws the swept
footprint face-on at true scale. Do not judge coverage from the 3D preview: a
perspective projection makes swept density depend on the viewing angle, and it
has already produced a confident false report of an uncovered band.

Runs the real planner with no simulator, so it is the fastest signal that the
generic coverage path still produces sane geometry for every window shape M5
must handle. Reports stroke counts, band counts, per-panel and per-region
coverage, and fails loudly if any cleanable surface receives nothing.
"""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    CleaningStrokeSurface,
    FrameRegion,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner

BRUSH_WIDTH_M = 0.42
BRUSH_HEIGHT_M = 0.14
STILE_WIDTH_M = 0.06
REVEAL_WIDTH_M = 0.05
LINTEL_HEIGHT_M = 0.12
MINIMUM_MEASURED_COVERAGE = 0.98
COVERAGE_GRID = 340


def grid_window(
    window_id: str, width_m: float, height_m: float, rows: tuple[int, ...]
) -> WindowGeometry:
    """Build a window whose rows may each hold a different number of panels.

    Rows are given top-down, so ``(2, 3, 4)`` is two panels across the top, then
    three, then four. Row heights are equal; only the horizontal division
    differs, which is what makes the layout irregular.
    """
    panels: list[WindowPanelGeometry] = []
    row_height_m = height_m / len(rows)
    for row_index, columns in enumerate(rows):
        upper_y_m = height_m - row_index * row_height_m
        lower_y_m = upper_y_m - row_height_m
        for column in range(columns):
            lower_x_m = width_m * column / columns
            upper_x_m = width_m * (column + 1) / columns
            panels.append(
                WindowPanelGeometry(
                    panel_id=f"{window_id}.pane.r{row_index}c{column}",
                    lower_x_m=lower_x_m + STILE_WIDTH_M / 2.0,
                    upper_x_m=upper_x_m - STILE_WIDTH_M / 2.0,
                    lower_y_m=lower_y_m + STILE_WIDTH_M / 2.0,
                    upper_y_m=upper_y_m - STILE_WIDTH_M / 2.0,
                )
            )
    return WindowGeometry(
        window_id=window_id,
        frame_id=f"{window_id}.frame",
        width_m=width_m,
        height_m=height_m,
        panels=tuple(panels),
        frame_regions=frame_regions(window_id, width_m, height_m),
    )


def frame_regions(
    window_id: str, width_m: float, height_m: float
) -> tuple[FrameRegion, ...]:
    """Derive stiles, reveals, and the lintel from the window's outer extent."""
    return (
        FrameRegion(
            region_id=f"{window_id}.frame.west",
            surface=CleaningStrokeSurface.FRAME_STILE,
            lower_x_m=0.0,
            upper_x_m=STILE_WIDTH_M,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.frame.east",
            surface=CleaningStrokeSurface.FRAME_STILE,
            lower_x_m=width_m - STILE_WIDTH_M,
            upper_x_m=width_m,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.reveal.west",
            surface=CleaningStrokeSurface.REVEAL,
            lower_x_m=-REVEAL_WIDTH_M,
            upper_x_m=0.0,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.reveal.east",
            surface=CleaningStrokeSurface.REVEAL,
            lower_x_m=width_m,
            upper_x_m=width_m + REVEAL_WIDTH_M,
            lower_y_m=0.0,
            upper_y_m=height_m,
        ),
        FrameRegion(
            region_id=f"{window_id}.lintel",
            surface=CleaningStrokeSurface.LINTEL,
            lower_x_m=-REVEAL_WIDTH_M,
            upper_x_m=width_m + REVEAL_WIDTH_M,
            lower_y_m=height_m,
            upper_y_m=height_m + LINTEL_HEIGHT_M,
        ),
    )


def report(window: WindowGeometry, label: str, out_dir: Path | None = None) -> bool:
    planner = TopFirstWindowPlanner(
        brush_width_m=BRUSH_WIDTH_M,
        brush_height_m=BRUSH_HEIGHT_M,
        # Exercise full reachable-window coverage. Whether a given scene may
        # actually sweep these is decided by its clearance preflight, not here.
        frame_surfaces=frozenset(
            (
                CleaningStrokeSurface.FRAME_STILE,
                CleaningStrokeSurface.FRAME_MULLION,
                CleaningStrokeSurface.REVEAL,
                CleaningStrokeSurface.LINTEL,
            )
        ),
    )
    plan = planner.plan(window)
    touched = {stroke.contact_region_id for stroke in plan.strokes}
    missed_panels = [
        panel.panel_id for panel in window.panels if panel.panel_id not in touched
    ]
    missed_regions = [
        region.region_id
        for region in window.frame_regions
        if region.region_id not in touched
    ]
    bands = sorted({stroke.band_index for stroke in plan.strokes})
    surfaces = sorted({stroke.surface.value for stroke in plan.strokes})
    measured = planner.measured_coverage_ratio(window, plan.strokes)
    print(f"{label}: {len(plan.strokes)} strokes, bands={bands}")
    print(f"  measured glass coverage {measured:.3f}")
    if out_dir is not None:
        path = out_dir / f"{label.replace(' ', '-').replace('.', '')}.png"
        coverage_png(window, plan.strokes, planner, path)
        print(f"  wrote {path}")
    print(f"  panels {len(window.panels) - len(missed_panels)}/{len(window.panels)}")
    print(
        f"  regions {len(window.frame_regions) - len(missed_regions)}"
        f"/{len(window.frame_regions)}"
    )
    print(f"  surfaces {surfaces}")
    if missed_panels:
        print(f"  MISSED PANELS: {missed_panels}")
    if missed_regions:
        print(f"  MISSED REGIONS: {missed_regions}")
    if measured < MINIMUM_MEASURED_COVERAGE:
        print(f"  LOW MEASURED COVERAGE: {measured:.3f}")
    return (
        not missed_panels
        and not missed_regions
        and measured >= MINIMUM_MEASURED_COVERAGE
    )


def coverage_png(
    window: WindowGeometry,
    plan_strokes: tuple[CleaningStroke, ...],
    planner: TopFirstWindowPlanner,
    path: Path,
) -> float:
    """Draw the swept glass footprint face-on and return reachable coverage.

    Sampling covers the whole window box, so the mullion gaps between panels
    read as uncovered -- they are frame, not glass. Panel outlines are drawn so
    a genuine hole inside a pane is distinguishable from that expected gap.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.patches as patches
    import matplotlib.pyplot as plt
    import numpy as np

    swept = tuple(
        (stroke.start, stroke.end)
        for stroke in plan_strokes
        if stroke.coverage_credit and stroke.surface is CleaningStrokeSurface.GLASS
    )
    xs = np.linspace(0.0, window.width_m, COVERAGE_GRID)
    ys = np.linspace(0.0, window.height_m, COVERAGE_GRID)
    covered = np.array(
        [
            [
                any(
                    planner._point_within_stroke(x_m, y_m, start, end)
                    for start, end in swept
                )
                for x_m in xs
            ]
            for y_m in ys
        ]
    )
    figure, axes = plt.subplots(figsize=(7, 7 * window.height_m / window.width_m))
    axes.imshow(
        covered,
        origin="lower",
        extent=(0.0, window.width_m, 0.0, window.height_m),
        cmap="Greens",
        vmin=0.0,
        vmax=1.4,
        interpolation="nearest",
    )
    for panel in window.panels:
        axes.add_patch(
            patches.Rectangle(
                (panel.lower_x_m, panel.lower_y_m),
                panel.width_m,
                panel.height_m,
                fill=False,
                edgecolor="#1b4f72",
                linewidth=1.4,
            )
        )
    ratio = planner.measured_coverage_ratio(window, plan_strokes)
    axes.set_title(f"{path.stem} — glass coverage {ratio:.3f}", fontsize=10)
    figure.tight_layout()
    figure.savefig(path, dpi=100)
    plt.close(figure)
    return ratio


def main() -> int:
    cases = (
        ("2-panel 1.27x1.43", grid_window("w2", 1.268, 1.43, (2,))),
        ("4-panel 2.40x1.60", grid_window("w4", 2.40, 1.60, (2, 2))),
        ("9-panel irregular 3.00x2.10", grid_window("w9", 3.00, 2.10, (2, 3, 4))),
    )
    parser = ArgumentParser()
    parser.add_argument(
        "--maps",
        type=Path,
        default=None,
        help="directory to write face-on coverage maps into",
    )
    args = parser.parse_args()
    if args.maps is not None:
        args.maps.mkdir(parents=True, exist_ok=True)
    ok = True
    for label, window in cases:
        ok = report(window, label, args.maps) and ok
        print()
    print("ALL COVERED" if ok else "COVERAGE GAPS FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
