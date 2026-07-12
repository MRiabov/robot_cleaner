"""Acceptance evidence for M8 SITE-3 compositional gardens and access cases."""

from __future__ import annotations

import pytest

from robot_cleaner.domain.procedural_environment import (
    ResidentialSceneSpec,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_garden import (
    GardenAccessOutcome,
    GardenContentCategory,
)
from robot_cleaner.domain.residential_regions import RegionConnectionType, RegionUse
from robot_cleaner.policy.procedural_environment import (
    ResidentialSceneGenerator,
    SceneValidator,
)


_FAMILY_PROFILES = (
    "dublin-raised-basement-terrace",
    "tralee-wide-gated-semi",
    "dublin-mixed-lawn-drive-row",
    "tralee-multi-glazed-bungalow",
)


def _inside_scene_region(
    scene: ResidentialSceneSpec, object_id: str, region_id: str
) -> bool:
    garden = scene.garden
    assert garden is not None
    item = next(item for item in scene.objects if item.semantic_id == object_id)
    region = next(
        item for item in garden.compiled_tree.regions if item.region_id == region_id
    )
    xs = tuple(vertex.x_m for vertex in region.polygon.vertices)
    ys = tuple(vertex.y_m for vertex in region.polygon.vertices)
    return min(xs) <= item.geometry.center_x_m <= max(xs) and min(
        ys
    ) <= item.geometry.center_y_m <= max(ys)


@pytest.mark.parametrize("profile_id", _FAMILY_PROFILES)
def test_one_hundred_seeds_per_family_cover_composable_garden_relationships(
    profile_id: str,
) -> None:
    """Garden coverage comes from compiled regions, connections, and placements."""
    scenes = tuple(
        ResidentialSceneGenerator().generate(seed, profile_id) for seed in range(100)
    )
    gardens = tuple(scene.garden for scene in scenes)
    assert all(garden is not None for garden in gardens)
    garden_records = tuple(garden for garden in gardens if garden is not None)
    assert all(SceneValidator().validate(scene).valid for scene in scenes)

    regions = tuple(
        region for garden in garden_records for region in garden.compiled_tree.regions
    )
    connections = tuple(
        connection
        for garden in garden_records
        for connection in garden.tree.connections
    )
    placements = tuple(
        placement for garden in garden_records for placement in garden.placements
    )
    assert {
        RegionUse.DRIVE,
        RegionUse.LAWN,
        RegionUse.SIDE,
        RegionUse.PATIO,
        RegionUse.PLANTED,
        RegionUse.GRAVEL,
        RegionUse.DIRT,
        RegionUse.MUD_RISK,
        RegionUse.DECK,
    } <= {region.use for region in regions}
    assert {
        SurfaceMaterial.PAVING,
        SurfaceMaterial.GRASS,
        SurfaceMaterial.SOIL,
        SurfaceMaterial.GRAVEL_COMPACT,
        SurfaceMaterial.GRAVEL_LOOSE,
        SurfaceMaterial.DIRT,
        SurfaceMaterial.MUD_RISK,
        SurfaceMaterial.DECKING,
    } <= {region.material for region in regions}
    assert {0.0, 0.12} <= {region.elevation_band.minimum_z_m for region in regions}
    assert set(RegionConnectionType) <= {
        connection.connection_type for connection in connections
    }
    assert set(GardenContentCategory) <= {
        placement.category for placement in placements
    }

    # Pairwise obligations are checked against compiled region data, never profile tags.
    region_pairs = {(region.use, region.material) for region in regions}
    assert (RegionUse.DRIVE, SurfaceMaterial.PAVING) in region_pairs
    assert (RegionUse.PLANTED, SurfaceMaterial.SOIL) in region_pairs
    assert (RegionUse.MUD_RISK, SurfaceMaterial.MUD_RISK) in region_pairs
    assert (RegionUse.DECK, SurfaceMaterial.DECKING) in region_pairs
    assert all(
        _inside_scene_region(scene, placement.object_id, placement.support_region_id)
        for scene in scenes
        for garden in (scene.garden,)
        if garden is not None
        for placement in garden.placements
    )


def test_garden_content_has_real_region_support_and_bounded_structure_variants() -> (
    None
):
    """Structures and ordinary contents are region-owned primitives until AST-2."""
    scenes = tuple(
        ResidentialSceneGenerator().generate(seed, "tralee-multi-glazed-bungalow")
        for seed in range(100)
    )
    structure_ids = {
        item.semantic_id
        for scene in scenes
        for item in scene.objects
        if item.semantic_id.startswith("garden.content.")
        and item.kind
        in {
            SceneObjectKind.SHED,
            SceneObjectKind.GREENHOUSE,
            SceneObjectKind.PERGOLA,
            SceneObjectKind.RAISED_BED,
            SceneObjectKind.EXTENSION,
        }
    }
    assert {
        "garden.content.shed",
        "garden.content.greenhouse",
        "garden.content.pergola",
        "garden.content.raised-bed",
        "garden.content.conservatory",
    } <= structure_ids
    assert all(
        item.owner == "customer"
        for scene in scenes
        for item in scene.objects
        if item.semantic_id.startswith("garden.")
    )


def test_required_access_is_clear_or_declares_a_deliberate_recovery_case() -> None:
    """No content silently blocks side/rear access; explicit blockages retain recovery."""
    clear_seen = blocked_seen = False
    for seed in range(100):
        scene = ResidentialSceneGenerator().generate(
            seed, "dublin-high-wall-narrow-gate"
        )
        garden = scene.garden
        assert garden is not None
        connection = garden.tree.connections[0]
        if garden.access_outcome is GardenAccessOutcome.CLEAR:
            clear_seen = True
            assert connection.permits_traversal
            assert garden.recovery_contract is None
            assert not any(
                placement.region_id == "garden.side.access"
                for placement in garden.placements
            )
        else:
            blocked_seen = True
            assert not connection.permits_traversal
            assert garden.recovery_contract == "manual-reposition-or-clear-obstruction"
            assert any(
                placement.object_id == "garden.content.access-blockage"
                for placement in garden.placements
            )
    assert clear_seen and blocked_seen
