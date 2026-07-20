"""Render a blank, complex window canvas for path annotation."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import Rectangle

WINDOW_WIDTH_M = 2.60
WINDOW_HEIGHT_M = 2.20
FRAME_WIDTH_M = 0.10
MULLION_WIDTH_M = 0.075


def _add_bar(
    axes: Axes,
    *,
    x_m: float,
    y_m: float,
    width_m: float,
    height_m: float,
) -> None:
    axes.add_patch(
        Rectangle(
            (x_m, y_m),
            width_m,
            height_m,
            facecolor="#596269",
            edgecolor="#252b2f",
            linewidth=2.0,
            joinstyle="miter",
            zorder=3,
        )
    )


def _draw_window(axes: Axes) -> None:
    axes.add_patch(
        Rectangle(
            (0.0, 0.0),
            WINDOW_WIDTH_M,
            WINDOW_HEIGHT_M,
            facecolor="#eaf7fc",
            edgecolor="#252b2f",
            linewidth=5.0,
            joinstyle="miter",
            zorder=0,
        )
    )

    # Heavy exterior frame.
    _add_bar(
        axes,
        x_m=0.0,
        y_m=0.0,
        width_m=WINDOW_WIDTH_M,
        height_m=FRAME_WIDTH_M,
    )
    _add_bar(
        axes,
        x_m=0.0,
        y_m=WINDOW_HEIGHT_M - FRAME_WIDTH_M,
        width_m=WINDOW_WIDTH_M,
        height_m=FRAME_WIDTH_M,
    )
    _add_bar(
        axes,
        x_m=0.0,
        y_m=0.0,
        width_m=FRAME_WIDTH_M,
        height_m=WINDOW_HEIGHT_M,
    )
    _add_bar(
        axes,
        x_m=WINDOW_WIDTH_M - FRAME_WIDTH_M,
        y_m=0.0,
        width_m=FRAME_WIDTH_M,
        height_m=WINDOW_HEIGHT_M,
    )

    # Full-height unequal columns.
    for center_x_m in (0.78, 1.72):
        _add_bar(
            axes,
            x_m=center_x_m - MULLION_WIDTH_M / 2.0,
            y_m=FRAME_WIDTH_M,
            width_m=MULLION_WIDTH_M,
            height_m=WINDOW_HEIGHT_M - 2.0 * FRAME_WIDTH_M,
        )

    # A common upper transom creates three top lights.
    transom_y_m = 1.63
    _add_bar(
        axes,
        x_m=FRAME_WIDTH_M,
        y_m=transom_y_m - MULLION_WIDTH_M / 2.0,
        width_m=WINDOW_WIDTH_M - 2.0 * FRAME_WIDTH_M,
        height_m=MULLION_WIDTH_M,
    )

    # Lower dividers deliberately differ by column to provide complex regions.
    left_divider_y_m = 0.69
    _add_bar(
        axes,
        x_m=FRAME_WIDTH_M,
        y_m=left_divider_y_m - MULLION_WIDTH_M / 2.0,
        width_m=0.78 - FRAME_WIDTH_M,
        height_m=MULLION_WIDTH_M,
    )
    center_divider_y_m = 0.92
    _add_bar(
        axes,
        x_m=0.78 + MULLION_WIDTH_M / 2.0,
        y_m=center_divider_y_m - MULLION_WIDTH_M / 2.0,
        width_m=1.72 - 0.78 - MULLION_WIDTH_M,
        height_m=MULLION_WIDTH_M,
    )
    right_divider_y_m = 0.48
    _add_bar(
        axes,
        x_m=1.72 + MULLION_WIDTH_M / 2.0,
        y_m=right_divider_y_m - MULLION_WIDTH_M / 2.0,
        width_m=WINDOW_WIDTH_M - FRAME_WIDTH_M - 1.72 - MULLION_WIDTH_M / 2.0,
        height_m=MULLION_WIDTH_M,
    )

    # Slim glazing bars inside the broad central lower light.
    slim_bar_width_m = 0.035
    for center_x_m in (1.10, 1.40):
        _add_bar(
            axes,
            x_m=center_x_m - slim_bar_width_m / 2.0,
            y_m=FRAME_WIDTH_M,
            width_m=slim_bar_width_m,
            height_m=center_divider_y_m - FRAME_WIDTH_M,
        )


def render(output_path: Path) -> None:
    """Save four uncluttered window templates at the requested path."""
    figure, axes_grid = plt.subplots(2, 2, figsize=(15, 13), dpi=200)
    figure.patch.set_facecolor("white")
    margin_m = 0.10
    for axes in axes_grid.flat:
        axes.set_facecolor("white")
        _draw_window(axes)
        axes.set_xlim(-margin_m, WINDOW_WIDTH_M + margin_m)
        axes.set_ylim(-margin_m, WINDOW_HEIGHT_M + margin_m)
        axes.set_aspect("equal")
        axes.axis("off")
    figure.subplots_adjust(
        left=0.015,
        right=0.985,
        bottom=0.015,
        top=0.985,
        wspace=0.06,
        hspace=0.06,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(
        output_path,
        dpi=200,
        bbox_inches="tight",
        pad_inches=0.05,
        facecolor="white",
    )
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    render(options.output)


if __name__ == "__main__":
    main()
