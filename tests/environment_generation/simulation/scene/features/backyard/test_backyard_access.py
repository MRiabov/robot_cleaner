"""O6 backyard objects, access outcomes, and exclusion coverage."""

from __future__ import annotations

from math import radians, sin

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    Point2D,
    Polygon2D,
)
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    AccessRouteMode,
    AccessRouteReason,
    BackyardAccessProtection,
    BackyardAccessSide,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import SceneObjectType


def test_o6_scene_contains_every_named_backyard_object_family() -> None:
    scene = ResidentialSceneGenerator().generate(7, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert {
        "access.side-passage",
        "access.rear-door-landing",
        "job_site_edge.rear.fence.panel.1",
        "job_site_edge.rear.fence.post.1",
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
    assert (
        by_id["rear.pergola.post.south-west"].scene_object_type
        is SceneObjectType.PERGOLA
    )
    assert by_id["garden.raised-bed.1"].scene_object_type is SceneObjectType.RAISED_BED
    assert by_id["rear.utility.tap"].scene_object_type is SceneObjectType.WATER_SOURCE
    assert (
        by_id["rear.greenhouse.glazing.front"].scene_object_type
        is SceneObjectType.GREENHOUSE
    )
    assert by_id["rear.greenhouse.glazing.front"].protected


def test_o6_greenhouse_glazing_is_framed_from_base_to_ridge() -> None:
    scene = ResidentialSceneGenerator().generate(
        1944685605, "tralee-multi-glazed-bungalow"
    )
    by_id = {item.semantic_id: item for item in scene.objects}

    def bounds(identifier: str) -> Bounds3D:
        return by_id[identifier].geometry.world_frame_bounds

    base = bounds("rear.greenhouse")
    walls = tuple(
        bounds(f"rear.greenhouse.glazing.{side}")
        for side in ("front", "rear", "west", "east")
    )
    eaves = tuple(
        bounds(f"rear.greenhouse.frame.{member}")
        for member in ("eave.west", "eave.east", "wall-plate.front", "wall-plate.rear")
    )
    roof = tuple(bounds(f"rear.greenhouse.roof.{side}") for side in ("west", "east"))
    ridge = bounds("rear.greenhouse.frame.ridge")

    # The glazing starts on the base and stops at the eave rail: an open skirt or
    # a slot under the roof shows through the wall as a line.
    assert all(wall.minimum.z_m == pytest.approx(base.maximum.z_m) for wall in walls)
    eave_z_m = max(wall.maximum.z_m for wall in walls)
    assert all(eave.minimum.z_m <= eave_z_m <= eave.maximum.z_m for eave in eaves)
    # The roof sits on that rail and its two panes meet under the ridge cap, so
    # a reviewer sees a roof instead of an open tub.
    assert all(roof_pane.minimum.z_m <= eave_z_m for roof_pane in roof)
    assert ridge.minimum.x_m <= roof[0].maximum.x_m + 0.05
    assert roof[1].minimum.x_m <= ridge.maximum.x_m + 0.05
    assert ridge.maximum.z_m >= max(roof_pane.maximum.z_m for roof_pane in roof)
    # The roof rises to the ridge: the end nearest the centre is the high one.
    ridge_centre_x_m = (ridge.minimum.x_m + ridge.maximum.x_m) / 2.0
    for side in ("west", "east"):
        geometry = by_id[f"rear.greenhouse.roof.{side}"].geometry
        assert isinstance(geometry, BoxGeometry)
        outer_end = -1.0 if geometry.center_x_m < ridge_centre_x_m else 1.0
        inner_z_m = geometry.center_z_m - (-outer_end) * geometry.size_x_m / 2.0 * sin(
            radians(geometry.pitch_deg)
        )
        outer_z_m = geometry.center_z_m - outer_end * geometry.size_x_m / 2.0 * sin(
            radians(geometry.pitch_deg)
        )
        assert inner_z_m > outer_z_m
    assert "greenhouse-frame" in by_id["rear.greenhouse.frame.ridge"].tags


def test_o6_rear_garden_dress_stands_clear_of_the_attached_structures() -> None:
    """The pergola and clothesline are placed in the garden after the extension."""
    for seed, profile_id in (
        (1944685605, "tralee-multi-glazed-bungalow"),
        (2, "dublin-raised-basement-terrace"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        reserved = [
            item.geometry.world_frame_bounds
            for item in scene.objects
            if item.semantic_id in {"rear.extension", "house.conservatory.foundation"}
        ]
        dress = [
            item
            for item in scene.objects
            if item.semantic_id.startswith(("rear.pergola.", "rear.clothesline."))
        ]

        assert reserved and dress
        for item in dress:
            bounds = item.geometry.world_frame_bounds
            for zone in reserved:
                assert not (
                    min(bounds.maximum.x_m, zone.maximum.x_m)
                    > max(bounds.minimum.x_m, zone.minimum.x_m)
                    and min(bounds.maximum.y_m, zone.maximum.y_m)
                    > max(bounds.minimum.y_m, zone.minimum.y_m)
                ), f"{item.semantic_id} stands inside the rear attachment"


def test_o6_rear_door_connects_to_deck_and_closed_rear_boundary() -> None:
    scene = ResidentialSceneGenerator().generate(16, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}
    threshold = by_id[
        "rear.extension.wall.garden-facing.door.1.threshold"
    ].geometry.world_frame_bounds
    extension = by_id["rear.extension"].geometry.world_frame_bounds
    landing = by_id["access.rear-door-landing"].geometry.world_frame_bounds
    deck = by_id["garden.deck"].geometry.world_frame_bounds
    rear_panels = tuple(
        item.geometry.world_frame_bounds
        for item in scene.objects
        if item.semantic_id.startswith("job_site_edge.rear.fence.panel.")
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
        (2, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (3, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (4, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (5, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
        (6, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (7, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (8, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (9, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (10, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (11, AccessRouteMode.BLOCKED, AccessRouteReason.SPLIT_LEVEL_BLOCKED),
        (12, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (13, AccessRouteMode.NO_TURNAROUND, AccessRouteReason.NO_TURNAROUND),
        (14, AccessRouteMode.REVERSE_ONLY, AccessRouteReason.NARROW_PASSAGE),
        (15, AccessRouteMode.BLOCKED, AccessRouteReason.OBSTACLE_BLOCKED),
        (16, AccessRouteMode.FORWARD, AccessRouteReason.VALID),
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
        .generate(seed, "dublin-raised-basement-terrace")
        .access_plan.routes
        if item.route_id == "route.rear.access"
    )

    assert route.mode is expected_mode
    assert route.reason is expected_reason
    assert route.safe_job_completion_pose_included


def test_o6_side_utility_protrusion_is_house_mounted_and_seeded_clearance_is_real() -> (
    None
):
    narrowing = ResidentialSceneGenerator().generate(
        2, "dublin-raised-basement-terrace"
    )
    blocked = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")

    for scene in (narrowing, blocked):
        by_id = {item.semantic_id: item for item in scene.objects}
        house = by_id["house.main"].geometry.world_frame_bounds
        passage = by_id["access.side-passage"].geometry.world_frame_bounds
        cabinet = by_id["access.side-passage.protrusion"].geometry.world_frame_bounds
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
            assert clear_width_m >= 0.9 - 1e-9
        else:
            assert clear_width_m < 0.42


def test_o6_every_added_object_has_owner_and_support_evidence() -> None:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    assert scene.garden is not None
    placed = {item.semantic_id for item in scene.garden.placements}
    owned_prefixes = (
        "access.",
        "job_site_edge.",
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


def test_o6_party_wall_does_not_put_access_or_boundary_inside_the_neighbour() -> None:
    """An attached house keeps access off the party wall but closes its garden.

    The overlapping west strip belongs to the adjoining house, so no side
    passage or gate may use it.  The garden still has to close on that side:
    the west wall sits on the party wall, in the front and rear gardens, and
    stops at the house faces.
    """
    scene = ResidentialSceneGenerator().generate(13, "dublin-reference-09")
    by_id = {item.semantic_id: item for item in scene.objects}
    assert scene.topology is not None

    assert not any(
        item.semantic_id.startswith("access.side-passage") and "west" in item.tags
        for item in scene.objects
    )
    assert not any(
        item.semantic_id.startswith("access.side-gate.secondary")
        for item in scene.objects
    )
    house = by_id["house.main"].geometry.world_frame_bounds
    west_walls = tuple(
        by_id[semantic_id].geometry.world_frame_bounds
        for semantic_id in (
            "job_site_edge.west.front-wall",
            "job_site_edge.west.rear-wall",
        )
        if semantic_id in by_id
    )
    assert len(west_walls) == 2
    for wall in west_walls:
        assert wall.minimum.x_m == pytest.approx(house.minimum.x_m)
        assert (
            wall.maximum.y_m <= house.minimum.y_m
            or wall.minimum.y_m >= house.maximum.y_m
        )
    assert "job_site_edge.west.front-wall.coping" in by_id
    assert scene.topology.lot_origin.x_m == pytest.approx(house.minimum.x_m)
    # The east side is the only remaining access.
    assert scene.access_plan.backyard_accesses
    assert {item.side for item in scene.access_plan.backyard_accesses} == {
        BackyardAccessSide.EAST
    }
    assert "house.party-wall.west" in by_id
    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == "route.rear.access"
    )
    assert route.mode is AccessRouteMode.NO_TURNAROUND


def test_o6_access_count_and_gate_protection_are_independent() -> None:
    no_access = ResidentialSceneGenerator().generate(13, "tralee-multi-glazed-bungalow")
    one_gated = ResidentialSceneGenerator().generate(4, "tralee-reference-07")
    two_gated = ResidentialSceneGenerator().generate(2, "dublin-mixed-lawn-drive-row")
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
    scene = ResidentialSceneGenerator().generate(13, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}
    house = by_id["house.main"].geometry.world_frame_bounds
    side_segments = tuple(
        item.geometry.world_frame_bounds
        for item in scene.objects
        if item.semantic_id
        in {
            "job_site_edge.east.front-wall",
            "job_site_edge.east.wall",
            "job_site_edge.west.front-wall",
            "job_site_edge.west.rear-wall",
        }
    )

    assert side_segments
    assert all(_plan_separated(segment, house) for segment in side_segments)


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


def _plan_separated(first: Bounds3D, second: Bounds3D) -> bool:
    """Return whether two plan footprints share no positive-area overlap."""
    return (
        first.maximum.x_m <= second.minimum.x_m
        or second.maximum.x_m <= first.minimum.x_m
        or first.maximum.y_m <= second.minimum.y_m
        or second.maximum.y_m <= first.minimum.y_m
    )


def test_o6_rear_ground_fills_the_sampled_garden_depth() -> None:
    """The rear ground reaches the rear lot inset instead of a fixed strip."""
    for seed, profile_id in (
        (435486148, "tralee-bungalow-estate"),
        (3, "tralee-reference-02"),
        (0, "tralee-reference-07"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        topology = scene.topology
        assert topology is not None
        rear_ground = next(
            item for item in scene.objects if item.semantic_id == "garden.rear-ground"
        ).geometry.world_frame_bounds
        lot_rear_y_m = topology.lot_origin.y_m + topology.lot_depth_m
        assert rear_ground.maximum.y_m <= lot_rear_y_m - 0.10
        assert rear_ground.maximum.y_m >= lot_rear_y_m - 0.40
        assert rear_ground.maximum.y_m - rear_ground.minimum.y_m >= 6.0


def test_o6_water_exclusion_and_stores_stand_clear_of_rear_structures() -> None:
    """The protected water region and the stores never intersect a structure."""
    for seed, profile_id in (
        (435486148, "tralee-bungalow-estate"),
        (3, "tralee-reference-02"),
        (0, "tralee-reference-07"),
        (801, "dublin-operable-windows"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        by_id = {item.semantic_id: item for item in scene.objects}

        greenhouses = [
            item.geometry.world_frame_bounds
            for item in scene.objects
            if item.semantic_id == "rear.greenhouse"
            or item.semantic_id.startswith("rear.greenhouse.")
        ]
        sheds = [
            item.geometry.world_frame_bounds
            for item in scene.objects
            if item.semantic_id == "rear.shed"
            or item.semantic_id.startswith("rear.shed.")
        ]
        water_region = [
            item.geometry.world_frame_bounds
            for item in scene.objects
            if item.semantic_id == "garden.water-exclusion"
            or item.semantic_id.startswith("garden.water-exclusion.edge.")
        ]
        storage = by_id["rear.storage-box"].geometry.world_frame_bounds

        assert greenhouses and sheds and water_region
        for protected in water_region:
            for structure in greenhouses:
                assert _plan_separated(protected, structure), protected
        for structure in sheds:
            assert _plan_separated(storage, structure), structure


def test_o6_rear_retaining_edge_finishes_on_the_house_corners() -> None:
    """The rear retaining edge ends on the building, not in the open garden.

    It used to run a nominal 10.4 m whichever house stood there and dead-end at
    the side-passage mouth, which review read as a wall blocking the way.
    """
    for seed, profile_id in (
        (2033054197, "dublin-reference-09"),
        (0, "tralee-multi-glazed-bungalow"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        by_id = {item.semantic_id: item for item in scene.objects}
        house = by_id["house.main"].geometry.world_frame_bounds
        edge = by_id["garden.retaining-edge"].geometry.world_frame_bounds
        passage = by_id["access.side-passage"].geometry.world_frame_bounds

        assert edge.minimum.x_m == pytest.approx(house.minimum.x_m, abs=0.02)
        assert edge.maximum.x_m == pytest.approx(house.maximum.x_m, abs=0.02)
        assert edge.minimum.y_m == pytest.approx(house.maximum.y_m, abs=0.02)
        assert edge.maximum.x_m <= passage.minimum.x_m
