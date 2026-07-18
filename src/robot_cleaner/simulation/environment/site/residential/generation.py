"""Residential scene-generation orchestration."""

from random import Random

from robot_cleaner.domain.navigation import Point2D
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    DynamicSiteChange,
    DynamicSiteResponse,
    InteractionRole,
    ResidentialGenerationProfile,
    ResidentialSceneSpec,
    ResidentialTaskTruth,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
    WaterSupplyMode,
)
from robot_cleaner.domain.residential_garden import (
    select_garden_variants,
)
from robot_cleaner.domain.residential_openings import ResidentialPaneSurface
from robot_cleaner.domain.residential_topology import (
    ResidentialSiteTopology,
    sample_residential_topology,
    settlement_family_for_form,
)
from robot_cleaner.domain.scene_geometry import Vec3
from robot_cleaner.domain.surface_queries import SurfaceQueryEngine
from robot_cleaner.policy.residential_frontages import (
    build_frontage_context,
    sample_frontage,
)
from robot_cleaner.simulation.environment.architecture.residential import (
    build_house_shell,
    house_rear_structural_boundary_y_m,
)
from robot_cleaner.simulation.environment.architecture.residential.decorative_window_grids import (
    compile_between_glass_window_grids,
)
from robot_cleaner.simulation.environment.architecture.residential.operable_windows import (
    compile_operable_window_examples,
)
from robot_cleaner.simulation.environment.site.residential.access import (
    _frontage_access_outcomes,
    _frontage_drive_support_decision,
    _terrain_case,
)
from robot_cleaner.simulation.environment.site.residential.access_plan import (
    compile_scene_access,
)
from robot_cleaner.simulation.environment.site.residential.backyard import (
    build_backyard_objects,
    water_exclusion_no_go,
)
from robot_cleaner.simulation.environment.site.residential.composition import (
    _compile_generated_objects,
    _composition_evidence,
)
from robot_cleaner.simulation.environment.site.residential.extensions import (
    _append_extension_wall,
    _fallback_house_form,
    _house_finished_floor_z_m,
    _rear_extension_wall_height_m,
    _shared_extension_boundary_walls,
    _translate_customer_objects,
    extension_wall_specs,
)
from robot_cleaner.simulation.environment.site.residential.front_garden import (
    build_front_garden_objects,
)
from robot_cleaner.simulation.environment.site.residential.garden import (
    _garden_composition,
)
from robot_cleaner.simulation.environment.site.residential.neighbourhood import (
    build_site_neighbourhood_context,
)
from robot_cleaner.simulation.environment.site.residential.objects import (
    _object,
    build_o8_frontage_objects,
    build_o8_ordinary_objects,
)
from robot_cleaner.simulation.environment.site.residential.panes import (
    compile_o3_pane_surfaces,
)
from robot_cleaner.simulation.environment.site.residential.profiles import (
    FIXED_PROFILES,
    ResidentialProfile,
)
from robot_cleaner.simulation.environment.site.residential.soiling import (
    compile_window_soiling,
)
from robot_cleaner.simulation.environment.site.residential.terrain import (
    _apply_frontage_grade,
    _bind_frontage_datums,
    _generate_terrain,
    _place_graded_frontage_on_terrain_grid,
    _terrain_profile,
)
from robot_cleaner.simulation.environment.site.residential.validation import (
    SceneValidator,
    select_cleanable_panes,
)
from robot_cleaner.simulation.environment.site.residential.vegetation import (
    build_vegetation_objects,
    ground_vegetation,
)

GENERATOR_REVISION = "p0-residential-grammar-v9"
ASSET_CATALOG_REVISION = "p0-primitive-residential-v1"
TASK_TRUTH_REVISION = "m8-residential-task-truth-v1"


class ResidentialSceneGenerator:
    """Build deterministic semantic scenes with independently varied grammar elements."""

    def generate(
        self,
        seed: int,
        profile_id: str | ResidentialGenerationProfile,
        *,
        frontage_grade_deg: float | None = None,
        topology_override: ResidentialSiteTopology | None = None,
    ) -> ResidentialSceneSpec:
        """Generate and validate a fixed anchor or caller-supplied grammar profile."""
        profile = (
            next(item for item in FIXED_PROFILES if item.profile_id == profile_id)
            if isinstance(profile_id, str)
            else ResidentialProfile(
                profile_id=profile_id.profile_id,
                coverage_tags=("custom-profile", *profile_id.building_forms),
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
        terrain_case = _terrain_case(seed)
        # A fixed reference owns its observed site morphology.  Sampling a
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
        driveway_world_x_m = driveway_center_x_m + topology.house_translation.x_m
        street_left_x_m = topology.lot_origin.x_m - 1.0
        street_right_x_m = topology.lot_origin.x_m + topology.lot_width_m + 1.0
        crossing_left_x_m = driveway_world_x_m - driveway_width_m / 2.0
        crossing_right_x_m = driveway_world_x_m + driveway_width_m / 2.0
        # Keep the neutral route proxy equal to the selected sedan-family asset;
        # the van stays independently reviewable until a fixed scene explicitly
        # owns its larger envelope.
        vehicle_family = "sedan"
        vehicle_size = (1.79, 4.38, 1.41)
        add(
            _object(
                "site.road",
                SceneObjectKind.ROAD,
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
                SurfaceMaterial.TARMAC,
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
        frontage_surface_segments = (
            (
                ("", street_left_x_m, crossing_left_x_m),
                (".east", crossing_right_x_m, street_right_x_m),
            )
            if has_driveway
            else (("", street_left_x_m, street_right_x_m),)
        )
        for suffix, left_x_m, right_x_m in kerb_segments:
            add(
                _object(
                    f"site.kerb{suffix}",
                    SceneObjectKind.FOOTPATH,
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
                    SurfaceMaterial.STONE,
                    "public",
                    tags=("public", "kerb"),
                )
            )
        if topology.verge_width_m > 0.0:
            for suffix, left_x_m, right_x_m in frontage_surface_segments:
                add(
                    _object(
                        f"site.verge{suffix}",
                        SceneObjectKind.LAWN,
                        InteractionRole.STATIC_COLLIDABLE,
                        (left_x_m + right_x_m) / 2.0,
                        topology.lot_origin.y_m
                        - topology.footpath_width_m
                        - topology.verge_width_m / 2.0,
                        0.03,
                        right_x_m - left_x_m,
                        topology.verge_width_m,
                        0.06,
                        SurfaceMaterial.GRASS,
                        "public",
                        tags=("public", "verge"),
                    )
                )
        for suffix, left_x_m, right_x_m in frontage_surface_segments:
            add(
                _object(
                    f"site.footpath{suffix}",
                    SceneObjectKind.FOOTPATH,
                    InteractionRole.STATIC_COLLIDABLE,
                    (left_x_m + right_x_m) / 2.0,
                    topology.lot_origin.y_m - topology.footpath_width_m / 2.0,
                    0.1,
                    right_x_m - left_x_m,
                    topology.footpath_width_m,
                    0.1,
                    SurfaceMaterial.PAVING,
                    "public",
                    tags=("public", "boundary"),
                )
            )
        if seed % 2 == 0:
            add(
                _object(
                    "site.drain.frontage",
                    SceneObjectKind.DRAIN,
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
                    SurfaceMaterial.METAL,
                    "public",
                    tags=("public", "drain", "street-drainage", "kerb-recess"),
                )
            )
        rear_extension_depth_m = 2.0
        rear_extension_front_y_m = (
            house_rear_structural_boundary_y_m(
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
        # facade. Compile the extension below as genuine rear structure; the
        # house shell owns every facade opening through its wall-local 2D
        # aperture layout, so reference-only glazing proxies are not emitted.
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
            SurfaceMaterial.CONCRETE
            if random.random() < 0.5
            else SurfaceMaterial.PAVING
        )
        # The old one-piece driveway crossed the active-lot boundary while
        # retaining customer ownership.  Keep the driveway physically joined,
        # but compile the public crossing and customer drive as separate
        # surfaces so ownership remains true for their complete bounds.
        customer_drive_end_y_m = 3.15 + 7.8 / 2.0 + topology.house_translation.y_m
        customer_drive_start_y_m = topology.lot_origin.y_m
        customer_drive_length_m = customer_drive_end_y_m - customer_drive_start_y_m
        if has_driveway:
            add(
                _object(
                    "site.driveway.crossing",
                    SceneObjectKind.DRIVEWAY,
                    InteractionRole.STATIC_COLLIDABLE,
                    driveway_world_x_m,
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
                _object(
                    "terrain.driveway",
                    SceneObjectKind.DRIVEWAY,
                    InteractionRole.STATIC_COLLIDABLE,
                    driveway_center_x_m,
                    (customer_drive_start_y_m + customer_drive_end_y_m) / 2.0
                    - topology.house_translation.y_m,
                    0.05,
                    driveway_width_m,
                    customer_drive_length_m,
                    0.1,
                    driveway_material,
                    "customer",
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
            raise ValueError("O1_MISSING_FOUNDATION_SUPPORT_BOUNDARY")
        front_door = next(
            (item for item in objects if item.semantic_id == "house.door.front"),
            None,
        )
        foundation_front_y_m = foundation.geometry.world_bounds.minimum.y_m
        drive_end_y_m = customer_drive_end_y_m - topology.house_translation.y_m
        entrance_path_length_m = foundation_front_y_m - drive_end_y_m
        if entrance_path_length_m <= 0.0:
            raise ValueError("O1_ENTRANCE_PATH_NO_CLEAR_FOUNDATION_JOIN")
        add(
            _object(
                "terrain.entrance-path",
                SceneObjectKind.PATH,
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
                SurfaceMaterial.PAVING,
                "customer",
                tags=("traversable", "door-connection"),
            )
        )
        grass_material, bed_material, deck_material, rear_material = garden_materials
        add(
            _object(
                "garden.bed",
                SceneObjectKind.SOIL_BED,
                InteractionRole.STATIC_COLLIDABLE,
                9.8,
                5.4,
                0.03,
                2.0,
                2.0,
                0.06,
                bed_material,
                "customer",
                tags=("garden-region", "bed"),
            )
        )
        add(
            _object(
                "garden.deck",
                SceneObjectKind.PATIO,
                InteractionRole.STATIC_COLLIDABLE,
                8.75,
                15.0,
                0.04,
                3.5,
                2.0,
                0.08,
                deck_material,
                "customer",
                tags=("garden-region", "deck-or-patio"),
            )
        )
        add(
            _object(
                "garden.rear-ground",
                SceneObjectKind.GRAVEL,
                InteractionRole.STATIC_COLLIDABLE,
                5.8,
                16.0,
                0.03,
                10.4,
                4.0,
                0.06,
                rear_material,
                "customer",
                tags=("garden-region", "rear-ground"),
            )
        )
        add(
            _object(
                "garden.retaining-edge",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                13.45,
                0.25,
                10.4,
                0.18,
                0.5,
                SurfaceMaterial.STONE,
                "customer",
                tags=("garden-region", "retaining"),
            )
        )
        add(
            _object(
                "garden.water-exclusion",
                SceneObjectKind.WATER_EXCLUSION,
                InteractionRole.STATIC_COLLIDABLE,
                10.1,
                15.3,
                0.02,
                1.8,
                1.8,
                0.04,
                grass_material,
                "customer",
                protected=True,
                tags=("garden-region", "water-exclusion"),
            )
        )
        boundary_random = Random(f"m8-o5-boundary-height:{seed}:{profile.profile_id}")
        boundary_kind, boundary_material, boundary_height_range_m = {
            "LOW_WALL": (SceneObjectKind.WALL, SurfaceMaterial.STONE, (0.85, 1.20)),
            "HEDGE": (SceneObjectKind.HEDGE, SurfaceMaterial.GRASS, (1.25, 1.80)),
            "MIXED": (SceneObjectKind.FENCE, SurfaceMaterial.TIMBER, (1.10, 1.65)),
        }[topology.boundary_variant]
        boundary_height_m = round(boundary_random.uniform(*boundary_height_range_m), 2)
        side_boundary_height_m = round(boundary_random.uniform(1.45, 1.90), 2)
        lot_right_local_x_m = (
            topology.lot_origin.x_m
            + topology.lot_width_m
            - topology.house_translation.x_m
        )
        lot_front_local_y_m = topology.lot_origin.y_m - topology.house_translation.y_m
        front_gate_width_m = {
            "SIDE": 0.95,
            "FRONT": 1.05,
            "WIDE": 1.10,
        }[topology.gate_variant]
        # Centre the pedestrian gate on the entrance path while constraining
        # its variants to that path's 1.10 m width.  The previous 1.40 m leaf
        # intruded into the adjacent driveway.
        entrance_center_x_m = (
            front_door.geometry.center_x_m
            if front_door is not None
            else foundation.geometry.center_x_m
        )
        driveway_right_x_m = (
            driveway_center_x_m + driveway_width_m / 2.0
            if has_driveway
            else float("-inf")
        )
        front_gate_x_m = max(
            entrance_center_x_m,
            driveway_right_x_m + 0.10 + front_gate_width_m / 2.0,
        )
        front_gate_left_x_m = front_gate_x_m - front_gate_width_m / 2.0
        front_gate_right_x_m = front_gate_left_x_m + front_gate_width_m
        front_boundary_right_x_m = lot_right_local_x_m - 0.12
        front_boundary_left_x_m = front_gate_right_x_m + 0.18
        add(
            _object(
                "boundary.front-wall",
                boundary_kind,
                InteractionRole.STATIC_COLLIDABLE,
                (front_boundary_left_x_m + front_boundary_right_x_m) / 2.0,
                lot_front_local_y_m + 0.12,
                boundary_height_m / 2.0,
                front_boundary_right_x_m - front_boundary_left_x_m,
                0.25,
                boundary_height_m,
                boundary_material,
                "customer",
                tags=("boundary", f"boundary-form:{topology.boundary_variant}"),
            )
        )
        west_boundary_start_y_m = lot_front_local_y_m + 0.12
        west_boundary_split_y_m = min(
            lot_front_local_y_m + 9.20,
            lot_front_local_y_m + topology.lot_depth_m,
        )
        west_boundary_end_y_m = lot_front_local_y_m + topology.lot_depth_m
        add(
            _object(
                "boundary.west.front-wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                0.45,
                (west_boundary_start_y_m + west_boundary_split_y_m) / 2.0,
                side_boundary_height_m / 2.0,
                0.18,
                west_boundary_split_y_m - west_boundary_start_y_m,
                side_boundary_height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=("boundary", "west", "side-wall"),
            )
        )
        add(
            _object(
                "boundary.west.rear-wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                0.45,
                (west_boundary_split_y_m + west_boundary_end_y_m) / 2.0,
                side_boundary_height_m / 2.0,
                0.18,
                west_boundary_end_y_m - west_boundary_split_y_m,
                side_boundary_height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=("boundary", "west", "side-wall"),
            )
        )
        east_boundary_length_m = topology.lot_depth_m * (
            0.65 if topology.corner_condition else 1.0
        )
        east_boundary_center_y_m = (
            topology.lot_origin.y_m
            + topology.lot_depth_m
            - east_boundary_length_m / 2.0
            - topology.house_translation.y_m
        )
        add(
            _object(
                "boundary.east.wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                topology.lot_origin.x_m
                + topology.lot_width_m
                - topology.house_translation.x_m,
                east_boundary_center_y_m,
                side_boundary_height_m / 2.0,
                0.18,
                east_boundary_length_m,
                side_boundary_height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=(
                    "boundary",
                    "east",
                    "side-wall",
                    "corner-return" if topology.corner_condition else "interior-lot",
                ),
            )
        )
        add(
            _object(
                "access.front-gate",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                front_gate_x_m,
                lot_front_local_y_m + 0.12,
                0.85,
                front_gate_width_m,
                0.12,
                1.70,
                SurfaceMaterial.TIMBER,
                "customer",
                tags=(
                    "customer-access",
                    "front-pedestrian-gate",
                    "operable-hinged",
                    "gate-state:closed",
                    "hinge:west",
                    f"gate-form:{topology.gate_variant}",
                ),
            )
        )
        if has_driveway:
            shared_post_inner_x_m = front_gate_left_x_m - 0.18
            driveway_leaf_min_x_m = driveway_center_x_m - driveway_width_m / 2.0
            driveway_leaf_max_x_m = shared_post_inner_x_m
            driveway_leaf_gap_m = 0.04
            driveway_leaf_width_m = (
                driveway_leaf_max_x_m - driveway_leaf_min_x_m - driveway_leaf_gap_m
            ) / 2.0
            if driveway_leaf_width_m <= 0.0:
                raise ValueError("O5_DRIVEWAY_GATE_NO_CLEAR_OPENING")
            for side, center_x_m, hinge_tag in (
                (
                    "west",
                    driveway_leaf_min_x_m + driveway_leaf_width_m / 2.0,
                    "hinge:west",
                ),
                (
                    "east",
                    driveway_leaf_max_x_m - driveway_leaf_width_m / 2.0,
                    "hinge:east",
                ),
            ):
                add(
                    _object(
                        f"access.driveway-gate.leaf.{side}",
                        SceneObjectKind.GATE,
                        InteractionRole.STATIC_COLLIDABLE,
                        center_x_m,
                        lot_front_local_y_m + 0.12,
                        0.72,
                        driveway_leaf_width_m,
                        0.10,
                        1.44,
                        SurfaceMaterial.METAL,
                        "customer",
                        tags=(
                            "customer-access",
                            "driveway-vehicle-gate",
                            "operable-hinged",
                            "gate-state:closed",
                            hinge_tag,
                            "paired-leaf",
                        ),
                    )
                )
        front_gate_path_start_y_m = lot_front_local_y_m + 0.18
        add(
            _object(
                "terrain.front-gate-path",
                SceneObjectKind.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                front_gate_x_m,
                (front_gate_path_start_y_m + drive_end_y_m) / 2.0,
                0.05,
                front_gate_width_m,
                drive_end_y_m - front_gate_path_start_y_m,
                0.10,
                SurfaceMaterial.PAVING,
                "customer",
                tags=("traversable", "front-pedestrian-access"),
            )
        )
        add(
            _object(
                "vehicle.customer",
                SceneObjectKind.VEHICLE,
                InteractionRole.STATIC_COLLIDABLE,
                1.65,
                3.5,
                vehicle_size[2] / 2.0,
                *vehicle_size,
                None,
                "customer",
                protected=True,
                tags=("vehicle", f"asset-family:{vehicle_family}"),
            )
        )
        extension_floor_z_m = _house_finished_floor_z_m(objects)
        extension_wall_height_m = _rear_extension_wall_height_m(
            objects,
            centre_x_m=rear_extension_centre_x_m,
            width_m=rear_extension_width_m,
            floor_z_m=extension_floor_z_m,
        )
        shared_extension_walls = _shared_extension_boundary_walls(
            objects,
            rear_extension_centre_x_m,
            rear_extension_centre_y_m,
            rear_extension_width_m,
            rear_extension_depth_m,
            extension_floor_z_m + extension_wall_height_m,
        )
        add(
            _object(
                "rear.extension",
                SceneObjectKind.EXTENSION,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_centre_y_m,
                extension_floor_z_m / 2.0,
                rear_extension_width_m,
                rear_extension_depth_m,
                extension_floor_z_m,
                SurfaceMaterial.CONCRETE,
                "customer",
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
        # Names are house-local: while facing the entrance, left/right do not
        # change if a generated property is rotated in a future site layout.
        for side, direction in (("front-left", -1.0), ("front-right", 1.0)):
            if side in shared_extension_walls:
                boundary = next(
                    item
                    for item in objects
                    if item.semantic_id == shared_extension_walls[side]
                )
                extension_side_x_m = rear_extension_centre_x_m + direction * (
                    rear_extension_width_m / 2.0
                )
                join_width_m = (
                    abs(boundary.geometry.center_x_m - extension_side_x_m) + 0.24
                )
                add(
                    _object(
                        f"rear.extension.wall.{side}.boundary-join",
                        SceneObjectKind.FACADE,
                        InteractionRole.STATIC_COLLIDABLE,
                        (boundary.geometry.center_x_m + extension_side_x_m) / 2.0,
                        rear_extension_centre_y_m,
                        extension_floor_z_m + extension_wall_height_m / 2.0,
                        join_width_m,
                        rear_extension_depth_m,
                        extension_wall_height_m,
                        SurfaceMaterial.BRICK,
                        "customer",
                        parent_id="rear.extension",
                        tags=(
                            "rear-extension",
                            "shared-boundary-wall",
                            f"boundary-owner:{boundary.semantic_id}",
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
            _object(
                "rear.extension.roof",
                SceneObjectKind.ROOF,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_centre_y_m,
                extension_floor_z_m + extension_wall_height_m + 0.1,
                rear_extension_width_m + 0.35,
                rear_extension_depth_m + 0.25,
                0.2,
                SurfaceMaterial.SLATE,
                "customer",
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
                _object(
                    f"rear.extension.roof.fascia.{side}",
                    SceneObjectKind.ROOF_FASCIA,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    y_m,
                    extension_roof_z_m,
                    size_x_m,
                    size_y_m,
                    0.26,
                    SurfaceMaterial.METAL,
                    "customer",
                    parent_id="rear.extension",
                    protected=True,
                    tags=("rear-extension", "flat-roof-edge", side),
                )
            )
        add(
            _object(
                "rear.extension.gutter.rear",
                SceneObjectKind.GUTTER,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_rear_y_m + 0.12,
                extension_floor_z_m + extension_wall_height_m,
                rear_extension_width_m + 0.35,
                0.12,
                0.12,
                SurfaceMaterial.METAL,
                "customer",
                parent_id="rear.extension",
                protected=True,
                tags=("rear-extension", "drainage", "roof-edge"),
            )
        )
        add(
            _object(
                "rear.extension.downpipe.rear.east",
                SceneObjectKind.DOWNPIPE,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m + rear_extension_width_m / 2.0 + 0.08,
                rear_extension_rear_y_m + 0.15,
                extension_floor_z_m + extension_wall_height_m / 2.0,
                0.12,
                0.12,
                extension_wall_height_m,
                SurfaceMaterial.METAL,
                "customer",
                parent_id="rear.extension",
                protected=True,
                tags=("rear-extension", "drainage", "roof-edge"),
            )
        )
        add(
            _object(
                "rear.shed",
                SceneObjectKind.SHED,
                InteractionRole.STATIC_COLLIDABLE,
                2.0,
                16.2,
                0.06,
                2.0,
                2.0,
                0.12,
                SurfaceMaterial.CONCRETE,
                "customer",
                tags=("outbuilding",),
            )
        )
        add(
            _object(
                "rear.greenhouse",
                SceneObjectKind.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                10.0,
                16.0,
                0.05,
                2.2,
                2.0,
                0.1,
                SurfaceMaterial.CONCRETE,
                "customer",
                protected=True,
                tags=("glass", "non-target"),
            )
        )
        add(
            _object(
                "rear.utility",
                SceneObjectKind.UTILITY,
                InteractionRole.STATIC_COLLIDABLE,
                1.5,
                14.6,
                0.7,
                0.8,
                0.5,
                1.4,
                None,
                "customer",
                protected=True,
                tags=("utility",),
            )
        )
        objects.extend(build_o8_ordinary_objects(profile.difficulty.clutter))
        objects.extend(build_backyard_objects(objects, topology, seed=seed))
        side_passage = next(
            item for item in objects if item.semantic_id == "access.side-passage"
        )
        side_passage_bounds = side_passage.geometry.world_bounds
        lot_left_local_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
        gate_opening_min_x_m = (
            max(side_passage_bounds.minimum.x_m, lot_left_local_x_m) + 0.15
        )
        gate_opening_max_x_m = (
            min(side_passage_bounds.maximum.x_m, lot_right_local_x_m) - 0.15
        )
        side_gate_width_m = min(
            max(gate_opening_max_x_m - gate_opening_min_x_m, 0.04), 1.00
        )
        side_gate_on_west = "west" in side_passage.tags
        side_gate_x_m = (
            gate_opening_max_x_m - side_gate_width_m / 2.0
            if side_gate_on_west
            else gate_opening_min_x_m + side_gate_width_m / 2.0
        )
        side_gate_y_m = side_passage_bounds.minimum.y_m + 0.45
        add(
            _object(
                "access.side-gate",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                side_gate_x_m,
                side_gate_y_m,
                0.975,
                side_gate_width_m,
                0.12,
                1.95,
                SurfaceMaterial.TIMBER,
                "customer",
                tags=(
                    "customer-access",
                    "side-passage-gate",
                    "operable-hinged",
                    "gate-state:closed",
                    "hinge:house-side",
                    f"gate-form:{topology.gate_variant}",
                ),
            )
        )
        infill_min_x_m = (
            gate_opening_min_x_m
            if side_gate_on_west
            else side_gate_x_m + side_gate_width_m / 2.0
        )
        infill_max_x_m = (
            side_gate_x_m - side_gate_width_m / 2.0
            if side_gate_on_west
            else gate_opening_max_x_m
        )
        if infill_max_x_m - infill_min_x_m > 0.18:
            add(
                _object(
                    "access.side-gate.fixed-panel",
                    SceneObjectKind.FENCE,
                    InteractionRole.STATIC_COLLIDABLE,
                    (infill_min_x_m + infill_max_x_m) / 2.0,
                    side_gate_y_m,
                    0.975,
                    infill_max_x_m - infill_min_x_m,
                    0.12,
                    1.95,
                    SurfaceMaterial.METAL,
                    "customer",
                    tags=("side-passage-gate", "fixed-infill"),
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
        neighbourhood = build_site_neighbourhood_context(
            topology, seed, profile.profile_id, profile.street_context
        )
        objects.extend(neighbourhood.objects)
        neighbourhood_decisions = neighbourhood.decisions
        objects = _translate_customer_objects(objects, topology.house_translation)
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
                f"boundary_form:{topology.boundary_variant}",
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
        terrain = _generate_terrain(
            seed, profile.difficulty, topology.house_translation, terrain_case
        )
        objects = _apply_frontage_grade(objects, terrain_profile)
        objects = ground_vegetation(objects, terrain)
        objects = compile_between_glass_window_grids(objects, profile.profile_id)
        objects, operable_window_states = compile_operable_window_examples(
            objects, profile.profile_id
        )
        objects, pane_soiling = compile_window_soiling(objects, seed)
        compiled_objects = _compile_generated_objects(objects)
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
            SurfaceQueryEngine((), terrain).query(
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
            surface
            for surface in _first_surface_per_window(pane_surfaces)
            if surface.approach_vector.y_m < -0.5
            and ".lower-ground" not in surface.window_id
        )
        safe_completion_pose, approach_poses, access_plan = compile_scene_access(
            compiled_objects,
            stay,
            no_go,
            approach_surfaces,
            house_translation=topology.house_translation,
            terrain_height_at=terrain.height_at_m,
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
            safe_completion_pose=safe_completion_pose,
            approach_poses=approach_poses,
            task_truth=_task_truth(seed, compiled_objects, target_panes),
            pane_surfaces=pane_surfaces,
            pane_soiling=pane_soiling,
            operable_window_states=operable_window_states,
            objects=compiled_objects,
            composition=_composition_evidence(
                compiled_objects,
                topology.house_translation,
                Point2D(
                    x_m=front_gate_x_m,
                    y_m=lot_front_local_y_m + 0.12,
                ),
            ),
            generation_decisions=decisions,
            coverage_tags=profile.coverage_tags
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
                f"generated scene invalid: {report.reasons}; evidence={report.evidence}"
            )
        return spec


def _first_surface_per_window(
    pane_surfaces: tuple[ResidentialPaneSurface, ...],
) -> tuple[ResidentialPaneSurface, ...]:
    first_by_window: dict[str, ResidentialPaneSurface] = {}
    for surface in pane_surfaces:
        first_by_window.setdefault(surface.window_id, surface)
    return tuple(first_by_window[window_id] for window_id in sorted(first_by_window))


def _task_truth(
    seed: int,
    objects: tuple[SceneObject, ...],
    target_panes: tuple[SceneObject, ...],
) -> ResidentialTaskTruth:
    dynamic_candidates = tuple(
        item
        for item in objects
        if item.kind
        in {SceneObjectKind.VEHICLE, SceneObjectKind.BIN, SceneObjectKind.GATE}
        and item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
    )
    dynamic_changes = (
        (
            DynamicSiteChange(
                event_id=f"occupied-site-change-{seed}",
                trigger_time_s=5.0 + float(seed % 7),
                affected_object_ids=(
                    dynamic_candidates[seed % len(dynamic_candidates)].semantic_id,
                ),
                invalidates=("route", "base-pose", "target-observation"),
                expected_response=DynamicSiteResponse.REPLAN,
            ),
        )
        if seed % 5 == 0 and dynamic_candidates
        else ()
    )
    manual_panes = sum(
        item.kind is SceneObjectKind.PANE and item.reachable is False
        for item in objects
    )
    return ResidentialTaskTruth(
        task_revision=TASK_TRUTH_REVISION,
        target_pane_ids=tuple(item.semantic_id for item in target_panes),
        eligible_pane_count=len(target_panes),
        required_pane_count=len(target_panes),
        expected_manual_pane_count=manual_panes,
        water_supply_mode=(
            WaterSupplyMode.HOSE_CONNECTED
            if seed % 2 == 0
            else WaterSupplyMode.TANK_RESERVE
        ),
        dynamic_site_changes=dynamic_changes,
    )
