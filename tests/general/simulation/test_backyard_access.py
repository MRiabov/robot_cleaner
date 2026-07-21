"""O6 backyard objects, access outcomes, and exclusion coverage."""

from __future__ import annotations

import pytest

from robot_cleaner.contracts.jobs.navigation import Point2D, Polygon2D
from robot_cleaner.scene.model.residential.access import (
    AccessRouteMode,
    AccessRouteReason,
    BackyardAccessProtection,
    BackyardAccessSide,
)
from robot_cleaner.scene.model.residential.environment import SceneObjectKind
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)


def test_o6_scene_contains_every_named_backyard_object_family() -> None:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert {
        "access.side-passage",
        "access.rear-door-landing",
        "boundary.rear.fence.panel.1",
        "boundary.rear.fence.post.1",
        "access.side-passage.protrusion",
        "garden.deck.paving-slab.1",
        "garden.deck.access-step",
        "rear.shed.wall.front",
        "rear.shed.door",
        "rear.greenhouse.frame.post.north-east",
        "rear.greenhouse.glazing.front",
        "rear.pergola.post.south-west",
        "garden.raised-bed.1",
        "rear.clothesline.line.2",
        "rear.storage-box",
        "rear.compost-bin",
        "rear.utility.tap",
        "rear.utility.hose-source-anchor",
        "garden.water-exclusion.edge.front",
    } <= set(by_id)
    assert by_id["rear.pergola.post.south-west"].kind is SceneObjectKind.PERGOLA
    assert by_id["garden.raised-bed.1"].kind is SceneObjectKind.RAISED_BED
    assert by_id["rear.utility.tap"].kind is SceneObjectKind.WATER_SOURCE
    assert by_id["rear.greenhouse.glazing.front"].kind is SceneObjectKind.GREENHOUSE
    assert by_id["rear.greenhouse.glazing.front"].protected


def test_o6_rear_door_connects_to_deck_and_closed_rear_boundary() -> None:
    scene = ResidentialSceneGenerator().generate(16, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}
    threshold = by_id[
        "rear.extension.wall.garden-facing.door.1.threshold"
    ].geometry.world_bounds
    extension = by_id["rear.extension"].geometry.world_bounds
    landing = by_id["access.rear-door-landing"].geometry.world_bounds
    deck = by_id["garden.deck"].geometry.world_bounds
    rear_panels = tuple(
        item.geometry.world_bounds
        for item in scene.objects
        if item.semantic_id.startswith("boundary.rear.fence.panel.")
    )
    lot_x = tuple(point.x_m for point in scene.active_lot.vertices)
    lot_y = tuple(point.y_m for point in scene.active_lot.vertices)

    assert landing.minimum.x_m <= threshold.minimum.x_m
    assert landing.maximum.x_m >= threshold.maximum.x_m
    assert abs(landing.minimum.y_m - threshold.maximum.y_m) < 1e-6
    assert landing.maximum.y_m >= deck.minimum.y_m
    door_center_x_m = (threshold.minimum.x_m + threshold.maximum.x_m) / 2.0
    assert deck.minimum.x_m <= door_center_x_m <= deck.maximum.x_m
    assert deck.minimum.y_m >= extension.maximum.y_m
    rear_access_surfaces = (
        by_id["access.rear-door-landing"].geometry,
        by_id["garden.deck"].geometry,
    )
    assert all(
        not any(
            clutter.geometry.overlaps_xy(surface) for surface in rear_access_surfaces
        )
        for clutter in scene.objects
        if clutter.semantic_id.startswith("clutter.")
    )
    assert rear_panels
    assert min(panel.minimum.x_m for panel in rear_panels) <= min(lot_x) + 0.20
    assert max(panel.maximum.x_m for panel in rear_panels) >= max(lot_x) - 0.20
    assert all(panel.maximum.y_m <= max(lot_y) for panel in rear_panels)


@pytest.mark.parametrize(
    ("seed", "expected_mode", "expected_reason"),
    (
        (0, AccessRouteMode.FORWARD, AccessRouteReason.VALID),
        (1, AccessRouteMode.NO_TURNAROUND, AccessRouteReason.NO_TURNAROUND),
        (2, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (3, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (4, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (5, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
        (6, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (7, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (8, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (9, AccessRouteMode.NO_TURNAROUND, AccessRouteReason.NO_TURNAROUND),
        (10, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (11, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
        (12, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (13, AccessRouteMode.NO_TURNAROUND, AccessRouteReason.NO_TURNAROUND),
        (14, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (15, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (16, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (17, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
        (18, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (19, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (20, AccessRouteMode.FORWARD, AccessRouteReason.VALID),
        (21, AccessRouteMode.NO_TURNAROUND, AccessRouteReason.NO_TURNAROUND),
        (22, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (23, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
    ),
)
def test_o6_seeded_geometry_produces_expected_route_outcome(
    seed: int,
    expected_mode: AccessRouteMode,
    expected_reason: AccessRouteReason,
) -> None:
    route = next(
        item
        for item in ResidentialSceneGenerator()
        .generate(seed, "dublin-raised-basement-terrace", frontage_grade_deg=0.0)
        .access_plan.routes
        if item.route_id == "route.rear.access"
    )

    assert route.mode is expected_mode
    assert route.reason is expected_reason
    assert route.safe_completion_pose_included


def test_o6_side_utility_protrusion_is_house_mounted_and_seeded_clearance_is_real() -> (
    None
):
    narrowing = ResidentialSceneGenerator().generate(
        2, "dublin-raised-basement-terrace"
    )
    blocked = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")

    for scene in (narrowing, blocked):
        by_id = {item.semantic_id: item for item in scene.objects}
        house = by_id["house.main"].geometry.world_bounds
        passage = by_id["access.side-passage"].geometry.world_bounds
        cabinet = by_id["access.side-passage.protrusion"].geometry.world_bounds
        on_west = "west" in by_id["access.side-passage"].tags
        attachment_gap_m = (
            abs(cabinet.maximum.x_m - house.minimum.x_m)
            if on_west
            else abs(cabinet.minimum.x_m - house.maximum.x_m)
        )
        clear_width_m = (
            cabinet.minimum.x_m - passage.minimum.x_m
            if on_west
            else passage.maximum.x_m - cabinet.maximum.x_m
        )

        assert attachment_gap_m < 1e-6
        if scene.seed == 2:
            assert clear_width_m >= 0.9
        else:
            assert clear_width_m < 0.42


def test_o6_topology_blocked_strip_does_not_fabricate_out_of_lot_obstacle() -> None:
    scene = ResidentialSceneGenerator().generate(
        100467,
        "tralee-multi-glazed-bungalow",
        require_heightfield_support=True,
    )

    by_id = {item.semantic_id: item for item in scene.objects}
    passage = by_id["access.side-passage"]
    assert "blocked-strip-evidence" in passage.tags
    assert "access.side-passage.protrusion" not in by_id
    assert not scene.access_plan.backyard_accesses


def test_o6_every_added_object_has_owner_and_support_evidence() -> None:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    assert scene.garden is not None
    placed = {item.semantic_id for item in scene.garden.placements}
    owned_prefixes = (
        "access.",
        "boundary.",
        "garden.bed",
        "garden.deck",
        "garden.lawn",
        "garden.lightwell",
        "garden.planter.front",
        "garden.raised-bed",
        "garden.water-exclusion",
        "rear.shed",
        "rear.greenhouse",
        "rear.pergola",
        "rear.clothesline",
        "rear.storage-box",
        "rear.compost-bin",
        "rear.utility",
    )
    expected = {
        item.semantic_id
        for item in scene.objects
        if item.semantic_id.startswith(owned_prefixes)
    }

    assert expected <= placed


def test_o6_water_feature_is_physical_and_in_deterministic_no_go_truth() -> None:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    water = next(
        item for item in scene.objects if item.semantic_id == "garden.water-exclusion"
    )
    centre = Point2D(
        x_m=water.geometry.center_x_m,
        y_m=water.geometry.center_y_m,
    )

    assert water.protected
    assert any(_inside(centre, polygon) for polygon in scene.no_go_regions)


def test_o6_party_wall_records_blocked_strip_without_leaving_customer_lot() -> None:
    scene = ResidentialSceneGenerator().generate(16, "tralee-multi-glazed-bungalow")
    passage = next(
        item for item in scene.objects if item.semantic_id == "access.side-passage"
    )
    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == "route.rear.access"
    )
    lot_x = tuple(point.x_m for point in scene.active_lot.vertices)
    bounds = passage.geometry.world_bounds

    assert min(lot_x) <= bounds.minimum.x_m <= bounds.maximum.x_m <= max(lot_x)
    assert "blocked-strip-evidence" in passage.tags
    assert not any(
        item.semantic_id.startswith("access.side-gate") for item in scene.objects
    )
    assert passage.geometry.size_x_m <= 0.05
    assert route.mode is AccessRouteMode.BLOCKED
    assert scene.access_plan.backyard_accesses == ()
    assert scene.access_plan.usable_backyard_access_count == 0
    assert scene.operable_gate_states == ()
    rear_pane_ids = {
        surface.pane_id
        for surface in scene.pane_surfaces
        if surface.approach_vector.y_m > 0.5
    }
    assert rear_pane_ids
    assert rear_pane_ids.isdisjoint(scene.task_truth.target_pane_ids)


def test_o6_access_count_and_gate_protection_are_independent() -> None:
    no_access = ResidentialSceneGenerator().generate(16, "tralee-multi-glazed-bungalow")
    one_gated = ResidentialSceneGenerator().generate(
        0, "dublin-raised-basement-terrace"
    )
    two_gated = ResidentialSceneGenerator().generate(
        2, "dublin-raised-basement-terrace"
    )
    two_open = ResidentialSceneGenerator().generate(0, "tralee-mature-tree-gravel")
    rural_two_gated = ResidentialSceneGenerator().generate(
        1, "tralee-mature-tree-gravel"
    )

    assert len(no_access.access_plan.backyard_accesses) == 0
    assert len(one_gated.access_plan.backyard_accesses) == 1
    assert len(two_gated.access_plan.backyard_accesses) == 2
    assert {item.side for item in two_gated.access_plan.backyard_accesses} == {
        BackyardAccessSide.WEST,
        BackyardAccessSide.EAST,
    }
    assert all(
        item.protection is BackyardAccessProtection.GATED and item.gate_id is not None
        for item in two_gated.access_plan.backyard_accesses
    )
    assert len(two_gated.operable_gate_states) == 2
    assert all(
        item.protection is BackyardAccessProtection.OPEN and item.gate_id is None
        for item in two_open.access_plan.backyard_accesses
    )
    assert two_open.operable_gate_states == ()
    assert all(
        item.protection is BackyardAccessProtection.GATED
        for item in rural_two_gated.access_plan.backyard_accesses
    )
    assert len(rural_two_gated.operable_gate_states) == 2


def test_o6_party_wall_boundary_segments_stop_at_the_house() -> None:
    scene = ResidentialSceneGenerator().generate(16, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}
    house = by_id["house.main"].geometry.world_bounds
    side_segments = tuple(
        item.geometry.world_bounds
        for item in scene.objects
        if item.semantic_id
        in {
            "boundary.east.front-wall",
            "boundary.east.wall",
            "boundary.west.front-wall",
            "boundary.west.rear-wall",
        }
    )

    assert len(side_segments) == 4
    assert all(
        segment.maximum.y_m <= house.minimum.y_m
        or segment.minimum.y_m >= house.maximum.y_m
        for segment in side_segments
    )


def _inside(point: Point2D, polygon: Polygon2D) -> bool:
    crossings = 0
    for first, second in zip(
        polygon.vertices, (*polygon.vertices[1:], polygon.vertices[0])
    ):
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            x_at_y = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m <= x_at_y:
                crossings += 1
    return crossings % 2 == 1
