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
    column_weights: tuple[float, ...],
    row_weights: tuple[float, ...],
    mullion_width_m: float,
    transom_height_m: float,
) -> RectangularGrid:
    """Partition one clear opening from arbitrary positive row/column weights."""
    column_spans = _weighted_cell_spans(clear_width_m, mullion_width_m, column_weights)
    row_spans = _weighted_cell_spans(clear_height_m, transom_height_m, row_weights)
    column_centers, mullions = _cell_centers_and_members(
        clear_width_m, column_spans, mullion_width_m
    )
    row_centers, transoms = _cell_centers_and_members(
        clear_height_m, row_spans, transom_height_m
    )
    return RectangularGrid(
        cells=tuple(
            GridCell(
                row=row,
                column=column,
                center_u_m=column_centers[column],
                center_v_m=row_centers[row],
                width_m=column_spans[column],
                height_m=row_spans[row],
            )
            for row in range(len(row_spans))
            for column in range(len(column_spans))
        ),
        mullions=mullions,
        transoms=transoms,
    )


def window_grid_weights(variant: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Return bounded compositional weights for one scene arrangement family."""
    layouts = {
        "two-over-two": ((1.0, 1.0), (1.0, 1.0)),
        "three-light": ((1.0, 1.0, 1.0), (1.0,)),
        "picture-with-sidelights": ((0.22, 0.56, 0.22), (1.0,)),
        "four-light": ((1.0, 1.0, 1.0, 1.0), (1.0,)),
        "sash-two-part": ((1.0,), (0.52, 0.48)),
        "toplight-over-pair": ((1.0, 1.0), (0.74, 0.26)),
        "three-row": ((1.0, 1.0), (1.0, 1.0, 1.0)),
        "unequal-vertical-narrow-east": ((0.68, 0.32), (1.0,)),
        "unequal-vertical-narrow-west": ((0.32, 0.68), (1.0,)),
    }
    try:
        return layouts[variant]
    except KeyError as error:
        raise ValueError(f"O3_WINDOW_GRID_VARIANT_UNSUPPORTED:{variant}") from error


def _weighted_cell_spans(
    clear_span_m: float,
    member_span_m: float,
    weights: tuple[float, ...],
) -> tuple[float, ...]:
    if not weights or any(weight <= 0.0 for weight in weights):
        raise ValueError("O3_WINDOW_GRID_WEIGHTS_INVALID")
    available_span_m = clear_span_m - (len(weights) - 1) * member_span_m
    if available_span_m <= 0.0:
        raise ValueError("O3_WINDOW_GRID_CAPACITY_EXCEEDED")
    weight_total = sum(weights)
    return tuple(available_span_m * weight / weight_total for weight in weights)


def _cell_centers_and_members(
    clear_span_m: float,
    cell_spans_m: tuple[float, ...],
    member_span_m: float,
) -> tuple[tuple[float, ...], tuple[GridMember, ...]]:
    cursor_m = -clear_span_m / 2.0
    centers: list[float] = []
    members: list[GridMember] = []
    for index, cell_span_m in enumerate(cell_spans_m):
        centers.append(cursor_m + cell_span_m / 2.0)
        cursor_m += cell_span_m
        if index < len(cell_spans_m) - 1:
            members.append(
                GridMember(index=index, center_m=cursor_m + member_span_m / 2.0)
            )
            cursor_m += member_span_m
    if abs(cursor_m - clear_span_m / 2.0) > 1.0e-9:
        raise ValueError("O3_WINDOW_GRID_PARTITION_INCOMPLETE")
    return tuple(centers), tuple(members)
