# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Pinned Genesis terrain-family materialization for O1 ground evidence."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from robot_cleaner.domain.procedural_environment import (
    HeightFieldTerrain,
    ResidentialTerrainProfile,
    SceneObject,
)
from robot_cleaner.simulation.genesis.environment import get_genesis_module


# v2 changes both the road-footprint composition and graded-slope calibration.
# Genesis uses the morph name in its terrain cache path, so this revision bump
# is required to prevent old raw samples from being reused as new terrain.
O1_TERRAIN_ADAPTER_REVISION = "m8-o1-genesis-terrain-v4"
_ORIGIN_M = (-16.0, -16.0)
_SUBTERRAIN_SIZE_M = (8.0, 8.0)
_SUBTERRAIN_COUNT = (6, 6)
# 0.25 m is the current verified O1 support-query resolution. It aligns every
# sampled road half-width (the topology uses 0.5 m increments) and keeps the
# 48 m square terrain at 193² vertices, below Genesis's >50k-vertex SDF
# pre-processing limit. A denser terrain is not accepted until wheel/foot
# hazard requirements name and validate the corresponding sampling budget.
_HORIZONTAL_SCALE_M = 0.25
_VERTICAL_SCALE_M = 0.005
_CENTRAL_FLAT_PATCHES = frozenset({(2, 2), (2, 3), (3, 2), (3, 3)})
_GRADE_WORLD_MIN_X_M = -16.0
_GRADE_WORLD_WIDTH_M = 48.0
_GRADE_LOWER_PAD_DEPTH_M = 16.0
_GRADE_UPPER_PAD_DEPTH_M = 16.0


def materialize_o1_terrain(
    profile: ResidentialTerrainProfile,
    controlled_objects: Sequence[SceneObject] = (),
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
        samples = tuple(
            _world_oriented_samples(parse_terrain(morph, surface)[2])
            for morph in morphs
        )
        offsets = tuple(
            round(float(morph.pos[2]) / _VERTICAL_SCALE_M) for morph in morphs
        )
        non_terminal_samples = tuple(
            sample[:, :-1] + offset
            for sample, offset in zip(samples[:-1], offsets[:-1], strict=True)
        )
        rounded = np.concatenate(
            (*non_terminal_samples, samples[-1] + offsets[-1]),
            axis=1,
        )
        if controlled_objects:
            rounded = _compile_frontage_height_map(
                gs, profile, rounded, controlled_objects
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
            _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
            if profile.frontage_grade_deg > 0.0
            else _ORIGIN_M[1]
        ),
        horizontal_scale_m=_HORIZONTAL_SCALE_M,
        vertical_scale_m=_VERTICAL_SCALE_M,
        height_samples=tuple(tuple(int(value) for value in row) for row in rounded),
    )


def _compile_frontage_height_map(
    gs: Any,
    profile: ResidentialTerrainProfile,
    base_samples: np.ndarray,
    controlled_objects: Sequence[SceneObject],
) -> np.ndarray:
    """Compile one authoritative height map from native and custom-height zones.

    Genesis supplies the seeded random-uniform samples for unpaved terrain.
    The site compiler, rather than random noise, owns every height that must
    join to a road, hardscape, foundation, stair, or retaining assembly. The
    returned array is the sole terrain source for visual and rigid evidence.
    """
    from genesis.utils.terrain import parse_terrain

    origin_y_m = _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
    relief = np.zeros(base_samples.shape, dtype=np.int64)
    x_m = _GRADE_WORLD_MIN_X_M + np.arange(base_samples.shape[0]) * _HORIZONTAL_SCALE_M
    y_m = origin_y_m + np.arange(base_samples.shape[1]) * _HORIZONTAL_SCALE_M
    grid_x_m, grid_y_m = np.meshgrid(x_m, y_m, indexing="ij")

    def add_native_tile(
        terrain_type: str,
        parameters: dict[str, dict[str, float]],
        *,
        x_min_m: float,
        y_min_m: float,
        size_m: float,
        name_suffix: str,
    ) -> None:
        """Blend one bounded Genesis relief region into the compiled terrain."""
        morph = gs.morphs.Terrain(
            pos=(x_min_m, y_min_m, 0.0),
            n_subterrains=(1, 1),
            subterrain_size=(size_m, size_m),
            horizontal_scale=_HORIZONTAL_SCALE_M,
            vertical_scale=_VERTICAL_SCALE_M,
            subterrain_types=terrain_type,
            subterrain_parameters=parameters,
            # `randomize=False` resets NumPy to zero for every native tile,
            # which makes a nominally random lawn identical for every seed.
            # The Genesis module is seeded from the profile before this call,
            # so this remains reproducible while varying across environments.
            randomize=True,
            name=(
                f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-relief-"
                f"{name_suffix}-{profile.frontage_grade_case}-{profile.generation_seed}"
            ),
        )
        samples = np.rint(
            np.asarray(
                parse_terrain(
                    morph,
                    gs.surfaces.Default(color=(0.70, 0.70, 0.70), double_sided=False),
                )[2]
            )
        ).astype(np.int64)
        # The boundary is a one-metre fade between two Genesis-generated
        # fields. It removes a vertical lawn seam; engineered support zones
        # are separately masked below and remain exactly flat.
        edge_samples = 4
        x_weight = np.minimum(
            np.minimum(np.arange(samples.shape[0]), np.arange(samples.shape[0])[::-1])
            / edge_samples,
            1.0,
        )
        y_weight = np.minimum(
            np.minimum(np.arange(samples.shape[1]), np.arange(samples.shape[1])[::-1])
            / edge_samples,
            1.0,
        )
        samples = np.rint(samples * np.minimum.outer(x_weight, y_weight)).astype(
            np.int64
        )
        x_index = round((x_min_m - _GRADE_WORLD_MIN_X_M) / _HORIZONTAL_SCALE_M)
        y_index = round((y_min_m - origin_y_m) / _HORIZONTAL_SCALE_M)
        x_end = x_index + samples.shape[0]
        y_end = y_index + samples.shape[1]
        terrain_row_count = len(relief)
        terrain_column_count = len(relief[0])
        if (
            x_index < 0
            or y_index < 0
            or x_end > terrain_row_count
            or y_end > terrain_column_count
        ):
            raise RuntimeError("O1_FRONTAGE_RELIEF_TILE_OUT_OF_BOUNDS")
        relief[x_index:x_end, y_index:y_end] += samples

    foundation = next(
        item
        for item in controlled_objects
        if item.semantic_id == "house.foundation.plinth"
    )
    road = next(item for item in controlled_objects if item.semantic_id == "site.road")
    # These terrain regions start against actual road/site boundaries and end
    # underneath the driveway, stairs, or foundation masks. They therefore
    # read as rough lawn regions rather than free-standing decorative squares.
    add_native_tile(
        "random_uniform_terrain",
        {
            "random_uniform_terrain": {
                # The primary lawn is deliberately more difficult than the
                # secondary lawn: frequent 75 cm-scale variations make route
                # and stabilisation policy observe terrain rather than a
                # decorative sinusoid.
                "min_height": -0.12,
                "max_height": 0.12,
                "step": _VERTICAL_SCALE_M,
                "downsampled_scale": 0.75,
            }
        },
        x_min_m=road.geometry.world_bounds.minimum.x_m,
        y_min_m=road.geometry.world_bounds.maximum.y_m,
        # Six metres stays below the pinned renderer's practical irregular
        # height-field build limit; the lawn boundary placement above means it
        # still occupies a real garden region rather than a decorative island.
        size_m=6.0,
        name_suffix="rugged-west-lawn",
    )
    add_native_tile(
        "random_uniform_terrain",
        {
            "random_uniform_terrain": {
                "min_height": -0.06,
                "max_height": 0.06,
                "step": _VERTICAL_SCALE_M,
                "downsampled_scale": 0.5,
            }
        },
        x_min_m=foundation.geometry.world_bounds.maximum.x_m,
        y_min_m=road.geometry.world_bounds.maximum.y_m,
        size_m=4.0,
        name_suffix="broken-east-lawn",
    )
    # `base_samples` holds the purposefully compiled road/pad/slope/stair
    # underlay values. Copy it explicitly as the custom-height layer, then
    # expose native relief only where no named built support owns the height.
    custom_height_samples = base_samples.copy()
    custom_height_mask = np.zeros(base_samples.shape, dtype=bool)
    for item in controlled_objects:
        if not (
            item.semantic_id
            in {
                "site.road",
                "site.footpath",
                "site.kerb",
                "site.driveway.crossing",
                "terrain.driveway",
                "terrain.entrance-path",
                "house.foundation.plinth",
            }
            or item.semantic_id.startswith("site.grade.")
        ):
            continue
        bounds = item.geometry.world_bounds
        margin_m = 0.25
        custom_height_mask |= (
            (grid_x_m >= bounds.minimum.x_m - margin_m)
            & (grid_x_m <= bounds.maximum.x_m + margin_m)
            & (grid_y_m >= bounds.minimum.y_m - margin_m)
            & (grid_y_m <= bounds.maximum.y_m + margin_m)
        )
    natural_height_samples = base_samples + relief
    return np.where(
        custom_height_mask,
        custom_height_samples,
        natural_height_samples,
    ).astype(np.int64)


def o1_terrain_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Map a neutral O1 terrain request to a validated Genesis terrain family."""
    if profile.frontage_grade_deg > 0.0:
        return o1_terrain_morphs(gs, profile)[
            3 if profile.frontage_transition == "terraces-retaining-stairs" else 2
        ]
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

    A graded site joins exact built-in lower-ground, road-underlay, exposed
    road-to-pad slope, and level upper-pad outputs. The road slab alone owns
    its visible footprint: the underlay stops at its underside and the slope
    begins beyond its upper edge. This keeps the house plumb without burying
    the rear foundation in a global slope. Stairs and retaining faces remain
    explicit scene geometry, as required for multi-valued transitions.
    """
    if profile.frontage_grade_deg <= 0.0:
        return (o1_terrain_morph(gs, profile),)
    front = _frontage_slope_morph(gs, profile)
    _, _, road_height_m, _, _, _ = _frontage_datums(profile)
    # The slope morph is rotated into the world frontage frame.  Its raw
    # height-field array therefore cannot be indexed as though the final row
    # were the house pad: doing so detached the native upper pad from the
    # compiler-owned foundation datum.  Bind that pad to the exact declared
    # road-to-house elevation instead.
    if profile.frontage_target_rise_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_TARGET_RISE")
    pad_height_m = road_height_m + profile.frontage_target_rise_m
    if profile.frontage_transition == "terraces-retaining-stairs":
        # The steep terrain is level below the explicit stairs and retaining
        # faces, but the plumb upper pad remains at the same declared datum.
        pass
    shared = (
        _frontage_lower_pad_morph(gs, profile),
        _frontage_road_underlay_morph(gs, profile),
    )
    if profile.frontage_transition == "terraces-retaining-stairs":
        return (
            *shared,
            _frontage_lower_apron_morph(gs, profile),
            front,
            _frontage_pad_morph(gs, profile, pad_height_m),
        )
    return (*shared, front, _frontage_pad_morph(gs, profile, pad_height_m))


def _frontage_lower_pad_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Provide level ground ending at, but never inside, the road slab."""
    _, _, _, road_lower_edge_y_m, _, road_base_height_m = _frontage_datums(profile)
    return gs.morphs.Terrain(
        pos=(
            _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
            road_lower_edge_y_m - _GRADE_LOWER_PAD_DEPTH_M,
            road_base_height_m,
        ),
        euler=(0.0, 0.0, 90.0),
        n_subterrains=(1, 1),
        subterrain_size=(_GRADE_LOWER_PAD_DEPTH_M, _GRADE_WORLD_WIDTH_M),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="flat_terrain",
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-lower-pad-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )


def _frontage_road_underlay_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Fill the road's query band at its underside without z-fighting its top."""
    (
        _,
        _,
        _,
        road_lower_edge_y_m,
        road_upper_edge_y_m,
        road_base_height_m,
    ) = _frontage_datums(profile)
    return gs.morphs.Terrain(
        pos=(
            _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
            road_lower_edge_y_m,
            road_base_height_m,
        ),
        euler=(0.0, 0.0, 90.0),
        n_subterrains=(1, 1),
        subterrain_size=(
            road_upper_edge_y_m - road_lower_edge_y_m,
            _GRADE_WORLD_WIDTH_M,
        ),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="flat_terrain",
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-road-underlay-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )


def _frontage_lower_apron_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Keep the declared low drive apron level before the steep stair climb."""
    _, _, road_surface_height_m, _, road_upper_edge_y_m, _ = _frontage_datums(profile)
    access_start_y_m = _frontage_access_start_y_m(profile)
    if access_start_y_m <= road_upper_edge_y_m:
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_APRON_RUN")
    return gs.morphs.Terrain(
        pos=(
            _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
            road_upper_edge_y_m,
            road_surface_height_m - _VERTICAL_SCALE_M,
        ),
        euler=(0.0, 0.0, 90.0),
        n_subterrains=(1, 1),
        subterrain_size=(
            access_start_y_m - road_upper_edge_y_m,
            _GRADE_WORLD_WIDTH_M,
        ),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="flat_terrain",
        randomize=False,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-lower-apron-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )


def _frontage_slope_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    (
        _,
        house_pad_y_m,
        road_surface_height_m,
        _,
        road_upper_edge_y_m,
        _,
    ) = _frontage_datums(profile)
    access_start_y_m = _frontage_access_start_y_m(profile)
    slope_start_y_m = (
        access_start_y_m
        if profile.frontage_transition == "terraces-retaining-stairs"
        else road_upper_edge_y_m
    )
    local_run_m = house_pad_y_m - slope_start_y_m
    if local_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_SLOPE_RUN")
    # The macro grade is measured road-centre to house-pad. The road itself is
    # level, so the exposed lawn/drive slope begins at its far edge and uses the
    # exact local rise needed to reach that independently compiled pad. A 30°
    # transition uses Genesis's stepped terrain family across the site width;
    # it never hides a continuous ramp below the explicit stair assembly.
    if profile.frontage_target_rise_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_TARGET_RISE")
    target_rise_m = profile.frontage_target_rise_m
    is_stepped_transition = profile.frontage_transition == "terraces-retaining-stairs"
    # Genesis applies `stairs_terrain` across the raw width before the pinned
    # 90-degree terrain orientation. The transverse source dimension is thus
    # the deterministic count axis for this world-Y climb.
    step_count = 19
    if is_stepped_transition and step_count <= 0:
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_STEP_COUNT")
    # Calibrate once from actual integer samples, because the built-in generator
    # quantizes its height field.
    if is_stepped_transition:
        # The steep composition's actual climb belongs to explicit structural
        # stairs, terraces, and retaining faces. Keep the terrain below that
        # assembly level; do not hide a second procedural stair/ramp inside it.
        return gs.morphs.Terrain(
            pos=(
                _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
                slope_start_y_m,
                road_surface_height_m,
            ),
            euler=(0.0, 0.0, 90.0),
            n_subterrains=(1, 1),
            subterrain_size=(local_run_m, _GRADE_WORLD_WIDTH_M),
            horizontal_scale=_HORIZONTAL_SCALE_M,
            vertical_scale=_VERTICAL_SCALE_M,
            subterrain_types="flat_terrain",
            randomize=False,
            name=(
                f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-stair-underlay-"
                f"{profile.frontage_grade_case}-{profile.generation_seed}"
            ),
        )
    requested_parameter = target_rise_m / local_run_m

    def build_slope(parameter: float) -> Any:
        terrain_type = "sloped_terrain"
        parameters: dict[str, dict[str, float]] = {
            "sloped_terrain": {"slope": parameter}
        }
        return gs.morphs.Terrain(
            pos=(
                _GRADE_WORLD_MIN_X_M + _GRADE_WORLD_WIDTH_M,
                slope_start_y_m,
                road_surface_height_m,
            ),
            euler=(0.0, 0.0, 90.0),
            n_subterrains=(1, 1),
            subterrain_size=(local_run_m, _GRADE_WORLD_WIDTH_M),
            horizontal_scale=_HORIZONTAL_SCALE_M,
            vertical_scale=_VERTICAL_SCALE_M,
            subterrain_types=terrain_type,
            subterrain_parameters=parameters,
            randomize=False,
            name=(
                f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-frontage-slope-"
                f"{profile.frontage_grade_case}-{profile.generation_seed}"
            ),
        )

    provisional = build_slope(requested_parameter)
    from genesis.utils.terrain import parse_terrain

    samples = np.asarray(
        parse_terrain(
            provisional,
            gs.surfaces.Default(color=(0.70, 0.70, 0.70), double_sided=False),
        )[2]
    )
    materialized_rise_m = float(samples[-1, 0] - samples[0, 0]) * _VERTICAL_SCALE_M
    if materialized_rise_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_GENERATOR_NON_ASCENDING")
    return build_slope(requested_parameter * target_rise_m / materialized_rise_m)


def _frontage_pad_morph(
    gs: Any, profile: ResidentialTerrainProfile, height_m: float
) -> Any:
    _, house_pad_y_m, _, _, _, _ = _frontage_datums(profile)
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


def _frontage_datums(
    profile: ResidentialTerrainProfile,
) -> tuple[float, float, float, float, float, float]:
    """Require compiled datums before materializing a grade-bearing terrain."""
    values = (
        profile.frontage_road_datum_y_m,
        profile.frontage_house_pad_datum_y_m,
        profile.frontage_road_surface_height_m,
        profile.frontage_road_lower_edge_y_m,
        profile.frontage_road_upper_edge_y_m,
        profile.frontage_road_base_height_m,
    )
    if any(value is None for value in values):
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_DATUM")
    (
        road_datum_y_m,
        house_pad_y_m,
        road_surface_height_m,
        road_lower_edge_y_m,
        road_upper_edge_y_m,
        road_base_height_m,
    ) = values
    assert road_datum_y_m is not None
    assert house_pad_y_m is not None
    assert road_surface_height_m is not None
    assert road_lower_edge_y_m is not None
    assert road_upper_edge_y_m is not None
    assert road_base_height_m is not None
    grid_resolution_m = profile.frontage_grid_resolution_m
    if grid_resolution_m is None or grid_resolution_m != _HORIZONTAL_SCALE_M:
        raise ValueError("O1_FRONTAGE_GRADE_GRID_RESOLUTION_MISMATCH")
    run_m = house_pad_y_m - road_datum_y_m
    if run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_GRID_RUN")
    nearest_grid_run_m = round(run_m / grid_resolution_m) * grid_resolution_m
    if not np.isclose(run_m, nearest_grid_run_m, atol=1e-9):
        raise ValueError("O1_FRONTAGE_GRADE_RUN_NOT_TERRAIN_GRID_ALIGNED")
    local_run_m = house_pad_y_m - road_upper_edge_y_m
    nearest_local_run_m = round(local_run_m / grid_resolution_m) * grid_resolution_m
    if local_run_m <= 0.0 or not np.isclose(
        local_run_m, nearest_local_run_m, atol=1e-9
    ):
        raise ValueError("O1_FRONTAGE_GRADE_LOCAL_RUN_NOT_TERRAIN_GRID_ALIGNED")
    if not (
        road_lower_edge_y_m < road_datum_y_m < road_upper_edge_y_m
        and road_base_height_m < road_surface_height_m
    ):
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_ROAD_BOUNDS")
    return (
        road_datum_y_m,
        house_pad_y_m,
        road_surface_height_m,
        road_lower_edge_y_m,
        road_upper_edge_y_m,
        road_base_height_m,
    )


def _frontage_access_start_y_m(profile: ResidentialTerrainProfile) -> float:
    """Require the compiler-owned start of the steep access assembly."""
    if profile.frontage_transition != "terraces-retaining-stairs":
        return _frontage_datums(profile)[4]
    if profile.frontage_access_start_y_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_ACCESS_START")
    return profile.frontage_access_start_y_m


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
