"""Seeded, compositional residential scene generation and deterministic validation."""

from dataclasses import dataclass
from random import Random

from robot_cleaner.domain.navigation import Point2D, Polygon2D, WindowApproachPose
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    EnvironmentDifficulty,
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
    SceneValidationReason,
    SceneValidationReport,
    SurfaceMaterial,
)
from robot_cleaner.policy.residential_architecture import (
    build_house_shell,
    build_neighbour_shell,
)


GENERATOR_REVISION = "p0-residential-grammar-v1"
ASSET_CATALOG_REVISION = "p0-primitive-residential-v1"


@dataclass(frozen=True)
class ResidentialProfile:
    """Named fixed profile that selects grammar dimensions, not a full scene template."""

    profile_id: str
    coverage_tags: tuple[str, ...]
    difficulty: EnvironmentDifficulty


FIXED_PROFILES: tuple[ResidentialProfile, ...] = (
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


class ResidentialSceneGenerator:
    """Build deterministic semantic scenes with independently varied grammar elements."""

    def generate(self, seed: int, profile_id: str) -> ResidentialSceneSpec:
        """Generate and validate one fixed-profile residential site from an explicit seed."""
        profile = next(item for item in FIXED_PROFILES if item.profile_id == profile_id)
        random = Random(seed)
        objects: list[SceneObject] = []
        add = objects.append
        lot = _rectangle(0.0, 0.0, 12.0, 18.0)
        stay = _rectangle(0.8, 0.8, 11.2, 11.5)
        no_go = (_rectangle(-8.0, -5.0, 20.0, 0.0), _rectangle(12.2, 0.0, 20.0, 18.0))
        add(
            _object(
                "terrain.context.substrate",
                SceneObjectKind.TERRAIN,
                InteractionRole.STATIC_COLLIDABLE,
                0.0,
                0.0,
                -0.05,
                200.0,
                200.0,
                0.1,
                SurfaceMaterial.SOIL,
                "site",
                tags=("continuous-ground", "support-surface"),
            )
        )
        add(
            _object(
                "terrain.customer-lot",
                SceneObjectKind.TERRAIN,
                InteractionRole.STATIC_COLLIDABLE,
                6.0,
                9.0,
                0.01,
                12.0,
                18.0,
                0.02,
                SurfaceMaterial.GRASS,
                "customer",
                tags=("continuous-property-ground", "support-surface"),
            )
        )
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
        objects.extend(build_house_shell(profile.profile_id, seed))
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
                "terrain.lawn",
                SceneObjectKind.LAWN,
                InteractionRole.STATIC_COLLIDABLE,
                8.7,
                3.9,
                0.02,
                5.0,
                5.8,
                0.04,
                SurfaceMaterial.GRASS,
                "customer",
                tags=("soft-ground",),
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
            f"profile:{profile.profile_id}",
            f"seed:{seed}",
            f"clutter_count:{1 + profile.difficulty.clutter}",
            "visual_context:outside_task_envelope",
        )
        spec = ResidentialSceneSpec(
            seed=seed,
            generator_revision=GENERATOR_REVISION,
            asset_catalog_revision=ASSET_CATALOG_REVISION,
            profile_id=profile.profile_id,
            difficulty=profile.difficulty,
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


def _intersects_task_envelope(geometry: BoxGeometry) -> bool:
    return -0.5 <= geometry.center_x_m <= 12.5 and -0.5 <= geometry.center_y_m <= 12.5
