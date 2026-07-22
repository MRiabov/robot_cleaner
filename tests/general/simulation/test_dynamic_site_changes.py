import pytest

from robot_cleaner.scene.model.residential.environment import (
    DynamicSiteEventFamily,
    InteractionRole,
)
from robot_cleaner.simulation.environment.residential.dynamic_site import (
    replan_route_after_dynamic_change,
    static_route_obstacles_after_change,
    translated_object_footprint,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    route_centerline_is_valid,
    route_region_clearance,
)
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    RESET_ENVELOPE_RADIUS_M,
)


def test_authored_dynamic_change_invalidates_and_replans_exact_route() -> None:
    scene = ResidentialSceneGenerator().generate(
        100004, "dublin-raised-basement-terrace"
    )
    event = scene.task_truth.dynamic_site_changes[0]
    affected = next(
        item
        for item in scene.objects
        if item.semantic_id == event.affected_object_ids[0]
    )
    route = next(
        item
        for item in scene.access_plan.routes
        if item.route_id == event.invalidated_route_ids[0]
    )
    obstacle = translated_object_footprint(affected, event.target_position)
    static_obstacles = static_route_obstacles_after_change(
        scene.objects,
        event.affected_object_ids,
        scene.stay_region,
        route,
    )

    replanned = replan_route_after_dynamic_change(
        route,
        scene.stay_region,
        scene.no_go_regions,
        obstacle,
        static_obstacles=static_obstacles,
    )

    assert replanned is not None
    assert static_obstacles
    assert replanned.route_id == route.route_id
    assert replanned.points != route.points
    assert replanned.points[0] == route.points[0]
    assert replanned.points[-1] == route.points[-1]
    assert route_centerline_is_valid(
        replanned.points,
        scene.stay_region,
        (*scene.no_go_regions, *static_obstacles, obstacle),
    )
    assert (
        route_region_clearance(
            replanned.points,
            scene.stay_region,
            (*scene.no_go_regions, *static_obstacles, obstacle),
        )
        >= RESET_ENVELOPE_RADIUS_M + 0.12
    )


def test_dynamic_change_is_byte_stable_for_same_seed() -> None:
    generator = ResidentialSceneGenerator()

    first = generator.generate(40, "tralee-bungalow-estate")
    replay = generator.generate(40, "tralee-bungalow-estate")

    assert replay.task_truth.dynamic_site_changes == (
        first.task_truth.dynamic_site_changes
    )


@pytest.mark.parametrize(
    ("seed", "profile_id", "family", "semantic_id"),
    (
        (
            100032,
            "dublin-raised-basement-terrace",
            DynamicSiteEventFamily.MOVABLE_OBJECT,
            "front.clutter.bicycle",
        ),
        (
            100204,
            "tralee-wide-gated-semi",
            DynamicSiteEventFamily.VEHICLE,
            "vehicle.customer",
        ),
        (
            100040,
            "dublin-raised-basement-terrace",
            DynamicSiteEventFamily.VEGETATION,
            "vegetation.windfall-branch",
        ),
    ),
)
def test_dynamic_change_families_are_authored_only_as_movable_runtime_entities(
    seed: int,
    profile_id: str,
    family: DynamicSiteEventFamily,
    semantic_id: str,
) -> None:
    scene = ResidentialSceneGenerator().generate(
        seed,
        profile_id,
        require_heightfield_support=True,
    )

    event = scene.task_truth.dynamic_site_changes[0]
    affected = next(
        item for item in scene.objects if item.semantic_id in event.affected_object_ids
    )

    assert event.event_family is family
    assert affected.semantic_id == semantic_id
    assert affected.interaction_role is InteractionRole.DYNAMIC_RIGID
