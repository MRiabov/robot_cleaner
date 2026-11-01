"""Terrain generation, frontage grading, and datum binding."""

from collections.abc import Callable
from math import atan2, copysign, cos, degrees, floor, radians, tan
from random import Random

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Point2D, Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.house_structure.shell import (
    house_front_structural_edge_y_m,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    FrontageGroundProfile,
    HeightFieldTerrain,
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.scene.features.terrain.terrain_kernel import (
    TERRAIN_COLUMN_COUNT,
    TERRAIN_HORIZONTAL_SCALE_M,
    TERRAIN_ORIGIN_M,
    TERRAIN_ROW_COUNT,
    TERRAIN_VERTICAL_SCALE_M,
    terrain_height_samples,
)
from robot_cleaner.simulation.scene.infrastructure.construction.frontage_access import (
    _moderate_grade_access_geometry,
    _steep_grade_access_geometry,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    SceneDifficulty,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType

# Kinds whose declared top face is walkable hard ground: the height map must
# stay exactly on the frontage ground under them, never on top of soft relief.
_HARD_GROUND_KINDS = frozenset(
    {
        SceneObjectType.ROAD,
        SceneObjectType.FOOTPATH,
        SceneObjectType.DRIVEWAY,
        SceneObjectType.PATH,
    }
)

# The shell floor and, on raised forms, the plinth are the house's bearing slab.
_HOUSE_SUPPORT_IDS = frozenset({"house.main", "house.foundation.plinth"})


def _generate_terrain(
    seed: int,
    difficulty: SceneDifficulty,
    topology: ResidentialJobSiteTopology,
    terrain_case: str,
    objects: list[SceneObject],
    profile: ResidentialTerrainProfile,
) -> tuple[HeightFieldTerrain, FrontageGroundProfile | None]:
    """Generate a reproducible height field with flat hardscape and soft ground.

    The terrain—not a display box—is the supporting collision geometry.  It
    carries the same frontage ground the rest of the scene is mounted on: the
    street keeps the job-site datum, the lot climbs from the road surface to the
    house pad, and the house and hard footprints stay flat on that ground.
    Grass and unpaved ground receive bounded low-frequency variation.
    """
    frontage = _frontage_ground_profile(profile, topology, objects)
    lot_vertices = topology.active_lot.vertices
    lot = Bounds3D(
        minimum=Vec3(
            x_m=min(point.x_m for point in lot_vertices),
            y_m=min(point.y_m for point in lot_vertices),
            z_m=0.0,
        ),
        maximum=Vec3(
            x_m=max(point.x_m for point in lot_vertices),
            y_m=max(point.y_m for point in lot_vertices),
            z_m=0.0,
        ),
    )
    map_max_x_m = (
        TERRAIN_ORIGIN_M + (TERRAIN_COLUMN_COUNT - 1) * TERRAIN_HORIZONTAL_SCALE_M
    )
    map_max_y_m = (
        TERRAIN_ORIGIN_M + (TERRAIN_ROW_COUNT - 1) * TERRAIN_HORIZONTAL_SCALE_M
    )
    if (
        lot.minimum.x_m < TERRAIN_ORIGIN_M
        or lot.maximum.x_m > map_max_x_m
        or lot.minimum.y_m < TERRAIN_ORIGIN_M
        or lot.maximum.y_m > map_max_y_m
    ):
        raise ValueError("O1_TERRAIN_MAP_DOES_NOT_COVER_THE_LOT")
    samples = terrain_height_samples(
        seed,
        difficulty,
        topology.house_translation,
        terrain_case,
        frontage=frontage,
        lot=lot,
        flat_footprints=_flat_ground_footprints(objects),
    )
    return (
        HeightFieldTerrain(
            semantic_id="terrain.job_site.heightfield",
            origin_x_m=TERRAIN_ORIGIN_M,
            origin_y_m=TERRAIN_ORIGIN_M,
            horizontal_scale_m=TERRAIN_HORIZONTAL_SCALE_M,
            vertical_scale_m=TERRAIN_VERTICAL_SCALE_M,
            height_samples=samples,
        ),
        frontage,
    )


def _frontage_ground_profile(
    profile: ResidentialTerrainProfile,
    topology: ResidentialJobSiteTopology,
    objects: list[SceneObject],
) -> FrontageGroundProfile | None:
    """Bind the recorded frontage datums to the lot the height map covers.

    A level request keeps the scene's historic job-site datum; every graded
    request must already carry the road surface, the pad datum, and the realised
    rise, so the ground the height map carries is the one the house was moved
    to rather than a second approximation of it.
    """
    if profile.frontage_grade_deg == 0.0:
        return None
    road_surface_m = profile.frontage_road_surface_height_m
    road_upper_edge_y_m = profile.frontage_road_upper_edge_y_m
    house_pad_y_m = profile.frontage_house_pad_datum_y_m
    target_rise_m = profile.frontage_target_rise_m
    if (
        road_surface_m is None
        or road_upper_edge_y_m is None
        or house_pad_y_m is None
        or target_rise_m is None
    ):
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_GROUND_PROFILE")
    # The house must stand on its pad even where a shell overhangs the lot edge;
    # a ground height map that stops at the lot would bury that edge in the street
    # datum. The graded span therefore covers the bearing slabs as well.
    support_x_m = tuple(
        (bounds.minimum.x_m, bounds.maximum.x_m)
        for item in objects
        if isinstance(item.geometry, BoxGeometry)
        and item.semantic_id in _HOUSE_SUPPORT_IDS
        for bounds in (item.geometry.world_frame_bounds,)
    )
    # The level apron runs from the lot's front edge to the structural climb.
    # A continuous or stepped grade owns the whole frontage; a severe grade
    # hands the climb to the explicit stairs and terraces and leaves the ground
    # level either side of them.
    if profile.frontage_transition == "terraces-retaining-stairs":
        entrance_path = next(
            (item for item in objects if item.semantic_id == "terrain.entrance-path"),
            None,
        )
        if (
            profile.frontage_access_start_y_m is None
            or entrance_path is None
            or not isinstance(entrance_path.geometry, BoxGeometry)
        ):
            raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_STEEP_GROUND")
        apron_end_y_m = profile.frontage_access_start_y_m
        pad_y_m = entrance_path.geometry.world_frame_bounds.minimum.y_m
    else:
        apron_end_y_m = topology.lot_origin.y_m
        pad_y_m = house_pad_y_m
    # The pad datum is read back from the nearest lattice sample, so let the ramp
    # reach the pad at the lattice line on or before the house front. Otherwise a
    # sample one cell down-slope leaves the foundation corner up to half a cell of
    # grade above the ground it rests on.
    pad_grid_y_m = TERRAIN_ORIGIN_M + TERRAIN_HORIZONTAL_SCALE_M * floor(
        (pad_y_m - TERRAIN_ORIGIN_M) / TERRAIN_HORIZONTAL_SCALE_M
    )
    apron_end_y_m = min(apron_end_y_m, pad_grid_y_m - TERRAIN_HORIZONTAL_SCALE_M)
    if apron_end_y_m <= topology.lot_origin.y_m:
        apron_end_y_m = topology.lot_origin.y_m
    # A stepped transition keeps its stairs in an entrance corridor and carries a
    # level platform either side, deep enough to hold a window approach. Without
    # it the robot would have to stand and work on the ramp.
    stepped = profile.frontage_transition in {
        "slope-steps-landing",
        "terraces-retaining-stairs",
    }
    entrance_path = next(
        (item for item in objects if item.semantic_id == "terrain.entrance-path"),
        None,
    )
    if (
        stepped
        and entrance_path is not None
        and isinstance(entrance_path.geometry, BoxGeometry)
    ):
        bounds = entrance_path.geometry.world_frame_bounds
        corridor_minimum_x_m = bounds.minimum.x_m - _FRONTAGE_CORRIDOR_MARGIN_M
        corridor_maximum_x_m = bounds.maximum.x_m + _FRONTAGE_CORRIDOR_MARGIN_M
        platform_start_y_m = TERRAIN_ORIGIN_M + TERRAIN_HORIZONTAL_SCALE_M * floor(
            (pad_grid_y_m - _FRONTAGE_PLATFORM_APRON_M - TERRAIN_ORIGIN_M)
            / TERRAIN_HORIZONTAL_SCALE_M
        )
        pad_apron_y_m = min(
            pad_grid_y_m - TERRAIN_HORIZONTAL_SCALE_M,
            max(apron_end_y_m + TERRAIN_HORIZONTAL_SCALE_M, platform_start_y_m),
        )
    else:
        corridor_minimum_x_m = None
        corridor_maximum_x_m = None
        pad_apron_y_m = pad_grid_y_m
    # The nearest lattice sample can sit one cell outside a footprint edge, so
    # the graded span carries the same one-cell margin the flat mask uses.
    margin_m = TERRAIN_HORIZONTAL_SCALE_M
    return FrontageGroundProfile(
        lot_minimum_x_m=min(
            topology.lot_origin.x_m,
            *(minimum_x_m for minimum_x_m, _maximum_x_m in support_x_m),
        )
        - margin_m,
        lot_maximum_x_m=max(
            topology.lot_origin.x_m + topology.lot_width_m,
            *(maximum_x_m for _minimum_x_m, maximum_x_m in support_x_m),
        )
        + margin_m,
        road_upper_edge_y_m=road_upper_edge_y_m,
        apron_end_y_m=apron_end_y_m,
        house_pad_y_m=pad_grid_y_m,
        pad_apron_y_m=pad_apron_y_m,
        road_surface_height_m=road_surface_m,
        house_pad_height_m=road_surface_m + target_rise_m,
        entrance_corridor_x_min_m=corridor_minimum_x_m,
        entrance_corridor_x_max_m=corridor_maximum_x_m,
    )


def _flat_ground_footprints(objects: list[SceneObject]) -> tuple[Bounds3D, ...]:
    """Return the plan footprints whose ground is the frontage ground itself.

    Previously the kernel held house-local rectangles that matched one profile;
    every other shell, drive, and path got relief through its walls. The scene
    already names its hard surfaces and its bearing slabs, so the height map
    reads those instead of a duplicated constant.
    """
    return tuple(
        item.geometry.world_frame_bounds
        for item in objects
        if isinstance(item.geometry, BoxGeometry)
        and (
            item.semantic_id in _HOUSE_SUPPORT_IDS
            or item.scene_object_type in _HARD_GROUND_KINDS
            or item.semantic_id.startswith("rear.")
        )
    )


def _terrain_profile(
    seed: int,
    profile_id: str,
    difficulty: SceneDifficulty,
    terrain_case: str,
    *,
    frontage_grade_deg: float | None,
) -> ResidentialTerrainProfile:
    """Select terrain semantics; the backend owns the concrete family mapping."""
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
        semantic_id="terrain.job_site.profile",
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
            # adding an artificial height discontinuity at either hard edge.
            return round(grade_deg, 1)


_O1_FRONTAGE_TERRAIN_GRID_M = 0.25
_O1_STEEP_FRONTAGE_ELEVATION_CAP_M = 1.5
# A structural transition owns this much frontage; the rest of the lot stays
# level at the house pad so the house and its garden are not left on a ramp.
_O1_STEEP_FRONTAGE_ACCESS_RUN_M = 2.5
# A stepped frontage leaves this much level platform in front of the house,
# enough for a window approach pose, with the stairs cut through it.
_FRONTAGE_PLATFORM_APRON_M = 2.5
_FRONTAGE_CORRIDOR_MARGIN_M = 0.3


def _place_graded_frontage_on_terrain_grid(
    topology: ResidentialJobSiteTopology,
    profile: ResidentialTerrainProfile,
    profile_id: str,
    seed: int,
    house_form: str | None,
) -> tuple[ResidentialJobSiteTopology, ResidentialTerrainProfile]:
    """Place a requested grade on exact, declared terrain patch bounds.

    Built-in terrain patches require their dimensions to be integral
    multiples of the horizontal scale.  The road datum itself may be at any
    job-site-frame coordinate, but the road-to-house-pad *run* must therefore be
    grid-aligned.  We make that bounded placement choice in the job-site compiler,
    before property-owner geometry, paths, regions, and task poses are generated.

    This is not an adapter-side repair: the emitted topology and terrain profile
    keep the adjustment, so the same two compiled datums reach the scene.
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
        house_front_structural_edge_y_m(profile_id, seed, house_form=house_form)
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
    # A nearest-cell placement is bounded to half a cell.  Keep, rather than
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
    road = by_id.get("job_site.road")
    foundation = _frontage_foundation_support(by_id)
    entrance_path = by_id.get("terrain.entrance-path")
    if road is None or foundation is None or entrance_path is None:
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_SCENE_OBJECT")
    road_surface_height_m = road.geometry.world_frame_bounds.maximum.z_m
    house_pad_y_m = foundation.geometry.world_frame_bounds.minimum.y_m
    requested_rise_m = tan(radians(profile.frontage_grade_deg)) * (
        house_pad_y_m - road.geometry.center_y_m
    )
    # The road is the job-site base datum and the house pad always remains within
    # ±1.5 m of it. Requested angle chooses the local access treatment, not an
    # unbounded elevation difference across an arbitrary frontage depth.
    elevation_cap_m = _O1_STEEP_FRONTAGE_ELEVATION_CAP_M
    target_rise_m = copysign(
        min(abs(requested_rise_m), elevation_cap_m), requested_rise_m
    )
    if profile.frontage_transition == "terraces-retaining-stairs":
        # A severe request uses a *shorter run* with a structural transition
        # rather than stretching the climb across the whole frontage: a 1.5 m
        # rise at 18 degrees would otherwise consume five metres of garden and
        # leave no level ground for the house or for a qualified lower apron.
        # The capped run stays aligned to the native 0.25 m terrain lattice.
        raw_access_run_m = abs(target_rise_m) / tan(
            radians(abs(profile.frontage_grade_deg))
        )
        access_run_m = (
            round(
                min(raw_access_run_m, _O1_STEEP_FRONTAGE_ACCESS_RUN_M)
                / _O1_FRONTAGE_TERRAIN_GRID_M
            )
            * _O1_FRONTAGE_TERRAIN_GRID_M
        )
        if access_run_m <= 0.0:
            raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_ACCESS_RUN")
        access_start_y_m = (
            entrance_path.geometry.world_frame_bounds.minimum.y_m - access_run_m
        )
    else:
        access_start_y_m = road.geometry.world_frame_bounds.maximum.y_m
    return profile.model_copy(
        update={
            "frontage_road_datum_y_m": road.geometry.center_y_m,
            "frontage_house_pad_datum_y_m": house_pad_y_m,
            "frontage_road_surface_height_m": road_surface_height_m,
            "frontage_road_base_height_m": road.geometry.world_frame_bounds.minimum.z_m,
            "frontage_road_lower_edge_y_m": road.geometry.world_frame_bounds.minimum.y_m,
            "frontage_road_upper_edge_y_m": road.geometry.world_frame_bounds.maximum.y_m,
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
    objects: list[SceneObject],
    profile: ResidentialTerrainProfile,
    frontage: FrontageGroundProfile | None,
    terrain: HeightFieldTerrain,
) -> list[SceneObject]:
    """Build the selected road-to-house elevation relationship.

    The road remains at its public datum.  The house and its foundation are
    translated as one plumb assembly to the independently sampled house-pad
    datum.  Continuous shallow grades use inclined hardscape; the moderate case
    adds an entrance landing and steps, while the steep case explicitly replaces
    a fictitious drive ramp with terraced ground, retaining faces, and stairs.
    The backend owns the continuous terrain samples beneath these structures; this
    compiler owns the named architectural transitions between them.
    """
    if frontage is None:
        return objects
    by_id = {item.semantic_id: item for item in objects}
    road = by_id.get("job_site.road")
    foundation = _frontage_foundation_support(by_id)
    drive = by_id.get("terrain.driveway")
    entrance_path = by_id.get("terrain.entrance-path")
    if road is None or foundation is None or entrance_path is None:
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_SCENE_OBJECT")
    road_y_m = road.geometry.center_y_m
    house_pad_y_m = foundation.geometry.world_frame_bounds.minimum.y_m
    horizontal_run_m = house_pad_y_m - road_y_m
    if horizontal_run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_NON_POSITIVE_RUN")
    # The height map carries this same pad height under the foundation, so the
    # house is translated onto the ground it actually rests on.
    pad_rise_m = frontage.house_pad_height_m
    support_translation_m = (
        pad_rise_m - foundation.geometry.world_frame_bounds.minimum.z_m
    )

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
            raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_SCENE_OBJECT")
        return _apply_no_drive_frontage_grade(
            graded,
            profile,
            road=road,
            foundation=graded_foundation,
            entrance_path=entrance_path,
            pad_rise_m=pad_rise_m,
            frontage=frontage,
            terrain=terrain,
        )

    drive_bounds = drive.geometry.world_frame_bounds
    drive_start_y_m = drive_bounds.minimum.y_m
    drive_end_y_m = drive_bounds.maximum.y_m

    def replace_geometry(item: SceneObject, **updates: float) -> SceneObject:
        return item.model_copy(
            update={"geometry": item.geometry.model_copy(update=updates)}
        )

    if profile.frontage_transition != "terraces-retaining-stairs":
        # The public crossing owns the span from the road's far edge to the
        # property-owner driveway.  Start the property-owner slope at its actual physical
        # start, not at the road edge behind that separate slab; otherwise the
        # compiler creates a hidden height discontinuity below their named
        # join.  The small 15 mm finish separation is intentional.
        local_grade_start_y_m = (
            drive.geometry.center_y_m - drive.geometry.size_y_m / 2.0
        )
        if house_pad_y_m <= local_grade_start_y_m:
            raise ValueError("O1_FRONTAGE_GRADE_INVALID_LOCAL_SUPPORT_RUN")

        def local_ground_height_m(x_m: float, y_m: float) -> float:
            """Read the height map's own ground, never a copy."""
            return terrain.height_at_m(x_m, y_m)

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
                local_ground_height_m(geometry.center_x_m, plan_start_y_m)
                + hardscape_clearance_m
            )
            end_height_m = (
                local_ground_height_m(geometry.center_x_m, plan_end_y_m)
                + hardscape_clearance_m
            )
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
            # the real backend join views.  The named entrance-path component
            # is the final landing; the preceding grade is owned exclusively
            # by the individual stair components below.
            if not isinstance(entrance_path.geometry, BoxGeometry):
                raise ValueError("O1_MODERATE_GRADE_PATH_NOT_BOX")
            landing_depth_m = min(0.55, entrance_path.geometry.size_y_m * 0.45)
            foundation_bounds = graded_by_id[
                "house.foundation.plinth"
            ].geometry.world_frame_bounds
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
        return _mount_property_owner_components_to_frontage(
            graded, profile, frontage=frontage, terrain=terrain
        )

    # A 30-degree house-to-road relationship cannot be represented as a
    # fabricated drivable plane.  Preserve only a low entrance apron, then
    # construct the climb from discrete, collision-bearing steps and terraces.
    if profile.frontage_access_start_y_m is None:
        raise ValueError("O1_FRONTAGE_GRADE_UNBOUND_ACCESS_START")
    apron_length_m = (
        profile.frontage_access_start_y_m
        - drive.geometry.world_frame_bounds.minimum.y_m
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
        raise ValueError("O1_FRONTAGE_GRADE_MISSING_DATUM_SCENE_OBJECT")
    graded.extend(
        _steep_grade_access_geometry(
            drive,
            entrance_path,
            foundation=graded_foundation,
            ground_base_z_m=road.geometry.world_frame_bounds.maximum.z_m,
            pad_rise_m=pad_rise_m,
        )
    )
    return _mount_property_owner_components_to_frontage(
        graded, profile, frontage=frontage, terrain=terrain
    )


def _apply_no_drive_frontage_grade(
    graded: list[SceneObject],
    profile: ResidentialTerrainProfile,
    *,
    road: SceneObject,
    foundation: SceneObject,
    entrance_path: SceneObject,
    pad_rise_m: float,
    frontage: FrontageGroundProfile,
    terrain: HeightFieldTerrain,
) -> list[SceneObject]:
    """Grade pedestrian access without inventing driveway hardstanding."""
    footpaths = tuple(
        item for item in graded if item.semantic_id.startswith("job_site.footpath")
    )
    if not footpaths:
        raise ValueError("O1_NO_DRIVE_ACCESS_MISSING_PUBLIC_FOOTPATH")
    access_start_y_m = max(
        item.geometry.world_frame_bounds.maximum.y_m for item in footpaths
    )
    house_pad_y_m = foundation.geometry.world_frame_bounds.minimum.y_m
    if access_start_y_m >= house_pad_y_m:
        raise ValueError("O1_NO_DRIVE_ACCESS_NON_POSITIVE_RUN")
    road_surface_height_m = road.geometry.world_frame_bounds.maximum.z_m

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
            semantic_id="job_site.grade.pedestrian-approach",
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
            semantic_id="job_site.grade.pedestrian-approach",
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

    return _mount_property_owner_components_to_frontage(
        graded, profile, frontage=frontage, terrain=terrain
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
    """Place one pedestrian slab between two measured support datums."""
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


_FRONTAGE_FOLLOWING_GROUND_TYPES = frozenset(
    {
        SceneObjectType.SOIL_BED,
        SceneObjectType.PATIO,
        SceneObjectType.GRAVEL,
        SceneObjectType.WATER_EXCLUSION,
    }
)


def _mount_property_owner_components_to_frontage(
    objects: list[SceneObject],
    profile: ResidentialTerrainProfile,
    *,
    frontage: FrontageGroundProfile,
    terrain: HeightFieldTerrain,
) -> list[SceneObject]:
    """Mount every non-structural property-owner component on the graded terrain.

    The house, rear assembly, driveway, entry path, and explicit grade steps
    have their own anchoring rules.  Every other component the property owner
    owns must still be grounded: a wide soil/deck/gravel member follows the
    local ground plane, while vertical scene objects keep their plumb transform
    and receive the ground elevation beneath their centre.  This prevents a
    grade from burying garden components or leaving trees, job site edges,
    clutter, and vehicles at the former flat job-site zero datum.
    """
    if profile.frontage_grade_deg == 0.0:
        return objects

    def support_height_m(x_m: float, y_m: float) -> float:
        """Read the height map the backend will actually collide.

        The frontage profile is only the base grade; soft relief is added on
        top of it. Mounting garden components on the base left them under the
        ground wherever relief rose, which is what buried the trees and fences.
        """
        return terrain.height_at_m(x_m, y_m)

    from robot_cleaner.simulation.scene.features.vegetation.vegetation import (
        tree_assembly_id,
        tree_assembly_lifts,
    )

    tree_lifts = tree_assembly_lifts(objects, support_height_m)
    west_job_site_edge_members = tuple(
        item
        for item in objects
        if item.semantic_id.startswith("job_site_edge.west.")
        and isinstance(item.geometry, BoxGeometry)
    )
    west_job_site_edge_top_z_m = max(
        (
            max(
                support_height_m(
                    item.geometry.center_x_m,
                    item.geometry.world_frame_bounds.minimum.y_m,
                ),
                support_height_m(
                    item.geometry.center_x_m,
                    item.geometry.world_frame_bounds.maximum.y_m,
                ),
            )
            + item.geometry.size_z_m
            for item in west_job_site_edge_members
        ),
        default=0.0,
    )
    mounted: list[SceneObject] = []
    for item in objects:
        if (
            item.owner != "property_owner"
            or item.semantic_id.startswith(
                ("house.", "rear.", "terrain.", "job_site.grade.")
            )
            or not isinstance(item.geometry, BoxGeometry)
        ):
            mounted.append(item)
            continue
        bounds = item.geometry.world_frame_bounds
        tree_id = tree_assembly_id(item.semantic_id, tree_lifts)
        if tree_id is not None:
            geometry = item.geometry.model_copy(
                update={"center_z_m": item.geometry.center_z_m + tree_lifts[tree_id]}
            )
        elif (
            item.parent_id is not None
            and item.parent_id.startswith("access.")
            and "operable-hardware" in item.tags
        ):
            geometry = item.geometry.model_copy(
                update={
                    "center_z_m": item.geometry.center_z_m
                    + support_height_m(
                        item.geometry.center_x_m, item.geometry.center_y_m
                    )
                }
            )
        elif item.scene_object_type in _FRONTAGE_FOLLOWING_GROUND_TYPES:
            start_height_m = support_height_m(
                item.geometry.center_x_m, bounds.minimum.y_m
            )
            end_height_m = support_height_m(
                item.geometry.center_x_m, bounds.maximum.y_m
            )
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
        elif item.semantic_id.startswith(
            "job_site_edge."
        ) and item.scene_object_type in {
            SceneObjectType.FENCE,
            SceneObjectType.HEDGE,
        }:
            followed = _follow_ground_member(item, support_height_m)
            geometry = (
                followed
                if followed is not None
                else item.geometry.model_copy(
                    update={
                        "center_z_m": item.geometry.center_z_m
                        + support_height_m(
                            item.geometry.center_x_m, item.geometry.center_y_m
                        )
                        - bounds.minimum.z_m
                    }
                )
            )
        elif (
            item.semantic_id.startswith("job_site_edge.")
            and item.scene_object_type is SceneObjectType.WALL
        ):
            # A long plumb job-site edge cannot be grounded by lifting its centre:
            # that makes the uphill half float and buries the downhill half.
            # Preserve the intended visible height above the highest endpoint,
            # and extend the member down to the scene datum (or lower for a
            # downhill frontage). The buried portion acts as the retaining
            # foundation and leaves no daylight under the wall.
            support_start_m = support_height_m(
                item.geometry.center_x_m, bounds.minimum.y_m
            )
            support_end_m = support_height_m(
                item.geometry.center_x_m, bounds.maximum.y_m
            )
            bottom_z_m = min(0.0, support_start_m, support_end_m)
            top_z_m = (
                west_job_site_edge_top_z_m
                if item.semantic_id.startswith("job_site_edge.west.")
                else max(support_start_m, support_end_m) + item.geometry.size_z_m
            )
            geometry = item.geometry.model_copy(
                update={
                    "center_z_m": (bottom_z_m + top_z_m) / 2.0,
                    "size_z_m": top_z_m - bottom_z_m,
                }
            )
        else:
            elevation_m = support_height_m(
                item.geometry.center_x_m, item.geometry.center_y_m
            )
            geometry = item.geometry.model_copy(
                update={
                    "center_z_m": item.geometry.center_z_m
                    + elevation_m
                    - bounds.minimum.z_m
                }
            )
        mounted.append(item.model_copy(update={"geometry": geometry}))
    return mounted


def _follow_ground_member(
    item: SceneObject, support_height_m: Callable[[float, float], float]
) -> BoxGeometry | None:
    """Tilt one long, narrow member so its base follows the ground under it.

    A level panel spanning sloping ground either floats at one end or is eaten
    at the other. Fences, hedges, and their posts are plumb members, so their
    long axis follows the sampled ground and their own height stays constant.
    Short members (a post) are left to the centre lift.
    """
    geometry = item.geometry
    if not isinstance(geometry, BoxGeometry):
        return None
    along_x_m = geometry.size_x_m >= geometry.size_y_m
    run_m = geometry.size_x_m if along_x_m else geometry.size_y_m
    if run_m < 1.0:
        return None
    half_run_m = run_m / 2.0
    if along_x_m:
        start_m = support_height_m(
            geometry.center_x_m - half_run_m, geometry.center_y_m
        )
        end_m = support_height_m(geometry.center_x_m + half_run_m, geometry.center_y_m)
    else:
        start_m = support_height_m(
            geometry.center_x_m, geometry.center_y_m - half_run_m
        )
        end_m = support_height_m(geometry.center_x_m, geometry.center_y_m + half_run_m)
    if abs(end_m - start_m) < 1.0e-4:
        return None
    angle_deg = degrees(atan2(end_m - start_m, run_m))
    half_thickness_m = geometry.size_z_m / (2.0 * cos(radians(angle_deg)))
    center_z_m = (start_m + end_m) / 2.0 + half_thickness_m
    if along_x_m:
        return geometry.model_copy(
            update={
                "center_z_m": center_z_m,
                "size_x_m": run_m / cos(radians(angle_deg)),
                "pitch_deg": -angle_deg,
            }
        )
    return geometry.model_copy(
        update={
            "center_z_m": center_z_m,
            "size_y_m": run_m / cos(radians(angle_deg)),
            "roll_deg": angle_deg,
        }
    )


def frontage_grade_angle(rise_m: float, run_m: float) -> float:
    """Return the signed grade angle while rejecting a degenerate transition."""
    if run_m <= 0.0:
        raise ValueError("O1_FRONTAGE_GRADE_INVALID_TRANSITION")
    return atan2(rise_m, run_m)
