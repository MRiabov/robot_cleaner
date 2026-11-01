"""Contiguous numeric kernel for repeatable residential height fields."""

import numpy as np

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Point2D
from robot_cleaner.simulation.scene.features.terrain.models import (
    FrontageGroundProfile,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    SceneDifficulty,
)

TERRAIN_ORIGIN_M = -25.0
TERRAIN_HORIZONTAL_SCALE_M = 0.5
TERRAIN_VERTICAL_SCALE_M = 0.002
# The map is a rectangle, not a square: the street and the opposite row need
# about 20 m in front of the lot, while the deepest sampled rear garden puts the
# lot's rear edge at 55 m. A 50 m square stopped under the garden and left the
# far half of a deep lot over nothing.
TERRAIN_COLUMN_COUNT = 101
TERRAIN_ROW_COUNT = 165
_FLAT_RELIEF_CASES = frozenset(
    {"flat", "longitudinal-slope", "cross-slope", "cambered-drive"}
)


def terrain_height_samples(
    seed: int,
    difficulty: SceneDifficulty,
    house_translation: Point2D,
    terrain_case: str,
    *,
    frontage: FrontageGroundProfile | None = None,
    lot: Bounds3D | None = None,
    flat_footprints: tuple[Bounds3D, ...] = (),
) -> tuple[tuple[int, ...], ...]:
    """Evaluate the complete terrain lattice in contiguous numeric buffers.

    The lattice holds one continuous ground: the frontage ground rises from
    the road to the house pad everywhere inside the active lot, and soft relief
    is added only inside that lot and outside the hard footprints the scene
    declares. Every consumer reads the same samples, so the house, the
    hardscape, and the robot cannot be left on different datums.
    """
    x_axis_m = TERRAIN_ORIGIN_M + TERRAIN_HORIZONTAL_SCALE_M * np.arange(
        TERRAIN_COLUMN_COUNT, dtype=float
    )
    y_axis_m = TERRAIN_ORIGIN_M + TERRAIN_HORIZONTAL_SCALE_M * np.arange(
        TERRAIN_ROW_COUNT, dtype=float
    )
    x_m, y_m = np.meshgrid(x_axis_m, y_axis_m, indexing="ij")
    local_x_m = x_m - house_translation.x_m
    local_y_m = y_m - house_translation.y_m

    ground_m = _frontage_ground_array(frontage, x_m, y_m)
    flat_supported, distance_m = _supported_ground_arrays(x_m, y_m, flat_footprints)
    soft_ground_fade = np.minimum(distance_m / 5.0, 1.0)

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
    inside_lot_m = _inside_lot_scale(lot, x_m, y_m)
    height_m = np.where(
        flat_supported,
        ground_m,
        ground_m + (relief_m + terrain_case_height_m) * soft_ground_fade * inside_lot_m,
    )
    quantized = np.rint(height_m / TERRAIN_VERTICAL_SCALE_M).astype(np.int64)
    return tuple(tuple(row) for row in quantized.tolist())


def _frontage_ground_array(
    frontage: FrontageGroundProfile | None,
    x_m: np.ndarray,
    y_m: np.ndarray,
) -> np.ndarray:
    """Return the road-to-pad ground height for every lattice sample."""
    if frontage is None:
        return np.zeros_like(x_m)
    road_surface_m = np.where(
        y_m <= frontage.road_upper_edge_y_m, 0.0, frontage.road_surface_height_m
    )
    ramp_end_m = np.full_like(x_m, frontage.pad_apron_y_m)
    if frontage.entrance_corridor_x_min_m is not None:
        ramp_end_m = np.where(
            (x_m >= frontage.entrance_corridor_x_min_m)
            & (x_m <= frontage.entrance_corridor_x_max_m),
            frontage.house_pad_y_m,
            ramp_end_m,
        )
    fraction = np.clip(
        (y_m - frontage.apron_end_y_m) / (ramp_end_m - frontage.apron_end_y_m),
        0.0,
        1.0,
    )
    ramped_m = frontage.road_surface_height_m + fraction * (
        frontage.house_pad_height_m - frontage.road_surface_height_m
    )
    inside_lot = (x_m >= frontage.lot_minimum_x_m) & (x_m <= frontage.lot_maximum_x_m)
    return np.where(
        inside_lot,
        np.where(y_m <= frontage.apron_end_y_m, road_surface_m, ramped_m),
        0.0,
    )


def _inside_lot_scale(
    lot: Bounds3D | None, x_m: np.ndarray, y_m: np.ndarray
) -> np.ndarray:
    """Return one inside the active lot and zero on the surrounding context.

    The job site's relief is the property owner's ground; the street and the
    neighbours stay on the street datum. Letting relief run into their lots
    buried the visual context shells and trees that are placed at that datum.
    """
    if lot is None:
        return np.ones_like(x_m)
    return (
        (x_m >= lot.minimum.x_m)
        & (x_m <= lot.maximum.x_m)
        & (y_m >= lot.minimum.y_m)
        & (y_m <= lot.maximum.y_m)
    ).astype(float)


def _supported_ground_arrays(
    x_m: np.ndarray,
    y_m: np.ndarray,
    footprints: tuple[Bounds3D, ...],
) -> tuple[np.ndarray, np.ndarray]:
    """Return the flat hard-footprint mask and distance to the nearest one."""
    if not footprints:
        return np.zeros_like(x_m, dtype=bool), np.full_like(x_m, np.inf)
    # One lattice cell of margin: a query interpolates the four surrounding
    # samples, so a sample just outside a footprint would otherwise pull relief
    # through the wall it belongs to.
    margin_m = TERRAIN_HORIZONTAL_SCALE_M
    outside_x_m = np.stack(
        tuple(
            np.maximum(
                np.maximum(item.minimum.x_m - margin_m - x_m, 0.0),
                x_m - (item.maximum.x_m + margin_m),
            )
            for item in footprints
        )
    )
    outside_y_m = np.stack(
        tuple(
            np.maximum(
                np.maximum(item.minimum.y_m - margin_m - y_m, 0.0),
                y_m - (item.maximum.y_m + margin_m),
            )
            for item in footprints
        )
    )
    distance_m = np.min(np.hypot(outside_x_m, outside_y_m), axis=0)
    return distance_m <= 0.0, distance_m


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
