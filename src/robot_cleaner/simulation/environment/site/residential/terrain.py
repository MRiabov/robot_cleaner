"""Terrain generation, frontage grading, and datum binding."""

from math import atan2, copysign, cos, degrees, radians, tan
from random import Random

import numpy as np

from robot_cleaner.domain.navigation import Point2D
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    EnvironmentDifficulty,
    HeightFieldTerrain,
    ResidentialTerrainProfile,
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.domain.residential_topology import (
    ResidentialSiteTopology,
)
from robot_cleaner.simulation.environment.architecture.residential import (
    house_front_structural_boundary_y_m,
)
from robot_cleaner.simulation.environment.site.residential.access import (
    _moderate_grade_access_geometry,
    _steep_grade_access_geometry,
)

_TERRAIN_ORIGIN_M = -25.0
_TERRAIN_HORIZONTAL_SCALE_M = 0.5
_TERRAIN_VERTICAL_SCALE_M = 0.002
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


def _generate_terrain(
    seed: int,
    difficulty: EnvironmentDifficulty,
    house_translation: Point2D,
    terrain_case: str,
) -> HeightFieldTerrain:
    """Generate a reproducible height field with flat hardscape and soft ground.

    The terrain—not a display box—is the supporting collision surface.  The
    street, footpath, driveway, entry path and building foundation are held at
    grade; grass and unpaved ground receive bounded low-frequency variation.
    """
    samples = _terrain_height_samples(seed, difficulty, house_translation, terrain_case)
    return HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=_TERRAIN_ORIGIN_M,
        origin_y_m=_TERRAIN_ORIGIN_M,
        horizontal_scale_m=_TERRAIN_HORIZONTAL_SCALE_M,
        vertical_scale_m=_TERRAIN_VERTICAL_SCALE_M,
        height_samples=samples,
    )


def _terrain_height_samples(
    seed: int,
    difficulty: EnvironmentDifficulty,
    house_translation: Point2D,
    terrain_case: str,
) -> tuple[tuple[int, ...], ...]:
    """Evaluate the complete terrain lattice in contiguous numeric buffers."""
    axis_m = _TERRAIN_ORIGIN_M + _TERRAIN_HORIZONTAL_SCALE_M * np.arange(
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
    quantized = np.rint(height_m / _TERRAIN_VERTICAL_SCALE_M).astype(np.int64)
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


def _terrain_profile(
    seed: int,
    profile_id: str,
    difficulty: EnvironmentDifficulty,
    terrain_case: str,
    *,
    frontage_grade_deg: float | None,
) -> ResidentialTerrainProfile:
    """Select terrain semantics; Genesis owns the concrete family mapping."""
    grade_deg = (
        sample_frontage_grade_deg(seed)
        if frontage_grade_deg is None
        else frontage_grade_deg
    )
    if not -30.0 <= grade_deg <= 30.0:
        raise ValueError("O1_FRONTAGE_GRADE_OUTSIDE_DECLARED_CAPABILITY")
    transition = (
        "level"
        if grade_deg == 0.0
        else "continuous-slope"
        if abs(grade_deg) <= 3.0
        else "slope-steps-landing"
        if abs(grade_deg) <= 15.0
        else "terraces-retaining-stairs"
    )
    return ResidentialTerrainProfile(
        semantic_id="terrain.site.profile",
        profile_id=profile_id,
        terrain_case=terrain_case,
        difficulty=difficulty.terrain,
        generation_seed=seed,
        support_intent="continuous-rigid-ground",
        frontage_grade_case=f"{grade_deg:g}-degree",
        frontage_grade_deg=grade_deg,
        frontage_transition=transition,
    )


def sample_frontage_grade_deg(seed: int) -> float:
    """Choose a reproducible zero-biased grade from the declared O1 range."""
    random = Random(seed)
    while True:
        grade_deg = random.gauss(0.0, 10.0)
        if -30.0 <= grade_deg <= 30.0:
            # Quantization keeps manifests and review captions legible without
            # adding an artificial spike at either hard boundary.
            return round(grade_deg, 1)


_O1_FRONTAGE_TERRAIN_GRID_M = 0.25
_O1_STEEP_FRONTAGE_ELEVATION_CAP_M = 1.5


def _place_graded_frontage_on_terrain_grid(
    topology: ResidentialSiteTopology,
    profile: ResidentialTerrainProfile,
    profile_id: str,
    seed: int,
    house_form: str | None,
) -> tuple[ResidentialSiteTopology, ResidentialTerrainProfile]:
    """Place a requested grade on exact, declared Genesis Terrain patch bounds.

    Built-in Genesis terrain patches require their dimensions to be integral
    multiples of the horizontal scale.  The road datum itself may be at any
    site-frame coordinate, but the road-to-house-pad *run* must therefore be
    grid-aligned.  We make that bounded placement choice in the site compiler,
    before customer geometry, paths, regions, and task poses are generated.

    This is not an adapter-side repair: the emitted topology and terrain profile
    record the adjustment, so the evidence uses the same two compiled datums.
    Near-level scenes retain their originally sampled placement.
    """
    if profile.frontage_grade_deg == 0.0:
        return topology, profile
    road_datum_y_m = (
        topology.lot_origin.y_m
        - topology.kerb_width_m
        - topology.verge_width_m
        - topology.footpath_width_m
        - topology.road_width_m / 2.0
    )
    raw_house_pad_y_m = (
        house_front_structural_boundary_y_m(profile_id, seed, house_form=house_form)
        + topology.house_translation.y_m
    )
    raw_run_m = raw_house_pad_y_m - road_datum_y_m
    if raw_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_RAW_RUN")
    grid_run_m = round(raw_run_m / _O1_FRONTAGE_TERRAIN_GRID_M) * (
        _O1_FRONTAGE_TERRAIN_GRID_M
    )
    if grid_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_GRID_RUN")
    adjustment_m = grid_run_m - raw_run_m
    # A nearest-cell placement is bounded to half a cell.  Record, rather than
    # hide, that geometry-resolution decision; it remains well below the
    # tracker’s 0.10 m structural-signature threshold only when zero, so every
    # non-zero adjustment participates in the manifest and scene digest.
    if abs(adjustment_m) > _O1_FRONTAGE_TERRAIN_GRID_M / 2.0:
        raise ValueError("O1_FRONTAGE_GRADE_GRID_ADJUSTMENT_OUT_OF_BOUNDS")
    placed_topology = topology.model_copy(
        update={
            "house_translation": Point2D(
                x_m=topology.house_translation.x_m,
                y_m=topology.house_translation.y_m + adjustment_m,
            ),
            "front_setback_m": topology.front_setback_m + adjustment_m,
        }
    )
    return (
        placed_topology,
        profile.model_copy(
            update={
                "frontage_grid_resolution_m": _O1_FRONTAGE_TERRAIN_GRID_M,
                "frontage_grid_adjustment_m": adjustment_m,
            }
        ),
    )


def _bind_frontage_datums(
    profile: ResidentialTerrainProfile, objects: list[SceneObject]
) -> ResidentialTerrainProfile:
    """Bind one neutral grade request to compiled road and house-pad geometry."""
    by_id = {item.semantic_id: item for item in objects}
    road = by_id.get("site.road")
    foundation = _frontage_foundation_support(by_id)
    entrance_path = by_id.get("terrain.entrance-path")
    if road is None or foundation is None or entrance_path is None:
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT")
    road_surface_height_m = road.geometry.world_bounds.maximum.z_m
    house_pad_y_m = foundation.geometry.world_bounds.minimum.y_m
    requested_rise_m = tan(radians(profile.frontage_grade_deg)) * (
        house_pad_y_m - road.geometry.center_y_m
    )
    # The road is the site base datum and the house pad always remains within
    # ±1.5 m of it. Requested angle chooses the local access treatment, not an
    # unbounded elevation difference across an arbitrary frontage depth.
    elevation_cap_m = _O1_STEEP_FRONTAGE_ELEVATION_CAP_M
    target_rise_m = copysign(
        min(abs(requested_rise_m), elevation_cap_m), requested_rise_m
    )
    if profile.frontage_transition == "terraces-retaining-stairs":
        # Make the explicit stair itself the requested severe local grade.  A
        # 1.5 m capped rise at 30 degrees needs roughly 2.6 m of run; align it
        # to the native 0.25 m terrain lattice rather than stretching that
        # climb over the whole frontage and creating tall, implausible risers.
        raw_access_run_m = abs(target_rise_m) / tan(
            radians(abs(profile.frontage_grade_deg))
        )
        access_run_m = round(raw_access_run_m / _O1_FRONTAGE_TERRAIN_GRID_M) * (
            _O1_FRONTAGE_TERRAIN_GRID_M
        )
        if access_run_m <= 0.0:
            raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_ACCESS_RUN")
        access_start_y_m = (
            entrance_path.geometry.world_bounds.minimum.y_m - access_run_m
        )
    else:
        access_start_y_m = road.geometry.world_bounds.maximum.y_m
    return profile.model_copy(
        update={
            "frontage_road_datum_y_m": road.geometry.center_y_m,
            "frontage_house_pad_datum_y_m": house_pad_y_m,
            "frontage_road_surface_height_m": road_surface_height_m,
            "frontage_road_base_height_m": road.geometry.world_bounds.minimum.z_m,
            "frontage_road_lower_edge_y_m": road.geometry.world_bounds.minimum.y_m,
            "frontage_road_upper_edge_y_m": road.geometry.world_bounds.maximum.y_m,
            "frontage_access_start_y_m": access_start_y_m,
            "frontage_target_rise_m": target_rise_m,
            "frontage_elevation_cap_m": elevation_cap_m,
        }
    )


def _frontage_foundation_support(
    objects: dict[str, SceneObject],
) -> SceneObject | None:
    """Return the actual terrain-bearing house support for every shell form.

    Raised forms have an explicit brick plinth.  Ground-floor forms deliberately
    use the `house.main` structural floor itself as the support slab, rather
    than adding a second hidden box below it.  Frontage grading must use the
    same physical support geometry in both cases.
    """
    return objects.get("house.foundation.plinth") or objects.get("house.main")


def _apply_frontage_grade(
    objects: list[SceneObject], profile: ResidentialTerrainProfile
) -> list[SceneObject]:
    """Materialize the selected road-to-house elevation relationship.

    The road remains at its public datum.  The house and its foundation are
    translated as one plumb assembly to the independently sampled house-pad
    datum.  Continuous shallow grades use inclined hardscape; the moderate case
    adds an entrance landing and steps, while the steep case explicitly replaces
    a fictitious drive ramp with terraced ground, retaining faces, and stairs.
    Genesis owns the continuous terrain samples beneath these structures; this
    compiler owns the named architectural transitions between them.
    """
    if profile.frontage_grade_deg == 0.0:
        return objects
    by_id = {item.semantic_id: item for item in objects}
    road = by_id.get("site.road")
    foundation = _frontage_foundation_support(by_id)
    drive = by_id.get("terrain.driveway")
    entrance_path = by_id.get("terrain.entrance-path")
    if road is None or foundation is None or entrance_path is None:
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT")
    road_y_m = road.geometry.center_y_m
    house_pad_y_m = foundation.geometry.world_bounds.minimum.y_m
    horizontal_run_m = house_pad_y_m - road_y_m
    if horizontal_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_RUN")
    # The public road's *top* is the declared road-surface datum. The plumb
    # house-pad datum must be elevated from that surface, not from the terrain
    # mesh underneath the road construction.
    target_rise_m = profile.frontage_target_rise_m
    if target_rise_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_TARGET_RISE")
    pad_rise_m = road.geometry.world_bounds.maximum.z_m + target_rise_m
    support_translation_m = pad_rise_m - foundation.geometry.world_bounds.minimum.z_m

    def translate_up(item: SceneObject) -> SceneObject:
        geometry = item.geometry.model_copy(
            update={"center_z_m": item.geometry.center_z_m + support_translation_m}
        )
        return item.model_copy(update={"geometry": geometry})

    elevated_prefixes = ("house.", "rear.")
    graded = [
        translate_up(item) if item.semantic_id.startswith(elevated_prefixes) else item
        for item in objects
    ]
    graded_by_id = {item.semantic_id: item for item in graded}
    drive = graded_by_id.get("terrain.driveway")
    entrance_path = graded_by_id["terrain.entrance-path"]

    if drive is None:
        graded_foundation = _frontage_foundation_support(graded_by_id)
        if graded_foundation is None:
            raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT")
        return _apply_no_drive_frontage_grade(
            graded,
            profile,
            road=road,
            foundation=graded_foundation,
            entrance_path=entrance_path,
            pad_rise_m=pad_rise_m,
        )

    drive_bounds = drive.geometry.world_bounds
    drive_start_y_m = drive_bounds.minimum.y_m
    drive_end_y_m = drive_bounds.maximum.y_m

    def replace_geometry(item: SceneObject, **updates: float) -> SceneObject:
        return item.model_copy(
            update={"geometry": item.geometry.model_copy(update=updates)}
        )

    if profile.frontage_transition != "terraces-retaining-stairs":
        # The public crossing owns the span from the road's far edge to the
        # customer driveway.  Start the customer slope at its actual physical
        # start, not at the road edge behind that separate slab; otherwise the
        # compiler creates a hidden height discontinuity below their named
        # join.  The small 15 mm finish separation is intentional.
        local_grade_start_y_m = (
            drive.geometry.center_y_m - drive.geometry.size_y_m / 2.0
        )
        local_grade_run_m = house_pad_y_m - local_grade_start_y_m
        if local_grade_run_m <= 0.0:
            raise ValueError("O1_FRONTAGE_GRADE_INVALID_LOCAL_SUPPORT_RUN")

        def local_ground_height_m(y_m: float) -> float:
            if y_m <= local_grade_start_y_m:
                return road.geometry.world_bounds.maximum.z_m
            if y_m >= house_pad_y_m:
                return pad_rise_m
            return road.geometry.world_bounds.maximum.z_m + (
                (pad_rise_m - road.geometry.world_bounds.maximum.z_m)
                * (y_m - local_grade_start_y_m)
                / local_grade_run_m
            )

        def align_slab_to_local_grade(item: SceneObject) -> SceneObject:
            if not isinstance(item.geometry, BoxGeometry):
                raise ValueError("O1_FRONTAGE_GRADE_SLAB_NOT_BOX")
            geometry = item.geometry
            plan_start_y_m = geometry.center_y_m - geometry.size_y_m / 2.0
            plan_end_y_m = geometry.center_y_m + geometry.size_y_m / 2.0
            # A small positive construction offset prevents coplanar terrain
            # faces from z-fighting through the finished paving, while keeping
            # the two planes parallel rather than turning it into a wedge.
            hardscape_clearance_m = 0.015
            start_height_m = (
                local_ground_height_m(plan_start_y_m) + hardscape_clearance_m
            )
            end_height_m = local_ground_height_m(plan_end_y_m) + hardscape_clearance_m
            grade_deg = degrees(
                frontage_grade_angle(
                    end_height_m - start_height_m, plan_end_y_m - plan_start_y_m
                )
            )
            # For a rolled box the walking plane is offset above its centre by
            # t / (2 cos(theta)).  Put that plane, not the box centre or its
            # AABB, onto the local ground grade.
            center_z_m = (start_height_m + end_height_m) / 2.0 - geometry.size_z_m / (
                2.0 * cos(radians(grade_deg))
            )
            return replace_geometry(
                item,
                center_z_m=center_z_m,
                size_y_m=(plan_end_y_m - plan_start_y_m) / cos(radians(grade_deg)),
                roll_deg=grade_deg,
            )

        drive_run_m = drive_end_y_m - drive_start_y_m
        if drive_run_m <= 0.0:
            raise ValueError("O1_FRONTAGE_GRADE_INVALID_DRIVE_RUN")
        drive = align_slab_to_local_grade(drive)
        entrance_path = align_slab_to_local_grade(entrance_path)
        if profile.frontage_transition == "slope-steps-landing":
            # A moderate frontage is a drive, a discrete stair run, then one
            # final level entrance landing.  Keeping the original full-length
            # inclined entrance path and placing steps inside it created two
            # overlapping thin assemblies, which read as a floating void in
            # the real Genesis join views.  The named entrance-path component
            # is the final landing; the preceding grade is owned exclusively
            # by the individual stair components below.
            if not isinstance(entrance_path.geometry, BoxGeometry):
                raise ValueError("O1_MODERATE_GRADE_PATH_NOT_BOX")
            landing_depth_m = min(0.55, entrance_path.geometry.size_y_m * 0.45)
            foundation_bounds = graded_by_id[
                "house.foundation.plinth"
            ].geometry.world_bounds
            entrance_path = replace_geometry(
                entrance_path,
                center_y_m=foundation_bounds.minimum.y_m - landing_depth_m / 2.0,
                center_z_m=(
                    foundation_bounds.minimum.z_m
                    + entrance_path.geometry.size_z_m / 2.0
                ),
                size_y_m=landing_depth_m,
                roll_deg=0.0,
            )
        graded = [
            drive
            if item.semantic_id == drive.semantic_id
            else entrance_path
            if item.semantic_id == entrance_path.semantic_id
            else item
            for item in graded
        ]
        if profile.frontage_transition == "slope-steps-landing":
            graded.extend(
                _moderate_grade_access_geometry(
                    entrance_path,
                    drive=drive,
                )
            )
        return _mount_customer_components_to_frontage(
            graded,
            profile,
            road_upper_edge_y_m=road.geometry.world_bounds.maximum.y_m,
            road_surface_height_m=road.geometry.world_bounds.maximum.z_m,
            house_pad_y_m=house_pad_y_m,
            pad_rise_m=pad_rise_m,
        )

    # A 30-degree house-to-road relationship cannot be represented as a
    # fabricated drivable plane.  Preserve only a low entrance apron, then
    # construct the climb from discrete, collision-bearing steps and terraces.
    if profile.frontage_access_start_y_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_ACCESS_START")
    apron_length_m = (
        profile.frontage_access_start_y_m - drive.geometry.world_bounds.minimum.y_m
    )
    if not 0.0 < apron_length_m <= drive.geometry.size_y_m:
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_COMPILED_APRON")
    drive = replace_geometry(
        drive,
        center_y_m=drive_start_y_m + apron_length_m / 2.0,
        size_y_m=apron_length_m,
        center_z_m=drive.geometry.size_z_m / 2.0,
        roll_deg=0.0,
    )
    entrance_path = replace_geometry(
        entrance_path,
        center_z_m=pad_rise_m + entrance_path.geometry.size_z_m / 2.0,
        roll_deg=0.0,
    )
    graded = [
        drive
        if item.semantic_id == drive.semantic_id
        else entrance_path
        if item.semantic_id == entrance_path.semantic_id
        else item
        for item in graded
    ]
    graded_foundation = _frontage_foundation_support(graded_by_id)
    if graded_foundation is None:
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT")
    graded.extend(
        _steep_grade_access_geometry(
            drive,
            entrance_path,
            foundation=graded_foundation,
            ground_base_z_m=road.geometry.world_bounds.maximum.z_m,
            pad_rise_m=pad_rise_m,
        )
    )
    return _mount_customer_components_to_frontage(
        graded,
        profile,
        road_upper_edge_y_m=road.geometry.world_bounds.maximum.y_m,
        road_surface_height_m=road.geometry.world_bounds.maximum.z_m,
        house_pad_y_m=house_pad_y_m,
        pad_rise_m=pad_rise_m,
    )


def _apply_no_drive_frontage_grade(
    graded: list[SceneObject],
    profile: ResidentialTerrainProfile,
    *,
    road: SceneObject,
    foundation: SceneObject,
    entrance_path: SceneObject,
    pad_rise_m: float,
) -> list[SceneObject]:
    """Grade pedestrian access without inventing driveway hardstanding."""
    footpaths = tuple(
        item for item in graded if item.semantic_id.startswith("site.footpath")
    )
    if not footpaths:
        raise ValueError("O1_NO_DRIVE_ACCESS_MISSING_PUBLIC_FOOTPATH")
    access_start_y_m = max(item.geometry.world_bounds.maximum.y_m for item in footpaths)
    house_pad_y_m = foundation.geometry.world_bounds.minimum.y_m
    if access_start_y_m >= house_pad_y_m:
        raise ValueError("O1_NO_DRIVE_ACCESS_NON_POSITIVE_RUN")
    road_surface_height_m = road.geometry.world_bounds.maximum.z_m

    def replace_entrance_path(replacement: SceneObject) -> None:
        graded[:] = [
            replacement if item.semantic_id == entrance_path.semantic_id else item
            for item in graded
        ]

    if profile.frontage_transition == "continuous-slope":
        replacement = _span_frontage_path(
            entrance_path,
            semantic_id=entrance_path.semantic_id,
            start_y_m=access_start_y_m,
            end_y_m=house_pad_y_m,
            start_top_z_m=road_surface_height_m + 0.015,
            end_top_z_m=pad_rise_m + 0.015,
        )
        replace_entrance_path(replacement)
    elif profile.frontage_transition == "slope-steps-landing":
        landing_depth_m = min(0.55, entrance_path.geometry.size_y_m * 0.45)
        landing_start_y_m = house_pad_y_m - landing_depth_m
        available_run_m = landing_start_y_m - access_start_y_m
        stair_run_m = min(1.2, available_run_m * 0.25)
        if stair_run_m < 0.32:
            raise ValueError("O1_NO_DRIVE_MODERATE_ACCESS_INSUFFICIENT_RUN")
        approach_end_y_m = landing_start_y_m - stair_run_m
        approach_end_top_z_m = road_surface_height_m + (
            (pad_rise_m - road_surface_height_m)
            * (approach_end_y_m - access_start_y_m)
            / (house_pad_y_m - access_start_y_m)
        )
        approach = _span_frontage_path(
            entrance_path,
            semantic_id="site.grade.pedestrian-approach",
            start_y_m=access_start_y_m,
            end_y_m=approach_end_y_m,
            start_top_z_m=road_surface_height_m + 0.015,
            end_top_z_m=approach_end_top_z_m + 0.015,
        )
        landing = entrance_path.model_copy(
            update={
                "geometry": entrance_path.geometry.model_copy(
                    update={
                        "center_y_m": landing_start_y_m + landing_depth_m / 2.0,
                        "center_z_m": (
                            pad_rise_m + entrance_path.geometry.size_z_m / 2.0
                        ),
                        "size_y_m": landing_depth_m,
                        "roll_deg": 0.0,
                    }
                )
            }
        )
        replace_entrance_path(landing)
        graded.append(approach)
        graded.extend(_moderate_grade_access_geometry(landing, drive=approach))
    else:
        if profile.frontage_access_start_y_m is None:
            raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_ACCESS_START")
        stair_start_y_m = max(access_start_y_m, profile.frontage_access_start_y_m)
        landing = entrance_path.model_copy(
            update={
                "geometry": entrance_path.geometry.model_copy(
                    update={
                        "center_z_m": (
                            pad_rise_m + entrance_path.geometry.size_z_m / 2.0
                        ),
                        "roll_deg": 0.0,
                    }
                )
            }
        )
        approach = _span_frontage_path(
            entrance_path,
            semantic_id="site.grade.pedestrian-approach",
            start_y_m=access_start_y_m,
            end_y_m=stair_start_y_m,
            start_top_z_m=road_surface_height_m,
            end_top_z_m=road_surface_height_m,
        )
        replace_entrance_path(landing)
        graded.append(approach)
        graded.extend(
            _steep_grade_access_geometry(
                approach,
                landing,
                foundation=foundation,
                ground_base_z_m=road_surface_height_m,
                pad_rise_m=pad_rise_m,
            )
        )

    return _mount_customer_components_to_frontage(
        graded,
        profile,
        road_upper_edge_y_m=road.geometry.world_bounds.maximum.y_m,
        road_surface_height_m=road_surface_height_m,
        house_pad_y_m=house_pad_y_m,
        pad_rise_m=pad_rise_m,
    )


def _span_frontage_path(
    template: SceneObject,
    *,
    semantic_id: str,
    start_y_m: float,
    end_y_m: float,
    start_top_z_m: float,
    end_top_z_m: float,
) -> SceneObject:
    """Place one pedestrian slab between two measured support-surface datums."""
    if not isinstance(template.geometry, BoxGeometry):
        raise ValueError("O1_NO_DRIVE_ACCESS_PATH_NOT_BOX")
    plan_run_m = end_y_m - start_y_m
    if plan_run_m <= 0.0:
        raise ValueError("O1_NO_DRIVE_ACCESS_NON_POSITIVE_PATH_RUN")
    grade_deg = degrees(frontage_grade_angle(end_top_z_m - start_top_z_m, plan_run_m))
    thickness_m = template.geometry.size_z_m
    center_z_m = (start_top_z_m + end_top_z_m) / 2.0 - thickness_m / (
        2.0 * cos(radians(grade_deg))
    )
    return template.model_copy(
        update={
            "semantic_id": semantic_id,
            "geometry": template.geometry.model_copy(
                update={
                    "center_y_m": (start_y_m + end_y_m) / 2.0,
                    "center_z_m": center_z_m,
                    "size_y_m": plan_run_m / cos(radians(grade_deg)),
                    "roll_deg": grade_deg,
                }
            ),
            "tags": tuple(
                dict.fromkeys(
                    (
                        *template.tags,
                        "frontage-grade",
                        "pedestrian-approach",
                        "no-drive",
                    )
                )
            ),
        }
    )


_FRONTAGE_FOLLOWING_SURFACE_KINDS = frozenset(
    {
        SceneObjectKind.SOIL_BED,
        SceneObjectKind.PATIO,
        SceneObjectKind.GRAVEL,
        SceneObjectKind.WATER_EXCLUSION,
    }
)


def _mount_customer_components_to_frontage(
    objects: list[SceneObject],
    profile: ResidentialTerrainProfile,
    *,
    road_upper_edge_y_m: float,
    road_surface_height_m: float,
    house_pad_y_m: float,
    pad_rise_m: float,
) -> list[SceneObject]:
    """Mount every non-structural customer component on the graded terrain.

    The house, rear assembly, driveway, entry path, and explicit grade steps
    have their own anchoring rules.  Every other customer-owned component must
    still be grounded: a wide soil/deck/gravel member follows the local ground
    plane, while vertical objects keep their plumb transform and receive the
    ground elevation beneath their centre.  This prevents a grade from burying
    garden components or leaving trees, boundaries, clutter, and vehicles at
    the former flat-site zero datum.
    """
    if profile.frontage_grade_deg == 0.0:
        return objects
    local_run_m = house_pad_y_m - road_upper_edge_y_m
    if local_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_COMPONENT_SUPPORT_INVALID_RUN")

    def support_height_m(y_m: float) -> float:
        if y_m <= road_upper_edge_y_m:
            return road_surface_height_m
        if y_m >= house_pad_y_m:
            return pad_rise_m
        return road_surface_height_m + (
            (pad_rise_m - road_surface_height_m)
            * (y_m - road_upper_edge_y_m)
            / local_run_m
        )

    mounted: list[SceneObject] = []
    for item in objects:
        if (
            item.owner != "customer"
            or item.semantic_id.startswith(
                ("house.", "rear.", "terrain.", "site.grade.")
            )
            or not isinstance(item.geometry, BoxGeometry)
        ):
            mounted.append(item)
            continue
        bounds = item.geometry.world_bounds
        if item.kind in _FRONTAGE_FOLLOWING_SURFACE_KINDS:
            start_height_m = support_height_m(bounds.minimum.y_m)
            end_height_m = support_height_m(bounds.maximum.y_m)
            plan_run_m = bounds.maximum.y_m - bounds.minimum.y_m
            grade_deg = degrees(
                frontage_grade_angle(end_height_m - start_height_m, plan_run_m)
            )
            geometry = item.geometry.model_copy(
                update={
                    "center_z_m": item.geometry.size_z_m / 2.0
                    + (start_height_m + end_height_m) / 2.0,
                    "size_y_m": plan_run_m / cos(radians(grade_deg)),
                    "roll_deg": grade_deg,
                }
            )
        else:
            elevation_m = support_height_m(item.geometry.center_y_m)
            geometry = item.geometry.model_copy(
                update={
                    "center_z_m": item.geometry.center_z_m
                    + elevation_m
                    - bounds.minimum.z_m
                }
            )
        mounted.append(item.model_copy(update={"geometry": geometry}))
    return mounted


def frontage_grade_angle(rise_m: float, run_m: float) -> float:
    """Return the signed grade angle while rejecting a degenerate transition."""
    if run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_TRANSITION")
    return atan2(rise_m, run_m)
