"""Reference-derived frontage families for deterministic residential generation.

The supplied Dublin and Tralee images are qualitative configuration evidence,
not survey measurements.  This module records their decomposed morphology as
seeded, metric, simulator-neutral components.  It intentionally models only
observable relationships and labels constrained/occluded context explicitly.
"""

from dataclasses import dataclass
from random import Random

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    EnvironmentDifficulty,
    InteractionRole,
    ResidentialGenerationProfile,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_topology import ResidentialSiteTopology


@dataclass(frozen=True)
class ReferenceFrontage:
    """One supplied frontage decomposed into a reusable morphology family."""

    profile_id: str
    source_reference: str
    house_form: str
    features: tuple[str, ...]
    difficulty: EnvironmentDifficulty

    @property
    def coverage_tags(self) -> tuple[str, ...]:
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
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-02",
        "dublin-02",
        "linked-porch",
        (
            "occupied-drive",
            "projecting-porch",
            "street-tree",
            "masonry-boundary",
            "verge",
        ),
        EnvironmentDifficulty(access=2, occlusion=3, vehicle_proximity=3),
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
        EnvironmentDifficulty(access=2, clutter=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-04",
        "dublin-04",
        "semi-detached",
        ("side-passage", "small-lawn", "low-wall", "metal-gate", "porch"),
        EnvironmentDifficulty(access=3, occlusion=1),
    ),
    ReferenceFrontage(
        "dublin-reference-05",
        "dublin-05",
        "linked-porch",
        ("occupied-drive", "dense-shrub", "occluded-lower-facade", "low-wall"),
        EnvironmentDifficulty(occlusion=3, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "dublin-reference-06",
        "dublin-06",
        "raised-basement-terrace",
        (
            "raised-ground-floor",
            "basement-window",
            "long-stair",
            "stair-sidewall",
            "railing",
            "street-parking",
        ),
        EnvironmentDifficulty(terrain=2, access=3, occlusion=2, vehicle_proximity=2),
    ),
    ReferenceFrontage(
        "dublin-reference-07",
        "dublin-07",
        "raised-basement-terrace",
        (
            "asymmetric-access",
            "arched-entry",
            "basement-window",
            "dense-hedge",
            "railing",
            "bin",
        ),
        EnvironmentDifficulty(access=3, occlusion=3, clutter=2),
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
            "street-pole",
            "hedge",
        ),
        EnvironmentDifficulty(access=3, occlusion=2, clutter=2),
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
        EnvironmentDifficulty(access=3, occlusion=3, clutter=2),
    ),
    ReferenceFrontage(
        "dublin-reference-10",
        "dublin-10",
        "raised-basement-terrace",
        (
            "split-level",
            "central-stair",
            "basement-window",
            "retaining-wall",
            "dense-planting",
        ),
        EnvironmentDifficulty(terrain=3, access=3, occlusion=3),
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
        EnvironmentDifficulty(access=2, vehicle_proximity=3),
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
        EnvironmentDifficulty(occlusion=3, access=2),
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
        EnvironmentDifficulty(access=3, occlusion=2),
    ),
    ReferenceFrontage(
        "tralee-reference-01",
        "tralee-01",
        "detached-extension",
        ("deep-setback", "full-width-extension", "curved-wall", "hedge", "mature-tree"),
        EnvironmentDifficulty(occlusion=3, access=1),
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
        EnvironmentDifficulty(access=2, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "tralee-reference-03",
        "tralee-03",
        "detached",
        ("gravel-forecourt", "mature-tree", "deep-setback", "vehicle"),
        EnvironmentDifficulty(terrain=2, occlusion=3, vehicle_proximity=3),
    ),
    ReferenceFrontage(
        "tralee-reference-04",
        "tralee-04",
        "compact-semi",
        ("road-edge", "hardscape-forecourt", "near-facade-vehicle", "paired-entry"),
        EnvironmentDifficulty(access=2, vehicle_proximity=3),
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
        EnvironmentDifficulty(occlusion=2, access=1),
    ),
    ReferenceFrontage(
        "tralee-reference-06",
        "tralee-06",
        "linked-projection",
        (
            "shallow-hardscape",
            "near-facade-vehicle",
            "projecting-porch",
            "facade-base-clutter",
        ),
        EnvironmentDifficulty(occlusion=3, vehicle_proximity=3, clutter=2),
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
        EnvironmentDifficulty(terrain=2, access=1, occlusion=2),
    ),
    ReferenceFrontage(
        "tralee-reference-08",
        "tralee-08",
        "gabled-detached",
        (
            "side-drive",
            "subdivided-lawn",
            "overhead-wire",
            "street-pole",
            "person-exclusion",
        ),
        EnvironmentDifficulty(access=2, occlusion=2),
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
        EnvironmentDifficulty(occlusion=2, access=2),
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
            "service-clutter",
            "corner-lot",
        ),
        EnvironmentDifficulty(occlusion=2, clutter=2),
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
            "street-pole",
        ),
        EnvironmentDifficulty(access=3, occlusion=3, clutter=2),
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
            "street-pole",
        ),
        EnvironmentDifficulty(access=3, occlusion=3, terrain=2),
    ),
)


def reference_grammar_profiles() -> tuple[ResidentialGenerationProfile, ...]:
    """Return source anchors as ordinary inputs to the general grammar."""
    return tuple(reference.grammar_profile() for reference in REFERENCE_FRONTAGES)


def sample_frontage(profile: ResidentialGenerationProfile, seed: int) -> FrontageRecipe:
    """Select one deterministic house form and optional feature subset."""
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
    recipe: FrontageRecipe, seed: int, topology: ResidentialSiteTopology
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
            _object(
                "reference.garden.lawn",
                SceneObjectKind.LAWN,
                8.6,
                4.5,
                0.04,
                4.2,
                3.1,
                0.08,
                SurfaceMaterial.GRASS,
                protected=True,
                tags=tag_prefix
                + ("soft-ground", "lawn", "terrain-bound-material-region"),
            )
        )
    if features & {"gravel-forecourt", "tiny-gravel-strip"}:
        objects.append(
            _object(
                "reference.terrain.gravel",
                SceneObjectKind.GRAVEL,
                8.7,
                2.6,
                0.05,
                4.8,
                1.6,
                0.1,
                SurfaceMaterial.GRAVEL_COMPACT,
                tags=tag_prefix
                + ("hardstanding", "gravel", "terrain-bound-material-region"),
            )
        )
    if "basement-window" in features:
        objects.extend(_basement_window(tag_prefix))
    if "arched-entry" in features:
        objects.append(
            _object(
                "reference.entry.arched-transom",
                SceneObjectKind.CANOPY,
                5.75,
                7.36,
                2.3,
                1.35,
                0.18,
                0.54,
                SurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("arched-opening-approximation",),
            )
        )
    if "full-width-extension" in features:
        objects.append(
            _object(
                "reference.extension.full-width",
                SceneObjectKind.EXTENSION,
                6.0,
                7.1,
                1.45,
                8.4,
                1.15,
                2.9,
                SurfaceMaterial.RENDER,
                parent_id="house.main",
                tags=tag_prefix + ("front-extension",),
            )
        )
    if "drive-slope" in features:
        objects.append(
            _object(
                "reference.terrain.sloped-drive",
                SceneObjectKind.DRIVEWAY,
                3.25,
                4.1,
                0.16,
                4.4,
                6.2,
                0.14,
                SurfaceMaterial.PAVING,
                pitch_deg=-2.2,
                tags=tag_prefix + ("longitudinal-slope", "traversable"),
            )
        )
    if "person-exclusion" in features:
        objects.append(
            _object(
                "reference.transient.person-exclusion",
                SceneObjectKind.WATER_EXCLUSION,
                8.6,
                6.3,
                0.9,
                1.3,
                1.3,
                1.8,
                SurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("transient-person-exclusion", "requires-stop"),
            )
        )
    if features & {"service-clutter", "facade-base-clutter", "garden-objects"}:
        objects.append(
            _object(
                "reference.clutter.service",
                SceneObjectKind.CLUTTER,
                10.0,
                6.8,
                0.38,
                1.0,
                0.7,
                0.76,
                SurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("facade-base-clutter",),
            )
        )

    if features & {"low-wall", "masonry-boundary", "divider-wall", "raised-planter"}:
        objects.append(
            _object(
                "reference.boundary.low-wall",
                SceneObjectKind.WALL,
                8.9,
                1.35,
                0.48,
                5.2,
                0.24,
                0.96,
                SurfaceMaterial.RENDER,
                tags=tag_prefix + ("low-boundary",),
            )
        )
    if "high-wall" in features:
        objects.append(
            _object(
                "reference.boundary.high-wall",
                SceneObjectKind.WALL,
                6.0,
                1.45,
                1.25,
                10.6,
                0.3,
                2.5,
                SurfaceMaterial.STONE,
                tags=tag_prefix + ("opaque-boundary", "visibility-occlusion"),
            )
        )
    if features & {"iron-railing", "railing"}:
        objects.extend(_railings("reference.boundary.railing", tag_prefix))
    if "picket-fence" in features:
        objects.append(
            _object(
                "reference.boundary.picket",
                SceneObjectKind.FENCE,
                6.0,
                1.15,
                0.5,
                10.2,
                0.12,
                1.0,
                SurfaceMaterial.TIMBER,
                tags=tag_prefix + ("picket-boundary",),
            )
        )
    if features & {"narrow-gate", "metal-gate", "timber-gate"}:
        material = (
            SurfaceMaterial.TIMBER
            if "timber-gate" in features
            else SurfaceMaterial.METAL
        )
        objects.append(
            _object(
                "reference.access.narrow-gate",
                SceneObjectKind.GATE,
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
            _object(
                "reference.access.wide-gate",
                SceneObjectKind.GATE,
                4.2,
                1.18,
                0.9,
                3.4,
                0.12,
                1.8,
                SurfaceMaterial.METAL,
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
        "near-facade-vehicle",
    }:
        objects.extend(_vehicles(recipe, tag_prefix))
    if "bicycle" in features:
        objects.append(
            _object(
                "reference.clutter.bicycle",
                SceneObjectKind.BICYCLE,
                7.1,
                2.3,
                0.45,
                1.45,
                0.42,
                0.9,
                SurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("bicycle-clutter",),
            )
        )
    if "bin" in features:
        objects.append(
            _object(
                "reference.clutter.bin",
                SceneObjectKind.BIN,
                4.7,
                2.25,
                0.58,
                0.62,
                0.62,
                1.16,
                SurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("bin",),
            )
        )
    if features & {"street-pole", "person-exclusion"}:
        objects.append(
            _object(
                "reference.street.pole",
                SceneObjectKind.UTILITY,
                11.1,
                3.4,
                3.4,
                0.3,
                0.3,
                6.8,
                SurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("street-pole", "mast-obstacle"),
            )
        )
    if "overhead-wire" in features:
        objects.append(
            _object(
                "reference.utility.overhead-wire",
                SceneObjectKind.OVERHEAD_WIRE,
                6.0,
                4.2,
                6.7,
                13.0,
                0.09,
                0.09,
                SurfaceMaterial.METAL,
                protected=True,
                tags=tag_prefix + ("overhead-utility", "mast-exclusion"),
            )
        )
    if features & {"side-passage", "side-drive", "dual-drive"}:
        objects.append(
            _object(
                "reference.access.side-drive",
                SceneObjectKind.DRIVEWAY,
                1.55,
                5.0,
                0.06,
                1.65,
                7.4,
                0.12,
                SurfaceMaterial.PAVING,
                tags=tag_prefix
                + ("side-access", "traversable", "terrain-bound-material-region"),
            )
        )
    # Long stairs and their sidewalls are part of the raised-basement house,
    # not loose frontage furniture.  The architectural shell builds that
    # enclosed entrance extension; only genuine garden level changes use the
    # generic site stair here.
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
            _object(
                "reference.garden.internal-fence",
                SceneObjectKind.FENCE,
                8.25,
                4.1,
                0.65,
                0.12,
                3.5,
                1.3,
                SurfaceMaterial.TIMBER,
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
            _object(
                "reference.garden.raised-bed",
                SceneObjectKind.PLANTER,
                9.3,
                4.0,
                0.34,
                2.0,
                1.25,
                0.68,
                SurfaceMaterial.BRICK,
                protected=True,
                tags=tag_prefix + ("planted-exclusion",),
            )
        )
    if "unknown-region" in features:
        objects.append(
            _object(
                "reference.unknown.occluded",
                SceneObjectKind.CLUTTER,
                9.4,
                5.6,
                0.4,
                2.4,
                1.6,
                0.8,
                SurfaceMaterial.RENDER,
                protected=True,
                tags=tag_prefix + ("unknown-or-occluded-region",),
            )
        )
    return tuple(objects)


def _railings(prefix: str, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    return tuple(
        _object(
            f"{prefix}.{index + 1}",
            SceneObjectKind.RAILING,
            1.2 + index * 1.35,
            1.1,
            0.78,
            0.08,
            0.08,
            1.56,
            SurfaceMaterial.METAL,
            protected=True,
            tags=tags + ("railing",),
        )
        for index in range(8)
    )


def _hedges(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    height = 1.85 if "wraparound-hedge" in recipe.features else 1.25
    return (
        _object(
            "reference.vegetation.hedge.front",
            SceneObjectKind.HEDGE,
            8.6,
            2.25,
            height / 2.0,
            5.4,
            0.9,
            height,
            SurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("hedge", "visibility-occlusion"),
        ),
        _object(
            "reference.vegetation.hedge.side",
            SceneObjectKind.HEDGE,
            10.8,
            5.2,
            height / 2.0,
            0.9,
            5.0,
            height,
            SurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("hedge", "boundary"),
        ),
    )


def _shrubs(
    recipe: FrontageRecipe, random: Random, tags: tuple[str, ...]
) -> tuple[SceneObject, ...]:
    count = 9 if "dense-topiary" in recipe.features else 4
    return tuple(
        _object(
            f"reference.vegetation.shrub.{index + 1}",
            SceneObjectKind.SHRUB,
            7.1 + (index % 3) * 1.05,
            3.3 + (index // 3) * 0.9,
            0.42 + random.random() * 0.26,
            0.65 + random.random() * 0.32,
            0.65 + random.random() * 0.32,
            0.84 + random.random() * 0.52,
            SurfaceMaterial.GRASS,
            protected=True,
            tags=tags
            + (("topiary",) if "dense-topiary" in recipe.features else ("shrub",)),
        )
        for index in range(count)
    )


def _tree(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    return (
        _object(
            "reference.tree.trunk",
            SceneObjectKind.TREE_TRUNK,
            9.7,
            5.8,
            2.5,
            0.48,
            0.48,
            5.0,
            SurfaceMaterial.TIMBER,
            protected=True,
            tags=tags + ("tree", "root-exclusion"),
        ),
        _object(
            "reference.tree.canopy",
            SceneObjectKind.TREE_CANOPY,
            9.7,
            5.8,
            5.9,
            4.8,
            4.5,
            2.1,
            SurfaceMaterial.GRASS,
            protected=True,
            tags=tags + ("canopy", "mast-exclusion"),
        ),
    )


def _vehicles(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    near_facade = "near-facade-vehicle" in recipe.features
    primary = _object(
        "reference.vehicle.primary",
        SceneObjectKind.VEHICLE,
        3.3,
        6.45 if near_facade else 3.3,
        0.82,
        1.9,
        4.25,
        1.64,
        SurfaceMaterial.METAL,
        protected=True,
        tags=tags
        + ("vehicle", "facade-occlusion" if near_facade else "drive-occupation"),
    )
    if "dual-drive" not in recipe.features:
        return (primary,)
    return (
        primary,
        _object(
            "reference.vehicle.secondary",
            SceneObjectKind.VEHICLE,
            8.5,
            3.45,
            0.82,
            1.9,
            4.25,
            1.64,
            SurfaceMaterial.METAL,
            protected=True,
            tags=tags + ("vehicle", "drive-occupation"),
        ),
    )


def _stairs_and_retaining(
    recipe: FrontageRecipe, tags: tuple[str, ...]
) -> tuple[SceneObject, ...]:
    steps = tuple(
        _object(
            f"reference.access.step.{index + 1}",
            SceneObjectKind.STEP,
            5.8,
            5.9 - index * 0.38,
            0.18 * (4 - index),
            1.65,
            0.76,
            0.36 * (4 - index),
            SurfaceMaterial.STONE,
            tags=tags + ("grade-discontinuity",),
        )
        for index in range(4)
    )
    retaining = _object(
        "reference.retaining-wall",
        SceneObjectKind.WALL,
        8.7,
        4.8,
        0.8,
        3.2,
        0.25,
        1.6,
        SurfaceMaterial.STONE,
        tags=tags + ("retaining-edge",),
    )
    return (*steps, retaining)


def _basement_window(tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    """Build a recessed lower-ground window assembly, not a bare blue panel."""
    pane_x_m = 8.8
    pane_y_m = 7.64
    pane_z_m = 1.05
    pane_width_m = 1.15
    pane_height_m = 1.20
    frame_depth_m = 0.12
    frame_width_m = 0.10
    assembly_tags = tags + (
        "lower-ground",
        "basement-window",
        "recessed-lower-ground-opening",
    )
    return (
        _object(
            "reference.window.basement.pane",
            SceneObjectKind.PANE,
            pane_x_m,
            pane_y_m,
            pane_z_m,
            pane_width_m,
            0.04,
            pane_height_m,
            SurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=False,
            tags=assembly_tags,
        ),
        *(
            _object(
                f"reference.window.basement.frame.{side}",
                SceneObjectKind.WINDOW_FRAME,
                pane_x_m + direction * (pane_width_m + frame_width_m) / 2.0,
                pane_y_m - 0.04,
                pane_z_m,
                frame_width_m,
                frame_depth_m,
                pane_height_m + frame_width_m * 2.0,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                protected=True,
                tags=assembly_tags + ("exterior-member", side),
            )
            for side, direction in (("west", -1.0), ("east", 1.0))
        ),
        *(
            _object(
                f"reference.window.basement.frame.{edge}",
                SceneObjectKind.WINDOW_FRAME,
                pane_x_m,
                pane_y_m - 0.04,
                pane_z_m + direction * (pane_height_m + frame_width_m) / 2.0,
                pane_width_m + frame_width_m * 2.0,
                frame_depth_m,
                frame_width_m,
                SurfaceMaterial.STONE,
                parent_id="house.main",
                protected=True,
                tags=assembly_tags + ("exterior-member", edge),
            )
            for edge, direction in (("bottom", -1.0), ("top", 1.0))
        ),
        _object(
            "reference.window.basement.sill",
            SceneObjectKind.WINDOW_SILL,
            pane_x_m,
            pane_y_m - 0.11,
            pane_z_m - pane_height_m / 2.0 - 0.09,
            pane_width_m + 0.32,
            0.28,
            0.12,
            SurfaceMaterial.STONE,
            parent_id="house.main",
            protected=True,
            tags=assembly_tags + ("projecting-sill",),
        ),
    )


def _glazing(recipe: FrontageRecipe, tags: tuple[str, ...]) -> tuple[SceneObject, ...]:
    count = 5 if "multiple-glazed-extensions" in recipe.features else 3
    return tuple(
        _object(
            f"reference.extension.glazing.pane.{index + 1}",
            SceneObjectKind.PANE,
            3.2 + index * 1.15,
            6.92,
            1.35,
            0.9,
            0.05,
            2.3,
            SurfaceMaterial.GLASS,
            parent_id="house.main",
            reachable=False,
            tags=tags + ("glazed-extension", "non-target"),
        )
        for index in range(count)
    )


def _corner_context(
    recipe: FrontageRecipe,
    tags: tuple[str, ...],
    topology: ResidentialSiteTopology,
) -> tuple[SceneObject, ...]:
    segments = tuple(
        _object(
            f"reference.boundary.curved.{index + 1}",
            SceneObjectKind.WALL,
            8.8 + index * 0.9,
            1.5 + index * 0.22,
            0.55,
            1.1,
            0.22,
            1.1,
            SurfaceMaterial.RENDER,
            yaw_deg=12.0 * (index - 1),
            tags=tags + ("curved-boundary-approximation",),
        )
        for index in range(3)
    )
    # A corner road belongs beyond the active lot and the same kerb/verge/
    # footpath reservation used at the frontage.  The former fixed x=14 m
    # placement ignored sampled lot and house placement and could intersect a
    # wide or translated house.  Retain a neutral box as semantic bounds only;
    # Genesis paints this footprint on the native terrain rather than creating
    # a raised slab.
    public_realm_width_m = (
        topology.kerb_width_m + topology.verge_width_m + topology.footpath_width_m
    )
    road_min_x_m = topology.lot_origin.x_m + topology.lot_width_m + public_realm_width_m
    road_min_y_m = (
        topology.lot_origin.y_m - public_realm_width_m - topology.road_width_m
    )
    road_max_y_m = topology.lot_origin.y_m + topology.lot_depth_m
    road = _object(
        "reference.street.side-road",
        SceneObjectKind.ROAD,
        road_min_x_m + topology.road_width_m / 2.0,
        (road_min_y_m + road_max_y_m) / 2.0,
        0.05,
        topology.road_width_m,
        road_max_y_m - road_min_y_m,
        0.1,
        SurfaceMaterial.TARMAC,
        owner="public",
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        tags=tags + ("public", "side-street", "terrain-bound-material-region"),
    )
    return (*segments, road)


def _object(
    semantic_id: str,
    kind: SceneObjectKind,
    x_m: float,
    y_m: float,
    z_m: float,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    material: SurfaceMaterial,
    *,
    owner: str = "customer",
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
        kind=kind,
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
