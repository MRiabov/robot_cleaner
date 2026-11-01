"""Low-resolution watertight terrain meshes for ordinary Genesis CI."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir

import numpy as np
import trimesh

CI_TERRAIN_COLLISION_REPRESENTATION = "WATERTIGHT_HEIGHTFIELD_MESH"


def write_ci_heightfield_mesh(
    height_field: np.ndarray,
    *,
    horizontal_scale_m: float,
    vertical_scale_m: float,
    grid_size: int,
) -> tuple[Path, float]:
    """Sample a square field and cache its exact watertight mesh proxy."""
    field = np.asarray(height_field)
    if field.ndim != 2 or field.shape[0] != field.shape[1]:
        raise ValueError("GENESIS_CI_TERRAIN_GRID_NOT_SQUARE")
    if grid_size < 4:
        raise ValueError("GENESIS_CI_TERRAIN_GRID_TOO_SMALL")
    if field.shape[0] > grid_size:
        indices = np.linspace(0, field.shape[0] - 1, grid_size).astype(np.intp)
        bounded = np.ascontiguousarray(field[np.ix_(indices, indices)])
        effective_scale = horizontal_scale_m * ((field.shape[0] - 1) / (grid_size - 1))
    else:
        bounded = np.ascontiguousarray(field)
        effective_scale = horizontal_scale_m
    document = b"".join(
        (
            bounded.tobytes(),
            str(bounded.dtype).encode(),
            np.asarray(bounded.shape, dtype=np.int64).tobytes(),
            np.asarray((effective_scale, vertical_scale_m), dtype=np.float64).tobytes(),
        )
    )
    digest = sha256(document).hexdigest()
    path = Path(gettempdir()) / f"robot-cleaner-ci-terrain-{digest}.obj"
    if path.exists():
        return path, effective_scale
    mesh = _heightfield_mesh(bounded, effective_scale, vertical_scale_m)
    if not mesh.is_watertight:
        raise RuntimeError("GENESIS_CI_TERRAIN_MESH_NOT_WATERTIGHT")
    path.write_text(str(mesh.export(file_type="obj")), encoding="utf-8")
    return path, effective_scale


def crop_index_window(
    sample_count: int,
    origin_m: float,
    horizontal_scale_m: float,
    min_m: float,
    max_m: float,
) -> tuple[int, int]:
    """Return an inclusive [start, stop] sample index window covering [min,max].

    The window is expanded outward to whole samples so the cropped field fully
    contains the requested world-frame span, then clamped to the field extent.
    """
    if max_m < min_m:
        raise ValueError("GENESIS_TERRAIN_CROP_WINDOW_INVERTED")
    start = int(np.floor((min_m - origin_m) / horizontal_scale_m))
    stop = int(np.ceil((max_m - origin_m) / horizontal_scale_m))
    start = max(0, min(start, sample_count - 1))
    stop = max(start + 1, min(stop, sample_count - 1))
    return start, stop


def write_cropped_heightfield_mesh(
    height_field: np.ndarray,
    *,
    horizontal_scale_m: float,
    vertical_scale_m: float,
    origin_x_m: float,
    origin_y_m: float,
    bounds_xy_m: tuple[float, float, float, float],
) -> tuple[Path, tuple[float, float]]:
    """Cache a watertight collidable mesh cropped to a world-frame rectangle.

    ``bounds_xy_m`` is ``(min_x, min_y, max_x, max_y)`` in the job site frame.  The
    returned mesh preserves the field's exact samples inside the crop (no
    decimation, so collision is faithful) and the returned ``(x, y)`` origin is
    the world-frame position of the crop's first sample, to be added to the terrain
    ``pos`` z when placing the entity.
    """
    field = np.asarray(height_field)
    if field.ndim != 2:
        raise ValueError("GENESIS_TERRAIN_CROP_FIELD_NOT_2D")
    min_x_m, min_y_m, max_x_m, max_y_m = bounds_xy_m
    x_start, x_stop = crop_index_window(
        field.shape[0], origin_x_m, horizontal_scale_m, min_x_m, max_x_m
    )
    y_start, y_stop = crop_index_window(
        field.shape[1], origin_y_m, horizontal_scale_m, min_y_m, max_y_m
    )
    cropped = np.ascontiguousarray(field[x_start : x_stop + 1, y_start : y_stop + 1])
    document = b"".join(
        (
            b"cropped-v1",
            cropped.tobytes(),
            str(cropped.dtype).encode(),
            np.asarray(cropped.shape, dtype=np.int64).tobytes(),
            np.asarray(
                (horizontal_scale_m, vertical_scale_m), dtype=np.float64
            ).tobytes(),
        )
    )
    digest = sha256(document).hexdigest()
    path = Path(gettempdir()) / f"robot-cleaner-crop-terrain-{digest}.obj"
    crop_origin = (
        origin_x_m + x_start * horizontal_scale_m,
        origin_y_m + y_start * horizontal_scale_m,
    )
    if path.exists():
        return path, crop_origin
    mesh = _heightfield_mesh(cropped, horizontal_scale_m, vertical_scale_m)
    if not mesh.is_watertight:
        raise RuntimeError("GENESIS_TERRAIN_CROP_MESH_NOT_WATERTIGHT")
    path.write_text(str(mesh.export(file_type="obj")), encoding="utf-8")
    return path, crop_origin


def _heightfield_mesh(
    field: np.ndarray, horizontal_scale_m: float, vertical_scale_m: float
) -> trimesh.Trimesh:
    """Vectorize the top, bottom, and four edge face grids."""
    rows, columns = field.shape
    x, y = np.meshgrid(
        np.arange(rows, dtype=np.float32) * horizontal_scale_m,
        np.arange(columns, dtype=np.float32) * horizontal_scale_m,
        indexing="ij",
    )
    top = np.column_stack((x.ravel(), y.ravel(), field.ravel() * vertical_scale_m))
    bottom = top.copy()
    bottom[:, 2] = float(top[:, 2].min()) - 1.0
    vertices = np.concatenate((top, bottom))
    grid = np.arange(rows * columns, dtype=np.int64).reshape(rows, columns)
    a = grid[:-1, :-1].ravel()
    b = grid[1:, :-1].ravel()
    c = grid[:-1, 1:].ravel()
    d = grid[1:, 1:].ravel()
    top_faces = np.column_stack(
        (np.concatenate((a, c)), np.concatenate((b, b)), np.concatenate((c, d)))
    )
    offset = rows * columns
    bottom_faces = top_faces[:, ::-1] + offset
    boundaries = (
        grid[:, 0],
        grid[-1, :],
        grid[::-1, -1],
        grid[0, ::-1],
    )
    side_faces = []
    for job_site_edge in boundaries:
        start = job_site_edge[:-1]
        end = job_site_edge[1:]
        side_faces.extend(
            (
                np.column_stack((start, start + offset, end)),
                np.column_stack((end, start + offset, end + offset)),
            )
        )
    faces = np.concatenate((top_faces, bottom_faces, *side_faces))
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
