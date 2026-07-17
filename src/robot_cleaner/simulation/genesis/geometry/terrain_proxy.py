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
    payload = b"".join(
        (
            bounded.tobytes(),
            str(bounded.dtype).encode(),
            np.asarray(bounded.shape, dtype=np.int64).tobytes(),
            np.asarray((effective_scale, vertical_scale_m), dtype=np.float64).tobytes(),
        )
    )
    digest = sha256(payload).hexdigest()
    path = Path(gettempdir()) / f"robot-cleaner-ci-terrain-{digest}.obj"
    if path.exists():
        return path, effective_scale
    mesh = _heightfield_mesh(bounded, effective_scale, vertical_scale_m)
    if not mesh.is_watertight:
        raise RuntimeError("GENESIS_CI_TERRAIN_MESH_NOT_WATERTIGHT")
    path.write_text(str(mesh.export(file_type="obj")), encoding="utf-8")
    return path, effective_scale


def _heightfield_mesh(
    field: np.ndarray, horizontal_scale_m: float, vertical_scale_m: float
) -> trimesh.Trimesh:
    """Vectorize the top, bottom, and four boundary face grids."""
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
    for boundary in boundaries:
        start = boundary[:-1]
        end = boundary[1:]
        side_faces.extend(
            (
                np.column_stack((start, start + offset, end)),
                np.column_stack((end, start + offset, end + offset)),
            )
        )
    faces = np.concatenate((top_faces, bottom_faces, *side_faces))
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
