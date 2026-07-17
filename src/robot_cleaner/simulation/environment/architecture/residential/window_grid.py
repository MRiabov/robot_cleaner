"""Exact rectangular pane/member grids for O3 window assemblies."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GridCell:
    row: int
    column: int
    center_u_m: float
    center_v_m: float
    width_m: float
    height_m: float


@dataclass(frozen=True)
class GridMember:
    index: int
    center_m: float


@dataclass(frozen=True)
class RectangularGrid:
    cells: tuple[GridCell, ...]
    mullions: tuple[GridMember, ...]
    transoms: tuple[GridMember, ...]


def rectangular_window_grid(
    clear_width_m: float,
    clear_height_m: float,
    *,
    variant: str,
    mullion_width_m: float,
    transom_height_m: float,
) -> RectangularGrid:
    """Partition the clear opening without pane/member overlap or gaps."""
    columns = 4 if variant == "four-light" else 2
    rows = 3 if variant == "three-row" else 2
    pane_width_m = (
        clear_width_m - (columns - 1) * mullion_width_m
    ) / columns
    pane_height_m = (
        clear_height_m - (rows - 1) * transom_height_m
    ) / rows
    if pane_width_m <= 0.0 or pane_height_m <= 0.0:
        raise ValueError("O3_WINDOW_GRID_CAPACITY_EXCEEDED")

    column_centers = _cell_centers(
        clear_width_m, pane_width_m, mullion_width_m, columns
    )
    row_centers = _cell_centers(
        clear_height_m, pane_height_m, transom_height_m, rows
    )
    return RectangularGrid(
        cells=tuple(
            GridCell(
                row=row,
                column=column,
                center_u_m=column_centers[column],
                center_v_m=row_centers[row],
                width_m=pane_width_m,
                height_m=pane_height_m,
            )
            for row in range(rows)
            for column in range(columns)
        ),
        mullions=_members(column_centers),
        transoms=_members(row_centers),
    )


def _cell_centers(
    clear_span_m: float, cell_span_m: float, member_span_m: float, count: int
) -> tuple[float, ...]:
    return tuple(
        -clear_span_m / 2.0
        + cell_span_m / 2.0
        + index * (cell_span_m + member_span_m)
        for index in range(count)
    )


def _members(centers: tuple[float, ...]) -> tuple[GridMember, ...]:
    return tuple(
        GridMember(index=index, center_m=(left + right) / 2.0)
        for index, (left, right) in enumerate(zip(centers, centers[1:]))
    )
