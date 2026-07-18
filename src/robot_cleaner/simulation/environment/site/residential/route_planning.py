"""Deterministic simulator-neutral routing around residential planar obstacles."""

from __future__ import annotations

from heapq import heappop, heappush
from math import ceil, hypot, sqrt

from robot_cleaner.domain.navigation import Point2D, Polygon2D
from robot_cleaner.simulation.environment.site.residential.access_geometry import (
    point_in_polygon,
    point_region_clearance,
    route_centerline_is_valid,
    route_region_clearance,
)

_GRID_STEP_M = 0.75
_CONNECTION_RADIUS_M = _GRID_STEP_M * 1.5
_CORNER_EPSILON_M = 0.01


def plan_clear_route(
    required_points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...] | None:
    """Join required points with the shortest deterministic collision-clear route."""
    for start, end in zip(required_points, required_points[1:]):
        segment = (start, end)
        if not route_centerline_is_valid(segment, stay_region, no_go_regions):
            return None
        if (
            route_region_clearance(segment, stay_region, no_go_regions) + 1.0e-9
            < center_clearance_m - 0.12
        ):
            return None
    planning_stay_region = _offset_bounds_polygon(stay_region, -center_clearance_m)
    planning_no_go_regions = tuple(
        _expand_bounds_octagon(region, center_clearance_m) for region in no_go_regions
    )
    result = [required_points[0]]
    for start, end in zip(required_points, required_points[1:]):
        support_nodes: tuple[Point2D, ...] | None = None
        if not _edge_is_clear(
            start,
            end,
            planning_stay_region,
            planning_no_go_regions,
            center_clearance_m=0.0,
        ):
            local_regions = _regions_near_segment(
                start, end, planning_no_go_regions, padding_m=1.0
            )
            support_nodes = _routing_support_nodes(
                planning_stay_region,
                local_regions,
                center_clearance_m=0.0,
            )
        leg = _plan_leg(
            start,
            end,
            planning_stay_region,
            planning_no_go_regions,
            center_clearance_m=0.0,
            support_nodes=support_nodes,
        )
        if leg is None:
            return None
        result.extend(leg[1:])
    return _deduplicate(tuple(result))


def _offset_bounds_polygon(polygon: Polygon2D, offset_m: float) -> Polygon2D:
    minimum_x_m = min(point.x_m for point in polygon.vertices) - offset_m
    maximum_x_m = max(point.x_m for point in polygon.vertices) + offset_m
    minimum_y_m = min(point.y_m for point in polygon.vertices) - offset_m
    maximum_y_m = max(point.y_m for point in polygon.vertices) + offset_m
    return Polygon2D(
        vertices=(
            Point2D(x_m=minimum_x_m, y_m=minimum_y_m),
            Point2D(x_m=maximum_x_m, y_m=minimum_y_m),
            Point2D(x_m=maximum_x_m, y_m=maximum_y_m),
            Point2D(x_m=minimum_x_m, y_m=maximum_y_m),
        )
    )


def _expand_bounds_octagon(polygon: Polygon2D, clearance_m: float) -> Polygon2D:
    """Circumscribe the rounded clearance envelope of an axis-aligned region."""
    minimum_x_m = min(point.x_m for point in polygon.vertices)
    maximum_x_m = max(point.x_m for point in polygon.vertices)
    minimum_y_m = min(point.y_m for point in polygon.vertices)
    maximum_y_m = max(point.y_m for point in polygon.vertices)
    shoulder_m = clearance_m * (sqrt(2.0) - 1.0)
    return Polygon2D(
        vertices=(
            Point2D(x_m=minimum_x_m - clearance_m, y_m=minimum_y_m),
            Point2D(x_m=minimum_x_m - clearance_m, y_m=minimum_y_m - shoulder_m),
            Point2D(x_m=minimum_x_m - shoulder_m, y_m=minimum_y_m - clearance_m),
            Point2D(x_m=maximum_x_m + shoulder_m, y_m=minimum_y_m - clearance_m),
            Point2D(x_m=maximum_x_m + clearance_m, y_m=minimum_y_m - shoulder_m),
            Point2D(x_m=maximum_x_m + clearance_m, y_m=maximum_y_m + shoulder_m),
            Point2D(x_m=maximum_x_m + shoulder_m, y_m=maximum_y_m + clearance_m),
            Point2D(x_m=minimum_x_m - shoulder_m, y_m=maximum_y_m + clearance_m),
            Point2D(x_m=minimum_x_m - clearance_m, y_m=maximum_y_m + shoulder_m),
        )
    )


def _plan_leg(
    start: Point2D,
    end: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
    support_nodes: tuple[Point2D, ...] | None = None,
) -> tuple[Point2D, ...] | None:
    if _edge_is_clear(
        start, end, stay_region, no_go_regions, center_clearance_m=center_clearance_m
    ):
        return (start, end)
    if support_nodes is None:
        support_nodes = _routing_support_nodes(
            stay_region,
            no_go_regions,
            center_clearance_m=center_clearance_m,
        )
    nodes = (start, end, *support_nodes)
    frontier: list[tuple[float, float, int]] = [(0.0, 0.0, 0)]
    costs = {0: 0.0}
    previous: dict[int, int] = {}
    while frontier:
        _, cost, current = heappop(frontier)
        if cost > costs.get(current, float("inf")) + 1.0e-9:
            continue
        if current == 1:
            return _simplify(
                _reconstruct(nodes, previous),
                stay_region,
                no_go_regions,
                center_clearance_m=center_clearance_m,
            )
        for neighbor in _neighbor_indices(current, nodes):
            first = nodes[current]
            second = nodes[neighbor]
            if not _edge_is_clear(
                first,
                second,
                stay_region,
                no_go_regions,
                center_clearance_m=center_clearance_m,
            ):
                continue
            next_cost = cost + hypot(second.x_m - first.x_m, second.y_m - first.y_m)
            if next_cost + 1.0e-9 >= costs.get(neighbor, float("inf")):
                continue
            costs[neighbor] = next_cost
            previous[neighbor] = current
            heuristic = hypot(end.x_m - second.x_m, end.y_m - second.y_m)
            heappush(frontier, (next_cost + heuristic, next_cost, neighbor))
    return None


def _routing_support_nodes(
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...]:
    return _obstacle_corner_points(
        stay_region, no_go_regions, center_clearance_m=center_clearance_m
    )


def _valid_grid_points(
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...]:
    minimum_x_m = min(point.x_m for point in stay_region.vertices)
    maximum_x_m = max(point.x_m for point in stay_region.vertices)
    minimum_y_m = min(point.y_m for point in stay_region.vertices)
    maximum_y_m = max(point.y_m for point in stay_region.vertices)
    x_count = ceil((maximum_x_m - minimum_x_m) / _GRID_STEP_M)
    y_count = ceil((maximum_y_m - minimum_y_m) / _GRID_STEP_M)
    return tuple(
        point
        for x_index in range(x_count + 1)
        for y_index in range(y_count + 1)
        if _point_is_clear(
            (
                point := Point2D(
                    x_m=minimum_x_m + x_index * _GRID_STEP_M,
                    y_m=minimum_y_m + y_index * _GRID_STEP_M,
                )
            ),
            stay_region,
            no_go_regions,
            center_clearance_m=center_clearance_m,
        )
    )


def _neighbor_indices(
    current: int,
    nodes: tuple[Point2D, ...],
) -> tuple[int, ...]:
    point = nodes[current]
    nearby = tuple(
        index
        for index, candidate in enumerate(nodes)
        if index != current and candidate != point
    )
    return ((1 - current), *nearby) if current < 2 else nearby


def _obstacle_corner_points(
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...]:
    offset_m = center_clearance_m + _CORNER_EPSILON_M
    bounds_candidates = tuple(
        Point2D(x_m=x_m, y_m=y_m)
        for region in no_go_regions
        for x_m in (
            min(point.x_m for point in region.vertices) - offset_m,
            max(point.x_m for point in region.vertices) + offset_m,
        )
        for y_m in (
            min(point.y_m for point in region.vertices) - offset_m,
            max(point.y_m for point in region.vertices) + offset_m,
        )
    )
    vertex_candidates = tuple(
        Point2D(
            x_m=vertex.x_m
            + (_CORNER_EPSILON_M if vertex.x_m >= center_x_m else -_CORNER_EPSILON_M),
            y_m=vertex.y_m
            + (_CORNER_EPSILON_M if vertex.y_m >= center_y_m else -_CORNER_EPSILON_M),
        )
        for region in no_go_regions
        for center_x_m in (
            sum(point.x_m for point in region.vertices) / len(region.vertices),
        )
        for center_y_m in (
            sum(point.y_m for point in region.vertices) / len(region.vertices),
        )
        for vertex in region.vertices
    )
    return tuple(
        point
        for point in (*bounds_candidates, *vertex_candidates)
        if _point_is_clear(
            point,
            stay_region,
            no_go_regions,
            center_clearance_m=center_clearance_m,
        )
    )


def _point_is_clear(
    point: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> bool:
    if not point_in_polygon(point, stay_region) or any(
        point_in_polygon(point, region) for region in no_go_regions
    ):
        return False
    return center_clearance_m == 0.0 or (
        point_region_clearance(point, stay_region, no_go_regions) + 1.0e-9
        >= center_clearance_m
    )


def _edge_is_clear(
    start: Point2D,
    end: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> bool:
    points = (start, end)
    nearby_regions = _regions_near_segment(start, end, no_go_regions)
    if not route_centerline_is_valid(points, stay_region, nearby_regions):
        return False
    return center_clearance_m == 0.0 or (
        route_region_clearance(points, stay_region, nearby_regions) + 1.0e-9
        >= center_clearance_m
    )


def _regions_near_segment(
    start: Point2D,
    end: Point2D,
    regions: tuple[Polygon2D, ...],
    *,
    padding_m: float = 0.0,
) -> tuple[Polygon2D, ...]:
    minimum_x_m = min(start.x_m, end.x_m) - padding_m
    maximum_x_m = max(start.x_m, end.x_m) + padding_m
    minimum_y_m = min(start.y_m, end.y_m) - padding_m
    maximum_y_m = max(start.y_m, end.y_m) + padding_m
    return tuple(
        region
        for region in regions
        if max(point.x_m for point in region.vertices) >= minimum_x_m
        and min(point.x_m for point in region.vertices) <= maximum_x_m
        and max(point.y_m for point in region.vertices) >= minimum_y_m
        and min(point.y_m for point in region.vertices) <= maximum_y_m
    )


def _reconstruct(
    nodes: tuple[Point2D, ...], previous: dict[int, int]
) -> tuple[Point2D, ...]:
    indices = [1]
    while indices[-1] != 0:
        indices.append(previous[indices[-1]])
    return tuple(nodes[index] for index in reversed(indices))


def _simplify(
    points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...]:
    result = [points[0]]
    current = 0
    while current < len(points) - 1:
        target = len(points) - 1
        while target > current + 1 and not _edge_is_clear(
            points[current],
            points[target],
            stay_region,
            no_go_regions,
            center_clearance_m=center_clearance_m,
        ):
            target -= 1
        result.append(points[target])
        current = target
    return tuple(result)


def _deduplicate(points: tuple[Point2D, ...]) -> tuple[Point2D, ...]:
    return tuple(
        point
        for index, point in enumerate(points)
        if not index or point != points[index - 1]
    )
