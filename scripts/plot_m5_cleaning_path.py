"""Plot the M5 top-first cleaning path without initializing Genesis."""

from __future__ import annotations

import argparse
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


def _review_window() -> WindowGeometry:
    """Return the exact two-panel geometry used by the M5 review contract."""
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


def _draw_window(ax: Axes, window: WindowGeometry) -> None:
    for panel in window.panels:
        ax.add_patch(
            Rectangle(
                (panel.lower_x_m, panel.lower_y_m),
                panel.width_m,
                panel.height_m,
                facecolor="#eaf5fb",
                edgecolor="#24536b",
                linewidth=1.8,
                zorder=0,
            )
        )
    for member in window.exterior_members:
        ax.add_patch(
            Rectangle(
                (member.lower_x_m, 0.0),
                member.upper_x_m - member.lower_x_m,
                window.height_m,
                facecolor="#58646b",
                edgecolor="#30383c",
                linewidth=1.0,
                zorder=1,
            )
        )
    ax.axhline(
        window.height_m * 0.20,
        color="#8b5a2b",
        linestyle="--",
        linewidth=1.2,
        alpha=0.85,
        zorder=2,
    )
    ax.set_xlim(-0.06, window.width_m + 0.06)
    ax.set_ylim(-0.05, window.height_m + 0.07)
    ax.set_aspect("equal")
    ax.set_xlabel("window-local x (m)")
    ax.set_ylabel("height (m)")
    ax.grid(color="#ffffff", linewidth=0.8, alpha=0.9)


def _draw_strokes(
    ax: Axes,
    strokes: tuple[CleaningStroke, ...],
    *,
    color: str,
) -> None:
    for order, stroke in enumerate(strokes, start=1):
        alpha = 0.48 + 0.52 * order / len(strokes)
        ax.plot(
            (stroke.start.x_m, stroke.end.x_m),
            (stroke.start.y_m, stroke.end.y_m),
            color=color,
            linewidth=2.2,
            alpha=alpha,
            solid_capstyle="round",
            zorder=3,
        )
        if order == 1:
            ax.plot(
                stroke.start.x_m,
                stroke.start.y_m,
                marker="o",
                markersize=5,
                markerfacecolor="white",
                markeredgecolor=color,
                zorder=4,
            )


def plot_cleaning_path(output_path: Path) -> None:
    """Plot each ordered phase of the implemented top-first policy."""
    window = _review_window()
    plan = TopFirstWindowPlanner(
        brush_width_m=BRUSH_WIDTH_M,
        brush_height_m=BRUSH_HEIGHT_M,
    ).plan(window)
    phase_specs = (
        (
            CleaningStrokePhase.TOP_CONDITIONING,
            "1 — Condition the entire top first",
            "5 alternating sweeps per pane",
            "#1261a0",
        ),
        (
            CleaningStrokePhase.TOP_ZIGZAG,
            "2 — Add water with 25 cm zigzags",
            "up-right and back, pane by pane",
            "#00a087",
        ),
        (
            CleaningStrokePhase.PANEL_TOP_REINFORCEMENT,
            "3 — Reinforce each pane top",
            "2 extra passes before descending",
            "#e17c05",
        ),
        (
            CleaningStrokePhase.DESCENDING_BODY,
            "4 — Descend in broad bands",
            "50–75 cm strokes; upper band completes first",
            "#7b2cbf",
        ),
    )

    figure, axes = plt.subplots(1, 4, figsize=(15.5, 5.9), sharex=True, sharey=True)
    for ax, (phase, title, subtitle, color) in zip(axes, phase_specs, strict=True):
        _draw_window(ax, window)
        phase_strokes = tuple(
            stroke for stroke in plan.strokes if stroke.phase is phase
        )
        _draw_strokes(ax, phase_strokes, color=color)
        ax.set_title(f"{title}\n{subtitle}", fontsize=10.5, pad=10)

    axes[0].text(
        0.02,
        window.height_m * 0.20 - 0.035,
        "bottom 20% may remain only if unreachable",
        color="#70451f",
        fontsize=8.2,
        va="top",
    )
    figure.suptitle(
        "M5 deterministic window-cleaning path — actual planner output\n"
        "350 mm brush; strokes never cross the mullion; phases execute left to right",
        fontsize=14,
        y=1.02,
    )
    figure.text(
        0.5,
        0.015,
        "Circles mark the first stroke start in each phase. "
        "Fainter lines execute earlier; darker lines execute later. "
        "The dashed line marks the 80% coverage fallback, not a normal stopping target.",
        ha="center",
        fontsize=9,
    )
    figure.tight_layout(rect=(0.0, 0.055, 1.0, 0.96))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    plot_cleaning_path(options.output)


if __name__ == "__main__":
    main()
