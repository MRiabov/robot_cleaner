"""Acceptance coverage for M8 SITE-3 garden composition and evidence."""

from __future__ import annotations

import pytest

from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.scene.model.residential.garden import (
    GardenConnectionType,
    select_garden_variants,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)

_FAMILY_PROFILES = (
    "dublin-raised-basement-terrace",
    "tralee-wide-gated-semi",
    "dublin-mixed-lawn-drive-row",
    "tralee-multi-glazed-bungalow",
)


_SEED_BATCH_SIZE = 5


@pytest.mark.parametrize("seed_start", range(0, 100, _SEED_BATCH_SIZE))
@pytest.mark.parametrize("profile_id", _FAMILY_PROFILES)
def test_one_hundred_garden_samples_per_family_have_owned_supported_composition(
    profile_id: str, seed_start: int
) -> None:
    """Every seed in the 100-scene family sweep has complete SITE-3 evidence."""
    scenes = tuple(
        ResidentialSceneGenerator().generate(seed, profile_id)
        for seed in range(seed_start, seed_start + _SEED_BATCH_SIZE)
    )

    # generate() already runs the complete fail-closed SceneValidator and raises
    # with structured evidence. Revalidating all 400 expanded O5/O6 scenes here
    # doubled this portfolio's runtime without exercising another contract.
    assert all(scene.garden is not None for scene in scenes)
    gardens = tuple(scene.garden for scene in scenes if scene.garden is not None)
    assert len(gardens) == _SEED_BATCH_SIZE
    for garden in gardens:
        garden.validate_placement_evidence()
        expected_region_ids = {
            "garden.bed",
            "garden.deck",
            "garden.drive",
            "garden.front-access",
            "garden.front-gate",
            "garden.lawn",
            "garden.path",
            "garden.rear-ground",
            "garden.retaining-zone",
            "garden.side-access",
            "garden.structure",
            "garden.water-exclusion",
            "site",
        }
        if any(
            placement.semantic_id == "access.side-gate"
            for placement in garden.placements
        ):
            expected_region_ids.add("garden.side-gate")
        assert expected_region_ids == {
            region.region_id for region in garden.regions.regions
        }
        assert all(
            placement.connection_type is not GardenConnectionType.BLOCKED
            or placement.deliberately_blocks_access
            for placement in garden.placements
        )


def test_garden_material_and_content_axes_have_nonconstant_pairwise_evidence() -> None:
    """Seeded material variation changes real typed regions, not coverage tags."""
    variants_by_seed = {seed: select_garden_variants(seed)[1:] for seed in range(100)}
    witness_seeds = tuple(
        next(seed for seed, variant in variants_by_seed.items() if variant == target)
        for target in dict.fromkeys(variants_by_seed.values())
    )
    expected_by_region = {
        "garden.bed": {variant[0] for variant in variants_by_seed.values()},
        "garden.deck": {variant[1] for variant in variants_by_seed.values()},
        "garden.rear-ground": {variant[2] for variant in variants_by_seed.values()},
    }
    assert expected_by_region["garden.bed"] == {
        SurfaceMaterial.SOIL,
        SurfaceMaterial.DIRT,
    }
    assert expected_by_region["garden.deck"] == {
        SurfaceMaterial.PAVING,
        SurfaceMaterial.CONCRETE,
        SurfaceMaterial.DECKING,
    }
    assert expected_by_region["garden.rear-ground"] == {
        SurfaceMaterial.GRAVEL_COMPACT,
        SurfaceMaterial.GRAVEL_LOOSE,
        SurfaceMaterial.MUD_RISK,
    }
    material_pairs = {(variant[0], variant[1]) for variant in variants_by_seed.values()}
    assert material_pairs == {
        (bed, deck)
        for bed in (SurfaceMaterial.SOIL, SurfaceMaterial.DIRT)
        for deck in (
            SurfaceMaterial.PAVING,
            SurfaceMaterial.CONCRETE,
            SurfaceMaterial.DECKING,
        )
    }
    for seed in witness_seeds:
        garden = (
            ResidentialSceneGenerator()
            .generate(seed, "dublin-mixed-lawn-drive-row")
            .garden
        )
        assert garden is not None
        actual = tuple(
            next(
                region.material
                for region in garden.regions.regions
                if region.region_id == region_id
            )
            for region_id in ("garden.bed", "garden.deck", "garden.rear-ground")
        )
        assert actual == variants_by_seed[seed]


def test_missing_owner_wrong_support_and_silent_blockage_fail_closed() -> None:
    """Placement evidence cannot encode an unsafe garden arrangement silently."""
    garden = (
        ResidentialSceneGenerator().generate(17, "dublin-mixed-lawn-drive-row").garden
    )
    assert garden is not None

    missing_owner = garden.model_copy(
        update={
            "placements": (
                garden.placements[0].model_copy(update={"region_id": "missing"}),
                *garden.placements[1:],
            )
        }
    )
    wrong_support = garden.model_copy(
        update={
            "placements": (
                garden.placements[0].model_copy(
                    update={"support_material": SurfaceMaterial.MUD_RISK}
                ),
                *garden.placements[1:],
            )
        }
    )
    silent_blockage = garden.model_copy(
        update={
            "placements": (
                garden.placements[0].model_copy(
                    update={"connection_type": GardenConnectionType.BLOCKED}
                ),
                *garden.placements[1:],
            )
        }
    )

    with pytest.raises(ValueError, match="missing owning"):
        missing_owner.validate_placement_evidence()
    with pytest.raises(ValueError, match="support material"):
        wrong_support.validate_placement_evidence()
    with pytest.raises(ValueError, match="silent blocked"):
        silent_blockage.validate_placement_evidence()
