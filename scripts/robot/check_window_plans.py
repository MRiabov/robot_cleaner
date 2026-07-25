"""Plan-shape smoke check across 2-, 4-, and irregular 9-panel windows.

Runs the real planner with no simulator, so it is the fastest signal that the
generic coverage path still produces sane geometry for every window shape M5
must handle. Reports stroke counts, band counts, per-panel and per-region
coverage, and fails loudly if any cleanable surface receives nothing.
"""

from __future__ import annotations

from robot_cleaner.contracts.jobs.cleaning import (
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


def report(window: WindowGeometry, label: str) -> bool:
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


def main() -> int:
    cases = (
        ("2-panel 1.27x1.43", grid_window("w2", 1.268, 1.43, (2,))),
        ("4-panel 2.40x1.60", grid_window("w4", 2.40, 1.60, (2, 2))),
        ("9-panel irregular 3.00x2.10", grid_window("w9", 3.00, 2.10, (2, 3, 4))),
    )
    ok = True
    for label, window in cases:
        ok = report(window, label) and ok
        print()
    print("ALL COVERED" if ok else "COVERAGE GAPS FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
