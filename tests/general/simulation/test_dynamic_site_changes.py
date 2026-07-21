from robot_cleaner.simulation.environment.residential.dynamic_site import (
    replan_route_after_dynamic_change,
    translated_object_footprint,
)
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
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

    replanned = replan_route_after_dynamic_change(
        route,
        scene.stay_region,
        scene.no_go_regions,
        obstacle,
    )

    assert replanned is not None
    assert replanned.route_id == route.route_id
    assert replanned.points != route.points
    assert replanned.points[0] == route.points[0]
    assert replanned.points[-1] == route.points[-1]


def test_dynamic_change_is_byte_stable_for_same_seed() -> None:
    generator = ResidentialSceneGenerator()

    first = generator.generate(40, "tralee-bungalow-estate")
    replay = generator.generate(40, "tralee-bungalow-estate")

    assert replay.task_truth.dynamic_site_changes == (
        first.task_truth.dynamic_site_changes
    )
