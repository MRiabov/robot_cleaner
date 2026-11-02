"""Simulator-neutral geometry kernel for compiled scenes."""

from __future__ import annotations

from enum import StrEnum
from math import isfinite
from typing import Annotated, Literal, TypeAlias

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Transform3D,
    Vec3,
    _rotation_matrix,
)

GEOMETRY_KERNEL_REVISION = "m8-geometry-kernel-v1"


class GeometryValidationReason(StrEnum):
    """Stable reasons for a rejected shared geometry form."""

    DEGENERATE_POLYGON = "DEGENERATE_POLYGON"
    SELF_INTERSECTING_POLYGON = "SELF_INTERSECTING_POLYGON"
    CLOCKWISE_POLYGON = "CLOCKWISE_POLYGON"
    MALFORMED_EXTRUSION = "MALFORMED_EXTRUSION"
    REVERSED_VERTICAL_EXTENT_BAND = "REVERSED_VERTICAL_EXTENT_BAND"


class GeometryValidationError(ValueError):
    """Structured geometry rejection kept before any scene object is created."""

    def __init__(self, reason: GeometryValidationReason) -> None:
        self.reason = reason
        super().__init__(reason.value)


class ExtrudedPolygon(BaseModel):
    """A local simple polygon extruded symmetrically along local Z."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["EXTRUDED_POLYGON"] = "EXTRUDED_POLYGON"
    vertices_xy_m: Annotated[tuple[tuple[float, float], ...], Field(min_length=3)]
    height_m: float
    transform: Transform3D = Transform3D()

    @model_validator(mode="after")
    def validate_simple_counterclockwise_polygon(self) -> "ExtrudedPolygon":
        if not isfinite(self.height_m) or self.height_m <= 0.0:
            raise GeometryValidationError(GeometryValidationReason.MALFORMED_EXTRUSION)
        if len(set(self.vertices_xy_m)) != len(self.vertices_xy_m):
            raise GeometryValidationError(GeometryValidationReason.DEGENERATE_POLYGON)
        if _has_self_intersection(self.vertices_xy_m):
            raise GeometryValidationError(
                GeometryValidationReason.SELF_INTERSECTING_POLYGON
            )
        signed_area_twice = _signed_area_twice(self.vertices_xy_m)
        if abs(signed_area_twice) <= 1.0e-12:
            raise GeometryValidationError(GeometryValidationReason.DEGENERATE_POLYGON)
        if signed_area_twice < 0.0:
            raise GeometryValidationError(GeometryValidationReason.CLOCKWISE_POLYGON)
        return self


class HeightFieldReference(BaseModel):
    """A shared reference to a height-field owned by the neutral scene specification."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["HEIGHT_FIELD_REFERENCE"] = "HEIGHT_FIELD_REFERENCE"
    terrain_id: Annotated[str, Field(min_length=1)]
    transform: Transform3D = Transform3D()


class TriangleMeshReference(BaseModel):
    """A combined imported mesh reference with explicit local bounds."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["TRIANGLE_MESH_REFERENCE"] = "TRIANGLE_MESH_REFERENCE"
    mesh_id: Annotated[str, Field(min_length=1)]
    local_bounds: Bounds3D
    transform: Transform3D = Transform3D()


class TriangleMeshGeometry(BaseModel):
    """Explicit watertight local mesh for procedural structural pieces."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["TRIANGLE_MESH"] = "TRIANGLE_MESH"
    vertices: tuple[Vec3, ...] = Field(min_length=4)
    faces: tuple[tuple[int, int, int], ...] = Field(min_length=4)
    transform: Transform3D = Transform3D()

    @model_validator(mode="after")
    def validate_faces(self) -> "TriangleMeshGeometry":
        if any(
            len(set(face)) != 3
            or any(index < 0 or index >= len(self.vertices) for index in face)
            for face in self.faces
        ):
            raise GeometryValidationError(GeometryValidationReason.DEGENERATE_POLYGON)
        return self


SceneGeometry: TypeAlias = (
    OrientedBox
    | ExtrudedPolygon
    | HeightFieldReference
    | TriangleMeshReference
    | TriangleMeshGeometry
)


def _signed_area_twice(vertices: tuple[tuple[float, float], ...]) -> float:
    return sum(
        first[0] * second[1] - second[0] * first[1]
        for first, second in zip(vertices, (*vertices[1:], vertices[0]), strict=True)
    )


def _has_self_intersection(vertices: tuple[tuple[float, float], ...]) -> bool:
    edges = tuple(zip(vertices, (*vertices[1:], vertices[0]), strict=True))
    for first_index, (first_start, first_end) in enumerate(edges):
        for second_index, (second_start, second_end) in enumerate(
            edges[first_index + 1 :], start=first_index + 1
        ):
            if second_index == first_index + 1 or (
                first_index == 0 and second_index == len(edges) - 1
            ):
                continue
            if _segments_intersect(first_start, first_end, second_start, second_end):
                return True
    return False


def _segments_intersect(
    first_start: tuple[float, float],
    first_end: tuple[float, float],
    second_start: tuple[float, float],
    second_end: tuple[float, float],
) -> bool:
    def orientation(
        origin: tuple[float, float],
        first: tuple[float, float],
        second: tuple[float, float],
    ) -> float:
        return (first[0] - origin[0]) * (second[1] - origin[1]) - (
            first[1] - origin[1]
        ) * (second[0] - origin[0])

    first = orientation(first_start, first_end, second_start)
    second = orientation(first_start, first_end, second_end)
    third = orientation(second_start, second_end, first_start)
    fourth = orientation(second_start, second_end, first_end)
    return first * second <= 0.0 and third * fourth <= 0.0


def world_frame_vertices(geometry: SceneGeometry) -> tuple[Vec3, ...] | None:
    """Return exact transformed vertices where the supported form defines them."""
    if isinstance(geometry, OrientedBox):
        half = (
            geometry.size_x_m / 2.0,
            geometry.size_y_m / 2.0,
            geometry.size_z_m / 2.0,
        )
        return tuple(
            geometry.transform.apply(Vec3(x_m=x, y_m=y, z_m=z))
            for x in (-half[0], half[0])
            for y in (-half[1], half[1])
            for z in (-half[2], half[2])
        )
    if isinstance(geometry, ExtrudedPolygon):
        half = geometry.height_m / 2.0
        return tuple(
            geometry.transform.apply(Vec3(x_m=x, y_m=y, z_m=z))
            for x, y in geometry.vertices_xy_m
            for z in (-half, half)
        )
    if isinstance(geometry, TriangleMeshReference):
        bounds = geometry.local_bounds
        return tuple(
            geometry.transform.apply(Vec3(x_m=x, y_m=y, z_m=z))
            for x in (bounds.minimum.x_m, bounds.maximum.x_m)
            for y in (bounds.minimum.y_m, bounds.maximum.y_m)
            for z in (bounds.minimum.z_m, bounds.maximum.z_m)
        )
    if isinstance(geometry, TriangleMeshGeometry):
        return tuple(geometry.transform.apply(vertex) for vertex in geometry.vertices)
    return None


def world_frame_bounds(geometry: SceneGeometry) -> Bounds3D | None:
    """Derive axis-aligned job site bounds exclusively from supported geometry and transforms."""
    bounds = world_frame_bounds_array(geometry)
    if bounds is None:
        return None
    return _bounds_from_array(bounds)


def _bounds_from_array(bounds: np.ndarray) -> Bounds3D:
    """Cross one numeric ``[minimum, maximum]`` buffer into the typed contract."""
    return Bounds3D(
        minimum=Vec3(
            x_m=float(bounds[0, 0]),
            y_m=float(bounds[0, 1]),
            z_m=float(bounds[0, 2]),
        ),
        maximum=Vec3(
            x_m=float(bounds[1, 0]),
            y_m=float(bounds[1, 1]),
            z_m=float(bounds[1, 2]),
        ),
    )


def world_frame_bounds_array(geometry: SceneGeometry) -> np.ndarray | None:
    """Return one numeric ``[minimum, maximum]`` AABB without allocating geometry."""
    if isinstance(geometry, HeightFieldReference):
        return None
    transform = geometry.transform
    translation_xyz_m = (
        transform.translation.x_m,
        transform.translation.y_m,
        transform.translation.z_m,
    )
    translation = np.asarray(translation_xyz_m, dtype=float)
    angles = (transform.roll_deg, transform.pitch_deg, transform.yaw_deg)
    if isinstance(geometry, OrientedBox):
        return _oriented_box_bounds_array(
            translation_xyz_m,
            (geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
            angles,
        )
    if isinstance(geometry, TriangleMeshReference):
        local_minimum = np.asarray(
            (
                geometry.local_bounds.minimum.x_m,
                geometry.local_bounds.minimum.y_m,
                geometry.local_bounds.minimum.z_m,
            )
        )
        local_maximum = np.asarray(
            (
                geometry.local_bounds.maximum.x_m,
                geometry.local_bounds.maximum.y_m,
                geometry.local_bounds.maximum.z_m,
            )
        )
        local_center = (local_minimum + local_maximum) / 2.0
        local_half = (local_maximum - local_minimum) / 2.0
        rotation = np.asarray(transform.rotation_matrix)
        center = rotation @ local_center + translation
        extent = np.abs(rotation) @ local_half
        return np.stack((center - extent, center + extent))
    if isinstance(geometry, ExtrudedPolygon):
        half = geometry.height_m / 2.0
        planar = np.asarray(geometry.vertices_xy_m, dtype=float)
        vertices = np.empty((len(planar) * 2, 3), dtype=float)
        vertices[0::2, :2] = planar
        vertices[1::2, :2] = planar
        vertices[0::2, 2] = -half
        vertices[1::2, 2] = half
    else:
        vertices = np.asarray(
            [(vertex.x_m, vertex.y_m, vertex.z_m) for vertex in geometry.vertices],
            dtype=float,
        )
    if angles != (0.0, 0.0, 0.0):
        vertices = vertices @ np.asarray(transform.rotation_matrix).T
    vertices += translation
    return np.stack((vertices.min(axis=0), vertices.max(axis=0)))


def _oriented_box_bounds_array(
    center_xyz_m: tuple[float, float, float],
    size_xyz_m: tuple[float, float, float],
    euler_deg: tuple[float, float, float],
) -> np.ndarray:
    """Return a transformed box AABB directly from contiguous numeric inputs."""
    center = np.asarray(center_xyz_m, dtype=float)
    half = np.asarray(size_xyz_m, dtype=float) / 2.0
    if euler_deg == (0.0, 0.0, 0.0):
        return np.stack((center - half, center + half))
    extent = np.abs(np.asarray(_rotation_matrix(*euler_deg))) @ half
    return np.stack((center - extent, center + extent))
