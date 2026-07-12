"""Seeded, compositional residential scene generation and deterministic validation."""

from dataclasses import dataclass
from math import cos, sin
from random import Random

from robot_cleaner.domain.navigation import Point2D, Polygon2D, WindowApproachPose
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    EnvironmentDifficulty,
    HeightFieldTerrain,
    GablePrismGeometry,
    InteractionRole,
    ResidentialGenerationProfile,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
    SiteRegion,
    SiteRegionKind,
    SceneValidationReason,
    SceneValidationReport,
    SurfaceMaterial,
)
from robot_cleaner.policy.residential_architecture import (
    build_house_shell,
    build_neighbour_shell,
)
from robot_cleaner.policy.residential_frontages import (
    build_frontage_context,
    reference_grammar_profiles,
    sample_frontage,
)


GENERATOR_REVISION = "p0-residential-grammar-v1"
ASSET_CATALOG_REVISION = "p0-primitive-residential-v1"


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
        self, seed: int, profile_id: str | ResidentialGenerationProfile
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
        objects: list[SceneObject] = []
        add = objects.append
        lot = _rectangle(0.0, 0.0, 12.0, 18.0)
        regions = _initial_site_regions(lot)
        stay = _rectangle(0.8, 0.8, 11.2, 11.5)
        no_go = (_rectangle(-8.0, -5.0, 20.0, 0.0), _rectangle(12.2, 0.0, 20.0, 18.0))
        add(
            _object(
                "site.road",
                SceneObjectKind.ROAD,
                InteractionRole.KINEMATIC_VISUAL,
                -3.0,
                -2.5,
                0.05,
                30.0,
                5.0,
                0.1,
                SurfaceMaterial.TARMAC,
                "public",
                tags=("public", "street"),
            )
        )
        add(
            _object(
                "site.footpath",
                SceneObjectKind.FOOTPATH,
                InteractionRole.STATIC_COLLIDABLE,
                6.0,
                0.1,
                0.1,
                14.0,
                1.0,
                0.1,
                SurfaceMaterial.PAVING,
                "public",
                tags=("public", "boundary"),
            )
        )
        objects.extend(
            build_house_shell(
                profile.profile_id,
                seed,
                house_form=recipe.house_form if recipe is not None else None,
            )
        )
        if recipe is not None:
            objects.extend(build_frontage_context(recipe, seed))
        add(
            _object(
                "terrain.driveway",
                SceneObjectKind.DRIVEWAY,
                InteractionRole.STATIC_COLLIDABLE,
                3.0,
                3.75,
                0.05,
                4.2,
                6.5,
                0.1,
                SurfaceMaterial.CONCRETE
                if random.random() < 0.5
                else SurfaceMaterial.PAVING,
                "customer",
                tags=("traversable",),
            )
        )
        add(
            _object(
                "terrain.entrance-path",
                SceneObjectKind.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                5.45,
                7.3,
                0.05,
                1.1,
                1.5,
                0.1,
                SurfaceMaterial.PAVING,
                "customer",
                tags=("traversable", "door-connection"),
            )
        )
        add(
            _object(
                "boundary.front-wall",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                9.6,
                0.9,
                0.55,
                4.0,
                0.25,
                1.1,
                None,
                "customer",
                tags=("boundary",),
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
        add(
            _object(
                "access.side-gate",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                0.45,
                9.2,
                1.0,
                0.25,
                1.1,
                2.0,
                None,
                "customer",
                tags=("side-access",),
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
        add(
            _object(
                "rear.extension",
                SceneObjectKind.EXTENSION,
                InteractionRole.STATIC_COLLIDABLE,
                6.0,
                14.3,
                1.5,
                5.0,
                2.0,
                3.0,
                None,
                "customer",
                parent_id="house.main",
                tags=("rear-extension",),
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
        objects.extend(build_neighbour_shell("neighbour.house.west", -5.0, 12.0))
        objects.extend(build_neighbour_shell("neighbour.house.east", 18.0, 12.0))
        add(
            _object(
                "street.utility-pole",
                SceneObjectKind.UTILITY,
                InteractionRole.KINEMATIC_VISUAL,
                -2.0,
                1.0,
                3.0,
                0.3,
                0.3,
                6.0,
                None,
                "public",
                tags=("street", "overhead"),
            )
        )
        decisions = (
            (
                f"profile:{profile.profile_id}",
                f"seed:{seed}",
                f"clutter_count:{1 + profile.difficulty.clutter}",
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
        spec = ResidentialSceneSpec(
            seed=seed,
            generator_revision=GENERATOR_REVISION,
            asset_catalog_revision=ASSET_CATALOG_REVISION,
            profile_id=profile.profile_id,
            difficulty=profile.difficulty,
            terrain=_generate_terrain(seed, profile.difficulty),
            regions=regions,
            active_lot=lot,
            stay_region=stay,
            no_go_regions=no_go,
            safe_completion_pose=Point2D(x_m=2.0, y_m=2.0),
            approach_poses=(
                WindowApproachPose(
                    window_id="house.window.front.left.pane",
                    position=Point2D(x_m=3.0, y_m=6.3),
                ),
            ),
            objects=tuple(objects),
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
            raise ValueError(f"generated scene invalid: {report.reasons}")
        return spec


class SceneValidator:
    """Reject invalid scene semantics before materialization or policy evaluation."""

    def validate(self, scene: ResidentialSceneSpec) -> SceneValidationReport:
        """Return stable failures for references, pane ownership, task, and visual roles."""
        identifiers = {item.semantic_id for item in scene.objects}
        reasons: list[SceneValidationReason] = []
        if len(identifiers) != len(scene.objects):
            reasons.append(SceneValidationReason.DUPLICATE_IDENTIFIER)
        for item in scene.objects:
            if item.parent_id is not None and item.parent_id not in identifiers:
                reasons.append(SceneValidationReason.MISSING_PARENT)
            if item.kind is SceneObjectKind.PANE and item.parent_id != "house.main":
                reasons.append(SceneValidationReason.PANE_OUTSIDE_FACADE)
            if (
                item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                and _intersects_task_envelope(item.geometry)
            ):
                reasons.append(SceneValidationReason.VISUAL_ROLE_INTERSECTION)
        if not scene.approach_poses:
            reasons.append(SceneValidationReason.INVALID_APPROACH_POSE)
        if not any(
            item.kind is SceneObjectKind.PANE and item.reachable
            for item in scene.objects
        ):
            reasons.append(SceneValidationReason.MISSING_REACHABLE_PANE)
        if not any(
            item.kind is SceneObjectKind.PANE and item.reachable is False
            for item in scene.objects
        ):
            reasons.append(SceneValidationReason.MISSING_UNREACHABLE_PANE)
        return SceneValidationReport(
            valid=not reasons, reasons=tuple(sorted(set(reasons), key=str))
        )


def _generate_terrain(
    seed: int, difficulty: EnvironmentDifficulty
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
            if _is_flat_supported_region(x_m, y_m):
                height_m = 0.0
            else:
                undulation = (
                    0.5
                    + 0.3 * sin(x_m * 0.7 + phase_x)
                    + 0.2 * cos(y_m * 0.55 + phase_y)
                )
                height_m = max(0.0, amplitude_m * undulation)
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


def _is_flat_supported_region(x_m: float, y_m: float) -> bool:
    """Keep building and hardscape footprints at a deterministic zero grade."""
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


def _rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=left, y_m=bottom),
            Point2D(x_m=right, y_m=bottom),
            Point2D(x_m=right, y_m=top),
            Point2D(x_m=left, y_m=top),
        )
    )


def _initial_site_regions(customer_lot: Polygon2D) -> tuple[SiteRegion, ...]:
    """Declare the current site as parented regions before geometry compilation.

    This temporary baseline mirrors the existing layout while subsequent M8
    work moves the sampled placement grammar into this authoritative tree.
    """
    return (
        SiteRegion(
            semantic_id="region.customer-lot",
            kind=SiteRegionKind.CUSTOMER_LOT,
            polygon=customer_lot,
            material=SurfaceMaterial.GRASS,
        ),
        SiteRegion(
            semantic_id="region.building",
            kind=SiteRegionKind.BUILDING_FOOTPRINT,
            polygon=_rectangle(0.8, 7.5, 11.2, 13.5),
            material=SurfaceMaterial.CONCRETE,
            parent_id="region.customer-lot",
        ),
        SiteRegion(
            semantic_id="region.front-garden",
            kind=SiteRegionKind.FRONT_GARDEN,
            polygon=_rectangle(0.8, 0.8, 11.2, 7.5),
            material=SurfaceMaterial.GRASS,
            parent_id="region.customer-lot",
            protected=True,
        ),
        SiteRegion(
            semantic_id="region.driveway",
            kind=SiteRegionKind.DRIVEWAY,
            polygon=_rectangle(0.8, 0.4, 5.2, 7.1),
            material=SurfaceMaterial.PAVING,
            parent_id="region.front-garden",
            traversable=True,
        ),
        SiteRegion(
            semantic_id="region.entrance-path",
            kind=SiteRegionKind.ENTRANCE_PATH,
            polygon=_rectangle(4.8, 6.4, 6.1, 8.1),
            material=SurfaceMaterial.PAVING,
            parent_id="region.front-garden",
            traversable=True,
        ),
        SiteRegion(
            semantic_id="region.side-access",
            kind=SiteRegionKind.SIDE_ACCESS,
            polygon=_rectangle(0.8, 7.5, 1.9, 17.2),
            material=SurfaceMaterial.PAVING,
            parent_id="region.customer-lot",
            traversable=True,
        ),
        SiteRegion(
            semantic_id="region.rear-garden",
            kind=SiteRegionKind.REAR_GARDEN,
            polygon=_rectangle(0.8, 13.5, 11.2, 17.2),
            material=SurfaceMaterial.GRASS,
            parent_id="region.customer-lot",
            protected=True,
        ),
    )


def _intersects_task_envelope(geometry: BoxGeometry | GablePrismGeometry) -> bool:
    return -0.5 <= geometry.center_x_m <= 12.5 and -0.5 <= geometry.center_y_m <= 12.5
