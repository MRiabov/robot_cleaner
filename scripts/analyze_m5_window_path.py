"""Generate cheap numeric and Matplotlib evidence for the M5 waypoint path."""

from __future__ import annotations

import argparse
import json
from math import atan2, degrees, hypot
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import Rectangle

from robot_cleaner.domain.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    ExteriorMemberInterval,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.window_coverage import TopFirstWindowPlanner

BRUSH_WIDTH_M = 0.35
BRUSH_HEIGHT_M = 0.12


def review_window() -> WindowGeometry:
    """Return the exact two-panel geometry used by the M5 review scenario."""
    return WindowGeometry(
        window_id="house.window.front.left",
        frame_id="house.window.front.left.frame",
        width_m=1.268,
        height_m=1.43,
        panels=(
            WindowPanelGeometry(
                panel_id="house.window.front.left.pane",
                lower_x_m=0.0,
                upper_x_m=0.81124,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="house.window.front.left.pane.column.1",
                lower_x_m=0.88624,
                upper_x_m=1.268,
                upper_y_m=1.43,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(
                member_id="house.window.front.left.mullion.center",
                lower_x_m=0.81124,
                upper_x_m=0.88624,
            ),
        ),
    )


def _phase_strokes(
    strokes: tuple[CleaningStroke, ...], phase: CleaningStrokePhase
) -> tuple[CleaningStroke, ...]:
    return tuple(stroke for stroke in strokes if stroke.phase is phase)


def _draw_window(axes: Axes, geometry: WindowGeometry) -> None:
    for panel in geometry.panels:
        axes.add_patch(
            Rectangle(
                (panel.lower_x_m, panel.lower_y_m),
                panel.width_m,
                panel.height_m,
                facecolor="#edf8fc",
                edgecolor="#37474f",
                linewidth=1.6,
                zorder=0,
            )
        )
    for member in geometry.exterior_members:
        axes.add_patch(
            Rectangle(
                (member.lower_x_m, 0.0),
                member.upper_x_m - member.lower_x_m,
                geometry.height_m,
                facecolor="#606b72",
                edgecolor="#263238",
                linewidth=1.0,
                zorder=1,
            )
        )
    axes.set_xlim(-0.04, geometry.width_m + 0.04)
    axes.set_ylim(-0.04, geometry.height_m + 0.04)
    axes.set_aspect("equal")
    axes.axis("off")


def _draw_strokes(axes: Axes, strokes: tuple[CleaningStroke, ...]) -> None:
    lower_x_m = min(min(stroke.start.x_m, stroke.end.x_m) for stroke in strokes)
    upper_x_m = max(max(stroke.start.x_m, stroke.end.x_m) for stroke in strokes)
    lower_y_m = min(min(stroke.start.y_m, stroke.end.y_m) for stroke in strokes)
    upper_y_m = max(max(stroke.start.y_m, stroke.end.y_m) for stroke in strokes)
    axes.add_patch(
        Rectangle(
            (lower_x_m - BRUSH_WIDTH_M / 2.0, lower_y_m - BRUSH_HEIGHT_M / 2.0),
            upper_x_m - lower_x_m + BRUSH_WIDTH_M,
            upper_y_m - lower_y_m + BRUSH_HEIGHT_M,
            fill=False,
            edgecolor="#00a63c",
            linewidth=1.5,
            zorder=2,
        )
    )
    for stroke in strokes:
        axes.annotate(
            "",
            xy=(stroke.end.x_m, stroke.end.y_m),
            xytext=(stroke.start.x_m, stroke.start.y_m),
            arrowprops={
                "arrowstyle": "-|>",
                "color": "#ed1c24",
                "linewidth": 1.7,
                "mutation_scale": 8,
                "shrinkA": 0.0,
                "shrinkB": 0.0,
            },
            zorder=3,
        )


def _phase_metrics(strokes: tuple[CleaningStroke, ...]) -> dict[str, object]:
    vertical = tuple(
        stroke for stroke in strokes if abs(stroke.end.x_m - stroke.start.x_m) < 1e-9
    )
    angled = tuple(stroke for stroke in strokes if stroke not in vertical)
    advances = tuple(abs(stroke.end.x_m - stroke.start.x_m) for stroke in angled)
    angles = tuple(
        degrees(
            atan2(
                abs(stroke.end.x_m - stroke.start.x_m),
                abs(stroke.end.y_m - stroke.start.y_m),
            )
        )
        for stroke in angled
        if abs(stroke.end.y_m - stroke.start.y_m) > 1e-9
    )
    return {
        "segment_count": len(strokes),
        "vertical_stroke_count": len(vertical),
        "angled_advance_count": len(angles),
        "vertical_stroke_heights_m": sorted(
            {round(abs(stroke.end.y_m - stroke.start.y_m), 6) for stroke in vertical}
        ),
        "maximum_horizontal_advance_m": round(max(advances, default=0.0), 6),
        "maximum_advance_angle_from_vertical_deg": round(max(angles, default=0.0), 6),
        "path_length_m": round(
            sum(
                hypot(
                    stroke.end.x_m - stroke.start.x_m,
                    stroke.end.y_m - stroke.start.y_m,
                )
                for stroke in strokes
            ),
            6,
        ),
        "member_intersecting_segment_count": sum(
            bool(stroke.intersected_member_ids) for stroke in strokes
        ),
    }


def analyze(output_directory: Path) -> None:
    """Write deterministic numeric and visual path evidence without Genesis."""
    geometry = review_window()
    planner = TopFirstWindowPlanner(
        brush_width_m=BRUSH_WIDTH_M,
        brush_height_m=BRUSH_HEIGHT_M,
    )
    plan = planner.plan(geometry)
    phases = (
        CleaningStrokePhase.TOP_CONDITIONING,
        CleaningStrokePhase.UPPER_BOX,
        CleaningStrokePhase.MIDDLE_BOX,
        CleaningStrokePhase.LOWER_BOX,
    )
    titles = (
        "1. Five full-width top strokes",
        "2. Window-wide upper N box (250 mm)",
        "3. Window-wide middle N box",
        "4. Window-wide lower N box",
    )
    by_phase = {phase: _phase_strokes(plan.strokes, phase) for phase in phases}
    effective_brush_advance_m = BRUSH_WIDTH_M * (1.0 - planner.overlap_ratio)
    phase_handoffs = tuple(
        {
            "from": current.value,
            "to": following.value,
            "horizontal_distance_m": round(
                abs(by_phase[current][-1].end.x_m - by_phase[following][0].start.x_m),
                6,
            ),
            "distance_m": round(
                hypot(
                    by_phase[current][-1].end.x_m - by_phase[following][0].start.x_m,
                    by_phase[current][-1].end.y_m - by_phase[following][0].start.y_m,
                ),
                6,
            ),
        }
        for current, following in zip(phases, phases[1:])
    )
    report = {
        "revision": "m5-window-wide-n-path-v1",
        "genesis_initialized": False,
        "window": {
            "window_id": geometry.window_id,
            "width_m": geometry.width_m,
            "height_m": geometry.height_m,
            "panel_count": len(geometry.panels),
        },
        "brush": {
            "width_m": BRUSH_WIDTH_M,
            "height_m": BRUSH_HEIGHT_M,
            "overlap_ratio": planner.overlap_ratio,
            "maximum_gap_closing_advance_m": round(effective_brush_advance_m, 6),
        },
        "plan": {
            "planned_coverage_ratio": plan.planned_coverage_ratio,
            "path_within_window": plan.path_within_window,
            "total_segment_count": len(plan.strokes),
            "phase_order": [phase.value for phase in phases],
            "phase_handoffs": phase_handoffs,
            "phases": {
                phase.value: _phase_metrics(by_phase[phase]) for phase in phases
            },
        },
    }

    output_directory.mkdir(parents=True, exist_ok=True)
    (output_directory / "m5-window-path-analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    figure, axes_grid = plt.subplots(2, 2, figsize=(10, 9), dpi=180)
    for axes, phase, title in zip(axes_grid.flat, phases, titles, strict=True):
        _draw_window(axes, geometry)
        _draw_strokes(axes, by_phase[phase])
        axes.set_title(title, fontsize=11)
    figure.suptitle(
        "M5 analytical waypoint review — exact M8 window geometry",
        fontsize=14,
    )
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    figure.savefig(
        output_directory / "m5-window-path-analysis.png",
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_directory", type=Path)
    options = parser.parse_args()
    analyze(options.output_directory)


if __name__ == "__main__":
    main()
