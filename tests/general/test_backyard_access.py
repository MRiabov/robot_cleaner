"""O6 backyard objects, access outcomes, and exclusion coverage."""

from __future__ import annotations

from robot_cleaner.domain.navigation import Point2D, Polygon2D
from robot_cleaner.domain.procedural_environment import SceneObjectKind
from robot_cleaner.domain.residential_access import (
    AccessRouteMode,
    AccessRouteReason,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)


def test_o6_scene_contains_every_named_backyard_object_family() -> None:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert {
        "access.side-passage",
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


def test_o6_seeded_geometry_produces_nominal_and_recovery_route_outcomes() -> None:
    routes = tuple(
        next(
            item
            for item in ResidentialSceneGenerator()
            .generate(seed, "dublin-raised-basement-terrace")
            .access_plan.routes
            if item.route_id == "route.rear.access"
        )
        for seed in range(24)
    )

    assert AccessRouteMode.FORWARD in {item.mode for item in routes}
    assert AccessRouteMode.NO_TURNAROUND in {item.mode for item in routes}
    assert AccessRouteMode.REVERSE_ONLY in {item.mode for item in routes}
    assert AccessRouteMode.BLOCKED in {item.mode for item in routes}
    assert AccessRouteReason.OBSTACLE_BLOCKED in {item.reason for item in routes}
    assert AccessRouteReason.SPLIT_LEVEL_BLOCKED in {item.reason for item in routes}
    assert all(item.safe_completion_pose_included for item in routes)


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
    assert passage.geometry.size_x_m <= 0.05
    assert route.mode is AccessRouteMode.BLOCKED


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
