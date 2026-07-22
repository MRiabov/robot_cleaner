"""Deterministic occupied-site mutation and route-invalidation contracts."""

from __future__ import annotations

from math import hypot

from robot_cleaner.contracts.jobs.navigation import Point2D, Polygon2D
from robot_cleaner.scene.model.residential.access import (
    ResidentialAccessPlan,
    ResidentialAccessRoute,
)
from robot_cleaner.scene.model.residential.environment import (
    DynamicSiteChange,
    DynamicSiteEventFamily,
    DynamicSiteMutationKind,
    DynamicSiteResponse,
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    point_in_polygon,
    route_centerline_is_valid,
    route_region_clearance,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_obstacles import (
    project_route_obstacles,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_planning import (
    plan_clear_route,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    RESET_ENVELOPE_RADIUS_M,
)

DYNAMIC_SITE_CONTRACT_REVISION = "m8-dynamic-site-v3"
_BOUNDARY_MARGIN_M = 0.12
_ROUTE_CLEARANCE_M = RESET_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M
_MINIMUM_MUTATED_LEG_M = 1.5
_MOVABLE_KINDS = frozenset(
    {
        SceneObjectKind.BICYCLE,
        SceneObjectKind.CLUTTER,
    }
)
_EVENT_FAMILIES = (
    DynamicSiteEventFamily.MOVABLE_OBJECT,
    DynamicSiteEventFamily.VEHICLE,
    DynamicSiteEventFamily.VEGETATION,
)


def compile_dynamic_site_changes(
    seed: int,
    objects: tuple[SceneObject, ...],
    access_plan: ResidentialAccessPlan,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> tuple[DynamicSiteChange, ...]:
    """Author one solvable fixed-seed route mutation when geometry permits it."""
    candidates_by_family = {
        family: tuple(
            sorted(
                (item for item in objects if _dynamic_event_family(item) is family),
                key=lambda item: item.semantic_id,
            )
        )
        for family in _EVENT_FAMILIES
    }
    routes = tuple(
        sorted(
            (route for route in access_plan.routes if route.executable),
            key=lambda route: route.route_id,
        )
    )
    family_offset = seed % len(_EVENT_FAMILIES)
    ordered_families = (
        *_EVENT_FAMILIES[family_offset:],
        *_EVENT_FAMILIES[:family_offset],
    )
    for family in ordered_families:
        for route in routes:
            for candidate in candidates_by_family[family]:
                event = _solvable_translation(
                    seed,
                    family,
                    candidate,
                    route,
                    objects,
                    stay_region,
                    no_go_regions,
                )
                if event is not None:
                    return (event,)
    return ()


def _solvable_translation(
    seed: int,
    family: DynamicSiteEventFamily,
    candidate: SceneObject,
    route: ResidentialAccessRoute,
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> DynamicSiteChange | None:
    for start, end in zip(route.points, route.points[1:]):
        if hypot(end.x_m - start.x_m, end.y_m - start.y_m) < _MINIMUM_MUTATED_LEG_M:
            continue
        target = Point2D(
            x_m=(start.x_m + end.x_m) / 2.0,
            y_m=(start.y_m + end.y_m) / 2.0,
        )
        obstacle = translated_object_footprint(candidate, target)
        if not _placement_is_inside_site(obstacle, stay_region, no_go_regions):
            continue
        replanned = replan_route_after_dynamic_change(
            route,
            stay_region,
            no_go_regions,
            obstacle,
            static_obstacles=static_route_obstacles_after_change(
                objects,
                (candidate.semantic_id,),
                stay_region,
                route,
            ),
        )
        if replanned is None or replanned.points == route.points:
            continue
        return DynamicSiteChange(
            event_id=f"occupied-site-change-{family.value.lower()}-{seed}",
            event_family=family,
            trigger_time_s=5.0 + float(seed % 7),
            affected_object_ids=(candidate.semantic_id,),
            invalidates=("route", "base-pose", "target-observation"),
            invalidated_route_ids=(route.route_id,),
            mutation_kind=DynamicSiteMutationKind.TRANSLATE,
            target_position=target,
            expected_response=DynamicSiteResponse.REPLAN,
        )
    return None


def _dynamic_event_family(item: SceneObject) -> DynamicSiteEventFamily | None:
    if item.interaction_role is not InteractionRole.DYNAMIC_RIGID:
        return None
    if item.kind in _MOVABLE_KINDS and not item.protected:
        return DynamicSiteEventFamily.MOVABLE_OBJECT
    if item.kind is SceneObjectKind.VEHICLE:
        return DynamicSiteEventFamily.VEHICLE
    if item.kind is SceneObjectKind.TREE_BRANCH and "windfall-branch" in item.tags:
        return DynamicSiteEventFamily.VEGETATION
    return None


def replan_route_after_dynamic_change(
    route: ResidentialAccessRoute,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    obstacle: Polygon2D,
    *,
    static_obstacles: tuple[Polygon2D, ...] = (),
) -> ResidentialAccessRoute | None:
    """Invalidate the stale centerline and deterministically route around a change."""
    points = plan_clear_route(
        route.points,
        stay_region,
        (*no_go_regions, *static_obstacles, obstacle),
        center_clearance_m=_ROUTE_CLEARANCE_M,
    )
    if points is None or points == route.points:
        return None
    return route.model_copy(update={"points": points})


def static_route_obstacles_after_change(
    objects: tuple[SceneObject, ...],
    affected_object_ids: tuple[str, ...],
    stay_region: Polygon2D,
    baseline_route: ResidentialAccessRoute,
) -> tuple[Polygon2D, ...]:
    """Keep unchanged colliders already compatible with the authored route.

    Some cleaning-base endpoints intentionally touch conservative structural
    projections. Those pre-existing access-contract exceptions cannot be
    retroactively added as dynamic obstacles, but every other collider remains
    in the replan so a detour cannot cut through new scene geometry.
    """
    affected = frozenset(affected_object_ids)
    projected = tuple(
        region
        for _, region in project_route_obstacles(
            tuple(
                (item, item.geometry.world_bounds)
                for item in objects
                if item.semantic_id not in affected
            ),
            maximum_y_m=max(point.y_m for point in stay_region.vertices),
        )
    )
    return tuple(
        region
        for region in projected
        if route_centerline_is_valid(
            baseline_route.points,
            stay_region,
            (region,),
        )
        and route_region_clearance(
            baseline_route.points,
            stay_region,
            (region,),
        )
        >= _ROUTE_CLEARANCE_M
    )


def translated_object_footprint(item: SceneObject, target: Point2D) -> Polygon2D:
    """Translate one neutral object's measured XY bounds to a target centre."""
    bounds = item.geometry.world_bounds
    half_width_m = (bounds.maximum.x_m - bounds.minimum.x_m) / 2.0
    half_depth_m = (bounds.maximum.y_m - bounds.minimum.y_m) / 2.0
    return _rectangle(
        target.x_m - half_width_m,
        target.y_m - half_depth_m,
        target.x_m + half_width_m,
        target.y_m + half_depth_m,
    )


def measured_aabb_footprint(
    minimum_xyz: tuple[float, float, float],
    maximum_xyz: tuple[float, float, float],
) -> Polygon2D:
    """Convert a measured runtime AABB into simulator-neutral route geometry."""
    return _rectangle(
        minimum_xyz[0],
        minimum_xyz[1],
        maximum_xyz[0],
        maximum_xyz[1],
    )


def _placement_is_inside_site(
    obstacle: Polygon2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> bool:
    return all(
        point_in_polygon(point, stay_region) for point in obstacle.vertices
    ) and not any(
        point_in_polygon(point, region)
        for point in obstacle.vertices
        for region in no_go_regions
    )


def _rectangle(
    minimum_x_m: float,
    minimum_y_m: float,
    maximum_x_m: float,
    maximum_y_m: float,
) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=minimum_x_m, y_m=minimum_y_m),
            Point2D(x_m=maximum_x_m, y_m=minimum_y_m),
            Point2D(x_m=maximum_x_m, y_m=maximum_y_m),
            Point2D(x_m=minimum_x_m, y_m=maximum_y_m),
        )
    )


def dynamic_change_for_route(
    specification: ResidentialSceneSpec, route_id: str
) -> DynamicSiteChange | None:
    """Resolve the single authored change that invalidates one route."""
    matches = tuple(
        event
        for event in specification.task_truth.dynamic_site_changes
        if route_id in event.invalidated_route_ids
    )
    if len(matches) > 1:
        raise ValueError(f"DYNAMIC_ROUTE_EVENT_AMBIGUOUS:{route_id}")
    return matches[0] if matches else None
