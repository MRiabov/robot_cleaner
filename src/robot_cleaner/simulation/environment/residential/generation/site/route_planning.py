"""Deterministic simulator-neutral routing around residential planar obstacles."""

from __future__ import annotations

from heapq import heappop, heappush
from math import hypot, sqrt

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    point_in_polygon,
    polygon_bounds,
    route_centerline_is_valid,
)

_CORNER_EPSILON_M = 0.01
_BoundedRegion = tuple[Polygon2D, float, float, float, float]


def plan_clear_route(
    required_points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    center_clearance_m: float,
) -> tuple[Point2D, ...] | None:
    """Join required points with the shortest deterministic collision-clear route."""
    planning_stay_region = _offset_bounds_polygon(stay_region, -center_clearance_m)
    planning_no_go_regions = tuple(
        _expand_bounds_octagon(region, center_clearance_m) for region in no_go_regions
    )
    bounded_regions = tuple(
        (region, *polygon_bounds(region)) for region in planning_no_go_regions
    )
    if any(
        not _edge_is_clear(
            point,
            point,
            planning_stay_region,
            bounded_regions,
        )
        for point in dict.fromkeys(required_points)
    ):
        return None
    result = [required_points[0]]
    for start, end in zip(required_points, required_points[1:]):
        support_nodes: tuple[Point2D, ...] | None = None
        if not _edge_is_clear(
            start,
            end,
            planning_stay_region,
            bounded_regions,
        ):
            local_regions = _regions_near_segment(
                start, end, bounded_regions, padding_m=1.0
            )
            support_nodes = _obstacle_corner_points(planning_stay_region, local_regions)
        leg = _plan_leg(
            start,
            end,
            planning_stay_region,
            bounded_regions,
            support_nodes=support_nodes,
        )
        if leg is None:
            return None
        result.extend(leg[1:])
    return _deduplicate(tuple(result))


def _offset_bounds_polygon(polygon: Polygon2D, offset_m: float) -> Polygon2D:
    minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = polygon_bounds(polygon)
    minimum_x_m -= offset_m
    maximum_x_m += offset_m
    minimum_y_m -= offset_m
    maximum_y_m += offset_m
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
    minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = polygon_bounds(polygon)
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
    bounded_regions: tuple[_BoundedRegion, ...],
    *,
    support_nodes: tuple[Point2D, ...] | None = None,
) -> tuple[Point2D, ...] | None:
    if _edge_is_clear(start, end, stay_region, bounded_regions):
        return (start, end)
    if support_nodes is None:
        support_nodes = _obstacle_corner_points(stay_region, bounded_regions)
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
                bounded_regions,
            )
        for neighbor in _neighbor_indices(current, nodes):
            first = nodes[current]
            second = nodes[neighbor]
            if not _edge_is_clear(
                first,
                second,
                stay_region,
                bounded_regions,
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
    bounded_regions: tuple[_BoundedRegion, ...],
) -> tuple[Point2D, ...]:
    offset_m = _CORNER_EPSILON_M
    (
        stay_minimum_x_m,
        stay_maximum_x_m,
        stay_minimum_y_m,
        stay_maximum_y_m,
    ) = polygon_bounds(stay_region)
    bounds_candidates = tuple(
        Point2D(x_m=x_m, y_m=y_m)
        for _, minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m in bounded_regions
        for x_m in (
            minimum_x_m - offset_m,
            maximum_x_m + offset_m,
        )
        for y_m in (
            minimum_y_m - offset_m,
            maximum_y_m + offset_m,
        )
    )
    vertex_candidates = tuple(
        Point2D(
            x_m=vertex.x_m
            + (_CORNER_EPSILON_M if vertex.x_m >= center_x_m else -_CORNER_EPSILON_M),
            y_m=vertex.y_m
            + (_CORNER_EPSILON_M if vertex.y_m >= center_y_m else -_CORNER_EPSILON_M),
        )
        for region, *_ in bounded_regions
        for center_x_m in (
            sum(point.x_m for point in region.vertices) / len(region.vertices),
        )
        for center_y_m in (
            sum(point.y_m for point in region.vertices) / len(region.vertices),
        )
        for vertex in region.vertices
    )
    candidates = dict.fromkeys((*bounds_candidates, *vertex_candidates))
    return tuple(
        point
        for point in candidates
        if stay_minimum_x_m <= point.x_m <= stay_maximum_x_m
        and stay_minimum_y_m <= point.y_m <= stay_maximum_y_m
        and not any(
            minimum_x_m <= point.x_m <= maximum_x_m
            and minimum_y_m <= point.y_m <= maximum_y_m
            and point_in_polygon(point, region)
            for (
                region,
                minimum_x_m,
                maximum_x_m,
                minimum_y_m,
                maximum_y_m,
            ) in bounded_regions
        )
    )


def _edge_is_clear(
    start: Point2D,
    end: Point2D,
    stay_region: Polygon2D,
    bounded_regions: tuple[_BoundedRegion, ...],
) -> bool:
    points = (start, end)
    nearby_regions = _regions_near_segment(start, end, bounded_regions)
    return route_centerline_is_valid(
        points,
        stay_region,
        tuple(region[0] for region in nearby_regions),
        stay_bounds=polygon_bounds(stay_region),
        no_go_bounds=tuple(region[1:] for region in nearby_regions),
    )


def _regions_near_segment(
    start: Point2D,
    end: Point2D,
    regions: tuple[_BoundedRegion, ...],
    *,
    padding_m: float = 0.0,
) -> tuple[_BoundedRegion, ...]:
    minimum_x_m = min(start.x_m, end.x_m) - padding_m
    maximum_x_m = max(start.x_m, end.x_m) + padding_m
    minimum_y_m = min(start.y_m, end.y_m) - padding_m
    maximum_y_m = max(start.y_m, end.y_m) + padding_m
    return tuple(
        region
        for region in regions
        if region[2] >= minimum_x_m
        and region[1] <= maximum_x_m
        and region[4] >= minimum_y_m
        and region[3] <= maximum_y_m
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
    bounded_regions: tuple[_BoundedRegion, ...],
) -> tuple[Point2D, ...]:
    result = [points[0]]
    current = 0
    while current < len(points) - 1:
        target = len(points) - 1
        while target > current + 1 and not _edge_is_clear(
            points[current],
            points[target],
            stay_region,
            bounded_regions,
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
