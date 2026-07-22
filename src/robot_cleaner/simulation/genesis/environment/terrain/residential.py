# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Pinned Genesis terrain-family materialization for O1 ground evidence."""

from __future__ import annotations

from math import atan2, cos, sin
from typing import Any, Sequence

import numpy as np

from robot_cleaner.scene.model.residential.access import RobotSpawnCandidate
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    HeightFieldTerrain,
    ResidentialTerrainProfile,
    SceneObject,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_pose import (
    WHEEL_TRACK_M,
    WHEELBASE_M,
)
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module

# v7 changes moderate-grade ownership: explicit stair supports override the
# coarser driveway sample and the level landing owns its lower support face.
# Genesis uses the morph name in its terrain cache path, so this revision bump
# prevents old raw samples from being reused for this changed terrain field.
O1_TERRAIN_ADAPTER_REVISION = "m8-o1-genesis-terrain-v12"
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
_CENTRAL_FLAT_PATCHES = frozenset({(2, 2), (2, 3), (3, 2), (3, 3)})
_GRADE_WORLD_MIN_X_M = -16.0
_GRADE_WORLD_WIDTH_M = 48.0
_GRADE_LOWER_PAD_DEPTH_M = 16.0
_GRADE_UPPER_PAD_DEPTH_M = 16.0


def materialize_o1_terrain(
    profile: ResidentialTerrainProfile,
    controlled_objects: Sequence[SceneObject] = (),
    reset_candidates: Sequence[RobotSpawnCandidate] = (),
) -> HeightFieldTerrain:
    """Export the exact samples produced by the configured Genesis family."""
    gs = get_genesis_module(seed=profile.generation_seed)
    if profile.frontage_grade_deg != 0.0:
        # One Genesis-generated, site-wide field is the natural layer.  The
        # previous patch-by-patch parser composition retained multiple large
        # intermediate meshes and also made the lawn visibly rectangular.
        # Built heights are now compiled directly into this same field.
        native_relief = _materialize_site_wide_native_relief(
            gs, profile, _GRADE_WORLD_WIDTH_M
        )
        rounded = _compile_frontage_height_map(
            profile, native_relief, controlled_objects
        )
    else:
        rounded = np.rint(
            _generate_native_height_field(
                o1_terrain_morph(gs, profile), profile.generation_seed
            )
        ).astype(np.int64)
    rounded = _compile_reset_support_patches(rounded, profile, reset_candidates)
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


def _compile_reset_support_patches(
    samples: np.ndarray,
    profile: ResidentialTerrainProfile,
    candidates: Sequence[RobotSpawnCandidate],
) -> np.ndarray:
    """Keep authored reset poses stable on the sole native terrain field.

    The neutral task contract fixes each reset XY and yaw before Genesis terrain
    materialization. Seeded natural relief may otherwise make those four wheel
    samples non-coplanar. This compiler creates one small, smooth, level support
    patch in the same height field; it never adds a second support collider.
    """
    if not candidates:
        return samples
    origin_x_m = (
        _GRADE_WORLD_MIN_X_M if profile.frontage_grade_deg != 0.0 else _ORIGIN_M[0]
    )
    origin_y_m = (
        _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
        if profile.frontage_grade_deg != 0.0
        else _ORIGIN_M[1]
    )
    x_m = origin_x_m + np.arange(samples.shape[0]) * _HORIZONTAL_SCALE_M
    y_m = origin_y_m + np.arange(samples.shape[1]) * _HORIZONTAL_SCALE_M
    grid_x_m, grid_y_m = np.meshgrid(x_m, y_m, indexing="ij")
    compiled = samples.astype(float, copy=True)
    inner_forward_m = WHEELBASE_M / 2.0 + 0.35
    inner_lateral_m = WHEEL_TRACK_M / 2.0 + 0.35
    blend_width_m = 0.50
    for candidate in candidates:
        state = candidate.initial_state
        x, y, z, w = state.quaternion_xyzw
        yaw_rad = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
        delta_x_m = grid_x_m - state.position_site_m.x_m
        delta_y_m = grid_y_m - state.position_site_m.y_m
        forward_m = delta_x_m * cos(yaw_rad) + delta_y_m * sin(yaw_rad)
        lateral_m = -delta_x_m * sin(yaw_rad) + delta_y_m * cos(yaw_rad)
        forward_excess_m = np.maximum(np.abs(forward_m) - inner_forward_m, 0.0)
        lateral_excess_m = np.maximum(np.abs(lateral_m) - inner_lateral_m, 0.0)
        distance_m = np.hypot(forward_excess_m, lateral_excess_m)
        influence = np.clip(1.0 - distance_m / blend_width_m, 0.0, 1.0)
        influence = influence * influence * (3.0 - 2.0 * influence)
        center_row = int(
            np.clip(
                round((state.position_site_m.x_m - origin_x_m) / _HORIZONTAL_SCALE_M),
                0,
                samples.shape[0] - 1,
            )
        )
        center_column = int(
            np.clip(
                round((state.position_site_m.y_m - origin_y_m) / _HORIZONTAL_SCALE_M),
                0,
                samples.shape[1] - 1,
            )
        )
        support_sample = compiled[center_row, center_column]
        compiled = compiled * (1.0 - influence) + support_sample * influence
    return np.rint(compiled).astype(np.int64)


def _materialize_site_wide_native_relief(
    gs: Any, profile: ResidentialTerrainProfile, site_depth_m: float
) -> np.ndarray:
    """Materialize the smooth, profile-seeded Genesis natural-ground field."""
    origin_y_m = _frontage_datums(profile)[3] - _GRADE_LOWER_PAD_DEPTH_M
    native_morph = gs.morphs.Terrain(
        pos=(_GRADE_WORLD_MIN_X_M, origin_y_m, 0.0),
        n_subterrains=(1, 1),
        subterrain_size=(_GRADE_WORLD_WIDTH_M, site_depth_m),
        horizontal_scale=_HORIZONTAL_SCALE_M,
        vertical_scale=_VERTICAL_SCALE_M,
        subterrain_types="random_uniform_terrain",
        subterrain_parameters={
            "random_uniform_terrain": {
                "min_height": -0.12,
                "max_height": 0.12,
                "step": _VERTICAL_SCALE_M,
                "downsampled_scale": 2.0,
            }
        },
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
    # The PRD-owned quintic smoothstep fixes both endpoint heights and reaches
    # them with zero first and second derivatives. Cubic smoothstep preserved
    # the cap, but left too much curvature at the road and lowered house-pad
    # joins, making the ground read as a raised bank beside the facade.
    smooth_interpolation = (
        6.0 * interpolation**5 - 15.0 * interpolation**4 + 10.0 * interpolation**3
    )
    natural_macro_samples = np.rint(
        (road_surface_height_m + profile.frontage_target_rise_m * smooth_interpolation)
        / _VERTICAL_SCALE_M
    ).astype(np.int64)
    custom_height_samples = natural_macro_samples.copy()
    nearest_custom_height_m = np.full(native_relief.shape, np.inf)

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
            item.semantic_id in {"terrain.driveway", "terrain.entrance-path"}
            and isinstance(item.geometry, BoxGeometry)
            and abs(item.geometry.roll_deg) > 1e-6
        ):
            roll_rad = np.radians(item.geometry.roll_deg)
            support_height_m = (
                item.geometry.center_z_m
                + (grid_y_m - item.geometry.center_y_m) * np.tan(roll_rad)
                + item.geometry.size_z_m / (2.0 * np.cos(roll_rad))
                - (0.015 if item.semantic_id == "terrain.entrance-path" else 0.0)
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
        inside = (
            (grid_x_m >= bounds.minimum.x_m)
            & (grid_x_m <= bounds.maximum.x_m)
            & (grid_y_m >= bounds.minimum.y_m)
            & (grid_y_m <= bounds.maximum.y_m)
        )
        custom_height_samples[inside] = np.rint(
            support_height_m[inside] / _VERTICAL_SCALE_M
        ).astype(np.int64)
        outside_x_m = np.maximum(
            np.maximum(bounds.minimum.x_m - grid_x_m, 0.0),
            grid_x_m - bounds.maximum.x_m,
        )
        outside_y_m = np.maximum(
            np.maximum(bounds.minimum.y_m - grid_y_m, 0.0),
            grid_y_m - bounds.maximum.y_m,
        )
        nearest_custom_height_m = np.minimum(
            nearest_custom_height_m,
            np.hypot(outside_x_m, outside_y_m),
        )
    # A 1.5 m smoothstep blend band joins the custom-height surface to the
    # map-wide natural field. It blends the whole height, not only noise, so a
    # drive or path cannot acquire a sudden terrain bump at its edge.
    transition = np.clip(nearest_custom_height_m / 1.5, 0.0, 1.0)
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
    return np.rint(
        custom_height_samples * (1.0 - natural_weight)
        + natural_height_samples * natural_weight
    ).astype(np.int64)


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
