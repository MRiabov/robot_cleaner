"""Generic spatial index and typed query results derived from shared geometry."""

from __future__ import annotations

from enum import StrEnum
from math import inf, sqrt
from typing import Iterable

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Vec3,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    SceneGeometry,
    world_frame_bounds,
    world_frame_bounds_array,
)


class QueryClassification(StrEnum):
    """Whether a query is exact for the involved supported forms."""

    EXACT = "EXACT"
    CONSERVATIVE = "CONSERVATIVE"
    UNSUPPORTED = "UNSUPPORTED"


class SpatialEntry(BaseModel):
    """One geometry-only index entry; semantic kinds are intentionally absent."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    geometry: SceneGeometry

    @property
    def bounds(self) -> Bounds3D:
        value = world_frame_bounds(self.geometry)
        if value is None:
            raise ValueError(
                f"geometry {self.geometry_id} has no finite world-frame bounds"
            )
        return value


class SpatialQueryResult(BaseModel):
    """Result of an overlap or clearance query with the involved geometry IDs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_geometry_id: str
    second_geometry_id: str
    classification: QueryClassification
    intersects: bool
    distance_m: float = Field(ge=0.0)
    reason: str


class PointQueryResult(BaseModel):
    """Containment result for one point against one geometry entry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    classification: QueryClassification
    contained: bool
    reason: str


class RayQueryResult(BaseModel):
    """Nearest forward ray hit against one geometry entry, if supported."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    classification: QueryClassification
    hit: bool
    distance_m: float | None = Field(default=None, ge=0.0)
    reason: str


class VisibilityQueryResult(BaseModel):
    """Line-of-sight result between an observer and a target point."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    classification: QueryClassification
    visible: bool
    blocking_geometry_id: str | None = None
    reason: str


class SupportContactResult(BaseModel):
    """Result showing that a declared point is supported by compiled geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    supporting_geometry_id: str
    classification: QueryClassification
    supported: bool
    vertical_gap_m: float | None = Field(default=None, ge=0.0)
    reason: str


class SpatialIndex:
    """Repeatable broad phase derived only from centrally computed bounds."""

    def __init__(self, entries: Iterable[SpatialEntry]) -> None:
        self._entries = tuple(sorted(entries, key=lambda entry: entry.geometry_id))
        self._entries_by_id = {entry.geometry_id: entry for entry in self._entries}
        self._bounds_by_id: dict[str, np.ndarray | None] = {}

    def broad_phase_pairs(self) -> tuple[tuple[SpatialEntry, SpatialEntry], ...]:
        """Return candidates using an x-axis sweep over cached finite bounds."""
        bounded = tuple(
            (entry, bounds)
            for entry in self._entries
            if (bounds := self._bounds_for(entry.geometry_id)) is not None
        )
        if len(bounded) < 2:
            return ()
        bounds = np.stack([item[1] for item in bounded])
        overlaps = np.all(
            bounds[:, None, 0, :] <= bounds[None, :, 1, :], axis=2
        ) & np.all(bounds[None, :, 0, :] <= bounds[:, None, 1, :], axis=2)
        pairs = np.argwhere(
            overlaps & np.triu(np.ones(overlaps.shape, dtype=bool), k=1)
        )
        return tuple((bounded[first][0], bounded[second][0]) for first, second in pairs)

    def query(
        self, first_geometry_id: str, second_geometry_id: str
    ) -> SpatialQueryResult:
        """Return the exact intersection result or an explicitly conservative clearance."""
        first = self._entries_by_id[first_geometry_id]
        second = self._entries_by_id[second_geometry_id]
        first_bounds = self._bounds_for(first_geometry_id)
        second_bounds = self._bounds_for(second_geometry_id)
        if first_bounds is None or second_bounds is None:
            return SpatialQueryResult(
                first_geometry_id=first_geometry_id,
                second_geometry_id=second_geometry_id,
                classification=QueryClassification.UNSUPPORTED,
                intersects=False,
                distance_m=0.0,
                reason="HEIGHT_FIELD_PAIR_QUERY_UNSUPPORTED",
            )
        if isinstance(first.geometry, OrientedBox) and isinstance(
            second.geometry, OrientedBox
        ):
            intersects = _obb_intersects(first.geometry, second.geometry)
            return SpatialQueryResult(
                first_geometry_id=first_geometry_id,
                second_geometry_id=second_geometry_id,
                classification=(
                    QueryClassification.EXACT
                    if intersects
                    else QueryClassification.CONSERVATIVE
                ),
                intersects=intersects,
                distance_m=0.0
                if intersects
                else _aabb_distance(first_bounds, second_bounds),
                reason=(
                    "ORIENTED_BOX_SAT"
                    if intersects
                    else "ORIENTED_BOX_SAT_WITH_AABB_CLEARANCE_LOWER_BOUND"
                ),
            )
        intersects = _aabb_intersects(first_bounds, second_bounds)
        return SpatialQueryResult(
            first_geometry_id=first_geometry_id,
            second_geometry_id=second_geometry_id,
            classification=QueryClassification.CONSERVATIVE,
            intersects=intersects,
            distance_m=0.0
            if intersects
            else _aabb_distance(first_bounds, second_bounds),
            reason="WORLD_FRAME_BOUNDS_CONSERVATIVE",
        )

    def contains_point(self, geometry_id: str, point: Vec3) -> PointQueryResult:
        """Classify point containment without geometry rules that depend on the semantic type."""
        entry = self._entry_by_id(geometry_id)
        if isinstance(entry.geometry, OrientedBox):
            local = entry.geometry.transform.inverse_apply(point)
            half = (
                entry.geometry.size_x_m / 2.0,
                entry.geometry.size_y_m / 2.0,
                entry.geometry.size_z_m / 2.0,
            )
            return PointQueryResult(
                geometry_id=geometry_id,
                classification=QueryClassification.EXACT,
                contained=(
                    abs(local.x_m) <= half[0]
                    and abs(local.y_m) <= half[1]
                    and abs(local.z_m) <= half[2]
                ),
                reason="ORIENTED_BOX_LOCAL_CONTAINMENT",
            )
        if isinstance(entry.geometry, ExtrudedPolygon):
            local = entry.geometry.transform.inverse_apply(point)
            return PointQueryResult(
                geometry_id=geometry_id,
                classification=QueryClassification.EXACT,
                contained=(
                    abs(local.z_m) <= entry.geometry.height_m / 2.0
                    and _point_in_polygon(
                        (local.x_m, local.y_m), entry.geometry.vertices_xy_m
                    )
                ),
                reason="EXTRUDED_POLYGON_LOCAL_CONTAINMENT",
            )
        bounds = self._bounds_for(geometry_id)
        if bounds is None:
            return PointQueryResult(
                geometry_id=geometry_id,
                classification=QueryClassification.UNSUPPORTED,
                contained=False,
                reason="HEIGHT_FIELD_POINT_QUERY_UNSUPPORTED",
            )
        return PointQueryResult(
            geometry_id=geometry_id,
            classification=QueryClassification.CONSERVATIVE,
            contained=_point_in_bounds(point, bounds),
            reason="TRIANGLE_MESH_WORLD_FRAME_BOUNDS_CONTAINMENT",
        )

    def raycast(
        self, geometry_id: str, origin: Vec3, direction: Vec3
    ) -> RayQueryResult:
        """Return one forward hit using exact supported geometry or a named fallback."""
        direction = _normalise(direction)
        entry = self._entry_by_id(geometry_id)
        if isinstance(entry.geometry, OrientedBox):
            local_origin = entry.geometry.transform.inverse_apply(origin)
            local_direction = _inverse_rotate(entry.geometry, direction)
            distance = _ray_box_distance(
                local_origin,
                local_direction,
                (
                    -entry.geometry.size_x_m / 2.0,
                    -entry.geometry.size_y_m / 2.0,
                    -entry.geometry.size_z_m / 2.0,
                ),
                (
                    entry.geometry.size_x_m / 2.0,
                    entry.geometry.size_y_m / 2.0,
                    entry.geometry.size_z_m / 2.0,
                ),
            )
            return _ray_result(
                geometry_id, QueryClassification.EXACT, distance, "ORIENTED_BOX_RAY"
            )
        if isinstance(entry.geometry, ExtrudedPolygon):
            local_origin = entry.geometry.transform.inverse_apply(origin)
            local_direction = _inverse_rotate(entry.geometry, direction)
            distance = _ray_extruded_polygon_distance(
                local_origin, local_direction, entry.geometry
            )
            return _ray_result(
                geometry_id,
                QueryClassification.EXACT,
                distance,
                "EXTRUDED_POLYGON_RAY",
            )
        bounds = self._bounds_for(geometry_id)
        if bounds is None:
            return RayQueryResult(
                geometry_id=geometry_id,
                classification=QueryClassification.UNSUPPORTED,
                hit=False,
                reason="HEIGHT_FIELD_RAY_QUERY_UNSUPPORTED",
            )
        distance = _ray_box_distance(
            origin,
            direction,
            tuple(bounds[0]),
            tuple(bounds[1]),
        )
        return _ray_result(
            geometry_id,
            QueryClassification.CONSERVATIVE,
            distance,
            "TRIANGLE_MESH_WORLD_FRAME_BOUNDS_RAY",
        )

    def visible_from(
        self,
        origin: Vec3,
        target: Vec3,
        *,
        ignored_geometry_ids: frozenset[str] = frozenset(),
    ) -> VisibilityQueryResult:
        """Report whether any supported geometry blocks the finite sight segment."""
        direction = _subtract(target, origin)
        target_distance = _length(direction)
        if target_distance <= 1.0e-12:
            return VisibilityQueryResult(
                classification=QueryClassification.EXACT,
                visible=True,
                reason="COINCIDENT_OBSERVER_AND_TARGET",
            )
        classifications: set[QueryClassification] = set()
        closest: tuple[float, str] | None = None
        for entry in self._entries:
            if entry.geometry_id in ignored_geometry_ids:
                continue
            result = self.raycast(entry.geometry_id, origin, direction)
            classifications.add(result.classification)
            if (
                result.hit
                and result.distance_m is not None
                and result.distance_m < target_distance
            ):
                candidate = (result.distance_m, entry.geometry_id)
                if closest is None or candidate < closest:
                    closest = candidate
        if QueryClassification.UNSUPPORTED in classifications:
            classification = QueryClassification.UNSUPPORTED
        elif QueryClassification.CONSERVATIVE in classifications:
            classification = QueryClassification.CONSERVATIVE
        else:
            classification = QueryClassification.EXACT
        return VisibilityQueryResult(
            classification=classification,
            visible=closest is None,
            blocking_geometry_id=None if closest is None else closest[1],
            reason="NO_BLOCKING_GEOMETRY" if closest is None else "RAY_OCCLUDED",
        )

    def support_at(
        self,
        supporting_geometry_id: str,
        contact_point: Vec3,
        *,
        tolerance_m: float = 0.02,
    ) -> SupportContactResult:
        """Check vertical support at a declared contact datum without semantic rules."""
        if tolerance_m <= 0.0:
            raise ValueError("support tolerance must be positive")
        probe_origin = Vec3(
            x_m=contact_point.x_m,
            y_m=contact_point.y_m,
            z_m=contact_point.z_m + tolerance_m,
        )
        hit = self.raycast(
            supporting_geometry_id, probe_origin, Vec3(x_m=0.0, y_m=0.0, z_m=-1.0)
        )
        if hit.classification is QueryClassification.UNSUPPORTED:
            return SupportContactResult(
                supporting_geometry_id=supporting_geometry_id,
                classification=hit.classification,
                supported=False,
                reason="SUPPORT_QUERY_UNSUPPORTED",
            )
        gap = None if hit.distance_m is None else abs(hit.distance_m - tolerance_m)
        return SupportContactResult(
            supporting_geometry_id=supporting_geometry_id,
            classification=hit.classification,
            supported=gap is not None and gap <= tolerance_m,
            vertical_gap_m=gap,
            reason="VERTICAL_SUPPORT_CONTACT"
            if gap is not None and gap <= tolerance_m
            else "UNSUPPORTED_CONTACT_POINT",
        )

    def _entry_by_id(self, geometry_id: str) -> SpatialEntry:
        return self._entries_by_id[geometry_id]

    def _bounds_for(self, geometry_id: str) -> np.ndarray | None:
        if geometry_id not in self._bounds_by_id:
            self._bounds_by_id[geometry_id] = world_frame_bounds_array(
                self._entries_by_id[geometry_id].geometry
            )
        return self._bounds_by_id[geometry_id]


def _aabb_intersects(first: np.ndarray, second: np.ndarray) -> bool:
    return bool(np.all(first[0] <= second[1]) and np.all(second[0] <= first[1]))


def _aabb_distance(first: np.ndarray, second: np.ndarray) -> float:
    gaps = np.maximum(np.maximum(first[0] - second[1], second[0] - first[1]), 0.0)
    return float(np.linalg.norm(gaps))


def _obb_intersects(first: OrientedBox, second: OrientedBox) -> bool:
    """Use the standard 15-axis SAT test for two transformed oriented boxes."""
    axes_first = _axes(first)
    axes_second = _axes(second)
    center_delta = _subtract(second.transform.translation, first.transform.translation)
    half_first = (first.size_x_m / 2.0, first.size_y_m / 2.0, first.size_z_m / 2.0)
    half_second = (second.size_x_m / 2.0, second.size_y_m / 2.0, second.size_z_m / 2.0)
    axes = (
        *axes_first,
        *axes_second,
        *(_cross(a, b) for a in axes_first for b in axes_second),
    )
    for axis in axes:
        length = _length(axis)
        if length <= 1.0e-12:
            continue
        normal = _scale(axis, 1.0 / length)
        first_radius = sum(
            half * abs(_dot(normal, direction))
            for half, direction in zip(half_first, axes_first)
        )
        second_radius = sum(
            half * abs(_dot(normal, direction))
            for half, direction in zip(half_second, axes_second)
        )
        if abs(_dot(center_delta, normal)) > first_radius + second_radius:
            return False
    return True


def _axes(box: OrientedBox) -> tuple[Vec3, Vec3, Vec3]:
    origin = box.transform.apply(Vec3(x_m=0.0, y_m=0.0, z_m=0.0))
    x_axis, y_axis, z_axis = (
        _subtract(box.transform.apply(axis), origin)
        for axis in (
            Vec3(x_m=1.0, y_m=0.0, z_m=0.0),
            Vec3(x_m=0.0, y_m=1.0, z_m=0.0),
            Vec3(x_m=0.0, y_m=0.0, z_m=1.0),
        )
    )
    return (x_axis, y_axis, z_axis)


def _subtract(first: Vec3, second: Vec3) -> Vec3:
    return Vec3(
        x_m=first.x_m - second.x_m,
        y_m=first.y_m - second.y_m,
        z_m=first.z_m - second.z_m,
    )


def _dot(first: Vec3, second: Vec3) -> float:
    return first.x_m * second.x_m + first.y_m * second.y_m + first.z_m * second.z_m


def _cross(first: Vec3, second: Vec3) -> Vec3:
    return Vec3(
        x_m=first.y_m * second.z_m - first.z_m * second.y_m,
        y_m=first.z_m * second.x_m - first.x_m * second.z_m,
        z_m=first.x_m * second.y_m - first.y_m * second.x_m,
    )


def _length(value: Vec3) -> float:
    return sqrt(_dot(value, value))


def _scale(value: Vec3, scalar: float) -> Vec3:
    return Vec3(x_m=value.x_m * scalar, y_m=value.y_m * scalar, z_m=value.z_m * scalar)


def _inverse_rotate(geometry: OrientedBox | ExtrudedPolygon, vector: Vec3) -> Vec3:
    origin = geometry.transform.inverse_apply(Vec3(x_m=0.0, y_m=0.0, z_m=0.0))
    endpoint = geometry.transform.inverse_apply(vector)
    return _subtract(endpoint, origin)


def _normalise(vector: Vec3) -> Vec3:
    magnitude = _length(vector)
    if magnitude <= 1.0e-12:
        raise ValueError("ray direction must be non-zero")
    return _scale(vector, 1.0 / magnitude)


def _point_in_bounds(point: Vec3, bounds: np.ndarray) -> bool:
    values = np.asarray((point.x_m, point.y_m, point.z_m))
    return bool(np.all(bounds[0] <= values) and np.all(values <= bounds[1]))


def _point_in_polygon(
    point: tuple[float, float], vertices: tuple[tuple[float, float], ...]
) -> bool:
    inside = False
    for first, second in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
        if (first[1] > point[1]) == (second[1] > point[1]):
            continue
        intersection_x = (second[0] - first[0]) * (point[1] - first[1]) / (
            second[1] - first[1]
        ) + first[0]
        if point[0] <= intersection_x:
            inside = not inside
    return inside


def _ray_result(
    geometry_id: str,
    classification: QueryClassification,
    distance: float | None,
    reason: str,
) -> RayQueryResult:
    return RayQueryResult(
        geometry_id=geometry_id,
        classification=classification,
        hit=distance is not None,
        distance_m=distance,
        reason=reason,
    )


def _ray_box_distance(
    origin: Vec3,
    direction: Vec3,
    minimum: tuple[float, float, float],
    maximum: tuple[float, float, float],
) -> float | None:
    near, far = -inf, inf
    for origin_component, direction_component, low, high in zip(
        (origin.x_m, origin.y_m, origin.z_m),
        (direction.x_m, direction.y_m, direction.z_m),
        minimum,
        maximum,
        strict=True,
    ):
        if abs(direction_component) <= 1.0e-12:
            if origin_component < low or origin_component > high:
                return None
            continue
        first = (low - origin_component) / direction_component
        second = (high - origin_component) / direction_component
        near = max(near, min(first, second))
        far = min(far, max(first, second))
    if far < max(near, 0.0):
        return None
    return max(near, 0.0)


def _ray_extruded_polygon_distance(
    origin: Vec3, direction: Vec3, geometry: ExtrudedPolygon
) -> float | None:
    """Intersect a vertical extrusion through its caps and side walls."""
    half_height = geometry.height_m / 2.0
    candidates: list[float] = []
    if abs(direction.z_m) > 1.0e-12:
        for cap_z_m in (-half_height, half_height):
            distance = (cap_z_m - origin.z_m) / direction.z_m
            if distance >= 0.0 and _point_in_polygon(
                (
                    origin.x_m + distance * direction.x_m,
                    origin.y_m + distance * direction.y_m,
                ),
                geometry.vertices_xy_m,
            ):
                candidates.append(distance)
    for first, second in zip(
        geometry.vertices_xy_m,
        (*geometry.vertices_xy_m[1:], geometry.vertices_xy_m[0]),
        strict=True,
    ):
        edge_x = second[0] - first[0]
        edge_y = second[1] - first[1]
        determinant = direction.x_m * -edge_y - direction.y_m * -edge_x
        if abs(determinant) <= 1.0e-12:
            continue
        delta_x, delta_y = first[0] - origin.x_m, first[1] - origin.y_m
        distance = (delta_x * -edge_y - delta_y * -edge_x) / determinant
        edge_fraction = (
            direction.x_m * delta_y - direction.y_m * delta_x
        ) / determinant
        z_m = origin.z_m + distance * direction.z_m
        if distance >= 0.0 and 0.0 <= edge_fraction <= 1.0 and abs(z_m) <= half_height:
            candidates.append(distance)
    return min(candidates) if candidates else None
