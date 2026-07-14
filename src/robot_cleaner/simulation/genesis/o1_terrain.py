# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Pinned Genesis terrain-family materialization for O1 ground evidence."""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.domain.procedural_environment import (
    HeightFieldTerrain,
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.genesis.environment import get_genesis_module


O1_TERRAIN_ADAPTER_REVISION = "m8-o1-genesis-terrain-v1"
_ORIGIN_M = (-16.0, -16.0)
_SUBTERRAIN_SIZE_M = (8.0, 8.0)
_SUBTERRAIN_COUNT = (6, 6)
# 0.5 m is the current verified O1 support-query resolution.  It keeps the
# 56 m square terrain below Genesis's >50k-vertex SDF pre-processing limit;
# a denser terrain is not accepted until wheel/foot hazard requirements name
# and validate the corresponding sampling budget.
_HORIZONTAL_SCALE_M = 0.5
_VERTICAL_SCALE_M = 0.005
_CENTRAL_FLAT_PATCHES = frozenset({(2, 2), (2, 3), (3, 2), (3, 3)})
_GRADE_WORLD_MIN_X_M = -16.0
_GRADE_WORLD_WIDTH_M = 48.0
_GRADE_UPPER_PAD_DEPTH_M = 16.0


def materialize_o1_terrain(
    profile: ResidentialTerrainProfile,
) -> HeightFieldTerrain:
    """Export the exact samples produced by the configured Genesis family."""
    gs = get_genesis_module(seed=profile.generation_seed)
    morphs = o1_terrain_morphs(gs, profile)
    # Genesis's pinned parser is the single source of the terrain samples that
    # its Terrain morph will use for visual and collision meshes.  We retain
    # only its simulator-neutral integer samples for policy-side queries.
    from genesis.utils.terrain import parse_terrain

    surface = gs.surfaces.Default(color=(0.70, 0.70, 0.70), double_sided=False)
    if profile.frontage_grade_deg > 0.0:
        front_samples = _world_oriented_samples(parse_terrain(morphs[0], surface)[2])
        pad_samples = _world_oriented_samples(parse_terrain(morphs[1], surface)[2])
        rounded = np.concatenate(
            (
                front_samples[:, :-1]
                + round(float(morphs[0].pos[2]) / _VERTICAL_SCALE_M),
                pad_samples + round(float(morphs[1].pos[2]) / _VERTICAL_SCALE_M),
            ),
            axis=1,
        )
    else:
        rounded = np.rint(np.asarray(parse_terrain(morphs[0], surface)[2])).astype(
            np.int64
        )
    return HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=(
            _GRADE_WORLD_MIN_X_M if profile.frontage_grade_deg > 0.0 else _ORIGIN_M[0]
        ),
        origin_y_m=(
            _frontage_datums(profile)[0]
            if profile.frontage_grade_deg > 0.0
            else _ORIGIN_M[1]
        ),
        horizontal_scale_m=_HORIZONTAL_SCALE_M,
        vertical_scale_m=_VERTICAL_SCALE_M,
        height_samples=tuple(tuple(int(value) for value in row) for row in rounded),
    )


def o1_terrain_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Map a neutral O1 terrain request to a validated Genesis terrain family."""
    if profile.frontage_grade_deg > 0.0:
        return o1_terrain_morphs(gs, profile)[0]
    families, parameters = _genesis_family_selection(profile)
    return gs.morphs.Terrain(
        pos=(_ORIGIN_M[0], _ORIGIN_M[1], 0.0),
        n_subterrains=_SUBTERRAIN_COUNT,
        subterrain_size=_SUBTERRAIN_SIZE_M,
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types=families,
        subterrain_parameters=parameters,
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-"
            f"{profile.profile_id}-{profile.terrain_case}-{profile.generation_seed}"
        ),
    )


def o1_terrain_morphs(gs: Any, profile: ResidentialTerrainProfile) -> tuple[Any, ...]:
    """Return the actual Genesis terrain patches for one O1 scene.

    A graded site joins two exact built-in terrain outputs: a road-to-pad slope
    and a level upper pad. This keeps the house plumb without burying the rear
    foundation in a global slope. Stairs and retaining faces remain explicit
    scene geometry, as required for multi-valued residential transitions.
    """
    if profile.frontage_grade_deg <= 0.0:
        return (o1_terrain_morph(gs, profile),)
    front = _frontage_slope_morph(gs, profile)
    from genesis.utils.terrain import parse_terrain

    _, _, front_samples = parse_terrain(
        front, gs.surfaces.Default(color=(0.70, 0.70, 0.70), double_sided=False)
    )
    pad_height_m = float(np.asarray(front_samples)[-1, 0]) * _VERTICAL_SCALE_M + float(
        front.pos[2]
    )
    return (front, _frontage_pad_morph(gs, profile, pad_height_m))


def _frontage_slope_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    slope = float(np.tan(np.deg2rad(profile.frontage_grade_deg)))
    road_datum_y_m, house_pad_y_m, road_surface_height_m = _frontage_datums(profile)
    return gs.morphs.Terrain(
        pos=(
            _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
            road_datum_y_m,
            road_surface_height_m - _VERTICAL_SCALE_M,
        ),
        euler=(0.0, 0.0, 90.0),
        n_subterrains=(1, 1),
        subterrain_size=(
            house_pad_y_m - road_datum_y_m,
            _GRADE_WORLD_WIDTH_M,
        ),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="sloped_terrain",
        subterrain_parameters={"sloped_terrain": {"slope": slope}},
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-slope-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )


def _frontage_pad_morph(
    gs: Any, profile: ResidentialTerrainProfile, height_m: float
) -> Any:
    _, house_pad_y_m, _ = _frontage_datums(profile)
    return gs.morphs.Terrain(
        pos=(
            _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
            house_pad_y_m,
            height_m,
        ),
        euler=(0.0, 0.0, 90.0),
        n_subterrains=(1, 1),
        subterrain_size=(
            _GRADE_UPPER_PAD_DEPTH_M,
            _GRADE_WORLD_WIDTH_M,
        ),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="flat_terrain",
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-pad-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )


def _world_oriented_samples(samples: Any) -> np.ndarray:
    """Express a Z-rotated Genesis terrain in neutral X-major site samples."""
    return np.rint(np.asarray(samples)).astype(np.int64).T[::-1, :]


def _frontage_datums(profile: ResidentialTerrainProfile) -> tuple[float, float, float]:
    """Require compiled datums before materializing a grade-bearing terrain."""
    values = (
        profile.frontage_road_datum_y_m,
        profile.frontage_house_pad_datum_y_m,
        profile.frontage_road_surface_height_m,
    )
    if any(value is None for value in values):
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_DATUM")
    road_datum_y_m, house_pad_y_m, road_surface_height_m = values
    assert road_datum_y_m is not None
    assert house_pad_y_m is not None
    assert road_surface_height_m is not None
    grid_resolution_m = profile.frontage_grid_resolution_m
    if grid_resolution_m != _HORIZONTAL_SCALE_M:
        raise ValueError("O1_FRONTAGE_GRADE_GRID_RESOLUTION_MISMATCH")
    run_m = house_pad_y_m - road_datum_y_m
    if run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_GRID_RUN")
    nearest_grid_run_m = round(run_m / grid_resolution_m) * grid_resolution_m
    if not np.isclose(run_m, nearest_grid_run_m, atol=1e-9):
        raise ValueError("O1_FRONTAGE_GRADE_RUN_NOT_TERRAIN_GRID_ALIGNED")
    return road_datum_y_m, house_pad_y_m, road_surface_height_m


def _genesis_family_selection(
    profile: ResidentialTerrainProfile,
) -> tuple[list[list[str]], dict[str, dict[str, float]]]:
    """Keep support-critical centre patches flat while varying outer ground."""
    case_family = {
        "flat": "flat_terrain",
        "longitudinal-slope": "sloped_terrain",
        "cross-slope": "pyramid_sloped_terrain",
        "uneven-grass": "random_uniform_terrain",
        "gravel-dirt": "random_uniform_terrain",
        "cambered-drive": "pyramid_sloped_terrain",
        "mixed-edge": "wave_terrain",
    }.get(profile.terrain_case)
    if case_family is None:
        raise ValueError(f"O1_UNSUPPORTED_TERRAIN_CASE:{profile.terrain_case}")
    families = [
        [
            "flat_terrain" if (row, column) in _CENTRAL_FLAT_PATCHES else case_family
            for column in range(_SUBTERRAIN_COUNT[1])
        ]
        for row in range(_SUBTERRAIN_COUNT[0])
    ]
    if profile.terrain_case == "mixed-edge":
        families[0][0] = "random_uniform_terrain"
        families[0][-1] = "sloped_terrain"
        families[-1][0] = "wave_terrain"
        families[-1][-1] = "pyramid_sloped_terrain"
    amplitude_m = max(profile.difficulty, 1) * 0.015
    return families, {
        "sloped_terrain": {"slope": amplitude_m},
        "pyramid_sloped_terrain": {"slope": amplitude_m},
        "random_uniform_terrain": {
            "min_height": -amplitude_m,
            "max_height": amplitude_m,
            "step": _VERTICAL_SCALE_M,
            "downsampled_scale": 0.5,
        },
        "wave_terrain": {"num_waves": 2.0, "amplitude": amplitude_m},
    }
