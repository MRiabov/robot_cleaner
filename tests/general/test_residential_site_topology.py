"""Acceptance coverage for M8 SITE-2 residential site topology sampling."""

from __future__ import annotations

import pytest

from robot_cleaner.domain.navigation import Point2D, Polygon2D
from robot_cleaner.domain.procedural_environment import (
    ResidentialSceneSpec,
    SceneObjectKind,
)
from robot_cleaner.domain.residential_topology import (
    SettlementFamily,
    sample_residential_topology,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)

_FAMILY_PROFILES: tuple[tuple[SettlementFamily, str], ...] = (
    (SettlementFamily.TERRACE, "dublin-raised-basement-terrace"),
    (SettlementFamily.SEMI_DETACHED, "tralee-wide-gated-semi"),
    (SettlementFamily.DETACHED, "dublin-mixed-lawn-drive-row"),
    (SettlementFamily.BUNGALOW, "tralee-multi-glazed-bungalow"),
)


def _contains(point: Point2D, polygon: Polygon2D) -> bool:
    """Return whether a point is inside a convex topology rectangle."""
    xs = tuple(vertex.x_m for vertex in polygon.vertices)
    ys = tuple(vertex.y_m for vertex in polygon.vertices)
    return min(xs) <= point.x_m <= max(xs) and min(ys) <= point.y_m <= max(ys)


@pytest.mark.parametrize("seed", range(100))
@pytest.mark.parametrize(("family", "profile_id"), _FAMILY_PROFILES)
def test_one_hundred_generated_scenes_per_settlement_family_are_valid(
    family: SettlementFamily, profile_id: str, seed: int
) -> None:
    """Every accepted seed passes complete fail-closed scene validation."""
    scene = ResidentialSceneGenerator().generate(seed, profile_id)
    assert scene.topology is not None
    assert scene.topology.settlement_family is family


@pytest.mark.parametrize(("family", "profile_id"), _FAMILY_PROFILES)
def test_one_hundred_topology_samples_vary_every_axis(
    family: SettlementFamily, profile_id: str
) -> None:
    """Each supported family exercises real, independent topology choices."""
    topologies = tuple(
        sample_residential_topology(seed, family, profile_id) for seed in range(100)
    )

    # ResidentialSceneGenerator.generate() has already run the complete
    # fail-closed validator for each scene; avoid a second full validation pass
    # over the expanded O5/O6 object portfolio.
    assert {topology.settlement_family for topology in topologies} == {family}
    for axis in (
        "lot_width_m",
        "lot_depth_m",
        "front_setback_m",
        "corner_condition",
        "road_width_m",
        "footpath_width_m",
        "verge_width_m",
        "kerb_width_m",
        "neighbour_west_offset_m",
        "neighbour_east_offset_m",
        "boundary_variant",
        "drive_variant",
        "gate_variant",
    ):
        assert len({getattr(topology, axis) for topology in topologies}) > 1, axis


@pytest.mark.parametrize(("family", "profile_id"), _FAMILY_PROFILES)
def test_generated_authority_and_neighbour_outputs_vary(
    family: SettlementFamily, profile_id: str
) -> None:
    """Generated authority polygons and neighbour shells vary with the sample."""
    scenes: tuple[ResidentialSceneSpec, ...] = tuple(
        ResidentialSceneGenerator().generate(seed, profile_id) for seed in range(5)
    )
    lot_signatures = {
        tuple((vertex.x_m, vertex.y_m) for vertex in scene.active_lot.vertices)
        for scene in scenes
    }
    stay_signatures = {
        tuple((vertex.x_m, vertex.y_m) for vertex in scene.stay_region.vertices)
        for scene in scenes
    }
    no_go_signatures = {
        tuple(
            tuple((vertex.x_m, vertex.y_m) for vertex in region.vertices)
            for region in scene.no_go_regions
        )
        for scene in scenes
    }
    approach_signatures = {
        tuple((pose.position.x_m, pose.position.y_m) for pose in scene.approach_poses)
        for scene in scenes
    }
    neighbour_signatures = {
        tuple(
            (item.semantic_id, item.geometry.center_x_m, item.geometry.center_y_m)
            for item in scene.objects
            if item.owner == "neighbour"
        )
        for scene in scenes
    }
    assert all(
        len(signatures) > 1
        for signatures in (
            lot_signatures,
            stay_signatures,
            no_go_signatures,
            approach_signatures,
            neighbour_signatures,
        )
    )


def test_topology_sampling_is_deterministic_without_reusing_site_signatures() -> None:
    """A seed is reproducible, while different seeds produce distinct sites."""
    first = sample_residential_topology(17, SettlementFamily.TERRACE, "terrace")
    assert first == sample_residential_topology(17, SettlementFamily.TERRACE, "terrace")
    signatures = {
        (
            topology.lot_width_m,
            topology.lot_depth_m,
            topology.house_translation,
            topology.front_setback_m,
            topology.corner_condition,
            topology.road_width_m,
            topology.footpath_width_m,
            topology.verge_width_m,
            topology.kerb_width_m,
            topology.neighbour_west_offset_m,
            topology.neighbour_east_offset_m,
            topology.boundary_variant,
            topology.drive_variant,
            topology.gate_variant,
        )
        for seed in range(100)
        for topology in (
            sample_residential_topology(seed, SettlementFamily.TERRACE, "terrace"),
        )
    }
    assert len(signatures) > 1


@pytest.mark.parametrize("seed_start", range(0, 100, 25))
@pytest.mark.parametrize(("_family", "profile_id"), _FAMILY_PROFILES)
def test_public_and_neighbour_context_never_enters_autonomous_authority_or_targets(
    _family: SettlementFamily, profile_id: str, seed_start: int
) -> None:
    """Road, footpath, and adjacent properties remain context, never work targets."""
    generator = ResidentialSceneGenerator()
    for seed in range(seed_start, seed_start + 25):
        scene = generator.generate(seed, profile_id)
        by_id = {item.semantic_id: item for item in scene.objects}
        assert {"site.road", "site.footpath", "site.kerb"} <= by_id.keys()
        assert by_id["site.road"].owner == "public"
        assert by_id["site.footpath"].owner == "public"
        assert any(item.owner == "neighbour" for item in scene.objects)
        assert all(
            item.owner == "customer"
            for item in scene.objects
            if item.kind is SceneObjectKind.PANE
        )
        for item in scene.objects:
            if item.owner not in {"public", "neighbour"}:
                continue
            assert not _contains(
                Point2D(x_m=item.geometry.center_x_m, y_m=item.geometry.center_y_m),
                scene.stay_region,
            ), item.semantic_id
