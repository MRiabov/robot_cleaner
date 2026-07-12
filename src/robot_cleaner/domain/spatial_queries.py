"""Generic spatial index and typed query results derived from shared geometry."""

from __future__ import annotations

from enum import StrEnum
from itertools import combinations
from math import sqrt
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.scene_geometry import (
    Bounds3D,
    OrientedBox,
    SceneGeometry,
    Vec3,
    world_bounds,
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
        value = world_bounds(self.geometry)
        if value is None:
            raise ValueError(f"geometry {self.geometry_id} has no finite world bounds")
        return value


class SpatialQueryResult(BaseModel):
    """Evidence for overlap/clearance queries with involved geometry IDs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_geometry_id: str
    second_geometry_id: str
    classification: QueryClassification
    intersects: bool
    distance_m: float = Field(ge=0.0)
    reason: str


class SpatialIndex:
    """Deterministic broad phase derived only from centrally computed bounds."""

    def __init__(self, entries: Iterable[SpatialEntry]) -> None:
        self._entries = tuple(sorted(entries, key=lambda entry: entry.geometry_id))

    def broad_phase_pairs(self) -> tuple[tuple[SpatialEntry, SpatialEntry], ...]:
        """Return every AABB-overlapping candidate pair without semantic filtering."""
        return tuple(
            (first, second)
            for first, second in combinations(self._entries, 2)
            if _aabb_intersects(first.bounds, second.bounds)
        )

    def query(
        self, first_geometry_id: str, second_geometry_id: str
    ) -> SpatialQueryResult:
        """Return exact OBB evidence when available, else a conservative result."""
        by_id = {entry.geometry_id: entry for entry in self._entries}
        first, second = by_id[first_geometry_id], by_id[second_geometry_id]
        if isinstance(first.geometry, OrientedBox) and isinstance(
            second.geometry, OrientedBox
        ):
            intersects = _obb_intersects(first.geometry, second.geometry)
            return SpatialQueryResult(
                first_geometry_id=first_geometry_id,
                second_geometry_id=second_geometry_id,
                classification=QueryClassification.EXACT,
                intersects=intersects,
                distance_m=0.0
                if intersects
                else _aabb_distance(first.bounds, second.bounds),
                reason="ORIENTED_BOX_SAT",
            )
        intersects = _aabb_intersects(first.bounds, second.bounds)
        return SpatialQueryResult(
            first_geometry_id=first_geometry_id,
            second_geometry_id=second_geometry_id,
            classification=QueryClassification.CONSERVATIVE,
            intersects=intersects,
            distance_m=0.0
            if intersects
            else _aabb_distance(first.bounds, second.bounds),
            reason="WORLD_BOUNDS_CONSERVATIVE",
        )


def _aabb_intersects(first: Bounds3D, second: Bounds3D) -> bool:
    return (
        first.minimum.x_m <= second.maximum.x_m
        and second.minimum.x_m <= first.maximum.x_m
        and first.minimum.y_m <= second.maximum.y_m
        and second.minimum.y_m <= first.maximum.y_m
        and first.minimum.z_m <= second.maximum.z_m
        and second.minimum.z_m <= first.maximum.z_m
    )


def _aabb_distance(first: Bounds3D, second: Bounds3D) -> float:
    gaps = (
        max(
            first.minimum.x_m - second.maximum.x_m,
            second.minimum.x_m - first.maximum.x_m,
            0.0,
        ),
        max(
            first.minimum.y_m - second.maximum.y_m,
            second.minimum.y_m - first.maximum.y_m,
            0.0,
        ),
        max(
            first.minimum.z_m - second.maximum.z_m,
            second.minimum.z_m - first.maximum.z_m,
            0.0,
        ),
    )
    return sqrt(sum(value * value for value in gaps))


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
    return tuple(
        _subtract(box.transform.apply(axis), origin)
        for axis in (
            Vec3(x_m=1.0, y_m=0.0, z_m=0.0),
            Vec3(x_m=0.0, y_m=1.0, z_m=0.0),
            Vec3(x_m=0.0, y_m=0.0, z_m=1.0),
        )
    )  # type: ignore[return-value]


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
