"""Reference-derived frontage families for repeatable residential generation.

The supplied Dublin and Tralee images are qualitative configuration references,
not survey measurements.  This module notes their decomposed morphology as
seeded, metric, simulator-neutral components.  It intentionally models only
observable relationships and labels constrained/occluded context explicitly.
"""

from dataclasses import dataclass
from random import Random

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    ResidentialGenerationProfile,
    SceneDifficulty,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

# Reference proxies that stand on the ground and belong to the property owner;
# a public lamp, kerb, or overhead wire may legitimately leave the lot.
_NEIGHBOUR_SIDE_PROXY_PREFIXES = (
    "reference.job_site_edge.",
    "reference.access.",
    "reference.garden.",
    "reference.terrain.",
    "reference.clutter.",
    "reference.transient.",
)


@dataclass(frozen=True)
class ReferenceFrontage:
    """One supplied frontage decomposed into a reusable morphology family."""

    profile_id: str
    source_reference: str
    house_form: str
    features: tuple[str, ...]
    difficulty: SceneDifficulty

    @property
    def feature_tags(self) -> tuple[str, ...]:
        return (
            self.source_reference.split("-")[0],
            self.source_reference,
            self.house_form,
            *self.features,
        )

    def grammar_profile(self) -> ResidentialGenerationProfile:
        """Expose this source anchor as constraints for the general grammar."""
        return ResidentialGenerationProfile(
            profile_id=self.profile_id,
            building_forms=(self.house_form,),
            required_features=self.features,
            difficulty=self.difficulty,
            source_reference=self.source_reference,
        )


@dataclass(frozen=True)
class FrontageRecipe:
    """One seeded sample from a supplied morphology profile."""

    profile_id: str
    house_form: str
    features: tuple[str, ...]
    source_reference: str | None = None


REFERENCE_FRONTAGES: tuple[ReferenceFrontage, ...] = (
    ReferenceFrontage(
        "dublin-reference-01",
        "dublin-01",
        "terrace",
        (
            "shallow-setback",
            "mixed-drive-lawn",
            "low-wall",
            "brick-pier",
            "narrow-gate",
            "hedge",
            "unknown-region",
        ),
        SceneDifficulty(access=2, occlusion=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-02",
        "dublin-02",
        "linked-porch",
        (
            "occupied-drive",
            "projecting-porch",
            "street-tree",
            "masonry-job_site_edge",
            "verge",
        ),
        SceneDifficulty(access=2, occlusion=3, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "dublin-reference-03",
        "dublin-03",
        "terrace",
        (
            "hardscape-forecourt",
            "divider-wall",
            "bin",
            "street-vehicle",
            "shared-frontage",
        ),
        SceneDifficulty(access=2, clutter=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-04",
        "dublin-04",
        "semi-detached",
        ("side-passage", "small-lawn", "low-wall", "metal-gate", "porch"),
        SceneDifficulty(access=3, occlusion=1),
    ),
    ReferenceFrontage(
        "dublin-reference-05",
        "dublin-05",
        "linked-porch",
        ("occupied-drive", "dense-shrub", "occluded-lower-front-elevation", "low-wall"),
        SceneDifficulty(occlusion=3, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "dublin-reference-06",
        "dublin-06",
        "raised-basement-terrace",
        (
            "raised-ground-floor",
            "long-stair",
            "stair-sidewall",
            "railing",
            "street-parking",
        ),
        SceneDifficulty(terrain=2, access=3, occlusion=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-07",
        "dublin-07",
        "raised-basement-terrace",
        (
            "asymmetric-access",
            "arched-entry",
            "dense-hedge",
            "railing",
            "bin",
        ),
        SceneDifficulty(access=3, occlusion=3, clutter=2),
    ),
    ReferenceFrontage(
        "dublin-reference-08",
        "dublin-08",
        "paired-terrace",
        (
            "small-lawn",
            "iron-railing",
            "narrow-path",
            "bicycle",
            "street-lamp-post",
            "hedge",
        ),
        SceneDifficulty(access=3, occlusion=2, clutter=2),
    ),
    ReferenceFrontage(
        "dublin-reference-09",
        "dublin-09",
        "end-terrace",
        (
            "high-wall",
            "narrow-gate",
            "tiny-forecourt",
            "bicycle",
            "vegetation-occlusion",
        ),
        SceneDifficulty(access=3, occlusion=3, clutter=2),
    ),
    ReferenceFrontage(
        "dublin-reference-10",
        "dublin-10",
        "raised-basement-terrace",
        (
            "split-level",
            "central-stair",
            "retaining-wall",
            "dense-planting",
        ),
        SceneDifficulty(terrain=3, access=3, occlusion=3),
    ),
    ReferenceFrontage(
        "dublin-reference-11",
        "dublin-11",
        "paired-terrace",
        (
            "driveway-conversion",
            "retained-lawn",
            "central-path",
            "divider-wall",
            "occupied-drive",
        ),
        SceneDifficulty(access=2, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "dublin-reference-12",
        "dublin-12",
        "villa",
        (
            "projecting-bays",
            "wraparound-hedge",
            "corner-lot",
            "narrow-gate",
            "side-street",
        ),
        SceneDifficulty(occlusion=3, access=2),
    ),
    ReferenceFrontage(
        "dublin-reference-13",
        "dublin-13",
        "urban-bay-terrace",
        (
            "minimal-setback",
            "paired-bays",
            "arched-entry",
            "iron-railing",
            "tiny-gravel-strip",
            "immediate-footpath",
        ),
        SceneDifficulty(access=3, occlusion=2),
    ),
    ReferenceFrontage(
        "tralee-reference-01",
        "tralee-01",
        "detached-extension",
        ("deep-setback", "full-width-extension", "curved-wall", "hedge", "mature-tree"),
        SceneDifficulty(occlusion=3, access=1),
    ),
    ReferenceFrontage(
        "tralee-reference-02",
        "tralee-02",
        "detached-pair",
        (
            "dual-drive",
            "split-garden",
            "decorative-piers",
            "overhead-wire",
            "occupied-drive",
        ),
        SceneDifficulty(access=2, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "tralee-reference-03",
        "tralee-03",
        "detached",
        ("gravel-forecourt", "mature-tree", "deep-setback", "vehicle"),
        SceneDifficulty(terrain=2, occlusion=3, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "tralee-reference-04",
        "tralee-04",
        "compact-semi",
        (
            "road-edge",
            "hardscape-forecourt",
            "near-front-elevation-vehicle",
            "paired-entry",
        ),
        SceneDifficulty(access=2, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "tralee-reference-05",
        "tralee-05",
        "linked-projection",
        (
            "brick-paved-forecourt",
            "projecting-porch",
            "raised-planter",
            "hedge",
            "overhanging-canopy",
        ),
        SceneDifficulty(occlusion=2, access=1),
    ),
    ReferenceFrontage(
        "tralee-reference-06",
        "tralee-06",
        "linked-projection",
        (
            "shallow-hardscape",
            "near-front-elevation-vehicle",
            "projecting-porch",
            "front-elevation-base-clutter",
        ),
        SceneDifficulty(occlusion=3, vehicle_proximity=3, clutter=2),
    ),
    ReferenceFrontage(
        "tralee-reference-07",
        "tralee-07",
        "large-semi",
        (
            "dual-drive",
            "wide-gate",
            "raised-bed",
            "curved-wall",
            "drive-slope",
            "mature-tree",
        ),
        SceneDifficulty(terrain=2, access=1, occlusion=2),
    ),
    ReferenceFrontage(
        "tralee-reference-08",
        "tralee-08",
        "gabled-detached",
        (
            "side-drive",
            "subdivided-lawn",
            "overhead-wire",
            "street-lamp-post",
            "person-exclusion",
        ),
        SceneDifficulty(access=2, occlusion=2),
    ),
    ReferenceFrontage(
        "tralee-reference-09",
        "tralee-09",
        "glazed-bay-detached",
        (
            "paired-glazed-bays",
            "glazed-porch",
            "picket-fence",
            "side-drive",
            "overhead-wire",
            "climbing-vegetation",
        ),
        SceneDifficulty(occlusion=2, access=2),
    ),
    ReferenceFrontage(
        "tralee-reference-10",
        "tralee-10",
        "glazed-bungalow",
        (
            "multiple-glazed-extensions",
            "low-wall",
            "timber-gate",
            "narrow-hedge-strip",
            "utility-clutter",
            "corner-lot",
        ),
        SceneDifficulty(occlusion=2, clutter=2),
    ),
    ReferenceFrontage(
        "tralee-reference-11",
        "tralee-11",
        "partitioned-bungalow",
        (
            "partitioned-hedge-garden",
            "internal-fence",
            "narrow-gate",
            "garden-objects",
            "street-lamp-post",
        ),
        SceneDifficulty(access=3, occlusion=3, clutter=2),
    ),
    ReferenceFrontage(
        "tralee-reference-12",
        "tralee-12",
        "topiary-bungalow",
        (
            "dense-topiary",
            "soft-ground-gaps",
            "low-wall",
            "narrow-gate",
            "internal-hedge",
            "street-lamp-post",
        ),
        SceneDifficulty(access=3, occlusion=3, terrain=2),
    ),
)


def reference_grammar_profiles() -> tuple[ResidentialGenerationProfile, ...]:
    """Return source anchors as ordinary inputs to the general grammar."""
    return tuple(reference.grammar_profile() for reference in REFERENCE_FRONTAGES)


def sample_frontage(profile: ResidentialGenerationProfile, seed: int) -> FrontageRecipe:
    """Select one repeatable house form and optional feature subset."""
    random = Random(f"frontage-sample:{profile.profile_id}:{seed}")
    optional_count = random.randint(
        profile.min_optional_features, profile.max_optional_features
    )
    optional = random.sample(profile.optional_features, optional_count)
    return FrontageRecipe(
        profile_id=profile.profile_id,
        house_form=random.choice(profile.building_forms),
        features=tuple(sorted((*profile.required_features, *optional))),
        source_reference=profile.source_reference,
    )


def build_frontage_context(
    recipe: FrontageRecipe, seed: int, topology: ResidentialJobSiteTopology
) -> tuple[SceneObject, ...]:
    """Compose observable constraints from any sampled morphology recipe."""
    random = Random(f"frontage:{recipe.profile_id}:{seed}")
    objects: list[SceneObject] = []
    features = set(recipe.features)
    tag_prefix = ("generated-morphology", recipe.profile_id) + (
        ("reference-anchor", recipe.source_reference)
        if recipe.source_reference is not None
        else ()
    )

    if features & {
        "small-lawn",
        "retained-lawn",
        "split-garden",
        "subdivided-lawn",
        "narrow-planted-garden",
    }:
        objects.append(
            _scene_object(
                "reference.garden.lawn",
                SceneObjectType.LAWN,
                8.6,
                4.5,
                0.04,
                4.2,
                3.1,
                0.08,
                MountingSurfaceMaterial.GRASS,
                protected=True,
                tags=tag_prefix
                + ("soft-ground", "lawn", "terrain-bound-material-region"),
            )
        )
    if features & {"gravel-forecourt", "tiny-gravel-strip"}:
        objects.append(
            _scene_object(
                "reference.terrain.gravel",
                SceneObjectType.GRAVEL,
                8.7,
                2.6,
                0.05,
                4.8,
                1.6,
                0.1,
                MountingSurfaceMaterial.GRAVEL_COMPACT,
                tags=tag_prefix
                + ("hardstanding", "gravel", "terrain-bound-material-region"),
            )
        )
    if "arched-entry" in features:
        objects.append(
            _scene_object(
                "reference.entry.arched-transom",
                SceneObjectType.CANOPY,
                5.75,
                7.36,
                2.3,
                1.35,
                0.18,
                0.54,
                MountingSurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("arched-opening-approximation",),
            )
        )
    if "full-width-extension" in features:
        objects.append(
            _scene_object(
                "reference.extension.full-width",
                SceneObjectType.EXTENSION,
                6.0,
                7.1,
                1.45,
                8.4,
                1.15,
                2.9,
                MountingSurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=tag_prefix + ("front-extension",),
            )
        )
    if "drive-slope" in features:
        objects.append(
            _scene_object(
                "reference.terrain.sloped-drive",
                SceneObjectType.DRIVEWAY,
                3.25,
                4.1,
                0.16,
                4.4,
                6.2,
                0.14,
                MountingSurfaceMaterial.PAVING,
                pitch_deg=-2.2,
                tags=tag_prefix + ("longitudinal-slope", "traversable"),
            )
        )
    if "person-exclusion" in features:
        objects.append(
            _scene_object(
                "reference.transient.person-exclusion",
                SceneObjectType.WATER_EXCLUSION,
                8.6,
                6.3,
                0.9,
                1.3,
                1.3,
                1.8,
                MountingSurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("transient-person-exclusion", "requires-stop"),
            )
        )
    if features & {"utility-clutter", "front-elevation-base-clutter", "garden-objects"}:
        objects.append(
            _scene_object(
                "reference.clutter.utility",
                SceneObjectType.CLUTTER,
                10.0,
                6.8,
                0.38,
                1.0,
                0.7,
                0.76,
                MountingSurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("front-elevation-base-clutter",),
            )
        )

    if features & {
        "low-wall",
        "masonry-job_site_edge",
        "divider-wall",
        "raised-planter",
    }:
        objects.append(
            _scene_object(
                "reference.job_site_edge.low-wall",
                SceneObjectType.WALL,
                8.9,
                1.35,
                0.48,
                5.2,
                0.24,
                0.96,
                MountingSurfaceMaterial.RENDER,
                tags=tag_prefix + ("low-job_site_edge",),
            )
        )
    if "high-wall" in features:
        objects.append(
            _scene_object(
                "reference.job_site_edge.high-wall",
                SceneObjectType.WALL,
                6.0,
                1.45,
                1.25,
                10.6,
                0.3,
                2.5,
                MountingSurfaceMaterial.STONE,
                tags=tag_prefix + ("opaque-job_site_edge", "visibility-occlusion"),
            )
        )
    if features & {"iron-railing", "railing"}:
        objects.extend(_railings("reference.job_site_edge.railing", tag_prefix))
    if "picket-fence" in features:
        objects.append(
            _scene_object(
                "reference.job_site_edge.picket",
                SceneObjectType.FENCE,
                6.0,
                1.15,
                0.5,
                10.2,
                0.12,
                1.0,
                MountingSurfaceMaterial.TIMBER,
                tags=tag_prefix + ("picket-job_site_edge",),
            )
        )
    if features & {"narrow-gate", "metal-gate", "timber-gate"}:
        material = (
            MountingSurfaceMaterial.TIMBER
            if "timber-gate" in features
            else MountingSurfaceMaterial.METAL
        )
        objects.append(
            _scene_object(
                "reference.access.narrow-gate",
                SceneObjectType.GATE,
                6.0,
                1.18,
                0.9,
                0.62,
                0.12,
                1.8,
                material,
                tags=tag_prefix + ("human-scale-gate",),
            )
        )
    if "wide-gate" in features:
        objects.append(
            _scene_object(
                "reference.access.wide-gate",
                SceneObjectType.GATE,
                4.2,
                1.18,
                0.9,
                3.4,
                0.12,
                1.8,
                MountingSurfaceMaterial.METAL,
                tags=tag_prefix + ("vehicle-gate",),
            )
        )
    if features & {
        "hedge",
        "wraparound-hedge",
        "narrow-hedge-strip",
        "partitioned-hedge-garden",
        "internal-hedge",
    }:
        objects.extend(_hedges(recipe, tag_prefix))
    if features & {
        "dense-shrub",
        "dense-planting",
        "dense-topiary",
        "vegetation-occlusion",
    }:
        objects.extend(_shrubs(recipe, random, tag_prefix))
    if features & {"mature-tree", "street-tree", "overhanging-canopy"}:
        objects.extend(_tree(recipe, tag_prefix))
    if features & {
        "occupied-drive",
        "vehicle",
        "street-vehicle",
        "street-parking",
        "near-front-elevation-vehicle",
    }:
        objects.extend(_vehicles(recipe, tag_prefix))
    if "bicycle" in features:
        objects.append(
            _scene_object(
                "reference.clutter.bicycle",
                SceneObjectType.BICYCLE,
                7.1,
                2.3,
                0.45,
                1.45,
                0.42,
                0.9,
                MountingSurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("bicycle-clutter",),
            )
        )
    if "bin" in features:
        objects.append(
            _scene_object(
                "reference.clutter.bin",
                SceneObjectType.BIN,
                4.7,
                2.25,
                0.58,
                0.62,
                0.62,
                1.16,
                MountingSurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("bin",),
            )
        )
    if features & {"street-lamp-post", "person-exclusion"}:
        objects.append(
            _scene_object(
                "reference.street.lamp-post",
                SceneObjectType.UTILITY,
                11.1,
                3.4,
                3.4,
                0.3,
                0.3,
                6.8,
                MountingSurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("street-lamp-post", "mast-obstacle"),
            )
        )
    if "overhead-wire" in features:
        objects.append(
            _scene_object(
                "reference.utility.overhead-wire",
                SceneObjectType.OVERHEAD_WIRE,
                6.0,
                4.2,
                6.7,
                13.0,
                0.09,
                0.09,
                MountingSurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("overhead-utility", "mast-exclusion"),
            )
        )
    if features & {"side-passage", "side-drive", "dual-drive"}:
        objects.append(
            _scene_object(
                "reference.access.side-drive",
                SceneObjectType.DRIVEWAY,
                1.55,
                5.0,
                0.06,
                1.65,
                7.4,
                0.12,
                MountingSurfaceMaterial.PAVING,
                tags=tag_prefix
                + ("side-access", "traversable", "terrain-bound-material-region"),
            )
        )
    # Long stairs and their sidewalls are part of the raised-basement house,
    # not loose frontage furniture.  The architectural shell builds that
    # enclosed entrance extension; only genuine garden level changes use the
    # generic job site stair here.
    if features & {"split-level", "central-stair"}:
        objects.extend(_stairs_and_retaining(recipe, tag_prefix))
    if features & {
        "glazed-porch",
        "multiple-glazed-extensions",
        "full-width-extension",
    }:
        objects.extend(_glazing(recipe, tag_prefix))
    if features & {"curved-wall", "corner-lot", "side-street"}:
        objects.extend(_corner_context(recipe, tag_prefix, topology))
    if features & {"internal-fence", "partitioned-hedge-garden", "subdivided-lawn"}:
        objects.append(
            _scene_object(
                "reference.garden.internal-fence",
                SceneObjectType.FENCE,
                8.25,
                4.1,
                0.65,
                0.12,
                3.5,
                1.3,
                MountingSurfaceMaterial.TIMBER,
                tags=tag_prefix + ("garden-connectivity-edge",),
            )
        )
    if features & {
        "raised-bed",
        "raised-planter",
        "tiny-gravel-strip",
        "soft-ground-gaps",
    }:
        objects.append(
            _scene_object(
                "reference.garden.raised-bed",
                SceneObjectType.PLANTER,
                9.3,
                4.0,
                0.34,
                2.0,
                1.25,
                0.68,
                MountingSurfaceMaterial.BRICK,
                protected=True,
                tags=tag_prefix + ("planted-exclusion",),
            )
        )
    if "unknown-region" in features:
        objects.append(
            _scene_object(
                "reference.unknown.occluded",
                SceneObjectType.CLUTTER,
                9.4,
                5.6,
                0.4,
                2.4,
                1.6,
                0.8,
                MountingSurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("unknown-or-occluded-region",),
            )
        )
    # The frontage assembly builds the real job site edge and gate from the
    # same features.  Keeping the reference proxies as well put a second
    # parallel wall (and a second gate) in front of the house.  A ground proxy
    # west of the lot edge stands on the neighbouring property once a
    # party-wall house gives up its west verge.
    lot_left_local_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    return tuple(
        item
        for item in objects
        if item.semantic_id
        not in {"reference.job_site_edge.high-wall", "reference.access.narrow-gate"}
        and not (
            item.semantic_id.startswith(_NEIGHBOUR_SIDE_PROXY_PREFIXES)
            and item.geometry.world_frame_bounds.minimum.x_m < lot_left_local_x_m
        )
    )


def _railings(prefix: str, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    return tuple(
        _scene_object(
            f"{prefix}.{index + 1}",
            SceneObjectType.RAILING,
            1.2 + index * 1.35,
            1.1,
            0.78,
            0.08,
            0.08,
            1.56,
            MountingSurfaceMaterial.METAL,
            protected=True,
            tags=tags + ("railing",),
        )
        for index in range(8)
    )


def _hedges(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    height = 1.85 if "wraparound-hedge" in recipe.features else 1.25
    return (
        _scene_object(
            "reference.vegetation.hedge.front",
            SceneObjectType.HEDGE,
            8.6,
            2.25,
            height / 2.0,
            5.4,
            0.9,
            height,
            MountingSurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("hedge", "visibility-occlusion"),
        ),
        _scene_object(
            "reference.vegetation.hedge.side",
            SceneObjectType.HEDGE,
            10.8,
            5.2,
            height / 2.0,
            0.9,
            5.0,
            height,
            MountingSurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("hedge", "job_site_edge"),
        ),
    )


def _shrubs(
    recipe: FrontageRecipe, random: Random, tags: tuple[str, ...]
) -> tuple[SceneObject, ...]:
    count = 9 if "dense-topiary" in recipe.features else 4
    columns = 3 if count == 9 else 2
    return tuple(
        _scene_object(
            f"reference.vegetation.shrub.{index + 1}",
            SceneObjectType.SHRUB,
            7.1 + (index % columns) * 1.05,
            3.3 + (index // columns) * 0.9,
            0.42 + random.random() * 0.26,
            0.65 + random.random() * 0.32,
            0.65 + random.random() * 0.32,
            0.84 + random.random() * 0.52,
            MountingSurfaceMaterial.GRASS,
            protected=True,
            tags=tags
            + (("topiary",) if "dense-topiary" in recipe.features else ("shrub",)),
        )
        for index in range(count)
    )


def _tree(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    return (
        _scene_object(
            "reference.tree.trunk",
            SceneObjectType.TREE_TRUNK,
            9.7,
            5.8,
            2.5,
            0.48,
            0.48,
            5.0,
            MountingSurfaceMaterial.TIMBER,
            protected=True,
            tags=tags + ("tree", "root-exclusion"),
        ),
        _scene_object(
            "reference.tree.canopy",
            SceneObjectType.TREE_CANOPY,
            9.7,
            5.8,
            5.9,
            4.8,
            4.5,
            2.1,
            MountingSurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("canopy", "mast-exclusion"),
        ),
    )


def _vehicles(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    near_front_elevation = "near-front-elevation-vehicle" in recipe.features
    primary = _scene_object(
        "reference.vehicle.primary",
        SceneObjectType.VEHICLE,
        3.3,
        6.45 if near_front_elevation else 3.3,
        0.82,
        1.9,
        4.25,
        1.64,
        MountingSurfaceMaterial.METAL,
        protected=True,
        tags=tags
        + (
            "vehicle",
            "front-elevation-occlusion" if near_front_elevation else "drive-occupation",
        ),
    )
    if "dual-drive" not in recipe.features:
        return (primary,)
    return (
        primary,
        _scene_object(
            "reference.vehicle.secondary",
            SceneObjectType.VEHICLE,
            8.5,
            3.45,
            0.82,
            1.9,
            4.25,
            1.64,
            MountingSurfaceMaterial.METAL,
            protected=True,
            tags=tags + ("vehicle", "drive-occupation"),
        ),
    )


def _stairs_and_retaining(
    recipe: FrontageRecipe, tags: tuple[str, ...]
) -> tuple[SceneObject, ...]:
    steps = tuple(
        _scene_object(
            f"reference.access.step.{index + 1}",
            SceneObjectType.STEP,
            5.8,
            5.9 - index * 0.38,
            0.18 * (4 - index),
            1.65,
            0.76,
            0.36 * (4 - index),
            MountingSurfaceMaterial.STONE,
            tags=tags + ("grade-discontinuity",),
        )
        for index in range(4)
    )
    retaining = _scene_object(
        "reference.retaining-wall",
        SceneObjectType.WALL,
        8.7,
        4.8,
        0.8,
        3.2,
        0.25,
        1.6,
        MountingSurfaceMaterial.STONE,
        tags=tags + ("retaining-edge",),
    )
    return (*steps, retaining)


def _glazing(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    count = 5 if "multiple-glazed-extensions" in recipe.features else 3
    return tuple(
        _scene_object(
            f"reference.extension.glazing.pane.{index + 1}",
            SceneObjectType.PANE,
            3.2 + index * 1.15,
            6.92,
            1.35,
            0.9,
            0.05,
            2.3,
            MountingSurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=False,
            tags=tags + ("glazed-extension", "non-target"),
        )
        for index in range(count)
    )


def _corner_context(
    recipe: FrontageRecipe,
    tags: tuple[str, ...],
    topology: ResidentialJobSiteTopology,
) -> tuple[SceneObject, ...]:
    segments = tuple(
        _scene_object(
            f"reference.job_site_edge.curved.{index + 1}",
            SceneObjectType.WALL,
            8.8 + index * 0.9,
            1.5 + index * 0.22,
            0.55,
            1.1,
            0.22,
            1.1,
            MountingSurfaceMaterial.RENDER,
            yaw_deg=12.0 * (index - 1),
            tags=tags + ("curved-job_site_edge-approximation",),
        )
        for index in range(3)
    )
    # A corner road belongs beyond the active lot and the same kerb/verge/
    # footpath reservation used at the frontage.  The former fixed x=14 m
    # placement ignored sampled lot and house placement and could intersect a
    # wide or translated house.  Retain a neutral box as semantic bounds only;
    # The backend paints this footprint on the native terrain rather than creating
    # a raised slab.
    public_realm_width_m = (
        topology.kerb_width_m + topology.verge_width_m + topology.footpath_width_m
    )
    road_min_x_m = topology.lot_origin.x_m + topology.lot_width_m + public_realm_width_m
    road_min_y_m = (
        topology.lot_origin.y_m - public_realm_width_m - topology.road_width_m
    )
    road_max_y_m = topology.lot_origin.y_m + topology.lot_depth_m
    road = _scene_object(
        "reference.street.side-road",
        SceneObjectType.ROAD,
        road_min_x_m + topology.road_width_m / 2.0,
        (road_min_y_m + road_max_y_m) / 2.0,
        0.05,
        topology.road_width_m,
        road_max_y_m - road_min_y_m,
        0.1,
        MountingSurfaceMaterial.TARMAC,
        owner="public",
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        tags=tags + ("public", "side-street", "terrain-bound-material-region"),
    )
    return (*segments, road)


def _scene_object(
    semantic_id: str,
    type: SceneObjectType,
    x_m: float,
    y_m: float,
    z_m: float,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    material: MountingSurfaceMaterial,
    *,
    owner: str = "property_owner",
    parent_id: str | None = None,
    protected: bool = False,
    reachable: bool | None = None,
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    return SceneObject(
        semantic_id=semantic_id,
        scene_object_type=type,
        interaction_role=interaction_role,
        geometry=BoxGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=size_x_m,
            size_y_m=size_y_m,
            size_z_m=size_z_m,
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
