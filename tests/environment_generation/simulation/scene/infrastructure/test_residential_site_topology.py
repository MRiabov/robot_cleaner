"""Acceptance coverage for M8 SITE-2 residential site topology sampling."""

from __future__ import annotations

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.scene.features.front_garden.garden_models import (
    GardenConnectionType,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    REAR_GARDEN_DEPTHS_M,
    REAR_GARDEN_FRONT_LOCAL_Y_M,
    REAR_LOT_INSET_M,
    SettlementFamily,
    sample_residential_topology,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectType

_FAMILY_PROFILES: tuple[tuple[SettlementFamily, str], ...] = (
    (SettlementFamily.TERRACE, "dublin-raised-basement-terrace"),
    (SettlementFamily.SEMI_DETACHED, "tralee-wide-gated-semi"),
    (SettlementFamily.DETACHED, "dublin-mixed-lawn-drive-row"),
    (SettlementFamily.BUNGALOW, "tralee-multi-glazed-bungalow"),
)
_SEED_BATCH_SIZE = 5
_EXPECTED_GARDEN_REGION_IDS = {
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
    "job-site",
}


def _contains(point: Point2D, polygon: Polygon2D) -> bool:
    """Return whether a point is inside a convex topology rectangle."""
    xs = tuple(vertex.x_m for vertex in polygon.vertices)
    ys = tuple(vertex.y_m for vertex in polygon.vertices)
    return min(xs) <= point.x_m <= max(xs) and min(ys) <= point.y_m <= max(ys)


def _assert_portfolio_contracts(
    scene: ResidentialSceneSpec,
    *,
    family: SettlementFamily,
    profile_id: str,
    seed: int,
) -> None:
    """Check topology, authority, and garden evidence for one generated scene."""
    case = f"profile={profile_id} seed={seed}"
    assert scene.topology is not None, case
    assert scene.topology.settlement_family is family, case

    by_id = {item.semantic_id: item for item in scene.objects}
    assert {"job_site.road", "job_site.footpath", "job_site.kerb"} <= by_id.keys(), case
    assert by_id["job_site.road"].owner == "public", case
    assert by_id["job_site.footpath"].owner == "public", case
    assert any(item.owner == "neighbour" for item in scene.objects), case
    assert all(
        item.owner == "property_owner"
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
    ), case
    for item in scene.objects:
        if item.owner not in {"public", "neighbour"}:
            continue
        assert not _contains(
            Point2D(x_m=item.geometry.center_x_m, y_m=item.geometry.center_y_m),
            scene.stay_region,
        ), f"{case} object={item.semantic_id}"

    assert scene.garden is not None, case
    garden = scene.garden
    garden.validate_placement_ownership()
    expected_region_ids = set(_EXPECTED_GARDEN_REGION_IDS)
    if any(
        placement.semantic_id == "access.side-gate" for placement in garden.placements
    ):
        expected_region_ids.add("garden.side-gate")
    assert expected_region_ids == {
        region.region_id for region in garden.regions.regions
    }, case
    assert all(
        placement.connection_type is not GardenConnectionType.BLOCKED
        or placement.deliberately_blocks_access
        for placement in garden.placements
    ), case


def _assert_authority_outputs_vary(
    scenes: tuple[ResidentialSceneSpec, ...], *, profile_id: str
) -> None:
    signatures = (
        {
            tuple((vertex.x_m, vertex.y_m) for vertex in scene.active_lot.vertices)
            for scene in scenes
        },
        {
            tuple((vertex.x_m, vertex.y_m) for vertex in scene.stay_region.vertices)
            for scene in scenes
        },
        {
            tuple(
                tuple((vertex.x_m, vertex.y_m) for vertex in region.vertices)
                for region in scene.no_go_regions
            )
            for scene in scenes
        },
        {
            tuple(
                (pose.position.x_m, pose.position.y_m) for pose in scene.approach_poses
            )
            for scene in scenes
        },
        {
            tuple(
                (item.semantic_id, item.geometry.center_x_m, item.geometry.center_y_m)
                for item in scene.objects
                if item.owner == "neighbour"
            )
            for scene in scenes
        },
    )
    assert all(len(values) > 1 for values in signatures), (
        f"profile={profile_id} seeds=0-{_SEED_BATCH_SIZE - 1}"
    )


@pytest.mark.parametrize("seed_start", range(0, 100, _SEED_BATCH_SIZE))
@pytest.mark.parametrize(("family", "profile_id"), _FAMILY_PROFILES)
def test_generated_scene_portfolio_satisfies_topology_authority_and_garden_contracts(
    family: SettlementFamily,
    profile_id: str,
    seed_start: int,
) -> None:
    """Every seed in the required family sweep satisfies the complete contract."""
    generator = ResidentialSceneGenerator()
    scenes: list[ResidentialSceneSpec] = []
    for seed in range(seed_start, seed_start + _SEED_BATCH_SIZE):
        try:
            scene = generator.generate(seed, profile_id)
            scenes.append(scene)
            _assert_portfolio_contracts(
                scene,
                family=family,
                profile_id=profile_id,
                seed=seed,
            )
        except Exception as error:
            pytest.fail(
                f"profile={profile_id} seed={seed}: {error}",
                pytrace=True,
            )
    if seed_start == 0:
        _assert_authority_outputs_vary(tuple(scenes), profile_id=profile_id)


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
        "job_site_edge_variant",
        "drive_variant",
        "gate_variant",
    ):
        assert len({getattr(topology, axis) for topology in topologies}) > 1, axis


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
            topology.job_site_edge_variant,
            topology.drive_variant,
            topology.gate_variant,
        )
        for seed in range(100)
        for topology in (
            sample_residential_topology(seed, SettlementFamily.TERRACE, "terrace"),
        )
    }
    assert len(signatures) > 1


def test_rear_garden_depth_ranges_from_a_short_yard_to_a_long_plot() -> None:
    """The sampled rear garden is an Irish-scale garden, not a fixed strip."""
    topologies = tuple(
        sample_residential_topology(seed, SettlementFamily.BUNGALOW, "glazed-bungalow")
        for seed in range(200)
    )
    gardens = tuple(
        topology.lot_depth_m
        - topology.house_translation.y_m
        - REAR_GARDEN_FRONT_LOCAL_Y_M
        - REAR_LOT_INSET_M
        for topology in topologies
    )

    assert min(gardens) == pytest.approx(REAR_GARDEN_DEPTHS_M[0])
    assert max(gardens) == pytest.approx(REAR_GARDEN_DEPTHS_M[-1])
    # Most gardens sit in the 1.5-3x garden depth ratio range the review named,
    # with a long tail.
    sampled = tuple(round(garden, 6) for garden in gardens)
    assert sum(7.0 <= garden <= 13.0 for garden in sampled) / len(sampled) > 0.6
    assert sum(garden >= 30.0 for garden in sampled) >= 20
    assert set(sampled) == set(REAR_GARDEN_DEPTHS_M)
