"""Seeded, compositional residential scene generation and deterministic validation."""

from dataclasses import dataclass
from math import atan2, copysign, cos, degrees, radians, sin, tan
from random import Random

from robot_cleaner.domain.navigation import Point2D, Polygon2D, WindowApproachPose
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    ClearanceExpectation,
    EnvironmentDifficulty,
    GablePrismGeometry,
    HeightFieldTerrain,
    InteractionRole,
    PolygonPaneGeometry,
    ResidentialGenerationProfile,
    ResidentialSceneSpec,
    ResidentialTerrainProfile,
    SceneCompositionEvidence,
    SceneObject,
    SceneObjectKind,
    SceneValidationEvidence,
    SceneValidationReason,
    SceneValidationReport,
    SupportExpectation,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_garden import (
    GardenConnectionType,
    GardenContentCategory,
    GardenPlacement,
    ResidentialGardenComposition,
    select_garden_variants,
)
from robot_cleaner.domain.residential_regions import (
    DeliberateRegionConnection,
    ElevationBand,
    RegionUse,
    ResidentialRegion,
    ResidentialRegionTree,
    compile_region_tree,
)
from robot_cleaner.domain.residential_topology import (
    ResidentialSiteTopology,
    sample_residential_topology,
    settlement_family_for_form,
)
from robot_cleaner.domain.scene_aggregate import (
    GardenAggregateInput,
    GardenRegion,
    HouseAggregateInput,
    HouseStructuralMember,
    ResidentialAggregateInput,
    WindowAssemblyInput,
    WindowMember,
    compile_scene_objects,
)
from robot_cleaner.domain.scene_anchors import (
    AnchorConnection,
    AnchorConnectionKind,
    AnchorValidationError,
    DoorThresholdAnchor,
    ExtensionAttachmentAnchor,
    FoundationAnchor,
    GateAnchor,
    PathAnchor,
    StepAnchor,
    TerrainSupportAnchor,
    validate_anchor_interfaces,
)
from robot_cleaner.domain.scene_geometry import Bounds3D, Vec3, world_bounds
from robot_cleaner.domain.spatial_queries import SpatialEntry, SpatialIndex
from robot_cleaner.domain.surface_queries import SurfaceQueryEngine, SurfaceReason
from robot_cleaner.policy.residential_architecture import (
    build_house_shell,
    build_neighbour_shell,
    house_front_structural_boundary_y_m,
    house_rear_structural_boundary_y_m,
)
from robot_cleaner.policy.residential_frontages import (
    build_frontage_context,
    reference_grammar_profiles,
    sample_frontage,
)

GENERATOR_REVISION = "p0-residential-grammar-v1"
ASSET_CATALOG_REVISION = "p0-primitive-residential-v1"


@dataclass(frozen=True)
class ExtensionWindowSpec:
    """One aperture in an extension-local wall coordinate system."""

    centre_m: float
    width_m: float
    sill_m: float
    height_m: float
    columns: int = 2
    rows: int = 2


@dataclass(frozen=True)
class ExtensionWallSpec:
    """A local extension wall; an empty window tuple means wall-only."""

    local_wall_id: str
    windows: tuple[ExtensionWindowSpec, ...] = ()


@dataclass(frozen=True)
class ResidentialProfile:
    """Named fixed profile that selects grammar dimensions, not a full scene template."""

    profile_id: str
    coverage_tags: tuple[str, ...]
    difficulty: EnvironmentDifficulty
    source_reference: str | None = None
    generation_profile: ResidentialGenerationProfile | None = None


_LEGACY_FIXED_PROFILES: tuple[ResidentialProfile, ...] = (
    ResidentialProfile(
        "dublin-raised-basement-terrace",
        ("dublin", "stairs", "basement", "terrace"),
        EnvironmentDifficulty(
            terrain=2, access=2, occlusion=2, clutter=1, vehicle_proximity=2
        ),
    ),
    ResidentialProfile(
        "dublin-zero-setback-bay",
        ("dublin", "zero-setback", "bay", "frontage"),
        EnvironmentDifficulty(access=2, occlusion=1, vehicle_proximity=2),
    ),
    ResidentialProfile(
        "dublin-occupied-shallow-drive",
        ("dublin", "drive", "vehicle", "shallow"),
        EnvironmentDifficulty(access=2, clutter=2, vehicle_proximity=3),
    ),
    ResidentialProfile(
        "dublin-high-wall-narrow-gate",
        ("dublin", "high-wall", "narrow-gate", "side-access"),
        EnvironmentDifficulty(access=3, occlusion=2),
    ),
    ResidentialProfile(
        "dublin-dense-hedge",
        ("dublin", "hedge", "occlusion", "lawn"),
        EnvironmentDifficulty(occlusion=3, clutter=2),
    ),
    ResidentialProfile(
        "dublin-mixed-lawn-drive-row",
        ("dublin", "lawn", "drive", "terrace"),
        EnvironmentDifficulty(terrain=2, access=1),
    ),
    ResidentialProfile(
        "tralee-mature-tree-gravel",
        ("tralee", "tree", "gravel", "detached"),
        EnvironmentDifficulty(terrain=2, occlusion=3, vehicle_proximity=2),
    ),
    ResidentialProfile(
        "tralee-adjacent-occupied-drives",
        ("tralee", "adjacent", "drive", "vehicle"),
        EnvironmentDifficulty(access=2, vehicle_proximity=3),
    ),
    ResidentialProfile(
        "tralee-wide-gated-semi",
        ("tralee", "semi", "wide-gate", "slope"),
        EnvironmentDifficulty(terrain=2, access=1),
    ),
    ResidentialProfile(
        "tralee-car-occluded-hardstanding",
        ("tralee", "car", "hardstanding", "occlusion"),
        EnvironmentDifficulty(occlusion=3, vehicle_proximity=3),
    ),
    ResidentialProfile(
        "tralee-multi-glazed-bungalow",
        ("tralee", "bungalow", "glazing", "extension"),
        EnvironmentDifficulty(occlusion=2, access=1),
    ),
    ResidentialProfile(
        "tralee-hedge-pedestrian-gate",
        ("tralee", "hedge", "pedestrian-gate", "topiary"),
        EnvironmentDifficulty(access=3, occlusion=3),
    ),
    ResidentialProfile(
        "rear-reverse-only",
        ("backyard", "rear", "reverse-retreat", "side-access"),
        EnvironmentDifficulty(access=3, terrain=2, clutter=2),
    ),
    ResidentialProfile(
        "rear-split-level",
        ("backyard", "split-level", "steps", "retaining-wall"),
        EnvironmentDifficulty(terrain=3, access=2),
    ),
    ResidentialProfile(
        "rear-conservatory",
        ("backyard", "conservatory", "extension", "glazing"),
        EnvironmentDifficulty(occlusion=2, access=2),
    ),
    ResidentialProfile(
        "rear-family-clutter",
        ("backyard", "toys", "hose", "protected", "clutter"),
        EnvironmentDifficulty(clutter=3, access=2),
    ),
    ResidentialProfile(
        "rear-utility-outbuilding",
        ("backyard", "shed", "greenhouse", "utility"),
        EnvironmentDifficulty(clutter=3, access=2),
    ),
    ResidentialProfile(
        "rear-tree-soft-ground",
        ("backyard", "tree", "mud-risk", "no-base-pose"),
        EnvironmentDifficulty(terrain=3, occlusion=3),
    ),
    ResidentialProfile(
        "rear-shared-lane",
        ("backyard", "shared-lane", "boundary", "neighbour"),
        EnvironmentDifficulty(access=3, occlusion=2),
    ),
)

FIXED_PROFILES: tuple[ResidentialProfile, ...] = _LEGACY_FIXED_PROFILES + tuple(
    ResidentialProfile(
        profile_id=grammar.profile_id,
        coverage_tags=(
            grammar.source_reference.split("-")[0]
            if grammar.source_reference is not None
            else "custom",
            *((grammar.source_reference,) if grammar.source_reference else ()),
            *grammar.building_forms,
            *grammar.required_features,
        ),
        difficulty=grammar.difficulty,
        source_reference=grammar.source_reference,
        generation_profile=grammar,
    )
    for grammar in reference_grammar_profiles()
)


class ResidentialSceneGenerator:
    """Build deterministic semantic scenes with independently varied grammar elements."""

    def generate(
        self,
        seed: int,
        profile_id: str | ResidentialGenerationProfile,
        *,
        frontage_grade_deg: float | None = None,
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
        topology = sample_residential_topology(
            seed, settlement_family_for_form(house_form), house_form
        )
        terrain_case = _terrain_case(seed)
        terrain_profile = _terrain_profile(
            seed,
            profile.profile_id,
            profile.difficulty,
            terrain_case,
            frontage_grade_deg=frontage_grade_deg,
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
        # Reference recipes previously represented this condition with a large
        # opaque box across the front facade.  Compile it as a genuine rear
        # structural extension instead, so it changes the house footprint
        # without occluding windows or inventing a second building shell.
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
                for item in build_frontage_context(recipe, seed)
                if item.semantic_id != "reference.extension.full-width"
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
        boundary_kind, boundary_material, boundary_height_m = {
            "LOW_WALL": (SceneObjectKind.WALL, SurfaceMaterial.STONE, 1.1),
            "HEDGE": (SceneObjectKind.HEDGE, None, 1.45),
            "MIXED": (SceneObjectKind.FENCE, SurfaceMaterial.TIMBER, 1.3),
        }[topology.boundary_variant]
        add(
            _object(
                "boundary.front-wall",
                boundary_kind,
                InteractionRole.STATIC_COLLIDABLE,
                9.6,
                0.9,
                boundary_height_m / 2.0,
                4.0,
                0.25,
                boundary_height_m,
                boundary_material,
                "customer",
                tags=("boundary", f"boundary-form:{topology.boundary_variant}"),
            )
        )
        add(
            _object(
                "boundary.west.front-wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                0.45,
                4.81,
                0.8,
                0.18,
                7.62,
                1.6,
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
                13.64,
                0.8,
                0.18,
                7.72,
                1.6,
                SurfaceMaterial.STONE,
                "customer",
                tags=("boundary", "west", "side-wall"),
            )
        )
        add(
            _object(
                "boundary.east.wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                11.55,
                9.0,
                0.8,
                0.18,
                18.0,
                1.6,
                SurfaceMaterial.STONE,
                "customer",
                tags=("boundary", "east", "side-wall"),
            )
        )
        gate_x_m, gate_y_m, gate_width_m = {
            "SIDE": (0.45, 9.2, 1.1),
            "FRONT": (5.45, 0.55, 1.4),
            "WIDE": (0.45, 9.2, 1.8),
        }[topology.gate_variant]
        add(
            _object(
                "access.side-gate",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate_x_m,
                gate_y_m,
                1.0,
                0.25,
                gate_width_m,
                2.0,
                None,
                "customer",
                tags=("customer-access", f"gate-form:{topology.gate_variant}"),
            )
        )
        add(
            _object(
                "vehicle.customer",
                SceneObjectKind.VEHICLE,
                InteractionRole.STATIC_COLLIDABLE,
                3.2,
                3.6,
                0.8,
                1.9,
                4.2,
                1.6,
                None,
                "customer",
                protected=True,
                tags=("vehicle",),
            )
        )
        add(
            _object(
                "tree.front.trunk",
                SceneObjectKind.TREE_TRUNK,
                InteractionRole.STATIC_COLLIDABLE,
                10.4,
                5.4,
                2.0,
                0.5,
                0.5,
                4.0,
                None,
                "customer",
                protected=True,
                tags=("tree", "root-exclusion"),
            )
        )
        add(
            _object(
                "tree.front.canopy",
                SceneObjectKind.TREE_CANOPY,
                InteractionRole.STATIC_COLLIDABLE,
                10.4,
                5.4,
                5.0,
                4.0,
                4.0,
                2.0,
                None,
                "customer",
                protected=True,
                tags=("canopy", "mast-exclusion"),
            )
        )
        extension_floor_z_m = _house_finished_floor_z_m(objects)
        shared_extension_walls = _shared_extension_boundary_walls(
            objects,
            rear_extension_centre_x_m,
            rear_extension_centre_y_m,
            rear_extension_width_m,
            rear_extension_depth_m,
            extension_floor_z_m + 3.0,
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
                        extension_floor_z_m + 1.5,
                        join_width_m,
                        rear_extension_depth_m,
                        3.0,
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
                ExtensionWallSpec(
                    side,
                    (ExtensionWindowSpec(1.0, 0.95, 0.85, 1.25, columns=1, rows=2),)
                    if side == "front-right"
                    else (),
                ),
                x_m=rear_extension_centre_x_m
                + direction * (rear_extension_width_m / 2.0),
                y_m=rear_extension_centre_y_m,
                length_m=rear_extension_depth_m,
                along_x=False,
                base_z_m=extension_floor_z_m,
            )
            continue
            add(
                _object(
                    f"rear.extension.wall.{side}",
                    SceneObjectKind.FACADE,
                    InteractionRole.STATIC_COLLIDABLE,
                    rear_extension_centre_x_m
                    + direction
                    * (
                        rear_extension_width_m / 2.0
                        - rear_extension_wall_thickness_m / 2.0
                    ),
                    rear_extension_centre_y_m,
                    1.5,
                    rear_extension_wall_thickness_m,
                    rear_extension_depth_m,
                    3.0,
                    SurfaceMaterial.BRICK,
                    "customer",
                    parent_id="rear.extension",
                    tags=(
                        "rear-extension",
                        "structural-wall",
                        "entrance-side-wall",
                        side,
                    ),
                )
            )
        _append_extension_wall(
            objects,
            ExtensionWallSpec("garden-facing"),
            x_m=rear_extension_centre_x_m,
            y_m=rear_extension_rear_y_m - rear_extension_wall_thickness_m / 2.0,
            length_m=rear_extension_width_m,
            along_x=True,
            base_z_m=extension_floor_z_m,
        )
        add(
            _object(
                "rear.extension.roof",
                SceneObjectKind.ROOF,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_centre_y_m,
                extension_floor_z_m + 3.1,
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
        add(
            _object(
                "rear.extension.gutter.rear",
                SceneObjectKind.GUTTER,
                InteractionRole.STATIC_COLLIDABLE,
                rear_extension_centre_x_m,
                rear_extension_rear_y_m + 0.12,
                extension_floor_z_m + 3.0,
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
                extension_floor_z_m + 1.5,
                0.12,
                0.12,
                3.0,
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
                1.2,
                2.0,
                2.0,
                2.4,
                None,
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
                1.2,
                2.2,
                2.0,
                2.4,
                None,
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
        for index in range(1 + profile.difficulty.clutter):
            add(
                _object(
                    f"clutter.{index + 1}",
                    SceneObjectKind.CLUTTER,
                    InteractionRole.STATIC_COLLIDABLE,
                    5.0 + index * 0.8,
                    15.0 + (index % 2) * 1.2,
                    0.35,
                    0.5,
                    0.5,
                    0.7,
                    None,
                    "customer",
                    protected=index == 0,
                    tags=("hose" if index == 0 else "garden-item",),
                )
            )
        objects.extend(
            build_neighbour_shell(
                "neighbour.house.west", topology.neighbour_west_offset_m, 12.0
            )
        )
        objects.extend(
            build_neighbour_shell(
                "neighbour.house.east", topology.neighbour_east_offset_m, 12.0
            )
        )
        add(
            _object(
                "street.utility-pole",
                SceneObjectKind.UTILITY,
                InteractionRole.KINEMATIC_VISUAL,
                -2.0,
                topology.lot_origin.y_m
                - topology.kerb_width_m
                - topology.verge_width_m
                - topology.footpath_width_m
                - topology.road_width_m / 2.0,
                3.0,
                0.3,
                0.3,
                6.0,
                None,
                "public",
                tags=("street", "overhead"),
            )
        )
        objects = _translate_customer_objects(objects, topology.house_translation)
        if terrain_profile.frontage_grade_deg != 0.0:
            terrain_profile = _bind_frontage_datums(terrain_profile, objects)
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
            )
            + (
                (f"source_reference:{recipe.source_reference}",)
                if recipe is not None and recipe.source_reference is not None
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
        compiled_objects = _compile_generated_objects(objects)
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
        target_panes = select_cleanable_panes(compiled_objects)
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
            stay_region=stay,
            no_go_regions=no_go,
            safe_completion_pose=Point2D(
                x_m=2.0 + topology.house_translation.x_m,
                y_m=2.0 + topology.house_translation.y_m,
            ),
            approach_poses=tuple(
                WindowApproachPose(
                    window_id=pane.semantic_id,
                    position=Point2D(
                        x_m=pane.geometry.center_x_m,
                        y_m=pane.geometry.world_bounds.minimum.y_m - 1.5,
                    ),
                )
                for pane in target_panes[:2]
            ),
            objects=compiled_objects,
            composition=_composition_evidence(
                compiled_objects,
                topology.house_translation,
                Point2D(x_m=gate_x_m, y_m=gate_y_m),
            ),
            generation_decisions=decisions,
            coverage_tags=profile.coverage_tags
            + (
                "house",
                "front-garden",
                "mixed-ground",
                "neighbourhood",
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


class SceneValidator:
    """Reject invalid scene semantics before materialization or policy evaluation."""

    def validate(self, scene: ResidentialSceneSpec) -> SceneValidationReport:
        """Return stable failures for references, pane ownership, task, and visual roles."""
        identifiers = {item.semantic_id for item in scene.objects}
        reasons: list[SceneValidationReason] = []
        evidence: list[SceneValidationEvidence] = []

        def reject(
            reason: SceneValidationReason,
            involved_ids: tuple[str, ...] = (),
            **numeric_values: float,
        ) -> None:
            reasons.append(reason)
            evidence.append(
                SceneValidationEvidence(
                    reason=reason,
                    involved_ids=tuple(sorted(involved_ids)),
                    numeric_values=numeric_values,
                )
            )

        if len(identifiers) != len(scene.objects):
            reject(SceneValidationReason.DUPLICATE_IDENTIFIER)
        if not all(
            _polygon_has_area(polygon)
            for polygon in (scene.active_lot, scene.stay_region, *scene.no_go_regions)
        ):
            reject(SceneValidationReason.INVALID_POLYGON)
        for item in scene.objects:
            if item.parent_id is not None and item.parent_id not in identifiers:
                reject(
                    SceneValidationReason.MISSING_PARENT,
                    (item.semantic_id, item.parent_id),
                )
            if item.kind is SceneObjectKind.PANE and item.parent_id not in {
                "house.main",
                "rear.extension",
            }:
                reject(SceneValidationReason.PANE_OUTSIDE_FACADE, (item.semantic_id,))
            if (
                item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                and _intersects_task_envelope(item.geometry)
                and not {
                    "non-colliding-grid",
                    "transform-derived",
                }.intersection(item.tags)
            ):
                reject(
                    SceneValidationReason.VISUAL_ROLE_INTERSECTION, (item.semantic_id,)
                )
        if _has_parent_cycle(scene.objects):
            reject(SceneValidationReason.COMPOSITION_CYCLE)
        if not scene.approach_poses:
            reject(SceneValidationReason.INVALID_APPROACH_POSE)
        elif any(pose.window_id not in identifiers for pose in scene.approach_poses):
            reject(SceneValidationReason.MISSING_REFERENCE)
        selectable_panes = select_cleanable_panes(scene.objects)
        if not selectable_panes:
            reject(SceneValidationReason.MISSING_REACHABLE_PANE)
        if any(
            pose.window_id not in {pane.semantic_id for pane in selectable_panes}
            for pose in scene.approach_poses
        ):
            reject(SceneValidationReason.INVALID_APPROACH_POSE)
        if not any(
            item.kind is SceneObjectKind.PANE and item not in selectable_panes
            for item in scene.objects
        ):
            reject(SceneValidationReason.MISSING_UNREACHABLE_PANE)
        self._validate_opening_joins(scene, reject)
        self._validate_composition(scene, identifiers, reject)
        self._validate_garden(scene, identifiers, reject)
        return SceneValidationReport(
            valid=not reasons,
            reasons=tuple(sorted(set(reasons), key=str)),
            evidence=tuple(evidence),
        )

    def _validate_opening_joins(
        self, scene: ResidentialSceneSpec, reject: object
    ) -> None:
        """Reject doors or panes moved back into their structural facade."""
        by_id = {item.semantic_id: item for item in scene.objects}
        for item in scene.objects:
            if item.kind not in {
                SceneObjectKind.DOOR,
                SceneObjectKind.PANE,
            } or not item.semantic_id.startswith(("house.door.", "house.window.")):
                continue
            facade = next(
                (
                    tag.removesuffix("-door")
                    for tag in item.tags
                    if tag.endswith("-door")
                ),
                None,
            )
            if facade is None:
                facade = next(
                    (
                        tag.removesuffix("-glazing")
                        for tag in item.tags
                        if tag.endswith("-glazing")
                    ),
                    None,
                )
            if facade is None:
                continue
            for wall in scene.objects:
                if (
                    wall.kind is SceneObjectKind.FACADE
                    and f"{facade}-facade" in wall.tags
                    and _opening_overlaps_facade(item, wall, facade)
                ):
                    reject(
                        SceneValidationReason.INCOHERENT_JOIN,
                        (item.semantic_id, wall.semantic_id),
                    )  # type: ignore[operator]
            if item.kind is SceneObjectKind.DOOR:
                threshold = by_id.get(f"{item.semantic_id}.threshold")
                if threshold is None or not _threshold_joins_door(item, threshold):
                    reject(
                        SceneValidationReason.INCOHERENT_JOIN,
                        (item.semantic_id, f"{item.semantic_id}.threshold"),
                    )  # type: ignore[operator]

    def _validate_garden(
        self,
        scene: ResidentialSceneSpec,
        identifiers: set[str],
        reject: object,
    ) -> None:
        """Validate compiled garden ownership against the actual scene records."""
        if scene.garden is None:
            reject(SceneValidationReason.INVALID_GARDEN_PLACEMENT)  # type: ignore[operator]
            return
        try:
            scene.garden.validate_placement_evidence()
        except ValueError:
            reject(SceneValidationReason.INVALID_GARDEN_PLACEMENT)  # type: ignore[operator]
            return
        by_id = {item.semantic_id: item for item in scene.objects}
        for placement in scene.garden.placements:
            item = by_id.get(placement.semantic_id)
            if item is None or placement.semantic_id not in identifiers:
                reject(
                    SceneValidationReason.INVALID_GARDEN_PLACEMENT,
                    (placement.semantic_id,),
                )  # type: ignore[operator]
                continue
            region = scene.garden.region(placement.region_id)
            centre = Point2D(
                x_m=item.geometry.center_x_m,
                y_m=item.geometry.center_y_m,
            )
            if not _point_in_polygon(centre, region.polygon):
                reject(
                    SceneValidationReason.INVALID_GARDEN_PLACEMENT,
                    (item.semantic_id, region.region_id),
                )  # type: ignore[operator]

    def _validate_composition(
        self,
        scene: ResidentialSceneSpec,
        identifiers: set[str],
        reject: object,
    ) -> None:
        if scene.composition is None:
            reject(SceneValidationReason.INVALID_PARTIAL_SCENE)  # type: ignore[operator]
            return
        composition = scene.composition
        if set(composition.compiled_object_ids) != identifiers:
            reject(SceneValidationReason.INVALID_PARTIAL_SCENE)  # type: ignore[operator]
        try:
            validate_anchor_interfaces(composition.anchors, composition.connections)
        except AnchorValidationError as error:
            reject(SceneValidationReason.INCOHERENT_JOIN, error.involved_ids)  # type: ignore[operator]
        objects = {item.semantic_id: item for item in scene.objects}
        entries = tuple(
            SpatialEntry(
                geometry_id=item.semantic_id, geometry=item.geometry.shared_geometry
            )
            for item in scene.objects
        )
        index = SpatialIndex(entries)
        for identifier in composition.context_object_ids:
            item = objects.get(identifier)
            if item is None:
                reject(SceneValidationReason.MISSING_REFERENCE, (identifier,))  # type: ignore[operator]
                continue
            bounds = world_bounds(item.geometry.shared_geometry)
            if bounds is None or not _bounds_inside_polygon(bounds, scene.active_lot):
                reject(SceneValidationReason.LOT_CONTEXT_ESCAPE, (identifier,))  # type: ignore[operator]
        surface = SurfaceQueryEngine((), scene.terrain)
        for requirement in composition.support_expectations:
            if requirement.object_id not in objects:
                reject(
                    SceneValidationReason.MISSING_REFERENCE, (requirement.object_id,)
                )  # type: ignore[operator]
                continue
            result = surface.query(requirement.contact_point, requirement.tolerance_m)
            if (
                result.reason is SurfaceReason.UNSUPPORTED
                or result.geometry_id != requirement.support_geometry_id
            ):
                reject(
                    SceneValidationReason.UNSUPPORTED_OBJECT,
                    (requirement.object_id, requirement.support_geometry_id),
                )  # type: ignore[operator]
            elif result.reason is SurfaceReason.FLOATING:
                reject(
                    SceneValidationReason.FLOATING_OBJECT,
                    (requirement.object_id,),
                    clearance_m=result.clearance_m or 0.0,
                )  # type: ignore[operator]
        exclusive = tuple(
            identifier
            for identifier in composition.exclusive_object_ids
            if identifier in objects
        )
        for first_index, first_id in enumerate(exclusive):
            for second_id in exclusive[first_index + 1 :]:
                result = index.query(first_id, second_id)
                if result.intersects:
                    reject(
                        SceneValidationReason.UNINTENDED_INTERSECTION,
                        (first_id, second_id),
                    )  # type: ignore[operator]
        for requirement in composition.clearance_expectations:
            if (
                requirement.first_object_id not in objects
                or requirement.second_object_id not in objects
            ):
                reject(
                    SceneValidationReason.MISSING_REFERENCE,
                    (requirement.first_object_id, requirement.second_object_id),
                )  # type: ignore[operator]
                continue
            result = index.query(
                requirement.first_object_id, requirement.second_object_id
            )
            if result.distance_m < requirement.minimum_clearance_m:
                reject(
                    SceneValidationReason.CLEARANCE_FAILURE,
                    (requirement.first_object_id, requirement.second_object_id),
                    distance_m=result.distance_m,
                    minimum_clearance_m=requirement.minimum_clearance_m,
                )  # type: ignore[operator]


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
    origin_x_m = -25.0
    origin_y_m = -25.0
    horizontal_scale_m = 0.5
    vertical_scale_m = 0.002
    sample_count = 101
    phase_x = (seed % 17) * 0.19
    phase_y = (seed % 23) * 0.13
    amplitude_m = difficulty.terrain * 0.012
    samples: list[tuple[int, ...]] = []
    for x_index in range(sample_count):
        x_m = origin_x_m + x_index * horizontal_scale_m
        row: list[int] = []
        for y_index in range(sample_count):
            y_m = origin_y_m + y_index * horizontal_scale_m
            if _is_flat_supported_region(x_m, y_m, house_translation):
                height_m = 0.0
            else:
                local_x_m = x_m - house_translation.x_m
                local_y_m = y_m - house_translation.y_m
                soft_ground_fade = _soft_ground_fade(local_x_m, local_y_m)
                undulation = (
                    0.5
                    + 0.3 * sin(x_m * 0.7 + phase_x)
                    + 0.2 * cos(y_m * 0.55 + phase_y)
                )
                height_m = (
                    0.0
                    if terrain_case
                    in {"flat", "longitudinal-slope", "cross-slope", "cambered-drive"}
                    else max(0.0, amplitude_m * 3.0 * undulation)
                ) + _terrain_case_height(
                    terrain_case, local_x_m, local_y_m, difficulty.terrain
                )
                height_m *= soft_ground_fade
            row.append(round(height_m / vertical_scale_m))
        samples.append(tuple(row))
    return HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=origin_x_m,
        origin_y_m=origin_y_m,
        horizontal_scale_m=horizontal_scale_m,
        vertical_scale_m=vertical_scale_m,
        height_samples=tuple(samples),
    )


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


def _moderate_grade_access_geometry(
    entrance_path: SceneObject,
    *,
    drive: SceneObject,
) -> list[SceneObject]:
    """Add discrete steps before the final level entrance-path landing."""
    result: list[SceneObject] = []
    # Match the top-surface endpoint used by O1 join evidence. A rolled drive's
    # AABB includes its thickness and therefore is not its physical route end.
    if not isinstance(drive.geometry, BoxGeometry):
        raise ValueError("O1_MODERATE_GRADE_DRIVE_NOT_BOX")
    drive_geometry = drive.geometry
    drive_end_y_m = drive_geometry.center_y_m + drive_geometry.size_y_m / 2.0 * cos(
        radians(drive_geometry.roll_deg)
    )
    landing_start_y_m = entrance_path.geometry.world_bounds.minimum.y_m
    available_step_run_m = landing_start_y_m - drive_end_y_m
    if available_step_run_m <= 0.0:
        raise ValueError("O1_MODERATE_GRADE_NON_POSITIVE_STEP_RUN")
    # Ground-floor and raised-basement forms place the same visible entrance
    # landing at different physical offsets.  Four treads are appropriate only
    # when the available join is long enough; forcing four made a valid
    # ground-floor form fail compilation after the grade path had already
    # aligned its real support slab.  Keep the normal 0.08 m minimum tread run
    # and use fewer actual treads for the shorter, shallow transition.
    step_count = min(4, max(1, int(available_step_run_m / 0.08)))
    step_run_m = available_step_run_m / step_count
    if step_run_m < 0.08:
        raise ValueError("O1_MODERATE_GRADE_INSUFFICIENT_STEP_RUN")
    # The preceding drive is already on the native grade.  The former
    # implementation used the complete house-pad elevation here, which put
    # every thin step *inside* the last section of that slope.  Interpolate
    # from the actual end face of the compiled drive to the landing's walking
    # surface instead: each tread remains visible above its immediate approach
    # and the final riser lands exactly on the landing.
    drive_end_top_z_m = _box_walking_surface_z_m(drive_geometry, drive_end_y_m)
    landing_top_z_m = entrance_path.geometry.world_bounds.maximum.z_m
    first_y_m = drive_end_y_m + step_run_m / 2.0
    step_top_z_ms = tuple(
        drive_end_top_z_m
        + (landing_top_z_m - drive_end_top_z_m) * (index + 1) / (step_count + 1)
        for index in range(step_count)
    )
    support_floor_z_m = min(
        entrance_path.geometry.world_bounds.minimum.z_m,
        *(step_top_z_m - 0.12 for step_top_z_m in step_top_z_ms),
    )
    for index, step_top_z_m in enumerate(step_top_z_ms):
        step_lower_z_m = step_top_z_m - 0.12
        step_y_m = first_y_m + index * step_run_m
        result.append(
            _object(
                f"site.grade.entrance-step.{index + 1}",
                SceneObjectKind.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                entrance_path.geometry.center_x_m,
                step_y_m,
                step_top_z_m - 0.06,
                entrance_path.geometry.size_x_m,
                step_run_m,
                0.12,
                SurfaceMaterial.STONE,
                "customer",
                tags=("frontage-grade", "step", "12-degree"),
            )
        )
        support_height_m = step_lower_z_m - support_floor_z_m
        if support_height_m > 0.005:
            result.append(
                _object(
                    f"site.grade.entrance-step-support.{index + 1}",
                    SceneObjectKind.WALL,
                    InteractionRole.STATIC_COLLIDABLE,
                    entrance_path.geometry.center_x_m,
                    step_y_m,
                    support_floor_z_m + support_height_m / 2.0,
                    entrance_path.geometry.size_x_m,
                    step_run_m,
                    support_height_m,
                    SurfaceMaterial.STONE,
                    "customer",
                    tags=("frontage-grade", "step-support", "12-degree"),
                )
            )
    return result


def _box_walking_surface_z_m(geometry: BoxGeometry, y_m: float) -> float:
    """Return a rolled hardscape slab's physical top surface at world Y.

    An axis-aligned bound's maximum Z is only the approach endpoint for a
    positive roll.  Downhill grades reverse that relationship, so using it for
    access steps creates a visible flying first tread.
    """
    roll_rad = radians(geometry.roll_deg)
    projected_half_run_m = geometry.size_y_m * cos(roll_rad) / 2.0
    if not (
        geometry.center_y_m - projected_half_run_m - 1e-9
        <= y_m
        <= geometry.center_y_m + projected_half_run_m + 1e-9
    ):
        raise ValueError("O1_HARDSCAPE_WALKING_SURFACE_OUTSIDE_SLAB")
    return (
        geometry.center_z_m
        + (y_m - geometry.center_y_m) * tan(roll_rad)
        + geometry.size_z_m / (2.0 * cos(roll_rad))
    )


def _steep_grade_access_geometry(
    drive: SceneObject,
    entrance_path: SceneObject,
    *,
    foundation: SceneObject,
    ground_base_z_m: float,
    pad_rise_m: float,
) -> list[SceneObject]:
    """Create explicit 30° treads, terraces, and retaining faces."""
    start_y_m = drive.geometry.world_bounds.maximum.y_m
    end_y_m = entrance_path.geometry.world_bounds.minimum.y_m
    run_m = end_y_m - start_y_m
    if run_m <= 0.0:
        raise ValueError("O1_STEEP_GRADE_NO_TRANSITION_RUN")
    centre_x_m = entrance_path.geometry.center_x_m
    total_rise_m = pad_rise_m - ground_base_z_m
    # Keep residential risers below 0.16 m for either an uphill or downhill
    # frontage. The sign controls the direction of travel; the structural
    # height of every tread is measured from the lower of the two datums.
    step_count = max(1, round(abs(total_rise_m) / 0.15))
    step_run_m = run_m / step_count
    lower_datum_z_m = min(ground_base_z_m, pad_rise_m)
    result: list[SceneObject] = []
    for index in range(step_count):
        top_elevation_m = ground_base_z_m + total_rise_m * (index + 1) / step_count
        # The final downhill tread terminates exactly at the lower pad. Keep a
        # thin, explicit finished tread there rather than constructing a
        # zero-height box or leaving an unmodelled final step.
        height_m = max(top_elevation_m - lower_datum_z_m, 0.04)
        result.append(
            _object(
                f"site.grade.stair.{index + 1}",
                SceneObjectKind.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m,
                start_y_m + (index + 0.5) * step_run_m,
                lower_datum_z_m + height_m / 2.0,
                entrance_path.geometry.size_x_m,
                step_run_m,
                height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=("frontage-grade", "stair", "30-degree", "non-drivable"),
            )
        )
    terrace_width_m = 3.5
    previous_terrace_top_z_m = ground_base_z_m
    for index, fraction in enumerate((1 / 3, 2 / 3), start=1):
        terrace_y_m = start_y_m + run_m * fraction
        terrace_top_z_m = ground_base_z_m + (pad_rise_m - ground_base_z_m) * fraction
        terrace_height_m = terrace_top_z_m - lower_datum_z_m
        retaining_height_m = abs(terrace_top_z_m - previous_terrace_top_z_m)
        for side, x_offset_m in (("west", -2.9), ("east", 2.9)):
            result.append(
                _object(
                    f"site.grade.terrace.{index}.{side}",
                    SceneObjectKind.PATIO,
                    InteractionRole.STATIC_COLLIDABLE,
                    centre_x_m + x_offset_m,
                    terrace_y_m,
                    lower_datum_z_m + terrace_height_m / 2.0,
                    terrace_width_m,
                    1.1,
                    terrace_height_m,
                    SurfaceMaterial.PAVING,
                    "customer",
                    tags=("frontage-grade", "terrace", "30-degree"),
                )
            )
            result.append(
                _object(
                    f"site.grade.retaining-wall.{index}.{side}",
                    SceneObjectKind.WALL,
                    InteractionRole.STATIC_COLLIDABLE,
                    centre_x_m + x_offset_m,
                    terrace_y_m - 0.46,
                    min(previous_terrace_top_z_m, terrace_top_z_m)
                    + retaining_height_m / 2.0,
                    terrace_width_m,
                    0.18,
                    max(retaining_height_m, 0.28),
                    SurfaceMaterial.STONE,
                    "customer",
                    tags=("frontage-grade", "retaining", "30-degree"),
                )
            )
        previous_terrace_top_z_m = terrace_top_z_m
    # The terrain deliberately remains level below the steep structural climb.
    # Stairs and terraces therefore carry their own mass down to that datum.
    # For a downhill frontage the house pad is the lower datum and the native
    # upper pad directly supports the entrance path. There is no suspended
    # volume to retain beneath it, so adding an uphill-style plinth would be a
    # duplicate, floating assembly.
    if total_rise_m < 0.0:
        return result
    # The final path used to remain a thin slab at the house pad, visibly
    # floating above the last stair and lower terrain.  Keep the path itself
    # readable as paving, but give it an explicit named plinth that is grounded
    # at the same datum as the stair and terrace supports.
    path_bounds = entrance_path.geometry.world_bounds
    support_top_z_m = path_bounds.minimum.z_m
    support_height_m = support_top_z_m - ground_base_z_m
    if support_height_m <= 0.0:
        raise ValueError("O1_STEEP_GRADE_INVALID_ENTRANCE_PATH_SUPPORT")
    result.append(
        _object(
            "site.grade.entrance-path-support",
            SceneObjectKind.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            entrance_path.geometry.center_x_m,
            entrance_path.geometry.center_y_m,
            ground_base_z_m + support_height_m / 2.0,
            entrance_path.geometry.size_x_m,
            entrance_path.geometry.size_y_m,
            support_height_m,
            SurfaceMaterial.STONE,
            "customer",
            tags=("frontage-grade", "support-plinth", "30-degree"),
        )
    )
    # The stair and path cannot terminate against an empty volume below the
    # raised house.  The house plinth is intentionally a thin visible finish,
    # not the 6--7 m structural element that carries a 30-degree site.  Build
    # a retained upper platform from the same lower datum as the stairs:
    #
    # - the centre is the named entrance-path support above;
    # - two flanks close the space either side of that access path; and
    #
    # The native Genesis upper pad carries the house foundation itself.  This
    # explicit band is therefore deliberately limited to the final run before
    # that pad, where the terrain is lower and the path/stair transition needs
    # a visible retained face.
    #
    # These are adjacent, not overlapping, volumes.  That keeps the stair
    # readable, gives the support a real continuous load path, and prevents
    # dark background voids from reading as a detached house or a gap behind
    # the upper stair riser.
    foundation_bounds = foundation.geometry.world_bounds
    upper_platform_depth_m = entrance_path.geometry.size_y_m
    upper_platform_y_m = entrance_path.geometry.center_y_m
    flank_ranges = (
        ("west", foundation_bounds.minimum.x_m, path_bounds.minimum.x_m),
        ("east", path_bounds.maximum.x_m, foundation_bounds.maximum.x_m),
    )
    for side, minimum_x_m, maximum_x_m in flank_ranges:
        width_m = maximum_x_m - minimum_x_m
        if width_m <= 0.0:
            raise ValueError("O1_STEEP_GRADE_INVALID_UPPER_PLATFORM_FLANK")
        result.append(
            _object(
                f"site.grade.upper-platform-fill.{side}",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                (minimum_x_m + maximum_x_m) / 2.0,
                upper_platform_y_m,
                ground_base_z_m + support_height_m / 2.0,
                width_m,
                upper_platform_depth_m,
                support_height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=(
                    "frontage-grade",
                    "retained-platform",
                    "stair-backfill",
                    "30-degree",
                ),
            )
        )
    return result


def _terrain_case(seed: int) -> str:
    return (
        "flat",
        "longitudinal-slope",
        "cross-slope",
        "uneven-grass",
        "gravel-dirt",
        "cambered-drive",
        "mixed-edge",
    )[seed % 7]


def _terrain_case_height(case: str, x_m: float, y_m: float, difficulty: int) -> float:
    scale = max(difficulty, 1) * 0.03
    if case == "longitudinal-slope":
        return max(y_m - 0.6, 0.0) * scale
    if case == "cross-slope":
        return max(x_m + 10.0, 0.0) * scale
    if case == "uneven-grass":
        return scale * 2.5 * (0.5 + 0.5 * sin(x_m * 1.7) * cos(y_m * 1.3))
    if case == "gravel-dirt":
        return scale * (0.5 + abs(sin(x_m * 2.1 + y_m * 0.8)))
    if case == "cambered-drive":
        return scale * 2.0 * min(abs(x_m - 3.0) / 4.0, 1.0)
    if case == "mixed-edge":
        return (
            scale
            * 2.0
            * (
                0.2 * sin((x_m + y_m) * 0.9)
                + (0.45 if x_m < -2.0 or y_m > 14.0 else 0.0)
            )
        )
    return 0.0


def _soft_ground_fade(x_m: float, y_m: float) -> float:
    """Blend soft relief into hardscape datum so joins cannot become false ramps."""
    distance_m = min(
        _distance_to_rectangle(x_m, y_m, *rectangle)
        for rectangle in (
            (-100.0, -100.0, 100.0, 0.6),
            (0.8, 0.4, 5.2, 7.1),
            (4.8, 6.4, 6.1, 8.1),
            (0.8, 7.5, 11.2, 13.5),
        )
    )
    # Five metres gives the raised foundation/drive interfaces an observable
    # but gradual terrain transition instead of a one-cell artificial trench.
    return min(distance_m / 5.0, 1.0)


def _distance_to_rectangle(
    x_m: float, y_m: float, left_m: float, bottom_m: float, right_m: float, top_m: float
) -> float:
    outside_x_m = max(left_m - x_m, 0.0, x_m - right_m)
    outside_y_m = max(bottom_m - y_m, 0.0, y_m - top_m)
    return (outside_x_m**2 + outside_y_m**2) ** 0.5


def _drive_support_decision(grade_rad: float | None) -> str:
    if grade_rad is None:
        return "drive_support:unsupported"
    return (
        "drive_support:allowed"
        if grade_rad <= 0.0001
        else "drive_support:grade-rejected"
    )


def _frontage_drive_support_decision(
    profile: ResidentialTerrainProfile, grade_rad: float | None
) -> str:
    """Keep explicit frontage-grade support authorization conservative."""
    if profile.frontage_grade_deg == 0.0:
        return _drive_support_decision(grade_rad)
    if abs(profile.frontage_grade_deg) <= 3.0:
        return "drive_support:allowed"
    if abs(profile.frontage_grade_deg) <= 15.0:
        return "drive_support:grade-rejected"
    return "drive_support:manual-required"


def _frontage_access_outcomes(profile: ResidentialTerrainProfile) -> tuple[str, ...]:
    """Record grade-derived task truth without pretending steep stairs are driveable."""
    if profile.frontage_grade_deg == 0.0:
        return ()
    if abs(profile.frontage_grade_deg) <= 3.0:
        return (
            "frontage_spawn:qualified-hardstanding",
            "frontage_route:continuous-drive-valid",
            "frontage_retreat:continuous-drive-valid",
            "frontage_cleaning_base:qualified-hardstanding",
        )
    if abs(profile.frontage_grade_deg) <= 15.0:
        return (
            "frontage_spawn:qualified-hardstanding",
            "frontage_route:steps-required",
            "frontage_retreat:steps-required",
            "frontage_cleaning_base:landing-qualified",
            "frontage_skip:drive-support-rejected",
        )
    return (
        "frontage_spawn:qualified-lower-apron",
        "frontage_route:no-safe-direct-drive",
        "frontage_retreat:lower-apron-only",
        "frontage_cleaning_base:rejected",
        "frontage_skip:steep-frontage",
        "frontage_manual:required",
    )


def _is_flat_supported_region(
    x_m: float, y_m: float, house_translation: Point2D
) -> bool:
    """Keep building and hardscape footprints at a deterministic zero grade."""
    x_m -= house_translation.x_m
    y_m -= house_translation.y_m
    return (
        y_m <= 0.6
        or (0.8 <= x_m <= 5.2 and 0.4 <= y_m <= 7.1)
        or (4.8 <= x_m <= 6.1 and 6.4 <= y_m <= 8.1)
        or (0.8 <= x_m <= 11.2 and 7.5 <= y_m <= 13.5)
    )


def _object(
    semantic_id: str,
    kind: SceneObjectKind,
    role: InteractionRole,
    x_m: float,
    y_m: float,
    z_m: float,
    sx_m: float,
    sy_m: float,
    sz_m: float,
    material: SurfaceMaterial | None,
    owner: str,
    *,
    parent_id: str | None = None,
    protected: bool = False,
    reachable: bool | None = None,
    roll_deg: float = 0.0,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    return SceneObject(
        semantic_id=semantic_id,
        kind=kind,
        interaction_role=role,
        geometry=BoxGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=sx_m,
            size_y_m=sy_m,
            size_z_m=sz_m,
            roll_deg=roll_deg,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
        ),
        material=material,
        owner=owner,
        parent_id=parent_id,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )


def _shared_extension_boundary_walls(
    objects: list[SceneObject],
    centre_x_m: float,
    centre_y_m: float,
    width_m: float,
    depth_m: float,
    height_m: float,
) -> dict[str, str]:
    """Find garden walls within 0.5 m of an extension side and overlapping it."""
    result: dict[str, str] = {}
    for side, x_m in (
        ("front-left", centre_x_m - width_m / 2.0),
        ("front-right", centre_x_m + width_m / 2.0),
    ):
        for item in objects:
            if item.kind is not SceneObjectKind.WALL or "boundary" not in item.tags:
                continue
            bounds = item.geometry.world_bounds
            overlaps_y = (
                bounds.minimum.y_m < centre_y_m + depth_m / 2.0
                and bounds.maximum.y_m > centre_y_m - depth_m / 2.0
            )
            if (
                overlaps_y
                and bounds.maximum.z_m >= height_m
                and abs(item.geometry.center_x_m - x_m) < 0.5
            ):
                result[side] = item.semantic_id
                break
    return result


def _house_finished_floor_z_m(objects: list[SceneObject]) -> float:
    """Read the house-owned finished-floor datum for attached assemblies."""
    foundation = next(
        (item for item in objects if item.semantic_id == "house.foundation.plinth"),
        None,
    )
    if foundation is None:
        raise ValueError("O2_EXTENSION_MISSING_HOUSE_FOUNDATION")
    return foundation.geometry.world_bounds.maximum.z_m


def extension_wall_window_ids(spec: ExtensionWallSpec) -> tuple[str, ...]:
    """Expose stable window roots for a local extension-wall configuration."""
    return tuple(
        f"rear.extension.wall.{spec.local_wall_id}.window.{index}"
        for index, _ in enumerate(spec.windows, start=1)
    )


def _validate_extension_wall_spec(spec: ExtensionWallSpec, length_m: float) -> None:
    """Reject overlapping or out-of-wall extension apertures before assembly."""
    intervals: list[tuple[float, float]] = []
    for window in spec.windows:
        if window.width_m <= 0.0 or window.height_m <= 0.0:
            raise ValueError("EXTENSION_WINDOW_NON_POSITIVE_SIZE")
        if window.columns < 1 or window.rows < 1:
            raise ValueError("EXTENSION_WINDOW_INVALID_SPLIT")
        start_m = window.centre_m - window.width_m / 2.0
        end_m = window.centre_m + window.width_m / 2.0
        if start_m < 0.0 or end_m > length_m:
            raise ValueError("EXTENSION_WINDOW_OUTSIDE_WALL")
        if window.sill_m < 0.0 or window.sill_m + window.height_m > 3.0:
            raise ValueError("EXTENSION_WINDOW_OUTSIDE_HEIGHT")
        intervals.append((start_m, end_m))
    for (_, end_m), (next_start_m, _) in zip(sorted(intervals), sorted(intervals)[1:]):
        if end_m > next_start_m:
            raise ValueError("EXTENSION_WINDOW_OVERLAPPING_APERTURES")


def _append_extension_wall(
    objects: list[SceneObject],
    spec: ExtensionWallSpec,
    *,
    x_m: float,
    y_m: float,
    length_m: float,
    along_x: bool,
    base_z_m: float,
) -> None:
    """Compile an aperture-aware local extension wall and its split glazing."""
    _validate_extension_wall_spec(spec, length_m)
    thickness_m = 0.24
    origin_m = (x_m if along_x else y_m) - length_m / 2.0

    def add_member(
        identifier: str,
        lateral_m: float,
        z_m: float,
        width_m: float,
        height_m: float,
        material: SurfaceMaterial,
        kind: SceneObjectKind,
        tags: tuple[str, ...],
    ) -> None:
        objects.append(
            _object(
                identifier,
                kind,
                InteractionRole.STATIC_COLLIDABLE,
                lateral_m if along_x else x_m,
                y_m if along_x else lateral_m,
                base_z_m + z_m,
                width_m if along_x else thickness_m,
                thickness_m if along_x else width_m,
                height_m,
                material,
                "customer",
                parent_id="rear.extension",
                tags=tags,
            )
        )

    levels = sorted(
        {
            0.0,
            3.0,
            *(w.sill_m for w in spec.windows),
            *(w.sill_m + w.height_m for w in spec.windows),
        }
    )
    for band, (low_m, high_m) in enumerate(zip(levels, levels[1:])):
        intervals = sorted(
            (w.centre_m - w.width_m / 2.0, w.centre_m + w.width_m / 2.0)
            for w in spec.windows
            if w.sill_m <= low_m and w.sill_m + w.height_m >= high_m
        )
        cursor_m = 0.0
        for index, (start_m, end_m) in enumerate(intervals):
            if start_m > cursor_m:
                add_member(
                    f"rear.extension.wall.{spec.local_wall_id}.band.{band}.pier.{index}",
                    origin_m + (cursor_m + start_m) / 2.0,
                    (low_m + high_m) / 2.0,
                    start_m - cursor_m,
                    high_m - low_m,
                    SurfaceMaterial.BRICK,
                    SceneObjectKind.FACADE,
                    ("rear-extension", "structural-wall", spec.local_wall_id),
                )
            cursor_m = end_m
        if cursor_m < length_m:
            add_member(
                f"rear.extension.wall.{spec.local_wall_id}.band.{band}.pier.final",
                origin_m + (cursor_m + length_m) / 2.0,
                (low_m + high_m) / 2.0,
                length_m - cursor_m,
                high_m - low_m,
                SurfaceMaterial.BRICK,
                SceneObjectKind.FACADE,
                ("rear-extension", "structural-wall", spec.local_wall_id),
            )
    for index, window in enumerate(spec.windows, start=1):
        root = f"rear.extension.wall.{spec.local_wall_id}.window.{index}"
        centre_m = origin_m + window.centre_m
        for column in range(window.columns):
            for row in range(window.rows):
                pane_width_m = (window.width_m - 0.16) / window.columns
                pane_height_m = (window.height_m - 0.16) / window.rows
                add_member(
                    f"{root}.pane.{row}.{column}",
                    centre_m
                    - window.width_m / 2.0
                    + 0.08
                    + pane_width_m * (column + 0.5),
                    window.sill_m + 0.08 + pane_height_m * (row + 0.5),
                    pane_width_m - 0.04,
                    pane_height_m - 0.04,
                    SurfaceMaterial.GLASS,
                    SceneObjectKind.PANE,
                    ("rear-extension", "cleanable", "extension-glazing"),
                )


def _fallback_house_form(profile_id: str) -> str:
    if "bungalow" in profile_id:
        return "glazed-bungalow"
    if "semi" in profile_id:
        return "semi-detached"
    if "terrace" in profile_id or "raised-basement" in profile_id:
        return "terrace"
    return "detached"


def _translate_customer_objects(
    objects: list[SceneObject], translation: Point2D
) -> list[SceneObject]:
    """Apply sampled house placement to customer-owned neutral geometry only."""
    translated: list[SceneObject] = []
    for item in objects:
        if item.owner != "customer" and not item.semantic_id.startswith("house."):
            translated.append(item)
            continue
        geometry = item.geometry.model_copy(
            update={
                "center_x_m": item.geometry.center_x_m + translation.x_m,
                "center_y_m": item.geometry.center_y_m + translation.y_m,
            }
        )
        translated.append(item.model_copy(update={"geometry": geometry}))
    return translated


def select_cleanable_panes(
    objects: tuple[SceneObject, ...],
) -> tuple[SceneObject, ...]:
    """Derive O3 target eligibility from compiled pane geometry, never its flag."""
    return tuple(
        sorted(
            (
                item
                for item in objects
                if item.kind is SceneObjectKind.PANE
                and "cleanable" in item.tags
                and item.geometry.size_x_m >= 0.20
                and item.geometry.size_z_m >= 0.20
                and item.geometry.world_bounds.minimum.z_m >= 0.0
            ),
            key=lambda item: item.semantic_id,
        )
    )


def _opening_overlaps_facade(
    opening: SceneObject, facade: SceneObject, orientation: str
) -> bool:
    """Check aperture occupancy in the two coordinates shared with its wall."""
    opening_bounds = opening.geometry.world_bounds
    facade_bounds = facade.geometry.world_bounds
    horizontal_overlap = (
        opening_bounds.minimum.x_m < facade_bounds.maximum.x_m
        and facade_bounds.minimum.x_m < opening_bounds.maximum.x_m
        if orientation in {"front", "rear"}
        else opening_bounds.minimum.y_m < facade_bounds.maximum.y_m
        and facade_bounds.minimum.y_m < opening_bounds.maximum.y_m
    )
    vertical_overlap = (
        opening_bounds.minimum.z_m < facade_bounds.maximum.z_m
        and facade_bounds.minimum.z_m < opening_bounds.maximum.z_m
    )
    return horizontal_overlap and vertical_overlap


def _threshold_joins_door(door: SceneObject, threshold: SceneObject) -> bool:
    """Require a threshold to touch its door at ground level in plan and height."""
    door_bounds = door.geometry.world_bounds
    threshold_bounds = threshold.geometry.world_bounds
    plan_overlap = (
        door_bounds.minimum.x_m < threshold_bounds.maximum.x_m
        and threshold_bounds.minimum.x_m < door_bounds.maximum.x_m
        and door_bounds.minimum.y_m < threshold_bounds.maximum.y_m
        and threshold_bounds.minimum.y_m < door_bounds.maximum.y_m
    )
    # A threshold is grounded relative to its host door/foundation, not to the
    # global road datum.  A raised but plumb house therefore remains a valid
    # assembly on a graded site.
    vertical_contact = (
        threshold_bounds.minimum.z_m - 0.02
        <= door_bounds.minimum.z_m
        <= threshold_bounds.maximum.z_m + 0.02
    )
    return plan_overlap and vertical_contact


def _garden_composition(
    topology: ResidentialSiteTopology,
    objects: tuple[SceneObject, ...],
    materials: tuple[SurfaceMaterial, ...],
) -> ResidentialGardenComposition:
    """Compile SITE-3 region ownership and support evidence for one site."""
    grass, bed_material, deck_material, rear_material = materials

    def rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
        return Polygon2D(
            vertices=(
                Point2D(x_m=left, y_m=bottom),
                Point2D(x_m=right, y_m=bottom),
                Point2D(x_m=right, y_m=top),
                Point2D(x_m=left, y_m=top),
            )
        )

    by_id = {item.semantic_id: item for item in objects}
    driveway = by_id.get("terrain.driveway")
    drive_material = grass
    if driveway is not None:
        if driveway.material is None:
            raise ValueError("driveway must declare a supporting material")
        drive_material = driveway.material

    def item_rectangle(semantic_id: str, *, margin_m: float = 0.0) -> Polygon2D:
        """Return a region that follows one compiled, topology-shifted item."""
        item = by_id[semantic_id]
        bounds = item.geometry.world_bounds
        minimum_y_m = (
            item.geometry.center_y_m
            - item.geometry.size_y_m * cos(radians(item.geometry.roll_deg)) / 2.0
            if isinstance(item.geometry, BoxGeometry)
            else bounds.minimum.y_m
        )
        maximum_y_m = (
            item.geometry.center_y_m
            + item.geometry.size_y_m * cos(radians(item.geometry.roll_deg)) / 2.0
            if isinstance(item.geometry, BoxGeometry)
            else bounds.maximum.y_m
        )
        return rectangle(
            bounds.minimum.x_m - margin_m,
            minimum_y_m - margin_m,
            bounds.maximum.x_m + margin_m,
            maximum_y_m + margin_m,
        )

    regions = (
        ResidentialRegion(
            region_id="garden.bed",
            parent_region_id="site",
            polygon=rectangle(8.8, 4.4, 10.8, 6.4),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=bed_material,
            use=RegionUse.BED,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.deck",
            parent_region_id="site",
            polygon=rectangle(7.0, 14.0, 10.5, 16.0),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=deck_material,
            use=RegionUse.DECK
            if deck_material is SurfaceMaterial.DECKING
            else RegionUse.PATIO,
            traversable=True,
            anchor_ids=("deck.rear",),
        ),
        ResidentialRegion(
            region_id="garden.drive",
            parent_region_id="site",
            polygon=rectangle(0.8, 0.0, 5.8, 7.2),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=drive_material,
            use=RegionUse.DRIVE,
            traversable=True,
            anchor_ids=("drive.entry",),
        ),
        ResidentialRegion(
            region_id="garden.lawn",
            parent_region_id="site",
            polygon=rectangle(6.5, 1.0, 11.0, 7.0),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.LAWN,
            traversable=True,
        ),
        ResidentialRegion(
            region_id="garden.path",
            parent_region_id="site",
            # The entry path follows the physical house frontage, whose
            # topology placement can move by a terrain-grid adjustment.  Its
            # ownership region must follow the compiled path rather than a
            # nominal world-space rectangle.
            polygon=item_rectangle(
                "terrain.entrance-path", margin_m=0.1 if driveway is not None else 0.0
            ),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=SurfaceMaterial.PAVING,
            use=RegionUse.PATH,
            traversable=True,
            anchor_ids=("path.door",),
        ),
        ResidentialRegion(
            region_id="garden.rear-ground",
            parent_region_id="site",
            polygon=rectangle(0.8, 13.6, 11.2, 18.0),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=rear_material,
            use=RegionUse.GRAVEL,
            traversable=rear_material is not SurfaceMaterial.MUD_RISK,
        ),
        ResidentialRegion(
            region_id="garden.retaining-zone",
            parent_region_id="site",
            polygon=rectangle(0.8, 12.5, 11.2, 14.5),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=SurfaceMaterial.STONE,
            use=RegionUse.RETAINING,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.structure",
            parent_region_id="site",
            polygon=rectangle(0.8, 7.0, 11.2, 13.6),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=SurfaceMaterial.STONE,
            use=RegionUse.STRUCTURE,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.water-exclusion",
            parent_region_id="site",
            polygon=item_rectangle("garden.water-exclusion"),
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.WATER_EXCLUSION,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="site",
            polygon=topology.active_lot,
            elevation_band=ElevationBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.FRONT,
            traversable=False,
        ),
    )
    tree = compile_region_tree(
        ResidentialRegionTree(
            root_region_id="site",
            regions=regions,
            connections=(
                DeliberateRegionConnection(
                    connection_id="garden.drive-path",
                    source_region_id="garden.drive",
                    target_region_id="garden.path",
                    source_anchor_id="drive.entry",
                    target_anchor_id="path.door",
                ),
            )
            if driveway is not None
            else (),
        )
    )

    def placement(
        semantic_id: str,
        region_id: str,
        category: GardenContentCategory,
        connection_type: GardenConnectionType = GardenConnectionType.WALKABLE,
        *,
        deliberately_blocks_access: bool = False,
    ) -> GardenPlacement:
        item = by_id[semantic_id]
        region = next(
            region for region in tree.regions if region.region_id == region_id
        )
        return GardenPlacement(
            semantic_id=semantic_id,
            region_id=region_id,
            category=category,
            kind=item.kind.value,
            support_material=region.material,
            connection_type=connection_type,
            deliberately_blocks_access=deliberately_blocks_access,
        )

    composition = ResidentialGardenComposition(
        regions=tree,
        placements=(
            *(
                (
                    placement(
                        "terrain.driveway",
                        "garden.drive",
                        GardenContentCategory.STRUCTURE,
                    ),
                )
                if driveway is not None
                else ()
            ),
            placement(
                "terrain.entrance-path", "garden.path", GardenContentCategory.STRUCTURE
            ),
            placement("garden.bed", "garden.bed", GardenContentCategory.VEGETATION),
            placement("garden.deck", "garden.deck", GardenContentCategory.STRUCTURE),
            placement(
                "garden.rear-ground",
                "garden.rear-ground",
                GardenContentCategory.EXCLUSION,
            ),
            placement(
                "garden.retaining-edge",
                "garden.retaining-zone",
                GardenContentCategory.STRUCTURE,
            ),
            placement(
                "garden.water-exclusion",
                "garden.water-exclusion",
                GardenContentCategory.EXCLUSION,
            ),
            placement(
                "tree.front.trunk", "garden.lawn", GardenContentCategory.VEGETATION
            ),
            placement(
                "rear.shed", "garden.rear-ground", GardenContentCategory.STRUCTURE
            ),
            placement(
                "rear.greenhouse", "garden.rear-ground", GardenContentCategory.STRUCTURE
            ),
            placement(
                "rear.utility", "garden.rear-ground", GardenContentCategory.UTILITY
            ),
            placement("clutter.1", "garden.rear-ground", GardenContentCategory.CLUTTER),
        ),
    )
    composition.validate_placement_evidence()
    return composition


def _compile_generated_objects(objects: list[SceneObject]) -> tuple[SceneObject, ...]:
    """Compile generated records through restricted house, window, and site aggregates."""
    house_records = [
        item
        for item in objects
        if item.semantic_id.startswith("house.")
        and not item.semantic_id.startswith("house.window.")
    ]
    window_records = [
        item for item in objects if item.semantic_id.startswith("house.window.")
    ]
    site_records = [
        item for item in objects if item not in house_records + window_records
    ]
    if not house_records or not site_records:
        raise ValueError("generated scene must provide house and site aggregate roots")
    house = _house_aggregate(house_records)
    window_groups: dict[str, list[SceneObject]] = {}
    for item in window_records:
        window_groups.setdefault(_window_assembly_id(item.semantic_id), []).append(item)
    windows = tuple(
        WindowAssemblyInput(
            aggregate_id=f"window.{window_id}",
            house_aggregate_id=house.aggregate_id,
            host_member_id=house.root_member_id,
            members=tuple(
                WindowMember(
                    semantic_id=item.semantic_id,
                    geometry=item.geometry.shared_geometry,
                    interaction_role=item.interaction_role,
                )
                for item in sorted(records, key=lambda item: item.semantic_id)
            ),
        )
        for window_id, records in sorted(window_groups.items())
    )
    site_root = next(
        (item for item in site_records if item.semantic_id == "site.road"),
        site_records[0],
    )
    garden = _site_aggregate(site_root, site_records)
    return compile_scene_objects(
        ResidentialAggregateInput(houses=(house,), windows=windows, gardens=(garden,)),
        objects,
    )


def _window_assembly_id(semantic_id: str) -> str:
    """Return the opening-level owner of one bounded window member."""
    member_stems = {"frame", "pane", "sill", "mullion", "transom", "reveal", "lintel"}
    parts = semantic_id.split(".")
    for index, part in enumerate(parts):
        if part in member_stems:
            return ".".join(parts[:index])
    raise ValueError(f"window member lacks an assembly stem: {semantic_id}")


def _house_aggregate(records: list[SceneObject]) -> HouseAggregateInput:
    root_id = "house.main"
    identifiers = {item.semantic_id for item in records}
    children = _children_by_parent(records, root_id, identifiers)
    return HouseAggregateInput(
        aggregate_id="house.main.aggregate",
        root_member_id=root_id,
        members=tuple(
            HouseStructuralMember(
                semantic_id=item.semantic_id,
                geometry=item.geometry.shared_geometry,
                child_ids=children[item.semantic_id],
                interaction_role=item.interaction_role,
            )
            for item in sorted(records, key=lambda item: item.semantic_id)
        ),
    )


def _site_aggregate(
    root: SceneObject, records: list[SceneObject]
) -> GardenAggregateInput:
    identifiers = {item.semantic_id for item in records}
    children = _children_by_parent(records, root.semantic_id, identifiers)
    return GardenAggregateInput(
        aggregate_id="site.garden.aggregate",
        root_region_id=root.semantic_id,
        regions=tuple(
            GardenRegion(
                semantic_id=item.semantic_id,
                geometry=item.geometry.shared_geometry,
                child_ids=children[item.semantic_id],
                interaction_role=item.interaction_role,
            )
            for item in sorted(records, key=lambda item: item.semantic_id)
        ),
    )


def _children_by_parent(
    records: list[SceneObject], root_id: str, identifiers: set[str]
) -> dict[str, tuple[str, ...]]:
    children: dict[str, list[str]] = {identifier: [] for identifier in identifiers}
    for item in records:
        parent = item.parent_id if item.parent_id in identifiers else root_id
        if item.semantic_id != root_id:
            children[parent].append(item.semantic_id)
    return {
        identifier: tuple(sorted(values)) for identifier, values in children.items()
    }


def _composition_evidence(
    objects: tuple[SceneObject, ...], translation: Point2D, gate_position: Point2D
) -> SceneCompositionEvidence:
    """Declare compiled completeness and intentional world-space interface evidence."""

    def point(x_m: float, y_m: float, z_m: float) -> Vec3:
        return Vec3(
            x_m=x_m + translation.x_m,
            y_m=y_m + translation.y_m,
            z_m=z_m,
        )

    def vector(x_m: float, y_m: float, z_m: float) -> Vec3:
        return Vec3(x_m=x_m, y_m=y_m, z_m=z_m)

    up, outward, inward = (
        vector(0.0, 0.0, 1.0),
        vector(0.0, -1.0, 0.0),
        vector(0.0, 1.0, 0.0),
    )
    anchors = (
        FoundationAnchor(
            anchor_id="foundation",
            owner_id="house.main",
            position=point(6.0, 8.0, 0.0),
            outward_normal=up,
            footprint=(
                point(1.0, 7.0, 0.0),
                point(11.0, 7.0, 0.0),
                point(6.0, 13.0, 0.0),
            ),
            datum_z_m=0.0,
        ),
        TerrainSupportAnchor(
            anchor_id="terrain-support",
            owner_id="terrain.site.heightfield",
            position=point(6.0, 8.0, 0.0),
            outward_normal=up,
        ),
        DoorThresholdAnchor(
            anchor_id="door",
            owner_id="house.door.front",
            position=point(5.45, 7.3, 0.0),
            outward_normal=outward,
        ),
        StepAnchor(
            anchor_id="step-door",
            owner_id="entry.steps",
            position=point(5.45, 7.3, 0.0),
            outward_normal=inward,
        ),
        StepAnchor(
            anchor_id="step-path",
            owner_id="entry.steps",
            position=point(5.45, 7.8, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="path-step",
            owner_id="terrain.entrance-path",
            position=point(5.45, 7.8, 0.0),
            outward_normal=inward,
        ),
        GateAnchor(
            anchor_id="gate",
            owner_id="access.side-gate",
            position=point(gate_position.x_m, gate_position.y_m, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="path-gate",
            owner_id="terrain.entrance-path",
            position=point(gate_position.x_m, gate_position.y_m, 0.0),
            outward_normal=inward,
        ),
        ExtensionAttachmentAnchor(
            anchor_id="extension",
            owner_id="rear.extension",
            position=point(6.0, 13.3, 0.0),
            outward_normal=vector(0.0, 1.0, 0.0),
        ),
        ExtensionAttachmentAnchor(
            anchor_id="house-extension",
            owner_id="house.main",
            position=point(6.0, 13.3, 0.0),
            outward_normal=vector(0.0, -1.0, 0.0),
        ),
    )
    connections = (
        AnchorConnection(
            connection_id="foundation-terrain",
            kind=AnchorConnectionKind.FOUNDATION_TERRAIN,
            source_anchor_id="foundation",
            target_anchor_id="terrain-support",
            source_owner_id="house.main",
            target_owner_id="terrain.site.heightfield",
        ),
        AnchorConnection(
            connection_id="door-step",
            kind=AnchorConnectionKind.DOOR_STEP,
            source_anchor_id="door",
            target_anchor_id="step-door",
            source_owner_id="house.door.front",
            target_owner_id="entry.steps",
        ),
        AnchorConnection(
            connection_id="step-path",
            kind=AnchorConnectionKind.STEP_PATH,
            source_anchor_id="step-path",
            target_anchor_id="path-step",
            source_owner_id="entry.steps",
            target_owner_id="terrain.entrance-path",
        ),
        AnchorConnection(
            connection_id="gate-path",
            kind=AnchorConnectionKind.GATE_PATH,
            source_anchor_id="gate",
            target_anchor_id="path-gate",
            source_owner_id="access.side-gate",
            target_owner_id="terrain.entrance-path",
        ),
        AnchorConnection(
            connection_id="extension-house",
            kind=AnchorConnectionKind.EXTENSION_HOUSE,
            source_anchor_id="extension",
            target_anchor_id="house-extension",
            source_owner_id="rear.extension",
            target_owner_id="house.main",
        ),
    )
    has_driveway = any(item.semantic_id == "terrain.driveway" for item in objects)
    support_expectations = (
        *(
            (
                SupportExpectation(
                    object_id="terrain.driveway",
                    support_geometry_id="terrain.site.heightfield",
                    contact_point=point(3.0, 3.75, 0.0),
                ),
            )
            if has_driveway
            else ()
        ),
        SupportExpectation(
            object_id="terrain.entrance-path",
            support_geometry_id="terrain.site.heightfield",
            contact_point=point(5.45, 7.3, 0.0),
        ),
    )
    return SceneCompositionEvidence(
        compiled_object_ids=tuple(item.semantic_id for item in objects),
        anchors=anchors,
        connections=connections,
        support_expectations=support_expectations,
        exclusive_object_ids=("vehicle.customer", "rear.shed"),
        clearance_expectations=(
            ClearanceExpectation(
                first_object_id="vehicle.customer",
                second_object_id="rear.shed",
                minimum_clearance_m=2.0,
            ),
        ),
        context_object_ids=("rear.extension",),
    )


def _intersects_task_envelope(
    geometry: BoxGeometry | GablePrismGeometry | PolygonPaneGeometry,
) -> bool:
    return -0.5 <= geometry.center_x_m <= 12.5 and -0.5 <= geometry.center_y_m <= 12.5


def _polygon_has_area(polygon: Polygon2D) -> bool:
    vertices = polygon.vertices
    return (
        abs(
            sum(
                first.x_m * second.y_m - second.x_m * first.y_m
                for first, second in zip(vertices, (*vertices[1:], vertices[0]))
            )
        )
        > 1.0e-9
    )


def _has_parent_cycle(objects: tuple[SceneObject, ...]) -> bool:
    parents = {item.semantic_id: item.parent_id for item in objects}
    for start in parents:
        seen: set[str] = set()
        current = start
        while (parent := parents.get(current)) is not None:
            if parent in seen:
                return True
            seen.add(current)
            current = parent
    return False


def _bounds_inside_polygon(bounds: Bounds3D, polygon: Polygon2D) -> bool:
    minimum = bounds.minimum
    maximum = bounds.maximum
    return all(
        _point_in_polygon(point, polygon)
        for point in (
            Point2D(x_m=minimum.x_m, y_m=minimum.y_m),
            Point2D(x_m=minimum.x_m, y_m=maximum.y_m),
            Point2D(x_m=maximum.x_m, y_m=minimum.y_m),
            Point2D(x_m=maximum.x_m, y_m=maximum.y_m),
        )
    )


def _point_in_polygon(point: Point2D, polygon: Polygon2D) -> bool:
    crossings = 0
    vertices = polygon.vertices
    for first, second in zip(vertices, (*vertices[1:], vertices[0])):
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            x_at_y = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m <= x_at_y:
                crossings += 1
    return crossings % 2 == 1
