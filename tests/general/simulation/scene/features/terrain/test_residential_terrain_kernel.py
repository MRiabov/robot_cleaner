"""Exact-equivalence coverage for the residential terrain numeric kernel."""

from math import cos, sin

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.environment.residential.generation.site.access import (
    _is_flat_supported_region,
    _soft_ground_fade,
    _terrain_case_height,
)
from robot_cleaner.simulation.environment.residential.generation.site.terrain_kernel import (
    terrain_height_samples,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    EnvironmentDifficulty,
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


@pytest.mark.parametrize("terrain_case", _TERRAIN_CASES)
@pytest.mark.parametrize("difficulty", range(4))
@pytest.mark.parametrize(
    "translation",
    (Point2D(x_m=0.0, y_m=0.0), Point2D(x_m=-1.25, y_m=2.75)),
)
def test_vectorized_terrain_matches_the_scalar_contract_for_every_cell(
    terrain_case: str, difficulty: int, translation: Point2D
) -> None:
    """Vectorization must not change one deterministic quantized height sample."""
    seed = 83
    environment_difficulty = EnvironmentDifficulty(
        terrain=difficulty,
        access=1,
        occlusion=1,
        clutter=1,
        vehicle_proximity=1,
    )

    actual = terrain_height_samples(
        seed, environment_difficulty, translation, terrain_case
    )

    assert actual == _scalar_height_samples(
        seed, environment_difficulty, translation, terrain_case
    )


def _scalar_height_samples(
    seed: int,
    difficulty: EnvironmentDifficulty,
    translation: Point2D,
    terrain_case: str,
) -> tuple[tuple[int, ...], ...]:
    phase_x = (seed % 17) * 0.19
    phase_y = (seed % 23) * 0.13
    amplitude_m = difficulty.terrain * 0.012
    samples: list[tuple[int, ...]] = []
    for x_index in range(101):
        x_m = -25.0 + x_index * 0.5
        row: list[int] = []
        for y_index in range(101):
            y_m = -25.0 + y_index * 0.5
            if _is_flat_supported_region(x_m, y_m, translation):
                height_m = 0.0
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
                height_m = (
                    relief_m
                    + _terrain_case_height(
                        terrain_case, local_x_m, local_y_m, difficulty.terrain
                    )
                ) * _soft_ground_fade(local_x_m, local_y_m)
            row.append(round(height_m / 0.002))
        samples.append(tuple(row))
    return tuple(samples)
