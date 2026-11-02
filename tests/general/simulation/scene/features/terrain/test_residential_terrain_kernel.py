"""Exact-equivalence coverage for the residential terrain numeric kernel."""

from math import cos, sin

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Point2D, Vec3
from robot_cleaner.simulation.scene.features.terrain.models import (
    FrontageGroundProfile,
)
from robot_cleaner.simulation.scene.features.terrain.terrain_kernel import (
    TERRAIN_COLUMN_COUNT,
    TERRAIN_HORIZONTAL_SCALE_M,
    TERRAIN_ORIGIN_M,
    TERRAIN_ROW_COUNT,
    TERRAIN_VERTICAL_SCALE_M,
    terrain_height_samples,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    SceneDifficulty,
)

_TERRAIN_CASES = (
    "flat",
    "longitudinal-slope",
    "cross-slope",
    "uneven-grass",
    "gravel-dirt",
    "cambered-drive",
    "mixed-edge",
)


def _bounds(
    minimum_x_m: float, minimum_y_m: float, maximum_x_m: float, maximum_y_m: float
) -> Bounds3D:
    return Bounds3D(
        minimum=Vec3(x_m=minimum_x_m, y_m=minimum_y_m, z_m=0.0),
        maximum=Vec3(x_m=maximum_x_m, y_m=maximum_y_m, z_m=1.0),
    )


_FRONTAGE = FrontageGroundProfile(
    lot_minimum_x_m=-0.5,
    lot_maximum_x_m=12.0,
    road_upper_edge_y_m=-1.5,
    apron_end_y_m=0.0,
    house_pad_y_m=7.5,
    pad_apron_y_m=7.5,
    road_surface_height_m=0.1,
    house_pad_height_m=-0.6,
)

_FOOTPRINTS = (
    _bounds(-25.0, -25.0, 25.0, 0.6),
    _bounds(0.8, 0.4, 5.2, 7.1),
    _bounds(4.8, 6.4, 6.1, 8.1),
    _bounds(-1.0, 7.5, 13.0, 13.5),
)


@pytest.mark.parametrize("terrain_case", _TERRAIN_CASES)
@pytest.mark.parametrize("difficulty", range(4))
@pytest.mark.parametrize(
    "translation",
    (Point2D(x_m=0.0, y_m=0.0), Point2D(x_m=-1.25, y_m=2.75)),
)
@pytest.mark.parametrize("frontage", (None, _FRONTAGE))
def test_vectorized_terrain_matches_the_scalar_contract_for_every_cell(
    terrain_case: str,
    difficulty: int,
    translation: Point2D,
    frontage: FrontageGroundProfile | None,
) -> None:
    """Vectorization must not change one deterministic quantized height sample."""
    seed = 83
    environment_difficulty = SceneDifficulty(
        terrain=difficulty,
        access=1,
        occlusion=1,
        clutter=1,
        vehicle_proximity=1,
    )

    actual = terrain_height_samples(
        seed,
        environment_difficulty,
        translation,
        terrain_case,
        frontage=frontage,
        flat_footprints=_FOOTPRINTS,
    )

    assert actual == _scalar_height_samples(
        seed, environment_difficulty, translation, terrain_case, frontage
    )


def _scalar_height_samples(
    seed: int,
    difficulty: SceneDifficulty,
    translation: Point2D,
    terrain_case: str,
    frontage: FrontageGroundProfile | None,
) -> tuple[tuple[int, ...], ...]:
    phase_x = (seed % 17) * 0.19
    phase_y = (seed % 23) * 0.13
    amplitude_m = difficulty.terrain * 0.012
    samples: list[tuple[int, ...]] = []
    for x_index in range(TERRAIN_COLUMN_COUNT):
        x_m = TERRAIN_ORIGIN_M + x_index * TERRAIN_HORIZONTAL_SCALE_M
        row: list[int] = []
        for y_index in range(TERRAIN_ROW_COUNT):
            y_m = TERRAIN_ORIGIN_M + y_index * TERRAIN_HORIZONTAL_SCALE_M
            ground_m = 0.0 if frontage is None else frontage.height_at_m(x_m, y_m)
            distance_m = min(
                _distance_to_rectangle(x_m, y_m, footprint) for footprint in _FOOTPRINTS
            )
            if distance_m <= 0.0:
                height_m = ground_m
            else:
                local_x_m = x_m - translation.x_m
                local_y_m = y_m - translation.y_m
                undulation = (
                    0.5
                    + 0.3 * sin(x_m * 0.7 + phase_x)
                    + 0.2 * cos(y_m * 0.55 + phase_y)
                )
                relief_m = (
                    0.0
                    if terrain_case
                    in {"flat", "longitudinal-slope", "cross-slope", "cambered-drive"}
                    else max(0.0, amplitude_m * 3.0 * undulation)
                )
                height_m = ground_m + (
                    relief_m
                    + _terrain_case_height(
                        terrain_case, local_x_m, local_y_m, difficulty.terrain
                    )
                ) * min(distance_m / 5.0, 1.0)
            row.append(round(height_m / TERRAIN_VERTICAL_SCALE_M))
        samples.append(tuple(row))
    return tuple(samples)


def _distance_to_rectangle(x_m: float, y_m: float, footprint: Bounds3D) -> float:
    margin_m = 0.5
    outside_x_m = max(
        footprint.minimum.x_m - margin_m - x_m,
        0.0,
        x_m - (footprint.maximum.x_m + margin_m),
    )
    outside_y_m = max(
        footprint.minimum.y_m - margin_m - y_m,
        0.0,
        y_m - (footprint.maximum.y_m + margin_m),
    )
    return (outside_x_m**2 + outside_y_m**2) ** 0.5


def _terrain_case_height(case: str, x_m: float, y_m: float, difficulty: int) -> float:
    scale = max(difficulty, 1) * 0.03
    if case == "longitudinal-slope":
        return max(y_m - 0.6, 0.0) * scale
    if case == "cross-slope":
        return max(x_m + 10.0, 0.0) * scale
    if case == "uneven-grass":
        return scale * 2.5 * (0.5 + 0.5 * sin(x_m * 1.7) * cos(y_m * 1.3))
    if case == "gravel-dirt":
        return scale * (0.5 + abs(sin(x_m * 2.1 + y_m * 0.8)))
    if case == "cambered-drive":
        return scale * 2.0 * min(abs(x_m - 3.0) / 4.0, 1.0)
    if case == "mixed-edge":
        return (
            scale
            * 2.0
            * (
                0.2 * sin((x_m + y_m) * 0.9)
                + (0.45 if x_m < -2.0 or y_m > 14.0 else 0.0)
            )
        )
    return 0.0
