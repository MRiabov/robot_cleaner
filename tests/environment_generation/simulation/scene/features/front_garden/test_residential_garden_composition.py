"""Acceptance coverage for M8 SITE-3 garden composition and evidence."""

from __future__ import annotations

import pytest

from robot_cleaner.simulation.scene.features.front_garden.garden_models import (
    GardenConnectionType,
    select_garden_variants,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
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
        MountingSurfaceMaterial.SOIL,
        MountingSurfaceMaterial.DIRT,
    }
    assert expected_by_region["garden.deck"] == {
        MountingSurfaceMaterial.PAVING,
        MountingSurfaceMaterial.CONCRETE,
        MountingSurfaceMaterial.DECKING,
    }
    assert expected_by_region["garden.rear-ground"] == {
        MountingSurfaceMaterial.GRAVEL_COMPACT,
        MountingSurfaceMaterial.GRAVEL_LOOSE,
        MountingSurfaceMaterial.MUD_RISK,
    }
    material_pairs = {(variant[0], variant[1]) for variant in variants_by_seed.values()}
    assert material_pairs == {
        (bed, deck)
        for bed in (MountingSurfaceMaterial.SOIL, MountingSurfaceMaterial.DIRT)
        for deck in (
            MountingSurfaceMaterial.PAVING,
            MountingSurfaceMaterial.CONCRETE,
            MountingSurfaceMaterial.DECKING,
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
                    update={"support_material": MountingSurfaceMaterial.MUD_RISK}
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
        missing_owner.validate_placement_ownership()
    with pytest.raises(ValueError, match="support material"):
        wrong_support.validate_placement_ownership()
    with pytest.raises(ValueError, match="silent blocked"):
        silent_blockage.validate_placement_ownership()
