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


def materialize_o1_terrain(
    profile: ResidentialTerrainProfile,
) -> HeightFieldTerrain:
    """Export the exact samples produced by the configured Genesis family."""
    gs = get_genesis_module(seed=profile.generation_seed)
    morph = o1_terrain_morph(gs, profile)
    # Genesis's pinned parser is the single source of the terrain samples that
    # its Terrain morph will use for visual and collision meshes.  We retain
    # only its simulator-neutral integer samples for policy-side queries.
    from genesis.utils.terrain import parse_terrain

    _, _, samples = parse_terrain(
        morph, gs.surfaces.Default(color=(0.70, 0.70, 0.70), double_sided=False)
    )
    rounded = np.rint(np.asarray(samples)).astype(np.int64)
    return HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=_ORIGIN_M[0],
        origin_y_m=_ORIGIN_M[1],
        horizontal_scale_m=_HORIZONTAL_SCALE_M,
        vertical_scale_m=_VERTICAL_SCALE_M,
        height_samples=tuple(tuple(int(value) for value in row) for row in rounded),
    )


def o1_terrain_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Map a neutral O1 terrain request to a validated Genesis terrain family."""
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
