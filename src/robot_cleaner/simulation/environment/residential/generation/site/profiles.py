"""Fixed and grammar-backed residential generation profiles."""

from dataclasses import dataclass
from typing import Literal

from robot_cleaner.simulation.environment.residential.generation.frontages import (
    reference_grammar_profiles,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    EnvironmentDifficulty,
    ResidentialGenerationProfile,
)
from robot_cleaner.simulation.scene.infrastructure.topology import StreetContextVariant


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
class ExtensionDoorSpec:
    """One exterior door aperture in an extension-local wall."""

    centre_m: float
    width_m: float = 1.0
    height_m: float = 2.1
    glazed: bool = True
    arrangement: Literal["single-hinged", "french-pair", "sliding-patio"] = (
        "single-hinged"
    )


@dataclass(frozen=True)
class ExtensionWallSpec:
    """A local extension wall; an empty window tuple means wall-only."""

    local_wall_id: str
    windows: tuple[ExtensionWindowSpec, ...] = ()
    doors: tuple[ExtensionDoorSpec, ...] = ()


@dataclass(frozen=True)
class ResidentialProfile:
    """Named fixed profile that selects grammar dimensions, not a full scene template."""

    profile_id: str
    coverage_tags: tuple[str, ...]
    difficulty: EnvironmentDifficulty
    source_reference: str | None = None
    generation_profile: ResidentialGenerationProfile | None = None
    street_context: StreetContextVariant | None = None


_LEGACY_FIXED_PROFILES: tuple[ResidentialProfile, ...] = (
    ResidentialProfile(
        "dublin-street-close",
        ("dublin", "street-context", "close", "two-sided-housing"),
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
        source_reference="dublin-street-02",
        street_context=StreetContextVariant.DUBLIN_CLOSE,
    ),
    ResidentialProfile(
        "dublin-bus-corridor",
        ("dublin", "street-context", "marked-corridor", "bus-route"),
        EnvironmentDifficulty(access=3, occlusion=2, vehicle_proximity=3),
        source_reference="dublin-street-04",
        street_context=StreetContextVariant.DUBLIN_DISTRIBUTOR,
    ),
    ResidentialProfile(
        "dublin-inner-urban-terrace",
        ("dublin", "street-context", "inner-urban", "terrace"),
        EnvironmentDifficulty(access=3, occlusion=3, vehicle_proximity=3),
        source_reference="dublin-street-07",
        street_context=StreetContextVariant.DUBLIN_INNER_URBAN,
    ),
    ResidentialProfile(
        "dublin-public-green-edge",
        ("dublin", "street-context", "public-green", "open-edge"),
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
        source_reference="dublin-street-09",
        street_context=StreetContextVariant.DUBLIN_GREEN_EDGE,
    ),
    ResidentialProfile(
        "tralee-estate-court",
        ("tralee", "street-context", "estate-court", "terminal-road"),
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
        source_reference="tralee-street-02",
        street_context=StreetContextVariant.TRALEE_ESTATE_COURT,
    ),
    ResidentialProfile(
        "tralee-curved-green-edge",
        ("tralee", "street-context", "curved-road", "public-green"),
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
        source_reference="tralee-street-07",
        street_context=StreetContextVariant.TRALEE_GREEN_EDGE,
    ),
    ResidentialProfile(
        "tralee-bungalow-estate",
        ("tralee", "street-context", "bungalow", "open-frontage"),
        EnvironmentDifficulty(access=1, occlusion=2, vehicle_proximity=1),
        source_reference="tralee-street-06",
        street_context=StreetContextVariant.TRALEE_BUNGALOW_ESTATE,
    ),
    ResidentialProfile(
        "tralee-mature-tree-avenue",
        ("tralee", "street-context", "tree-avenue", "public-green"),
        EnvironmentDifficulty(access=2, occlusion=3, vehicle_proximity=2),
        source_reference="tralee-street-10",
        street_context=StreetContextVariant.TRALEE_TREE_AVENUE,
    ),
    ResidentialProfile(
        "dublin-operable-windows",
        ("dublin", "operable-window", "side-hung", "top-hung", "vertical-sash"),
        EnvironmentDifficulty(access=2, occlusion=2, vehicle_proximity=2),
    ),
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
        ("tralee", "tree", "gravel", "detached", "rural"),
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
