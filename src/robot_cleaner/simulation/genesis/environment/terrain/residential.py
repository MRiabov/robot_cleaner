# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Pinned Genesis terrain-family materialization for O1 ground evidence."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
from scipy.ndimage import distance_transform_edt

from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    HeightFieldTerrain,
    ResidentialTerrainProfile,
    SceneObject,
)
from robot_cleaner.simulation.environment.residential.generation.site.vegetation import (
    tree_assembly_id,
    tree_assembly_lifts,
)
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module

# v14 keeps the selected family on graded sites and joins engineered support
# heights to the surrounding natural field instead of blending natural relief
# against an unchanged macro field.
# Genesis uses the morph name in its terrain cache path, so this revision bump
# prevents old raw samples from being reused for this changed terrain field.
O1_TERRAIN_ADAPTER_REVISION = "m8-o1-genesis-terrain-v14"
_ORIGIN_M = (-16.0, -16.0)
_SUBTERRAIN_SIZE_M = (8.0, 8.0)
_SUBTERRAIN_COUNT = (6, 6)
# 0.25 m is the current verified O1 support-query resolution. It aligns every
# sampled road half-width (the topology uses 0.5 m increments). Genesis expands
# this 193² top surface into a 148,992-face watertight SDF source mesh, so the
# collision review explicitly bounds the auxiliary SDF lattice rather than
# downsampling the authoritative heightfield. A denser terrain is not accepted
# until wheel/foot hazard requirements name and validate the sampling budget.
_HORIZONTAL_SCALE_M = 0.25
_VERTICAL_SCALE_M = 0.005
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
    if profile.frontage_grade_deg != 0.0:
        # One Genesis-generated, site-wide field is the natural layer.  The
        # previous patch-by-patch parser composition retained multiple large
        # intermediate meshes and also made the lawn visibly rectangular.
        # Built heights are now compiled directly into this same field.
        native_relief = _materialize_site_wide_native_relief(gs, profile)
        rounded = _compile_frontage_height_map(
            profile, native_relief, controlled_objects
        )
    else:
        rounded = np.rint(
            _generate_native_height_field(
                o1_terrain_morph(gs, profile), profile.generation_seed
            )
        ).astype(np.int64)
    return HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=(
            _GRADE_WORLD_MIN_X_M if profile.frontage_grade_deg != 0.0 else _ORIGIN_M[0]
        ),
        origin_y_m=(
            _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
            if profile.frontage_grade_deg != 0.0
            else _ORIGIN_M[1]
        ),
        horizontal_scale_m=_HORIZONTAL_SCALE_M,
        vertical_scale_m=_VERTICAL_SCALE_M,
        height_samples=tuple(tuple(int(value) for value in row) for row in rounded),
    )


def mount_o1_objects_to_terrain(
    profile: ResidentialTerrainProfile,
    objects: tuple[SceneObject, ...],
    terrain: HeightFieldTerrain,
) -> tuple[SceneObject, ...]:
    """Mount scene assemblies on the final terrain without rewriting its samples."""
    support_lifts: dict[str, float] = {}
    level_support_ids: set[str] = set()
    if profile.frontage_grade_deg == 0.0:
        by_id = {item.semantic_id: item for item in objects}
        foundation = by_id.get("house.foundation.plinth") or by_id.get("house.main")
        if foundation is None:
            raise ValueError("O1_MISSING_FOUNDATION_SUPPORT_BOUNDARY")
        foundation_bounds = foundation.geometry.world_bounds
        house_lift_m = (
            _terrain_height_extrema(terrain, foundation_bounds)[1]
            - foundation_bounds.minimum.z_m
        )
        support_lifts.update(
            {
                item.semantic_id: house_lift_m
                for item in objects
                if item.semantic_id.startswith(("house.", "rear.", "access.entrance."))
            }
        )
        level_support_ids.update(
            {
                foundation.semantic_id,
                "access.entrance.landing",
                "terrain.entrance-path",
                "terrain.front-gate-path",
            }
        )
        driveway = by_id.get("terrain.driveway")
        if driveway is not None:
            driveway_bounds = driveway.geometry.world_bounds
            terrain_minimum_m, _ = _terrain_height_extrema(terrain, driveway_bounds)
            support_lifts[driveway.semantic_id] = (
                terrain_minimum_m
                - terrain.vertical_scale_m
                - driveway_bounds.maximum.z_m
            )
        entrance_path = by_id.get("terrain.entrance-path")
        if entrance_path is not None:
            path_bounds = entrance_path.geometry.world_bounds
            support_lifts[entrance_path.semantic_id] = (
                _terrain_height_extrema(terrain, path_bounds)[1]
                - path_bounds.minimum.z_m
            )
    tree_lifts = tree_assembly_lifts(objects, terrain.height_at_m)
    mounted: list[SceneObject] = []
    excluded_prefixes = ("house.", "rear.", "terrain.", "site.grade.")
    for item in objects:
        tree_id = tree_assembly_id(item.semantic_id, tree_lifts)
        if item.semantic_id in support_lifts:
            lift_m = support_lifts[item.semantic_id]
        elif tree_id is not None:
            lift_m = tree_lifts[tree_id]
        elif item.semantic_id in level_support_ids:
            lift_m = 0.0
        elif item.owner != "customer" or item.semantic_id.startswith(excluded_prefixes):
            mounted.append(item)
            continue
        elif "deck-or-patio" in item.tags:
            lift_m = (
                _terrain_height_extrema(terrain, item.geometry.world_bounds)[1]
                - item.geometry.world_bounds.minimum.z_m
            )
        else:
            bounds = item.geometry.world_bounds
            lift_m = (
                terrain.height_at_m(item.geometry.center_x_m, item.geometry.center_y_m)
                - bounds.minimum.z_m
            )
        if abs(lift_m) <= 0.01 and item.semantic_id not in level_support_ids:
            mounted.append(item)
            continue
        geometry_updates = {"center_z_m": round(item.geometry.center_z_m + lift_m, 9)}
        if item.semantic_id in level_support_ids:
            bounds = item.geometry.world_bounds
            terrain_minimum_m, _ = _terrain_height_extrema(terrain, bounds)
            extension_m = max(bounds.minimum.z_m + lift_m - terrain_minimum_m, 0.0)
            geometry_updates.update(
                {
                    "center_z_m": round(
                        item.geometry.center_z_m + lift_m - extension_m / 2.0, 9
                    ),
                    "size_z_m": round(item.geometry.size_z_m + extension_m, 9),
                }
            )
        mounted.append(
            item.model_copy(
                update={"geometry": item.geometry.model_copy(update=geometry_updates)}
            )
        )
    return tuple(mounted)


def _terrain_height_extrema(
    terrain: HeightFieldTerrain, bounds: Any
) -> tuple[float, float]:
    """Return the exact lowest and highest samples inside one support footprint."""
    samples = np.asarray(terrain.height_samples)
    x_start = max(
        0,
        int(
            np.floor(
                (bounds.minimum.x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
            )
        ),
    )
    x_stop = min(
        samples.shape[0],
        int(
            np.ceil(
                (bounds.maximum.x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
            )
        )
        + 1,
    )
    y_start = max(
        0,
        int(
            np.floor(
                (bounds.minimum.y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
            )
        ),
    )
    y_stop = min(
        samples.shape[1],
        int(
            np.ceil(
                (bounds.maximum.y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
            )
        )
        + 1,
    )
    if x_start >= x_stop or y_start >= y_stop:
        raise ValueError("O1_SUPPORT_FOOTPRINT_OUTSIDE_TERRAIN")
    footprint = samples[x_start:x_stop, y_start:y_stop]
    return (
        float(footprint.min()) * terrain.vertical_scale_m,
        float(footprint.max()) * terrain.vertical_scale_m,
    )


def _materialize_site_wide_native_relief(
    gs: Any, profile: ResidentialTerrainProfile
) -> np.ndarray:
    """Materialize the selected Genesis family across the graded site."""
    origin_y_m = _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
    families, parameters = _genesis_family_selection(profile)
    native_morph = gs.morphs.Terrain(
        pos=(_GRADE_WORLD_MIN_X_M, origin_y_m, 0.0),
        n_subterrains=_SUBTERRAIN_COUNT,
        subterrain_size=_SUBTERRAIN_SIZE_M,
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types=families,
        subterrain_parameters=parameters,
        randomize=True,
        name=(
            f"m8-o1-{O1_TERRAIN_ADAPTER_REVISION}-site-wide-natural-relief-"
            f"{profile.frontage_grade_case}-{profile.generation_seed}"
        ),
    )
    return np.rint(
        _generate_native_height_field(native_morph, profile.generation_seed)
    ).astype(np.int64)


def _generate_native_height_field(morph: Any, seed: int) -> np.ndarray:
    """Run Genesis's native terrain generators without constructing an unused mesh."""
    from genesis.ext.isaacgym import terrain_utils

    rows = int(morph.subterrain_size[0] / morph.horizontal_scale + 1.0e-12) + 1
    columns = int(morph.subterrain_size[1] / morph.horizontal_scale + 1.0e-12) + 1
    height_field = np.full(
        (
            morph.n_subterrains[0] * (rows - 1) + 1,
            morph.n_subterrains[1] * (columns - 1) + 1,
        ),
        fill_value=float("-inf"),
        dtype=float,
    )
    random_state = np.random.get_state()
    try:
        if morph.randomize:
            np.random.seed(seed)
        for row_index in range(morph.n_subterrains[0]):
            for column_index in range(morph.n_subterrains[1]):
                terrain_type = morph.subterrain_types[row_index][column_index]
                parameters = morph.subterrain_params[terrain_type]
                terrain = terrain_utils.SubTerrain(
                    width=rows,
                    length=columns,
                    vertical_scale=morph.vertical_scale,
                    horizontal_scale=morph.horizontal_scale,
                )
                if not morph.randomize:
                    np.random.seed(0)
                generated = _generate_subterrain(
                    terrain_utils, terrain_type, terrain, parameters
                )
                values = (
                    np.zeros((rows, columns), dtype=float)
                    if generated is None
                    else generated.height_field_raw
                )
                target = height_field[
                    row_index * (rows - 1) : (row_index + 1) * (rows - 1) + 1,
                    column_index * (columns - 1) : (column_index + 1) * (columns - 1)
                    + 1,
                ]
                np.maximum(target, values, out=target)
    finally:
        np.random.set_state(random_state)
    return height_field


def _generate_subterrain(
    terrain_utils: Any, terrain_type: str, terrain: Any, parameters: dict[str, float]
) -> Any:
    if terrain_type == "flat_terrain":
        return None
    if terrain_type == "random_uniform_terrain":
        return terrain_utils.random_uniform_terrain(
            terrain,
            min_height=parameters.get("min_height", -0.1),
            max_height=parameters.get("max_height", 0.1),
            step=parameters.get("step", 0.1),
            downsampled_scale=parameters.get("downsampled_scale", 0.5),
        )
    if terrain_type == "sloped_terrain":
        return terrain_utils.sloped_terrain(
            terrain, slope=parameters.get("slope", -0.5)
        )
    if terrain_type == "pyramid_sloped_terrain":
        return terrain_utils.pyramid_sloped_terrain(
            terrain, slope=parameters.get("slope", -0.1)
        )
    if terrain_type == "wave_terrain":
        return terrain_utils.wave_terrain(
            terrain,
            num_waves=parameters.get("num_waves", 2.0),
            amplitude=parameters.get("amplitude", 0.1),
        )
    raise ValueError(f"O1_UNSUPPORTED_GENESIS_TERRAIN_FAMILY:{terrain_type}")


def _compile_frontage_height_map(
    profile: ResidentialTerrainProfile,
    native_relief: np.ndarray,
    controlled_objects: Sequence[SceneObject],
) -> np.ndarray:
    """Compile one authoritative height map from native and custom-height zones.

    Genesis supplies the seeded random-uniform samples for unpaved terrain.
    The site compiler, rather than random noise, owns every height that must
    join to a road, hardscape, foundation, stair, or retaining assembly. The
    returned array is the sole terrain source for visual and rigid evidence.
    """
    origin_y_m = _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
    x_m = _GRADE_WORLD_MIN_X_M + np.arange(native_relief.shape[0]) * _HORIZONTAL_SCALE_M
    y_m = origin_y_m + np.arange(native_relief.shape[1]) * _HORIZONTAL_SCALE_M
    grid_x_m, grid_y_m = np.meshgrid(x_m, y_m, indexing="ij")
    (
        road_datum_y_m,
        house_pad_y_m,
        road_surface_height_m,
        _,
        _,
        _,
    ) = _frontage_datums(profile)
    if profile.frontage_target_rise_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_TARGET_RISE")
    interpolation = np.clip(
        (grid_y_m - road_datum_y_m) / (house_pad_y_m - road_datum_y_m),
        0.0,
        1.0,
    )
    # Smoothstep fixes the road and house-pad heights exactly while removing
    # the abrupt slope change produced by a piecewise flat/rough terrain map.
    smooth_interpolation = interpolation * interpolation * (3.0 - 2.0 * interpolation)
    natural_macro_samples = np.rint(
        (road_surface_height_m + profile.frontage_target_rise_m * smooth_interpolation)
        / _VERTICAL_SCALE_M
    ).astype(np.int64)
    custom_height_samples = natural_macro_samples.copy()
    custom_height_mask = np.zeros(native_relief.shape, dtype=bool)
    transition_height_mask = np.zeros(native_relief.shape, dtype=bool)

    # The driveway crossing and the customer driveway share a zero-width
    # logical boundary. On the sampled lattice that boundary can occupy one
    # common cell, so materialize the public crossing first and let the
    # customer walking surface own the shared cell. Explicit grade components
    # must then own their overlap with the driveway/path: a 0.25 m terrain
    # sample can straddle a 0.10 m stair tread. Within the stair assembly, its
    # named support owns the terrain datum beneath the thin visible tread.
    def height_owner_priority(candidate: SceneObject) -> int:
        if candidate.semantic_id == "site.driveway.crossing":
            return 0
        if candidate.semantic_id.startswith("site.grade.entrance-step."):
            return 2
        if candidate.semantic_id.startswith("site.grade.entrance-step-support."):
            return 3
        if candidate.semantic_id.startswith("site.grade."):
            return 3
        if candidate.semantic_id == "house.foundation.plinth":
            return 4
        return 1

    for item in sorted(
        controlled_objects,
        key=height_owner_priority,
    ):
        if not (
            item.semantic_id
            in {
                "site.road",
                "site.footpath",
                "site.kerb",
                "site.driveway.crossing",
                "terrain.driveway",
                "terrain.entrance-path",
                "terrain.front-gate-path",
                "house.foundation.plinth",
                "house.main",
            }
            or item.semantic_id.startswith("site.grade.")
        ):
            continue
        bounds = item.geometry.world_bounds
        # Broad road and driveway finishes are material regions on this terrain,
        # so their top walking plane (rather than a box underside) owns the
        # samples. A foundation and the remaining explicit hardscape still use
        # the support datum below their separate geometry.
        if (
            item.semantic_id
            in {
                "terrain.driveway",
                "terrain.entrance-path",
                "terrain.front-gate-path",
            }
            and isinstance(item.geometry, BoxGeometry)
            and abs(item.geometry.roll_deg) > 1e-6
        ):
            roll_rad = np.radians(item.geometry.roll_deg)
            support_height_m = (
                item.geometry.center_z_m
                + (grid_y_m - item.geometry.center_y_m) * np.tan(roll_rad)
                + item.geometry.size_z_m / (2.0 * np.cos(roll_rad))
                - (
                    0.015
                    if item.semantic_id
                    in {"terrain.entrance-path", "terrain.front-gate-path"}
                    else 0.0
                )
            )
        elif item.semantic_id in {
            "site.road",
            "site.driveway.crossing",
            "terrain.driveway",
        }:
            support_height_m = np.full(native_relief.shape, bounds.maximum.z_m)
        else:
            # The level moderate entrance-path is a visible landing above its
            # support, not an embedded continuous paving finish.  Its lower
            # face therefore owns the terrain datum. The shallow continuous
            # entrance path retains its 15 mm finish separation above.
            support_height_m = np.full(native_relief.shape, bounds.minimum.z_m)
        # HeightFieldTerrain queries the nearest lattice sample. Include the
        # half-cell whose sample can therefore support a point on a physical
        # foundation boundary. Do not widen adjacent thin stairs and landings:
        # their sub-cell footprints deliberately share the same lattice.
        sample_radius_m = (
            _HORIZONTAL_SCALE_M / 2.0
            if item.semantic_id in {"house.foundation.plinth", "house.main"}
            else 0.0
        )
        inside = (
            (grid_x_m >= bounds.minimum.x_m - sample_radius_m)
            & (grid_x_m <= bounds.maximum.x_m + sample_radius_m)
            & (grid_y_m >= bounds.minimum.y_m - sample_radius_m)
            & (grid_y_m <= bounds.maximum.y_m + sample_radius_m)
        )
        custom_height_samples[inside] = np.rint(
            support_height_m[inside] / _VERTICAL_SCALE_M
        ).astype(np.int64)
        custom_height_mask |= inside
        if item.semantic_id in {
            "site.road",
            "site.footpath",
            "site.driveway.crossing",
            "terrain.driveway",
            "terrain.front-gate-path",
        } or (
            item.semantic_id == "terrain.entrance-path"
            and isinstance(item.geometry, BoxGeometry)
            and abs(item.geometry.roll_deg) > 1e-6
        ):
            transition_height_mask |= inside
    # A 2 m smoothstep apron joins the custom-height surface to the
    # map-wide natural field. It blends the whole height, not only noise, so a
    # drive or path cannot acquire a sudden terrain bump at its edge.
    nearest_custom_height_m, nearest_custom_indices = distance_transform_edt(
        ~transition_height_mask,
        sampling=_HORIZONTAL_SCALE_M,
        return_indices=True,
    )
    transition_height_samples = custom_height_samples[tuple(nearest_custom_indices)]
    transition = np.clip(nearest_custom_height_m / 2.0, 0.0, 1.0)
    natural_weight = transition * transition * (3.0 - 2.0 * transition)
    foundation = next(
        (
            item
            for item in controlled_objects
            if item.semantic_id == "house.foundation.plinth"
        ),
        None,
    )
    if foundation is None:
        raise ValueError("O1_FRONTAGE_TERRAIN_MISSING_FOUNDATION")
    # Keep one Genesis-generated relief field, but give the narrow east lawn a
    # lower-amplitude expression of those exact samples.  The half-metre
    # smooth blend avoids a visible terrain seam; road and hardscape masks
    # still replace the field wherever engineered support is required.
    east_start_x_m = foundation.geometry.world_bounds.maximum.x_m
    east_fraction = np.clip((grid_x_m - east_start_x_m) / 0.5, 0.0, 1.0)
    east_blend = east_fraction * east_fraction * (3.0 - 2.0 * east_fraction)
    relief_scale = 1.0 - 0.5 * east_blend
    natural_height_samples = natural_macro_samples + np.rint(
        native_relief * relief_scale
    ).astype(np.int64)
    compiled = np.rint(
        transition_height_samples * (1.0 - natural_weight)
        + natural_height_samples * natural_weight
    ).astype(np.int64)
    compiled[custom_height_mask] = custom_height_samples[custom_height_mask]
    return compiled


def o1_terrain_morph(gs: Any, profile: ResidentialTerrainProfile) -> Any:
    """Map a neutral O1 terrain request to a validated Genesis terrain family."""
    if profile.frontage_grade_deg != 0.0:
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
    if profile.frontage_grade_deg == 0.0:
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
    if np.isclose(materialized_rise_m, 0.0):
        raise ValueError("O1_FRONTAGE_GRADE_GENERATOR_ZERO_RISE")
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
    """Materialize the selected terrain family across the complete site."""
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
        [case_family for _ in range(_SUBTERRAIN_COUNT[1])]
        for _ in range(_SUBTERRAIN_COUNT[0])
    ]
    if profile.terrain_case == "mixed-edge":
        families[0][0] = "random_uniform_terrain"
        families[0][-1] = "sloped_terrain"
        families[-1][0] = "wave_terrain"
        families[-1][-1] = "pyramid_sloped_terrain"
    # Preserve the accepted terrain-family difficulty scale. The former generic
    # 0.015 m mapping both halved slopes and collapsed the distinct uneven-grass
    # and gravel ranges into one near-flat family.
    difficulty_scale_m = max(profile.difficulty, 1) * 0.03
    random_amplitude_m = (
        difficulty_scale_m * 1.25
        if profile.terrain_case == "uneven-grass"
        else difficulty_scale_m * 0.5
    )
    return families, {
        "sloped_terrain": {"slope": difficulty_scale_m},
        "pyramid_sloped_terrain": {"slope": difficulty_scale_m},
        "random_uniform_terrain": {
            "min_height": -random_amplitude_m,
            "max_height": random_amplitude_m,
            "step": _VERTICAL_SCALE_M,
            "downsampled_scale": 0.5,
        },
        "wave_terrain": {
            "num_waves": 2.0,
            "amplitude": difficulty_scale_m * 2.0,
        },
    }
