"""Generate cheap numeric and Matplotlib evidence for the M5 waypoint path."""

from __future__ import annotations

import argparse
import json
from math import atan2, degrees, hypot
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.patches import Rectangle

from robot_cleaner.domain.cleaning import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeSurface,
    ExteriorMemberInterval,
    WindowGeometry,
    WindowPanelGeometry,
)
from robot_cleaner.policy.window_coverage import TopFirstWindowPlanner

BRUSH_WIDTH_M = 0.35
BRUSH_HEIGHT_M = 0.12
FOOTPRINT_SAMPLE_SPACING_M = 0.025
NUMERIC_TOLERANCE_M = 1.0e-9
VISUAL_FRAME_WIDTH_M = 0.075
PHASE_COLORS = {
    CleaningStrokePhase.TOP_FRAME_PASS: "#1f77b4",
    CleaningStrokePhase.UPPER_BOX: "#00a878",
    CleaningStrokePhase.MIDDLE_BOX: "#ff8c00",
    CleaningStrokePhase.LOWER_BOX: "#8e44ad",
}
type Rect = tuple[float, float, float, float]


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


def complex_stacked_window() -> WindowGeometry:
    """Return a stacked-pane stress geometry with the same outer dimensions."""
    reference = review_window()
    return WindowGeometry(
        window_id="analytic.complex.window",
        frame_id="analytic.complex.window.frame",
        width_m=reference.width_m,
        height_m=reference.height_m,
        panels=(
            WindowPanelGeometry(
                panel_id="upper-left",
                lower_x_m=0.0,
                upper_x_m=0.60,
                lower_y_m=0.76,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="upper-right",
                lower_x_m=0.67,
                upper_x_m=1.268,
                lower_y_m=0.76,
                upper_y_m=1.43,
            ),
            WindowPanelGeometry(
                panel_id="lower-left",
                lower_x_m=0.0,
                upper_x_m=0.60,
                lower_y_m=0.0,
                upper_y_m=0.69,
            ),
            WindowPanelGeometry(
                panel_id="lower-right",
                lower_x_m=0.67,
                upper_x_m=1.268,
                lower_y_m=0.0,
                upper_y_m=0.69,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(
                member_id="analytic.complex.window.mullion",
                lower_x_m=0.60,
                upper_x_m=0.67,
            ),
        ),
    )


def _phase_strokes(
    strokes: tuple[CleaningStroke, ...], phase: CleaningStrokePhase
) -> tuple[CleaningStroke, ...]:
    return tuple(stroke for stroke in strokes if stroke.phase is phase)


def _draw_window(axes: Axes, geometry: WindowGeometry) -> None:
    axes.add_patch(
        Rectangle(
            (0.0, 0.0),
            geometry.width_m,
            geometry.height_m,
            facecolor="#606b72",
            edgecolor="#263238",
            linewidth=1.6,
            zorder=0,
        )
    )
    for panel in geometry.panels:
        glass_x_m, glass_y_m, glass_width_m, glass_height_m = _glass_rect(panel)
        axes.add_patch(
            Rectangle(
                (glass_x_m, glass_y_m),
                glass_width_m,
                glass_height_m,
                facecolor="#edf8fc",
                edgecolor="#37474f",
                linewidth=1.6,
                zorder=1,
            )
        )
    for frame_x_m, frame_y_m, frame_width_m, frame_height_m in _frame_rects(geometry):
        axes.add_patch(
            Rectangle(
                (frame_x_m, frame_y_m),
                frame_width_m,
                frame_height_m,
                facecolor="#606b72",
                edgecolor="#263238",
                linewidth=1.0,
                zorder=2,
            )
        )
    axes.set_xlim(-0.04, geometry.width_m + 0.04)
    axes.set_ylim(-0.04, geometry.height_m + 0.04)
    axes.set_aspect("equal")
    axes.axis("off")


def _stroke_samples(stroke: CleaningStroke) -> np.ndarray:
    length_m = hypot(
        stroke.end.x_m - stroke.start.x_m,
        stroke.end.y_m - stroke.start.y_m,
    )
    count = max(2, int(np.ceil(length_m / FOOTPRINT_SAMPLE_SPACING_M)) + 1)
    return np.column_stack(
        (
            np.linspace(stroke.start.x_m, stroke.end.x_m, count),
            np.linspace(stroke.start.y_m, stroke.end.y_m, count),
        )
    )


def _phase_samples(strokes: tuple[CleaningStroke, ...]) -> np.ndarray:
    return np.concatenate(tuple(_stroke_samples(stroke) for stroke in strokes))


def _glass_rect(panel: WindowPanelGeometry) -> Rect:
    inset_m = min(
        VISUAL_FRAME_WIDTH_M,
        max(panel.width_m, panel.height_m) / 3.0,
        panel.width_m / 2.0 - 1.0e-6,
        panel.height_m / 2.0 - 1.0e-6,
    )
    return (
        panel.lower_x_m + inset_m,
        panel.lower_y_m + inset_m,
        panel.width_m - 2.0 * inset_m,
        panel.height_m - 2.0 * inset_m,
    )


def _top_frame_rect(panel: WindowPanelGeometry) -> Rect:
    inset_x_m = min(
        VISUAL_FRAME_WIDTH_M,
        panel.width_m / 2.0 - 1.0e-6,
    )
    return (
        panel.lower_x_m + inset_x_m,
        panel.upper_y_m - VISUAL_FRAME_WIDTH_M,
        panel.width_m - 2.0 * inset_x_m,
        VISUAL_FRAME_WIDTH_M,
    )


def _top_frame_rects(geometry: WindowGeometry) -> tuple[Rect, ...]:
    return tuple(
        _top_frame_rect(panel)
        for panel in geometry.panels
        if panel.upper_y_m > geometry.height_m - VISUAL_FRAME_WIDTH_M
    )


def _frame_rects(geometry: WindowGeometry) -> tuple[Rect, ...]:
    frame_rects: list[Rect] = [
        (0.0, 0.0, geometry.width_m, VISUAL_FRAME_WIDTH_M),
        (
            0.0,
            geometry.height_m - VISUAL_FRAME_WIDTH_M,
            geometry.width_m,
            VISUAL_FRAME_WIDTH_M,
        ),
        (0.0, 0.0, VISUAL_FRAME_WIDTH_M, geometry.height_m),
        (
            geometry.width_m - VISUAL_FRAME_WIDTH_M,
            0.0,
            VISUAL_FRAME_WIDTH_M,
            geometry.height_m,
        ),
    ]
    frame_rects.extend(
        (
            member.lower_x_m,
            0.0,
            member.upper_x_m - member.lower_x_m,
            geometry.height_m,
        )
        for member in geometry.exterior_members
    )
    x_edges = sorted(
        {panel.lower_x_m for panel in geometry.panels}
        | {panel.upper_x_m for panel in geometry.panels}
    )
    y_edges = sorted(
        {panel.lower_y_m for panel in geometry.panels}
        | {panel.upper_y_m for panel in geometry.panels}
    )
    for left_x_m, right_x_m in zip(x_edges, x_edges[1:]):
        if right_x_m <= left_x_m:
            continue
        for lower_y_m, upper_y_m in zip(y_edges, y_edges[1:]):
            if upper_y_m <= lower_y_m:
                continue
            covered = any(
                panel.lower_x_m <= left_x_m + 1.0e-9
                and panel.upper_x_m >= right_x_m - 1.0e-9
                and panel.lower_y_m <= lower_y_m + 1.0e-9
                and panel.upper_y_m >= upper_y_m - 1.0e-9
                for panel in geometry.panels
            )
            if not covered:
                frame_rects.append(
                    (left_x_m, lower_y_m, right_x_m - left_x_m, upper_y_m - lower_y_m)
                )
    return tuple(frame_rects)


def _stroke_surface_rects(
    geometry: WindowGeometry, stroke: CleaningStroke
) -> tuple[Rect, ...]:
    if stroke.surface is CleaningStrokeSurface.FRAME_TOP:
        top_frame_by_panel_id = {
            panel.panel_id: rect
            for panel, rect in zip(
                (
                    panel
                    for panel in geometry.panels
                    if panel.upper_y_m > geometry.height_m - VISUAL_FRAME_WIDTH_M
                ),
                _top_frame_rects(geometry),
                strict=True,
            )
        }
        selected = top_frame_by_panel_id.get(stroke.contact_region_id)
        return tuple((selected,) if selected is not None else ())
    return tuple(
        _glass_rect(panel)
        for panel in geometry.panels
        if panel.panel_id == stroke.contact_region_id
    )


def _intersect_rect(left: Rect, right: Rect) -> Rect | None:
    left_x, left_y, left_width, left_height = left
    right_x, right_y, right_width, right_height = right
    lower_x_m = max(left_x, right_x)
    lower_y_m = max(left_y, right_y)
    upper_x_m = min(left_x + left_width, right_x + right_width)
    upper_y_m = min(left_y + left_height, right_y + right_height)
    if upper_x_m <= lower_x_m or upper_y_m <= lower_y_m:
        return None
    return (lower_x_m, lower_y_m, upper_x_m - lower_x_m, upper_y_m - lower_y_m)


def _draw_brush_footprint(
    axes: Axes,
    geometry: WindowGeometry,
    stroke: CleaningStroke,
    x_m: float,
    y_m: float,
    brush_color: str,
    *,
    edge: bool,
) -> None:
    footprint = (
        x_m - BRUSH_WIDTH_M / 2.0,
        y_m - BRUSH_HEIGHT_M / 2.0,
        BRUSH_WIDTH_M,
        BRUSH_HEIGHT_M,
    )
    for surface in _stroke_surface_rects(geometry, stroke):
        clipped = _intersect_rect(footprint, surface)
        if clipped is None:
            continue
        axes.add_patch(
            Rectangle(
                (clipped[0], clipped[1]),
                clipped[2],
                clipped[3],
                facecolor=brush_color,
                edgecolor=brush_color if edge else "none",
                linewidth=0.25,
                alpha=0.04,
                zorder=3,
            )
        )


def _draw_strokes(
    axes: Axes,
    geometry: WindowGeometry,
    phase: CleaningStrokePhase,
    strokes: tuple[CleaningStroke, ...],
) -> None:
    lower_x_m = min(min(stroke.start.x_m, stroke.end.x_m) for stroke in strokes)
    upper_x_m = max(max(stroke.start.x_m, stroke.end.x_m) for stroke in strokes)
    lower_y_m = min(min(stroke.start.y_m, stroke.end.y_m) for stroke in strokes)
    upper_y_m = max(max(stroke.start.y_m, stroke.end.y_m) for stroke in strokes)
    phase_box = (
        lower_x_m - BRUSH_WIDTH_M / 2.0,
        lower_y_m - BRUSH_HEIGHT_M / 2.0,
        upper_x_m - lower_x_m + BRUSH_WIDTH_M,
        upper_y_m - lower_y_m + BRUSH_HEIGHT_M,
    )
    seen_surface_rects: set[Rect] = set()
    for stroke in strokes:
        for surface in _stroke_surface_rects(geometry, stroke):
            clipped = _intersect_rect(phase_box, surface)
            if clipped is None or clipped in seen_surface_rects:
                continue
            seen_surface_rects.add(clipped)
            axes.add_patch(
                Rectangle(
                    (clipped[0], clipped[1]),
                    clipped[2],
                    clipped[3],
                    fill=False,
                    edgecolor="#00a63c",
                    linewidth=1.5,
                    zorder=3,
                )
            )
    brush_color = PHASE_COLORS[phase]
    sample_index = 0
    for stroke in strokes:
        for x_m, y_m in _stroke_samples(stroke):
            _draw_brush_footprint(
                axes,
                geometry,
                stroke,
                float(x_m),
                float(y_m),
                brush_color,
                edge=sample_index % 8 == 0,
            )
            sample_index += 1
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
            zorder=4,
        )


def _numpy_coverage(
    geometry: WindowGeometry,
    phase_strokes: dict[CleaningStrokePhase, tuple[CleaningStroke, ...]],
) -> dict[str, object]:
    x_coordinates_m = np.linspace(0.0, geometry.width_m, 800)
    y_coordinates_m = np.linspace(0.0, geometry.height_m, 900)
    glass_mask = np.zeros((len(y_coordinates_m), len(x_coordinates_m)), dtype=np.bool_)
    for panel in geometry.panels:
        x_mask = (x_coordinates_m >= panel.lower_x_m) & (
            x_coordinates_m <= panel.upper_x_m
        )
        y_mask = (y_coordinates_m >= panel.lower_y_m) & (
            y_coordinates_m <= panel.upper_y_m
        )
        glass_mask[np.ix_(y_mask, x_mask)] = True

    swept_mask = np.zeros_like(glass_mask)
    phase_coverage: dict[str, float] = {}
    corner_results: list[dict[str, object]] = []
    for phase, strokes in phase_strokes.items():
        phase_mask = np.zeros_like(glass_mask)
        samples = _phase_samples(strokes)
        for x_m, y_m in samples:
            x_mask = (
                np.abs(x_coordinates_m - x_m)
                <= BRUSH_WIDTH_M / 2.0 + NUMERIC_TOLERANCE_M
            )
            y_mask = (
                np.abs(y_coordinates_m - y_m)
                <= BRUSH_HEIGHT_M / 2.0 + NUMERIC_TOLERANCE_M
            )
            phase_mask[np.ix_(y_mask, x_mask)] = True
        if phase is CleaningStrokePhase.TOP_FRAME_PASS:
            phase_coverage[phase.value] = 0.0
            continue
        swept_mask |= phase_mask
        phase_coverage[phase.value] = round(
            float(
                np.count_nonzero(phase_mask & glass_mask) / np.count_nonzero(glass_mask)
            ),
            6,
        )
        center_lower_y_m = min(
            min(stroke.start.y_m, stroke.end.y_m) for stroke in strokes
        )
        center_upper_y_m = max(
            max(stroke.start.y_m, stroke.end.y_m) for stroke in strokes
        )
        for panel in geometry.panels:
            clipped_lower_y_m = max(
                panel.lower_y_m,
                center_lower_y_m - BRUSH_HEIGHT_M / 2.0,
            )
            clipped_upper_y_m = min(
                panel.upper_y_m,
                center_upper_y_m + BRUSH_HEIGHT_M / 2.0,
            )
            if clipped_upper_y_m <= clipped_lower_y_m:
                continue
            for horizontal_edge, corner_x_m in (
                ("left", panel.lower_x_m),
                ("right", panel.upper_x_m),
            ):
                for vertical_edge, corner_y_m in (
                    ("bottom", clipped_lower_y_m),
                    ("top", clipped_upper_y_m),
                ):
                    touched = bool(
                        np.any(
                            (
                                np.abs(samples[:, 0] - corner_x_m)
                                <= BRUSH_WIDTH_M / 2.0 + NUMERIC_TOLERANCE_M
                            )
                            & (
                                np.abs(samples[:, 1] - corner_y_m)
                                <= BRUSH_HEIGHT_M / 2.0 + NUMERIC_TOLERANCE_M
                            )
                        )
                    )
                    corner_results.append(
                        {
                            "phase": phase.value,
                            "panel_id": panel.panel_id,
                            "corner": f"{vertical_edge}_{horizontal_edge}",
                            "touched": touched,
                        }
                    )
    glass_sample_count = int(np.count_nonzero(glass_mask))
    touched_corner_count = sum(bool(item["touched"]) for item in corner_results)
    return {
        "grid_shape": list(glass_mask.shape),
        "footprint_sample_spacing_m": FOOTPRINT_SAMPLE_SPACING_M,
        "glass_sample_count": glass_sample_count,
        "swept_glass_coverage_ratio": round(
            float(np.count_nonzero(swept_mask & glass_mask) / glass_sample_count), 6
        ),
        "phase_glass_coverage_ratio": phase_coverage,
        "pane_box_corner_target_count": len(corner_results),
        "pane_box_corner_touched_count": touched_corner_count,
        "all_pane_box_corners_touched": touched_corner_count == len(corner_results),
        "missed_pane_box_corners": tuple(
            item for item in corner_results if not item["touched"]
        ),
    }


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
        "contact_region_transition_count": sum(
            left.contact_region_id != right.contact_region_id
            for left, right in zip(strokes, strokes[1:])
        ),
        "surface_roles": sorted({stroke.surface.value for stroke in strokes}),
        "pane_edge_anchor_stroke_count": sum(
            bool(stroke.pane_edge_anchor_ids) for stroke in strokes
        ),
        "pane_edge_anchor_ids": sorted(
            {pane_id for stroke in strokes for pane_id in stroke.pane_edge_anchor_ids}
        ),
    }


def _render_figure(
    output_path: Path,
    geometry: WindowGeometry,
    by_phase: dict[CleaningStrokePhase, tuple[CleaningStroke, ...]],
    *,
    title: str,
) -> None:
    phases = tuple(by_phase)
    titles = (
        "1. Five passes over top frames",
        "2. Window-wide upper N box (250 mm)",
        "3. Window-wide middle N box",
        "4. Window-wide lower N box",
    )
    figure, axes_grid = plt.subplots(2, 2, figsize=(10, 9), dpi=180)
    for axes, phase, panel_title in zip(axes_grid.flat, phases, titles, strict=True):
        _draw_window(axes, geometry)
        _draw_strokes(axes, geometry, phase, by_phase[phase])
        axes.set_title(panel_title, fontsize=11)
    figure.suptitle(title, fontsize=14)
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    figure.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def analyze(output_directory: Path) -> None:
    """Write deterministic numeric and visual path evidence without Genesis."""
    geometry = review_window()
    planner = TopFirstWindowPlanner(
        brush_width_m=BRUSH_WIDTH_M,
        brush_height_m=BRUSH_HEIGHT_M,
    )
    plan = planner.plan(geometry)
    phases = (
        CleaningStrokePhase.TOP_FRAME_PASS,
        CleaningStrokePhase.UPPER_BOX,
        CleaningStrokePhase.MIDDLE_BOX,
        CleaningStrokePhase.LOWER_BOX,
    )
    by_phase = {phase: _phase_strokes(plan.strokes, phase) for phase in phases}
    complex_geometry = complex_stacked_window()
    complex_plan = planner.plan(complex_geometry)
    complex_by_phase = {
        phase: _phase_strokes(complex_plan.strokes, phase) for phase in phases
    }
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
        "revision": "m5-frame-aware-window-wide-n-path-v3",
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
            "top_frame_pass_surface": CleaningStrokeSurface.FRAME_TOP.value,
            "phases": {
                phase.value: _phase_metrics(by_phase[phase]) for phase in phases
            },
        },
        "numpy_swept_footprint": _numpy_coverage(geometry, by_phase),
        "complex_stacked_window_numpy_swept_footprint": _numpy_coverage(
            complex_geometry, complex_by_phase
        ),
    }

    output_directory.mkdir(parents=True, exist_ok=True)
    (output_directory / "m5-window-path-analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _render_figure(
        output_directory / "m5-window-path-analysis.png",
        geometry,
        by_phase,
        title="M5 analytical waypoint review — exact M8 window geometry",
    )
    _render_figure(
        output_directory / "m5-window-path-complex-analysis.png",
        complex_geometry,
        complex_by_phase,
        title="M5 analytical waypoint review — stacked complex panes",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_directory", type=Path)
    options = parser.parse_args()
    analyze(options.output_directory)


if __name__ == "__main__":
    main()
