"""Simulator-neutral planar clearance queries for residential access truth."""

from __future__ import annotations

from math import hypot

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D

_GEOMETRY_CACHE_LIMIT = 4096
_polygon_bounds_cache: dict[
    int, tuple[Polygon2D, tuple[float, float, float, float]]
] = {}
_polygon_edges_cache: dict[
    int, tuple[Polygon2D, tuple[tuple[Point2D, Point2D], ...]]
] = {}


def polygon_bounds(polygon: Polygon2D) -> tuple[float, float, float, float]:
    """Return minimum x, maximum x, minimum y, and maximum y."""
    cache_key = id(polygon)
    cached = _polygon_bounds_cache.get(cache_key)
    if cached is not None and cached[0] is polygon:
        return cached[1]
    x_coordinates = tuple(vertex.x_m for vertex in polygon.vertices)
    y_coordinates = tuple(vertex.y_m for vertex in polygon.vertices)
    bounds = (
        min(x_coordinates),
        max(x_coordinates),
        min(y_coordinates),
        max(y_coordinates),
    )
    _cache_geometry(_polygon_bounds_cache, cache_key, polygon, bounds)
    return bounds


def nearby_regions(
    points: tuple[Point2D, ...],
    regions: tuple[Polygon2D, ...],
    *,
    padding_m: float,
) -> tuple[Polygon2D, ...]:
    """Select polygons whose bounds overlap the padded point envelope."""
    minimum_x_m = min(point.x_m for point in points) - padding_m
    maximum_x_m = max(point.x_m for point in points) + padding_m
    minimum_y_m = min(point.y_m for point in points) - padding_m
    maximum_y_m = max(point.y_m for point in points) + padding_m
    return tuple(
        region
        for region in regions
        if (bounds := polygon_bounds(region))[1] >= minimum_x_m
        and bounds[0] <= maximum_x_m
        and bounds[3] >= minimum_y_m
        and bounds[2] <= maximum_y_m
    )


def deduplicate_points(points: tuple[Point2D, ...]) -> tuple[Point2D, ...]:
    """Remove consecutive duplicate waypoints without changing route order."""
    result: list[Point2D] = []
    for point in points:
        if not result or point != result[-1]:
            result.append(point)
    return tuple(result)


def point_in_polygon(
    point: Point2D,
    polygon: Polygon2D,
    *,
    bounds: tuple[float, float, float, float] | None = None,
) -> bool:
    """Return whether a point is inside or on the polygon boundary."""
    minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = (
        polygon_bounds(polygon) if bounds is None else bounds
    )
    if (
        point.x_m < minimum_x_m
        or point.x_m > maximum_x_m
        or point.y_m < minimum_y_m
        or point.y_m > maximum_y_m
    ):
        return False
    if len(polygon.vertices) == 4 and all(
        (vertex.x_m == minimum_x_m or vertex.x_m == maximum_x_m)
        and (vertex.y_m == minimum_y_m or vertex.y_m == maximum_y_m)
        for vertex in polygon.vertices
    ):
        return True
    if _point_to_polygon_boundary_distance(point, polygon) <= 1.0e-9:
        return True
    inside = False
    vertices = polygon.vertices
    for first, second in zip(vertices, (*vertices[1:], vertices[0])):
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            crossing_x_m = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m < crossing_x_m:
                inside = not inside
    return inside


def route_centerline_is_valid(
    points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    *,
    stay_bounds: tuple[float, float, float, float] | None = None,
    no_go_bounds: tuple[tuple[float, float, float, float], ...] | None = None,
) -> bool:
    """Reject centerlines that leave stay truth or cross no-go truth."""
    if not all(
        point_in_polygon(point, stay_region, bounds=stay_bounds) for point in points
    ):
        return False
    resolved_no_go_bounds = (
        tuple(polygon_bounds(region) for region in no_go_regions)
        if no_go_bounds is None
        else no_go_bounds
    )
    if any(
        point_in_polygon(point, region, bounds=bounds)
        for point in points
        for region, bounds in zip(no_go_regions, resolved_no_go_bounds, strict=True)
    ):
        return False
    for start, end in zip(points, points[1:]):
        if _segment_intersects_polygon_boundary(start, end, stay_region):
            return False
        if any(
            _segment_intersects_polygon_boundary(start, end, region)
            for region in no_go_regions
        ):
            return False
    return True


def point_region_clearance(
    point: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> float:
    """Measure from a point to the closest stay/no-go boundary."""
    clearance_m = _point_to_polygon_boundary_distance(point, stay_region)
    for region in no_go_regions:
        minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = polygon_bounds(region)
        x_gap_m = max(minimum_x_m - point.x_m, 0.0, point.x_m - maximum_x_m)
        y_gap_m = max(minimum_y_m - point.y_m, 0.0, point.y_m - maximum_y_m)
        if hypot(x_gap_m, y_gap_m) >= clearance_m:
            continue
        clearance_m = min(
            clearance_m, _point_to_polygon_boundary_distance(point, region)
        )
    return clearance_m


def route_region_clearance(
    points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> float:
    """Measure the complete polyline against every stay/no-go boundary."""
    segments = tuple(zip(points, points[1:]))
    clearance_m = min(
        _segment_to_polygon_boundary_distance(start, end, stay_region)
        for start, end in segments
    )
    for start, end in segments:
        segment_minimum_x_m = min(start.x_m, end.x_m)
        segment_maximum_x_m = max(start.x_m, end.x_m)
        segment_minimum_y_m = min(start.y_m, end.y_m)
        segment_maximum_y_m = max(start.y_m, end.y_m)
        for region in no_go_regions:
            minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = polygon_bounds(region)
            x_gap_m = max(
                minimum_x_m - segment_maximum_x_m,
                0.0,
                segment_minimum_x_m - maximum_x_m,
            )
            y_gap_m = max(
                minimum_y_m - segment_maximum_y_m,
                0.0,
                segment_minimum_y_m - maximum_y_m,
            )
            if hypot(x_gap_m, y_gap_m) >= clearance_m:
                continue
            clearance_m = min(
                clearance_m,
                _segment_to_polygon_boundary_distance(start, end, region),
            )
    return clearance_m


def _point_to_polygon_boundary_distance(point: Point2D, polygon: Polygon2D) -> float:
    return min(
        _point_to_segment_distance(point, start, end)
        for start, end in _polygon_edges(polygon)
    )


def _segment_intersects_polygon_boundary(
    start: Point2D, end: Point2D, polygon: Polygon2D
) -> bool:
    return any(
        _segments_intersect_or_touch(start, end, edge_start, edge_end)
        for edge_start, edge_end in _polygon_edges(polygon)
    )


def _segment_to_polygon_boundary_distance(
    start: Point2D, end: Point2D, polygon: Polygon2D
) -> float:
    return min(
        _segment_to_segment_distance(start, end, edge_start, edge_end)
        for edge_start, edge_end in _polygon_edges(polygon)
    )


def _polygon_edges(polygon: Polygon2D) -> tuple[tuple[Point2D, Point2D], ...]:
    cache_key = id(polygon)
    cached = _polygon_edges_cache.get(cache_key)
    if cached is not None and cached[0] is polygon:
        return cached[1]
    vertices = polygon.vertices
    edges = tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)])
        for index in range(len(vertices))
    )
    _cache_geometry(_polygon_edges_cache, cache_key, polygon, edges)
    return edges


def _cache_geometry[ValueT](
    cache: dict[int, tuple[Polygon2D, ValueT]],
    cache_key: int,
    polygon: Polygon2D,
    value: ValueT,
) -> None:
    if len(cache) >= _GEOMETRY_CACHE_LIMIT:
        del cache[next(iter(cache))]
    cache[cache_key] = (polygon, value)


def _point_to_segment_distance(point: Point2D, start: Point2D, end: Point2D) -> float:
    delta_x = end.x_m - start.x_m
    delta_y = end.y_m - start.y_m
    length_squared = delta_x * delta_x + delta_y * delta_y
    if length_squared <= 1.0e-18:
        return hypot(point.x_m - start.x_m, point.y_m - start.y_m)
    projection = (
        (point.x_m - start.x_m) * delta_x + (point.y_m - start.y_m) * delta_y
    ) / length_squared
    ratio = min(1.0, max(0.0, projection))
    return hypot(
        point.x_m - (start.x_m + ratio * delta_x),
        point.y_m - (start.y_m + ratio * delta_y),
    )


def _segment_to_segment_distance(
    first_start: Point2D,
    first_end: Point2D,
    second_start: Point2D,
    second_end: Point2D,
) -> float:
    if _segments_intersect_or_touch(first_start, first_end, second_start, second_end):
        return 0.0
    return min(
        _point_to_segment_distance(first_start, second_start, second_end),
        _point_to_segment_distance(first_end, second_start, second_end),
        _point_to_segment_distance(second_start, first_start, first_end),
        _point_to_segment_distance(second_end, first_start, first_end),
    )


def _segments_intersect_or_touch(
    first_start: Point2D,
    first_end: Point2D,
    second_start: Point2D,
    second_end: Point2D,
) -> bool:
    def orientation(origin: Point2D, first: Point2D, second: Point2D) -> float:
        return (first.x_m - origin.x_m) * (second.y_m - origin.y_m) - (
            first.y_m - origin.y_m
        ) * (second.x_m - origin.x_m)

    def on_segment(origin: Point2D, point: Point2D, end: Point2D) -> bool:
        return min(origin.x_m, end.x_m) <= point.x_m <= max(
            origin.x_m, end.x_m
        ) and min(origin.y_m, end.y_m) <= point.y_m <= max(origin.y_m, end.y_m)

    first = orientation(first_start, first_end, second_start)
    second = orientation(first_start, first_end, second_end)
    third = orientation(second_start, second_end, first_start)
    fourth = orientation(second_start, second_end, first_end)
    if first * second < 0.0 and third * fourth < 0.0:
        return True
    tolerance = 1.0e-9
    return (
        (abs(first) <= tolerance and on_segment(first_start, second_start, first_end))
        or (abs(second) <= tolerance and on_segment(first_start, second_end, first_end))
        or (
            abs(third) <= tolerance
            and on_segment(second_start, first_start, second_end)
        )
        or (
            abs(fourth) <= tolerance and on_segment(second_start, first_end, second_end)
        )
    )
