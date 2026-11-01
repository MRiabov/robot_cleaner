"""Residential scene build sequence."""

from collections.abc import Callable
from random import Random

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Vec3
from robot_cleaner.simulation.scene.features.backyard.access_plan import (
    compile_scene_access,
)
from robot_cleaner.simulation.scene.features.backyard.backyard import (
    build_backyard_objects,
    has_attached_west,
    water_exclusion_no_go,
)
from robot_cleaner.simulation.scene.features.backyard.side_gate_access import (
    backyard_accesses_are_gated,
)
from robot_cleaner.simulation.scene.features.front_garden.front_garden import (
    build_front_garden_objects,
)
from robot_cleaner.simulation.scene.features.front_garden.frontage_assembly import (
    build_front_job_site_edge_assembly,
)
from robot_cleaner.simulation.scene.features.front_garden.garden import (
    _garden_composition,
)
from robot_cleaner.simulation.scene.features.front_garden.garden_models import (
    select_garden_variants,
)
from robot_cleaner.simulation.scene.features.front_garden.operable_gates import (
    compile_operable_side_gate,
)
from robot_cleaner.simulation.scene.features.front_garden.side_gates import (
    build_side_gate_objects,
)
from robot_cleaner.simulation.scene.features.glazing.decorative_window_grids import (
    compile_between_glass_window_grids,
)
from robot_cleaner.simulation.scene.features.glazing.operable_windows import (
    compile_operable_window_examples,
)
from robot_cleaner.simulation.scene.features.house_structure.extensions import (
    _append_extension_wall,
    _fallback_house_form,
    _house_finished_floor_z_m,
    _rear_extension_wall_height_m,
    _shared_extension_garden_walls,
    _translate_property_owner_scene_objects,
    extension_wall_specs,
    extension_wall_without_apertures,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.house_structure.shell import (
    build_house_shell,
    house_rear_structural_wall_y_m,
    house_shell_width_m,
)
from robot_cleaner.simulation.scene.features.imported_assets.ordinary_objects import (
    build_o8_frontage_objects,
    build_o8_ordinary_objects,
)
from robot_cleaner.simulation.scene.features.openings.panes import (
    compile_o3_pane_surfaces,
)
from robot_cleaner.simulation.scene.features.openings.soiling import (
    compile_window_soiling,
)
from robot_cleaner.simulation.scene.features.street_base.neighbourhood import (
    adjoining_width_m_for,
    build_job_site_neighbourhood_context,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    HeightFieldTerrain,
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.scene.features.terrain.terrain import (
    _apply_frontage_grade,
    _bind_frontage_datums,
    _generate_terrain,
    _place_graded_frontage_on_terrain_grid,
    _terrain_profile,
)
from robot_cleaner.simulation.scene.features.vegetation.vegetation import (
    build_vegetation_objects,
    ground_vegetation,
    relocate_distant_tree,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.composition import (
    _compile_generated_objects,
    _composition_contract,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.job_specification import (
    build_job_specification,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.pane_surfaces import (
    first_pane_surface_per_window,
)
from robot_cleaner.simulation.scene.infrastructure.construction.frontage_access import (
    _frontage_access_outcomes,
    _frontage_drive_support_decision,
    _terrain_case,
)
from robot_cleaner.simulation.scene.infrastructure.construction.frontage_topology import (
    constrain_frontage_topology,
)
from robot_cleaner.simulation.scene.infrastructure.construction.frontages import (
    build_frontage_context,
    sample_frontage,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    ResidentialGenerationProfile,
)
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
    ResidentialProfile,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    RearExtensionFootprint,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.queries.surfaces import (
    SupportQuery,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    REAR_GARDEN_FRONT_LOCAL_Y_M,
    REAR_LOT_INSET_M,
    ResidentialJobSiteTopology,
    fit_house_inside_lot,
    sample_residential_topology,
    settlement_family_for_form,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
    select_cleanable_panes,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

GENERATOR_REVISION = "p0-residential-grammar-v16"
ASSET_CATALOG_REVISION = "p0-primitive-residential-v2"


SceneSupportCompiler = Callable[
    [ResidentialTerrainProfile, tuple[SceneObject, ...]],
    tuple[HeightFieldTerrain, tuple[SceneObject, ...]],
]


class ResidentialSceneGenerator:
    """Build repeatable semantic scenes with independently varied grammar elements."""

    def generate(
        self,
        seed: int,
        profile_id: str | ResidentialGenerationProfile,
        *,
        frontage_grade_deg: float | None = None,
        topology_override: ResidentialJobSiteTopology | None = None,
        support_compiler: SceneSupportCompiler | None = None,
        require_executable_front_route: bool = False,
    ) -> ResidentialSceneSpec:
        """Generate one scene and qualify its spawn against its final support field."""
        profile = (
            next(item for item in FIXED_PROFILES if item.profile_id == profile_id)
            if isinstance(profile_id, str)
            else ResidentialProfile(
                profile_id=profile_id.profile_id,
                feature_tags=("custom-profile", *profile_id.building_forms),
                difficulty=profile_id.difficulty,
                source_reference=profile_id.source_reference,
                generation_profile=profile_id,
            )
        )
        recipe = (
            sample_frontage(profile.generation_profile, seed)
            if profile.generation_profile is not None
            else None
        )
        random = Random(seed)
        garden_materials = select_garden_variants(seed)
        house_form = (
            recipe.house_form
            if recipe is not None
            else _fallback_house_form(profile.profile_id)
        )
        shell_form = recipe.house_form if recipe is not None else None
        expected_family = settlement_family_for_form(house_form)
        if topology_override is not None and (
            topology_override.house_form != house_form
            or topology_override.settlement_family is not expected_family
        ):
            raise ValueError("RESIDENTIAL_TOPOLOGY_OVERRIDE_FORM_MISMATCH")
        topology = topology_override or sample_residential_topology(
            seed, expected_family, house_form
        )
        if topology_override is None:
            topology = constrain_frontage_topology(
                topology,
                profile_id=profile.profile_id,
                features=(
                    recipe.features if recipe is not None else profile.feature_tags
                ),
            )
        terrain_case = _terrain_case(seed)
        # A fixed reference owns its observed job site morphology.  Sampling a
        # second, unrelated frontage grade can turn a level reference into a
        # steep terrain problem (and previously put generic hillside stairs in
        # front of the Reference 12 villa).  Explicit grade overrides remain
        # available to exercise O1 terrain capability independently.
        effective_frontage_grade_deg = (
            frontage_grade_deg
            if frontage_grade_deg is not None
            else 0.0
            if profile.source_reference is not None
            else None
        )
        terrain_profile = _terrain_profile(
            seed,
            profile.profile_id,
            profile.difficulty,
            terrain_case,
            frontage_grade_deg=effective_frontage_grade_deg,
        )
        topology, terrain_profile = _place_graded_frontage_on_terrain_grid(
            topology,
            terrain_profile,
            profile.profile_id,
            seed,
            shell_form,
        )
        topology = fit_house_inside_lot(
            topology,
            house_shell_width_m(profile.profile_id, seed, house_form=shell_form),
        )
        objects: list[SceneObject] = []
        add = objects.append
        lot = topology.active_lot
        stay = topology.stay_region
        no_go = topology.no_go_regions
        driveway_center_x_m, driveway_width_m = {
            "SINGLE": (3.0, 4.2),
            "SHARED": (3.4, 5.6),
            "NONE": (5.45, 1.1),
        }[topology.drive_variant]
        has_driveway = topology.drive_variant != "NONE"
        driveway_world_frame_x_m = driveway_center_x_m + topology.house_translation.x_m
        street_left_x_m = topology.lot_origin.x_m - 1.0
        street_right_x_m = topology.lot_origin.x_m + topology.lot_width_m + 1.0
        crossing_left_x_m = driveway_world_frame_x_m - driveway_width_m / 2.0
        crossing_right_x_m = driveway_world_frame_x_m + driveway_width_m / 2.0
        # Keep the neutral route proxy equal to the acceptance-selected sedan
        # family. Vans are optional development fixtures in the P0 catalog.
        vehicle_family = "sedan"
        vehicle_size = (1.79, 4.38, 1.41)
        add(
            _scene_object(
                "job_site.road",
                SceneObjectType.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                topology.lot_origin.x_m + topology.lot_width_m / 2.0,
                topology.lot_origin.y_m
                - topology.kerb_width_m
                - topology.verge_width_m
                - topology.footpath_width_m
                - topology.road_width_m / 2.0,
                0.05,
                topology.lot_width_m + 20.0,
                topology.road_width_m,
                0.1,
                MountingSurfaceMaterial.TARMAC,
                "public",
                tags=("public", "street"),
            )
        )
        drain_center_x_m = topology.lot_origin.x_m + topology.lot_width_m * 0.72
        drain_half_width_m = 0.48 / 2.0
        if not has_driveway and seed % 2 != 0:
            kerb_segments = [("", street_left_x_m, street_right_x_m)]
        elif not has_driveway:
            kerb_segments = [
                ("", street_left_x_m, drain_center_x_m - drain_half_width_m),
                (".east", drain_center_x_m + drain_half_width_m, street_right_x_m),
            ]
        else:
            kerb_segments = [("", street_left_x_m, crossing_left_x_m)]
            if seed % 2 == 0:
                kerb_segments.extend(
                    (
                        (
                            ".east.west",
                            crossing_right_x_m,
                            drain_center_x_m - drain_half_width_m,
                        ),
                        (
                            ".east.east",
                            drain_center_x_m + drain_half_width_m,
                            street_right_x_m,
                        ),
                    )
                )
            else:
                kerb_segments.append((".east", crossing_right_x_m, street_right_x_m))
        frontage_span_segments = (
            (
                ("", street_left_x_m, crossing_left_x_m),
                (".east", crossing_right_x_m, street_right_x_m),
            )
            if has_driveway
            else (("", street_left_x_m, street_right_x_m),)
        )
        for suffix, left_x_m, right_x_m in kerb_segments:
            add(
                _scene_object(
                    f"job_site.kerb{suffix}",
                    SceneObjectType.FOOTPATH,
                    InteractionRole.STATIC_COLLIDABLE,
                    (left_x_m + right_x_m) / 2.0,
                    topology.lot_origin.y_m
                    - topology.footpath_width_m
                    - topology.verge_width_m
                    - topology.kerb_width_m / 2.0,
                    0.08,
                    right_x_m - left_x_m,
                    topology.kerb_width_m,
                    0.16,
                    MountingSurfaceMaterial.STONE,
                    "public",
                    tags=("public", "kerb"),
                )
            )
        if topology.verge_width_m > 0.0:
            for suffix, left_x_m, right_x_m in frontage_span_segments:
                add(
                    _scene_object(
                        f"job_site.verge{suffix}",
                        SceneObjectType.LAWN,
                        InteractionRole.STATIC_COLLIDABLE,
                        (left_x_m + right_x_m) / 2.0,
                        topology.lot_origin.y_m
                        - topology.footpath_width_m
                        - topology.verge_width_m / 2.0,
                        0.03,
                        right_x_m - left_x_m,
                        topology.verge_width_m,
                        0.06,
                        MountingSurfaceMaterial.GRASS,
                        "public",
                        tags=("public", "verge"),
                    )
                )
        for suffix, left_x_m, right_x_m in frontage_span_segments:
            add(
                _scene_object(
                    f"job_site.footpath{suffix}",
                    SceneObjectType.FOOTPATH,
                    InteractionRole.STATIC_COLLIDABLE,
                    (left_x_m + right_x_m) / 2.0,
                    topology.lot_origin.y_m - topology.footpath_width_m / 2.0,
                    0.1,
                    right_x_m - left_x_m,
                    topology.footpath_width_m,
                    0.1,
                    MountingSurfaceMaterial.PAVING,
                    "public",
                    tags=("public", "job_site_edge"),
                )
            )
        if seed % 2 == 0:
            add(
                _scene_object(
                    "job_site.drain.frontage",
                    SceneObjectType.DRAIN,
                    InteractionRole.STATIC_COLLIDABLE,
                    drain_center_x_m,
                    topology.lot_origin.y_m
                    - topology.footpath_width_m
                    - topology.verge_width_m
                    - topology.kerb_width_m / 2.0,
                    0.085,
                    0.48,
                    topology.kerb_width_m * 1.15,
                    0.03,
                    MountingSurfaceMaterial.METAL,
                    "public",
                    tags=("public", "drain", "street-drainage", "kerb-recess"),
                )
            )
        rear_extension_depth_m = 2.0
        rear_extension_front_y_m = (
            house_rear_structural_wall_y_m(
                profile.profile_id, seed, house_form=shell_form
            )
            - 0.12
        )
        rear_extension_centre_y_m = (
            rear_extension_front_y_m + rear_extension_depth_m / 2.0
        )
        rear_extension_rear_y_m = rear_extension_front_y_m + rear_extension_depth_m
        # Reference recipes previously represented these conditions with a
        # large opaque box and free-standing pane slabs across the front
        # front elevation. Compile the extension below as genuine rear structure; the
        # house shell owns every elevation opening through its wall-local 2D
        # aperture arrangement, so reference-only glazing proxies are not emitted.
        rear_extension_width_m = (
            8.4
            if recipe is not None and "full-width-extension" in recipe.features
            else 5.0
        )
        rear_extension_centre_x_m = 6.0
        rear_extension_wall_thickness_m = 0.24
        objects.extend(
            build_house_shell(
                profile.profile_id,
                seed,
                house_form=shell_form,
                rear_extension_rear_y_m=rear_extension_rear_y_m,
                rear_extension_footprint=RearExtensionFootprint(
                    minimum_x_m=rear_extension_centre_x_m
                    - rear_extension_width_m / 2.0,
                    maximum_x_m=rear_extension_centre_x_m
                    + rear_extension_width_m / 2.0,
                    wall_thickness_m=rear_extension_wall_thickness_m,
                ),
            )
        )
        if recipe is not None:
            objects.extend(
                item
                for item in build_frontage_context(recipe, seed, topology)
                if item.semantic_id != "reference.extension.full-width"
                and not item.semantic_id.startswith("reference.extension.glazing.")
            )
        driveway_material = (
            MountingSurfaceMaterial.CONCRETE
            if random.random() < 0.5
            else MountingSurfaceMaterial.PAVING
        )
        # The old one-piece driveway crossed the active-lot edge while
        # retaining property owner attribution.  Keep the driveway physically joined,
        # but compile the public crossing and property owner drive as separate
        # surfaces so ownership remains true for their complete bounds.
        property_owner_drive_end_y_m = 3.15 + 7.8 / 2.0 + topology.house_translation.y_m
        property_owner_drive_start_y_m = topology.lot_origin.y_m
        property_owner_drive_length_m = (
            property_owner_drive_end_y_m - property_owner_drive_start_y_m
        )
        if has_driveway:
            add(
                _scene_object(
                    "job_site.driveway.crossing",
                    SceneObjectType.DRIVEWAY,
                    InteractionRole.STATIC_COLLIDABLE,
                    driveway_world_frame_x_m,
                    topology.lot_origin.y_m
                    - (
                        topology.kerb_width_m
                        + topology.verge_width_m
                        + topology.footpath_width_m
                    )
                    / 2.0,
                    0.05,
                    driveway_width_m,
                    topology.kerb_width_m
                    + topology.verge_width_m
                    + topology.footpath_width_m,
                    0.1,
                    driveway_material,
                    "public",
                    tags=("public", "driveway-crossing"),
                )
            )
            add(
                _scene_object(
                    "terrain.driveway",
                    SceneObjectType.DRIVEWAY,
                    InteractionRole.STATIC_COLLIDABLE,
                    driveway_center_x_m,
                    (property_owner_drive_start_y_m + property_owner_drive_end_y_m)
                    / 2.0
                    - topology.house_translation.y_m,
                    0.05,
                    driveway_width_m,
                    property_owner_drive_length_m,
                    0.1,
                    driveway_material,
                    "property_owner",
                    tags=("traversable", f"drive-form:{topology.drive_variant}"),
                )
            )
        foundation = next(
            (
                item
                for item in objects
                if item.semantic_id in {"house.foundation.plinth", "house.main"}
            ),
            None,
        )
        if foundation is None:
            raise ValueError("O1_MISSING_FOUNDATION_SUPPORT_EDGE")
        front_door = next(
            (item for item in objects if item.semantic_id == "house.door.front"),
            None,
        )
        foundation_front_y_m = foundation.geometry.world_frame_bounds.minimum.y_m
        drive_end_y_m = property_owner_drive_end_y_m - topology.house_translation.y_m
        entrance_path_length_m = foundation_front_y_m - drive_end_y_m
        if entrance_path_length_m <= 0.0:
            raise ValueError("O1_ENTRANCE_PATH_NO_CLEAR_FOUNDATION_JOIN")
        add(
            _scene_object(
                "terrain.entrance-path",
                SceneObjectType.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                (
                    front_door.geometry.center_x_m
                    if front_door is not None
                    else foundation.geometry.center_x_m
                ),
                drive_end_y_m + entrance_path_length_m / 2.0,
                0.05,
                1.1,
                entrance_path_length_m,
                0.1,
                MountingSurfaceMaterial.PAVING,
                "property_owner",
                tags=("traversable", "door-connection"),
            )
        )
        _, bed_material, deck_material, rear_material = garden_materials
        # The extension assembly is added below, but its garden-facing French
        # door is authored from these same resolved dimensions.  Anchor O6 to
        # that exterior threshold, never to the original door now enclosed by
        # the extension.
        rear_access_x_m = rear_extension_centre_x_m
        rear_threshold_y_m = rear_extension_rear_y_m + 0.27
        rear_landing_depth_m = 0.45
        rear_landing_width_m = 1.95
        rear_deck_depth_m = 1.0
        add(
            _scene_object(
                "garden.bed",
                SceneObjectType.SOIL_BED,
                InteractionRole.STATIC_COLLIDABLE,
                9.8,
                5.4,
                0.03,
                2.0,
                2.0,
                0.06,
                bed_material,
                "property_owner",
                tags=("garden-region", "bed"),
            )
        )
        add(
            _scene_object(
                "garden.deck",
                SceneObjectType.PATIO,
                InteractionRole.STATIC_COLLIDABLE,
                rear_access_x_m,
                rear_threshold_y_m + rear_landing_depth_m + rear_deck_depth_m / 2.0,
                0.04,
                3.5,
                rear_deck_depth_m,
                0.08,
                deck_material,
                "property_owner",
                tags=("garden-region", "deck-or-patio"),
            )
        )
        add(
            _scene_object(
                "access.rear-door-landing",
                SceneObjectType.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                rear_access_x_m,
                rear_threshold_y_m + rear_landing_depth_m / 2.0,
                0.04,
                rear_landing_width_m,
                rear_landing_depth_m,
                0.08,
                MountingSurfaceMaterial.PAVING,
                "property_owner",
                tags=("rear-access", "door-connection", "traversable"),
            )
        )
        # The rear ground runs from behind the house to the rear lot inset, so
        # the sampled garden depth is visible ground rather than an empty strip
        # behind a fixed four-metre yard.
        rear_ground_rear_y_m = (
            topology.lot_depth_m - topology.house_translation.y_m - REAR_LOT_INSET_M
        )
        if rear_ground_rear_y_m - REAR_GARDEN_FRONT_LOCAL_Y_M <= 1.0:
            raise ValueError("O6_REAR_GARDEN_TOO_SHALLOW")
        add(
            _scene_object(
                "garden.rear-ground",
                SceneObjectType.GRAVEL,
                InteractionRole.STATIC_COLLIDABLE,
                5.8,
                (REAR_GARDEN_FRONT_LOCAL_Y_M + rear_ground_rear_y_m) / 2.0,
                0.03,
                10.4,
                rear_ground_rear_y_m - REAR_GARDEN_FRONT_LOCAL_Y_M,
                0.06,
                rear_material,
                "property_owner",
                tags=("garden-region", "rear-ground"),
            )
        )
        add(
            _scene_object(
                "garden.retaining-edge",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                13.45,
                0.25,
                10.4,
                0.18,
                0.5,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=("garden-region", "retaining"),
            )
        )
        attached_west = has_attached_west(objects)
        frontage_assembly = build_front_job_site_edge_assembly(
            seed=seed,
            profile_id=profile.profile_id,
            features=(recipe.features if recipe is not None else profile.feature_tags),
            topology=topology,
            foundation=foundation,
            front_door=front_door,
            driveway_center_x_m=driveway_center_x_m,
            driveway_width_m=driveway_width_m,
            has_driveway=has_driveway,
            drive_end_y_m=drive_end_y_m,
            vehicle_family=vehicle_family,
            vehicle_size=vehicle_size,
            attached_west=attached_west,
        )
        objects.extend(frontage_assembly.objects)
        front_gate_x_m = frontage_assembly.front_gate_x_m
        lot_front_local_y_m = frontage_assembly.lot_front_local_y_m
        lot_right_local_x_m = (
            topology.lot_origin.x_m
            + topology.lot_width_m
            - topology.house_translation.x_m
        )
        extension_floor_z_m = _house_finished_floor_z_m(objects)
        extension_wall_height_m = _rear_extension_wall_height_m(
            objects,
            centre_x_m=rear_extension_centre_x_m,
            width_m=rear_extension_width_m,
            floor_z_m=extension_floor_z_m,
        )
        shared_extension_walls = _shared_extension_garden_walls(
            objects,
            rear_extension_centre_x_m,
            rear_extension_centre_y_m,
            rear_extension_width_m,
            rear_extension_depth_m,
            extension_floor_z_m + extension_wall_height_m,
        )
        add(
            _scene_object(
                "rear.extension",
                SceneObjectType.EXTENSION,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_centre_y_m,
                extension_floor_z_m / 2.0,
                rear_extension_width_m,
                rear_extension_depth_m,
                extension_floor_z_m,
                MountingSurfaceMaterial.CONCRETE,
                "property_owner",
                parent_id="house.main",
                tags=(
                    "rear-extension",
                    "aggregate-root",
                    "foundation",
                    "house-facing-attachment",
                ),
            )
        )
        extension_specs = {
            spec.local_wall_id: spec
            for spec in extension_wall_specs(
                recipe.features if recipe is not None else (),
                width_m=rear_extension_width_m,
                depth_m=rear_extension_depth_m,
            )
        }
        conservatory = next(
            (
                item
                for item in objects
                if item.semantic_id == "house.conservatory.foundation"
            ),
            None,
        )
        if conservatory is not None:
            conservatory_bounds = conservatory.geometry.world_frame_bounds
            garden_wall_origin_m = (
                rear_extension_centre_x_m - rear_extension_width_m / 2.0
            )
            extension_specs["garden-facing"] = extension_wall_without_apertures(
                extension_specs["garden-facing"],
                (
                    conservatory_bounds.minimum.x_m - garden_wall_origin_m,
                    conservatory_bounds.maximum.x_m - garden_wall_origin_m,
                ),
            )
        # Names are house-local: while facing the entrance, left/right do not
        # change if a generated property is rotated in a future job site topology.
        for side, direction in (("front-left", -1.0), ("front-right", 1.0)):
            if side in shared_extension_walls:
                job_site_edge = next(
                    item
                    for item in objects
                    if item.semantic_id == shared_extension_walls[side]
                )
                extension_side_x_m = rear_extension_centre_x_m + direction * (
                    rear_extension_width_m / 2.0
                )
                join_width_m = (
                    abs(job_site_edge.geometry.center_x_m - extension_side_x_m) + 0.24
                )
                add(
                    _scene_object(
                        f"rear.extension.wall.{side}.job_site_edge_join",
                        SceneObjectType.ELEVATION_WALL,
                        InteractionRole.STATIC_COLLIDABLE,
                        (job_site_edge.geometry.center_x_m + extension_side_x_m) / 2.0,
                        rear_extension_centre_y_m,
                        extension_floor_z_m + extension_wall_height_m / 2.0,
                        join_width_m,
                        rear_extension_depth_m,
                        extension_wall_height_m,
                        MountingSurfaceMaterial.BRICK,
                        "property_owner",
                        parent_id="rear.extension",
                        tags=(
                            "rear-extension",
                            "shared-garden-wall",
                            f"job-site-edge-owner:{job_site_edge.semantic_id}",
                        ),
                    )
                )
                continue
            _append_extension_wall(
                objects,
                extension_specs[side],
                x_m=rear_extension_centre_x_m
                + direction * (rear_extension_width_m / 2.0),
                y_m=rear_extension_centre_y_m,
                length_m=rear_extension_depth_m,
                along_x=False,
                base_z_m=extension_floor_z_m,
                wall_height_m=extension_wall_height_m,
            )
        _append_extension_wall(
            objects,
            extension_specs["garden-facing"],
            x_m=rear_extension_centre_x_m,
            y_m=rear_extension_rear_y_m - rear_extension_wall_thickness_m / 2.0,
            length_m=rear_extension_width_m,
            along_x=True,
            base_z_m=extension_floor_z_m,
            wall_height_m=extension_wall_height_m,
        )
        add(
            _scene_object(
                "rear.extension.roof",
                SceneObjectType.ROOF,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_centre_y_m,
                extension_floor_z_m + extension_wall_height_m + 0.1,
                rear_extension_width_m + 0.35,
                rear_extension_depth_m + 0.25,
                0.2,
                MountingSurfaceMaterial.SLATE,
                "property_owner",
                parent_id="rear.extension",
                protected=True,
                tags=("rear-extension", "bounded-flat-roof"),
            )
        )
        extension_roof_width_m = rear_extension_width_m + 0.35
        extension_roof_depth_m = rear_extension_depth_m + 0.25
        extension_roof_z_m = extension_floor_z_m + extension_wall_height_m + 0.1
        extension_fascia_depth_m = 0.10
        for side, x_m, y_m, size_x_m, size_y_m in (
            (
                "house-facing",
                rear_extension_centre_x_m,
                rear_extension_centre_y_m
                - extension_roof_depth_m / 2.0
                + extension_fascia_depth_m / 2.0,
                extension_roof_width_m,
                extension_fascia_depth_m,
            ),
            (
                "garden-facing",
                rear_extension_centre_x_m,
                rear_extension_centre_y_m
                + extension_roof_depth_m / 2.0
                - extension_fascia_depth_m / 2.0,
                extension_roof_width_m,
                extension_fascia_depth_m,
            ),
            (
                "west",
                rear_extension_centre_x_m
                - extension_roof_width_m / 2.0
                + extension_fascia_depth_m / 2.0,
                rear_extension_centre_y_m,
                extension_fascia_depth_m,
                extension_roof_depth_m,
            ),
            (
                "east",
                rear_extension_centre_x_m
                + extension_roof_width_m / 2.0
                - extension_fascia_depth_m / 2.0,
                rear_extension_centre_y_m,
                extension_fascia_depth_m,
                extension_roof_depth_m,
            ),
        ):
            add(
                _scene_object(
                    f"rear.extension.roof.fascia.{side}",
                    SceneObjectType.ROOF_FASCIA,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    y_m,
                    extension_roof_z_m,
                    size_x_m,
                    size_y_m,
                    0.26,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    parent_id="rear.extension",
                    protected=True,
                    tags=("rear-extension", "flat-roof-edge", side),
                )
            )
        add(
            _scene_object(
                "rear.extension.gutter.rear",
                SceneObjectType.GUTTER,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_rear_y_m + 0.12,
                extension_floor_z_m + extension_wall_height_m,
                rear_extension_width_m + 0.35,
                0.12,
                0.12,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="rear.extension",
                protected=True,
                tags=("rear-extension", "drainage", "roof-edge"),
            )
        )
        add(
            _scene_object(
                "rear.extension.downpipe.rear.east",
                SceneObjectType.DOWNPIPE,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m + rear_extension_width_m / 2.0 + 0.08,
                rear_extension_rear_y_m + 0.15,
                extension_floor_z_m + extension_wall_height_m / 2.0,
                0.12,
                0.12,
                extension_wall_height_m,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="rear.extension",
                protected=True,
                tags=("rear-extension", "drainage", "roof-edge"),
            )
        )
        add(
            _scene_object(
                "rear.shed",
                SceneObjectType.SHED,
                InteractionRole.STATIC_COLLIDABLE,
                2.0,
                16.2,
                0.06,
                2.0,
                2.0,
                0.12,
                MountingSurfaceMaterial.CONCRETE,
                "property_owner",
                tags=("outbuilding",),
            )
        )
        add(
            _scene_object(
                "rear.greenhouse",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                10.0,
                16.0,
                0.05,
                2.2,
                2.0,
                0.1,
                MountingSurfaceMaterial.CONCRETE,
                "property_owner",
                protected=True,
                tags=("glass", "non-target"),
            )
        )
        add(
            _scene_object(
                "rear.utility",
                SceneObjectType.UTILITY,
                InteractionRole.STATIC_COLLIDABLE,
                1.5,
                14.6,
                0.7,
                0.8,
                0.5,
                1.4,
                None,
                "property_owner",
                protected=True,
                tags=("utility",),
            )
        )
        # Clutter goes last: a garden item has to know what the yard already
        # holds, and the backyard pass places the shed, greenhouse, water
        # exclusion, and stores.
        objects.extend(build_backyard_objects(objects, topology, seed=seed))
        objects.extend(build_o8_ordinary_objects(profile.difficulty.clutter, objects))
        house = next(item for item in objects if item.semantic_id == "house.main")
        if not isinstance(house.geometry, BoxGeometry):
            raise TypeError("house.main must use box geometry")
        lot_left_local_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
        side_passages = tuple(
            item
            for item in objects
            if item.semantic_id
            in {"access.side-passage", "access.side-passage.secondary"}
            and "structural-backyard-access" in item.tags
        )
        if backyard_accesses_are_gated(
            topology, rural_context="rural" in profile.feature_tags, seed=seed
        ):
            for index, side_passage in enumerate(side_passages):
                objects.extend(
                    build_side_gate_objects(
                        side_passage,
                        house.geometry,
                        topology,
                        profile.profile_id,
                        seed,
                        index=index,
                        lot_left_local_x_m=lot_left_local_x_m,
                        lot_right_local_x_m=lot_right_local_x_m,
                    )
                )
        objects.extend(
            build_front_garden_objects(
                objects,
                topology,
                profile_id=profile.profile_id,
                seed=seed,
            )
        )
        front_lawn = next(
            item for item in objects if item.semantic_id == "garden.lawn.front"
        )
        if not isinstance(front_lawn.geometry, BoxGeometry):
            raise TypeError("front lawn must use box geometry")
        objects.extend(
            build_o8_frontage_objects(
                front_lawn.geometry,
                profile.difficulty.clutter,
                seed,
            )
        )
        objects = list(build_vegetation_objects(objects, topology, seed=seed))
        active_house = next(
            item for item in objects if item.semantic_id == "house.main"
        )
        neighbourhood = build_job_site_neighbourhood_context(
            topology,
            seed,
            profile.profile_id,
            profile.street_context,
            active_house_bounds=active_house.geometry.world_frame_bounds,
            adjoining_width_m=adjoining_width_m_for(topology, attached_west),
        )
        objects.extend(neighbourhood.objects)
        objects = relocate_distant_tree(objects)
        neighbourhood_decisions = neighbourhood.decisions
        objects = _translate_property_owner_scene_objects(
            objects, topology.house_translation
        )
        if terrain_profile.frontage_grade_deg != 0.0:
            terrain_profile = _bind_frontage_datums(terrain_profile, objects)
        source_reference = (
            recipe.source_reference
            if recipe is not None and recipe.source_reference is not None
            else profile.source_reference
        )
        decisions = (
            (
                f"profile:{profile.profile_id}",
                f"seed:{seed}",
                f"clutter_count:{1 + profile.difficulty.clutter}",
                f"settlement_family:{topology.settlement_family}",
                f"lot_width_m:{topology.lot_width_m}",
                f"lot_depth_m:{topology.lot_depth_m}",
                f"front_setback_m:{topology.front_setback_m}",
                f"corner:{topology.corner_condition}",
                f"job_site_edge_form:{topology.job_site_edge_variant}",
                f"drive_form:{topology.drive_variant}",
                f"gate_form:{topology.gate_variant}",
                f"terrain_case:{terrain_case}",
                f"frontage_grade_case:{terrain_profile.frontage_grade_case}",
                f"frontage_grade_deg:{terrain_profile.frontage_grade_deg:.3f}",
                f"frontage_transition:{terrain_profile.frontage_transition}",
                "visual_context:outside_task_envelope",
                "interior_background:m8-interior-background-v1",
                *neighbourhood_decisions,
            )
            + (
                (f"source_reference:{source_reference}",)
                if source_reference is not None
                else ()
            )
            + (
                (
                    f"building_form:{recipe.house_form}",
                    f"frontage_features:{'|'.join(recipe.features)}",
                )
                if recipe is not None
                else ()
            )
        )
        terrain, frontage = _generate_terrain(
            seed, profile.difficulty, topology, terrain_case, objects, terrain_profile
        )
        objects = _apply_frontage_grade(objects, terrain_profile, frontage, terrain)
        objects = list(ground_vegetation(tuple(objects), terrain))
        objects = compile_between_glass_window_grids(objects, profile.profile_id)
        objects, operable_window_states = compile_operable_window_examples(
            objects, profile.profile_id
        )
        objects, pane_soiling = compile_window_soiling(objects, seed)
        objects, operable_gate_states = compile_operable_side_gate(objects, seed)
        compiled_objects = _compile_generated_objects(objects)
        if support_compiler is not None:
            terrain, compiled_objects = support_compiler(
                terrain_profile, compiled_objects
            )
        no_go = (*no_go, water_exclusion_no_go(compiled_objects))
        driveway = next(
            (
                item
                for item in compiled_objects
                if item.semantic_id == "terrain.driveway"
            ),
            None,
        )
        drive_support = (
            SupportQuery((), terrain).query(
                Vec3(
                    x_m=driveway.geometry.center_x_m,
                    y_m=driveway.geometry.center_y_m,
                    z_m=1.0,
                )
            )
            if driveway is not None
            else None
        )
        decisions = (
            *decisions,
            (
                _frontage_drive_support_decision(
                    terrain_profile, drive_support.grade_rad
                )
                if drive_support is not None
                else "drive_support:not-applicable-no-drive"
            ),
            *_frontage_access_outcomes(terrain_profile),
        )
        garden = _garden_composition(topology, compiled_objects, garden_materials)
        pane_surfaces = compile_o3_pane_surfaces(compiled_objects)
        target_panes = select_cleanable_panes(compiled_objects, pane_surfaces)
        approach_surfaces = tuple(
            pane_surface
            for pane_surface in first_pane_surface_per_window(pane_surfaces)
            if pane_surface.approach_vector.y_m < -0.5
            and ".lower-ground" not in pane_surface.window_id
        )
        safe_job_completion_pose, approach_poses, access_plan = compile_scene_access(
            compiled_objects,
            stay,
            no_go,
            approach_surfaces,
            scene_seed=seed,
            house_translation=topology.house_translation,
            terrain_height_at=terrain.height_at_m,
            require_executable_front_route=require_executable_front_route,
            require_heightfield_support=support_compiler is not None,
        )
        if access_plan.usable_backyard_access_count == 0:
            rear_pane_ids = {
                pane_surface.pane_id
                for pane_surface in pane_surfaces
                if pane_surface.approach_vector.y_m > 0.5
            }
            target_panes = tuple(
                pane for pane in target_panes if pane.semantic_id not in rear_pane_ids
            )
        decisions = (
            *decisions,
            f"backyard_access_count:{len(access_plan.backyard_accesses)}",
            f"usable_backyard_access_count:{access_plan.usable_backyard_access_count}",
            "rear_task_assignment:included"
            if access_plan.usable_backyard_access_count
            else "rear_task_assignment:omitted-no-usable-access",
        )
        spec = ResidentialSceneSpec(
            seed=seed,
            generator_revision=GENERATOR_REVISION,
            asset_catalog_revision=ASSET_CATALOG_REVISION,
            profile_id=profile.profile_id,
            difficulty=profile.difficulty,
            terrain_profile=terrain_profile,
            terrain=terrain,
            active_lot=lot,
            topology=topology,
            garden=garden,
            access_plan=access_plan,
            stay_region=stay,
            no_go_regions=no_go,
            safe_job_completion_pose=safe_job_completion_pose,
            approach_poses=approach_poses,
            job_specification=build_job_specification(
                seed, compiled_objects, target_panes
            ),
            pane_surfaces=pane_surfaces,
            pane_soiling=pane_soiling,
            operable_window_states=operable_window_states,
            operable_gate_states=operable_gate_states,
            objects=compiled_objects,
            composition=_composition_contract(
                compiled_objects,
                topology.house_translation,
                Point2D(
                    x_m=front_gate_x_m,
                    y_m=lot_front_local_y_m + 0.12,
                ),
                terrain,
            ),
            generation_decisions=decisions,
            feature_tags=profile.feature_tags
            + (
                "house",
                "front-garden",
                "mixed-ground",
                "neighbourhood",
                "street-context",
                "street-context:"
                + (
                    profile.street_context.value
                    if profile.street_context is not None
                    else "seeded"
                ),
                "reachable-pane",
                "unreachable-pane",
            ),
        )
        report = SceneValidator().validate(spec)
        if not report.valid:
            raise ValueError(
                f"generated scene invalid: {report.reasons}; findings={report.validation_results}"
            )
        return spec
