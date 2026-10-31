"""Contiguous numeric kernel for deterministic residential height fields."""

import numpy as np

from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    EnvironmentDifficulty,
)

TERRAIN_ORIGIN_M = -25.0
TERRAIN_HORIZONTAL_SCALE_M = 0.5
TERRAIN_VERTICAL_SCALE_M = 0.002
_TERRAIN_SAMPLE_COUNT = 101
_FLAT_RELIEF_CASES = frozenset(
    {"flat", "longitudinal-slope", "cross-slope", "cambered-drive"}
)
_SUPPORTED_RECTANGLES = np.asarray(
    (
        (-100.0, -100.0, 100.0, 0.6),
        (0.8, 0.4, 5.2, 7.1),
        (4.8, 6.4, 6.1, 8.1),
        (0.8, 7.5, 11.2, 13.5),
    ),
    dtype=float,
)


def terrain_height_samples(
    seed: int,
    difficulty: EnvironmentDifficulty,
    house_translation: Point2D,
    terrain_case: str,
) -> tuple[tuple[int, ...], ...]:
    """Evaluate the complete terrain lattice in contiguous numeric buffers."""
    axis_m = TERRAIN_ORIGIN_M + TERRAIN_HORIZONTAL_SCALE_M * np.arange(
        _TERRAIN_SAMPLE_COUNT, dtype=float
    )
    x_m, y_m = np.meshgrid(axis_m, axis_m, indexing="ij")
    local_x_m = x_m - house_translation.x_m
    local_y_m = y_m - house_translation.y_m

    rectangles = _SUPPORTED_RECTANGLES[:, :, None, None]
    outside_x_m = np.maximum(
        np.maximum(rectangles[:, 0] - local_x_m, 0.0),
        local_x_m - rectangles[:, 2],
    )
    outside_y_m = np.maximum(
        np.maximum(rectangles[:, 1] - local_y_m, 0.0),
        local_y_m - rectangles[:, 3],
    )
    distance_m = np.min(np.hypot(outside_x_m, outside_y_m), axis=0)
    soft_ground_fade = np.minimum(distance_m / 5.0, 1.0)
    flat_supported = (
        (local_y_m <= 0.6)
        | (
            (0.8 <= local_x_m)
            & (local_x_m <= 5.2)
            & (0.4 <= local_y_m)
            & (local_y_m <= 7.1)
        )
        | (
            (4.8 <= local_x_m)
            & (local_x_m <= 6.1)
            & (6.4 <= local_y_m)
            & (local_y_m <= 8.1)
        )
        | (
            (0.8 <= local_x_m)
            & (local_x_m <= 11.2)
            & (7.5 <= local_y_m)
            & (local_y_m <= 13.5)
        )
    )

    relief_m = np.zeros_like(x_m)
    if terrain_case not in _FLAT_RELIEF_CASES:
        undulation = (
            0.5
            + 0.3 * np.sin(x_m * 0.7 + (seed % 17) * 0.19)
            + 0.2 * np.cos(y_m * 0.55 + (seed % 23) * 0.13)
        )
        relief_m = np.maximum(0.0, difficulty.terrain * 0.036 * undulation)
    terrain_case_height_m = _terrain_case_height_array(
        terrain_case, local_x_m, local_y_m, difficulty.terrain
    )
    height_m = np.where(
        flat_supported,
        0.0,
        (relief_m + terrain_case_height_m) * soft_ground_fade,
    )
    quantized = np.rint(height_m / TERRAIN_VERTICAL_SCALE_M).astype(np.int64)
    return tuple(tuple(row) for row in quantized.tolist())


def _terrain_case_height_array(
    terrain_case: str,
    x_m: np.ndarray,
    y_m: np.ndarray,
    difficulty: int,
) -> np.ndarray:
    """Return one terrain-family height matrix without scalar cell dispatch."""
    scale = max(difficulty, 1) * 0.03
    if terrain_case == "longitudinal-slope":
        return np.maximum(y_m - 0.6, 0.0) * scale
    if terrain_case == "cross-slope":
        return np.maximum(x_m + 10.0, 0.0) * scale
    if terrain_case == "uneven-grass":
        return scale * 2.5 * (0.5 + 0.5 * np.sin(x_m * 1.7) * np.cos(y_m * 1.3))
    if terrain_case == "gravel-dirt":
        return scale * (0.5 + np.abs(np.sin(x_m * 2.1 + y_m * 0.8)))
    if terrain_case == "cambered-drive":
        return scale * 2.0 * np.minimum(np.abs(x_m - 3.0) / 4.0, 1.0)
    if terrain_case == "mixed-edge":
        return (
            scale
            * 2.0
            * (
                0.2 * np.sin((x_m + y_m) * 0.9)
                + np.where((x_m < -2.0) | (y_m > 14.0), 0.45, 0.0)
            )
        )
    return np.zeros_like(x_m)
