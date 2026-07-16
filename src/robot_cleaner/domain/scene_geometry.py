"""Shared simulator-neutral geometry and transform kernel for compiled scenes."""

from __future__ import annotations

from enum import StrEnum
from math import asin, atan2, cos, isfinite, radians, sin, sqrt
from typing import Annotated, Literal, TypeAlias

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

GEOMETRY_KERNEL_REVISION = "m8-geometry-kernel-v1"


class GeometryValidationReason(StrEnum):
    """Stable reasons for a rejected shared geometry form."""

    DEGENERATE_POLYGON = "DEGENERATE_POLYGON"
    SELF_INTERSECTING_POLYGON = "SELF_INTERSECTING_POLYGON"
    CLOCKWISE_POLYGON = "CLOCKWISE_POLYGON"
    MALFORMED_EXTRUSION = "MALFORMED_EXTRUSION"
    REVERSED_ELEVATION_BAND = "REVERSED_ELEVATION_BAND"


class GeometryValidationError(ValueError):
    """Structured geometry rejection retained by pre-materialization validation."""

    def __init__(self, reason: GeometryValidationReason) -> None:
        self.reason = reason
        super().__init__(reason.value)


class Vec3(BaseModel):
    """A site-frame Cartesian point or vector in metres."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float
    z_m: float


class Transform3D(BaseModel):
    """Intrinsic XYZ local-to-parent transform; site frame uses right-handed metres."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    translation: Vec3 = Vec3(x_m=0.0, y_m=0.0, z_m=0.0)
    roll_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    pitch_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    def apply(self, point: Vec3) -> Vec3:
        """Transform a local point to parent coordinates using intrinsic XYZ Euler angles."""
        rotated = self.apply_vector(point)
        return Vec3(
            x_m=rotated.x_m + self.translation.x_m,
            y_m=rotated.y_m + self.translation.y_m,
            z_m=rotated.z_m + self.translation.z_m,
        )

    def apply_vector(self, vector: Vec3) -> Vec3:
        """Rotate a local free vector without applying the translation."""
        return _apply_rotation(self.rotation_matrix, vector)

    def apply_normal(self, normal: Vec3) -> Vec3:
        """Rotate and normalize a local surface normal under this rigid transform."""
        return _normalised(self.apply_vector(normal))

    @property
    def rotation_matrix(self) -> "RotationMatrix":
        """Return the local-to-parent rotation matrix for the documented Euler convention."""
        return _rotation_matrix(self.roll_deg, self.pitch_deg, self.yaw_deg)

    def compose(self, child: "Transform3D") -> "Transform3D":
        """Compose a child local transform into this parent frame."""
        translation = self.apply(child.translation)
        rotation = _multiply_rotation(self.rotation_matrix, child.rotation_matrix)
        roll_deg, pitch_deg, yaw_deg = _euler_xyz_from_rotation(rotation)
        return Transform3D(
            translation=translation,
            roll_deg=roll_deg,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
        )

    def inverse_apply(self, point: Vec3) -> Vec3:
        """Map a parent-frame point into this transform's local frame."""
        relative = Vec3(
            x_m=point.x_m - self.translation.x_m,
            y_m=point.y_m - self.translation.y_m,
            z_m=point.z_m - self.translation.z_m,
        )
        return _apply_rotation(_transpose_rotation(self.rotation_matrix), relative)


RotationMatrix: TypeAlias = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


def _rotation_matrix(
    roll_deg: float, pitch_deg: float, yaw_deg: float
) -> RotationMatrix:
    """Return the canonical intrinsic-XYZ rotation without allocating models."""
    roll, pitch, yaw = map(radians, (roll_deg, pitch_deg, yaw_deg))
    return (
        (
            cos(yaw) * cos(pitch),
            cos(yaw) * sin(pitch) * sin(roll) - sin(yaw) * cos(roll),
            cos(yaw) * sin(pitch) * cos(roll) + sin(yaw) * sin(roll),
        ),
        (
            sin(yaw) * cos(pitch),
            sin(yaw) * sin(pitch) * sin(roll) + cos(yaw) * cos(roll),
            sin(yaw) * sin(pitch) * cos(roll) - cos(yaw) * sin(roll),
        ),
        (-sin(pitch), cos(pitch) * sin(roll), cos(pitch) * cos(roll)),
    )


def _apply_rotation(rotation: RotationMatrix, vector: Vec3) -> Vec3:
    return Vec3(
        x_m=rotation[0][0] * vector.x_m
        + rotation[0][1] * vector.y_m
        + rotation[0][2] * vector.z_m,
        y_m=rotation[1][0] * vector.x_m
        + rotation[1][1] * vector.y_m
        + rotation[1][2] * vector.z_m,
        z_m=rotation[2][0] * vector.x_m
        + rotation[2][1] * vector.y_m
        + rotation[2][2] * vector.z_m,
    )


def _multiply_rotation(first: RotationMatrix, second: RotationMatrix) -> RotationMatrix:
    return tuple(
        tuple(
            sum(first[row][index] * second[index][column] for index in range(3))
            for column in range(3)
        )
        for row in range(3)
    )  # type: ignore[return-value]


def _transpose_rotation(rotation: RotationMatrix) -> RotationMatrix:
    return tuple(
        tuple(rotation[column][row] for column in range(3)) for row in range(3)
    )  # type: ignore[return-value]


def _euler_xyz_from_rotation(rotation: RotationMatrix) -> tuple[float, float, float]:
    """Recover an equivalent intrinsic-XYZ Euler triplet from a rigid rotation.

    The gimbal-lock branch selects roll zero and preserves the combined yaw/roll
    orientation.  It is still the same matrix, so composition remains correct.
    """
    pitch = asin(max(-1.0, min(1.0, -rotation[2][0])))
    cos_pitch = cos(pitch)
    if abs(cos_pitch) > 1.0e-12:
        roll = atan2(rotation[2][1], rotation[2][2])
        yaw = atan2(rotation[1][0], rotation[0][0])
    else:
        roll = 0.0
        yaw = atan2(-rotation[0][1], rotation[1][1])
    return (
        roll * 180.0 / 3.141592653589793,
        pitch * 180.0 / 3.141592653589793,
        yaw * 180.0 / 3.141592653589793,
    )


def _normalised(vector: Vec3) -> Vec3:
    magnitude = sqrt(vector.x_m**2 + vector.y_m**2 + vector.z_m**2)
    if magnitude <= 1.0e-12:
        raise ValueError("normal vector must be non-zero")
    return Vec3(
        x_m=vector.x_m / magnitude,
        y_m=vector.y_m / magnitude,
        z_m=vector.z_m / magnitude,
    )


class Bounds3D(BaseModel):
    """Axis-aligned world bounds derived from transformed geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum: Vec3
    maximum: Vec3


class ElevationBand(BaseModel):
    """Inclusive vertical extent used by terrain and region placement contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_z_m: float
    maximum_z_m: float

    @model_validator(mode="after")
    def validate_order(self) -> "ElevationBand":
        if self.maximum_z_m < self.minimum_z_m:
            raise GeometryValidationError(
                GeometryValidationReason.REVERSED_ELEVATION_BAND
            )
        return self


class OrientedBox(BaseModel):
    """A shared local box primitive with a typed local-to-parent transform."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["ORIENTED_BOX"] = "ORIENTED_BOX"
    size_x_m: Annotated[float, Field(gt=0.0)]
    size_y_m: Annotated[float, Field(gt=0.0)]
    size_z_m: Annotated[float, Field(gt=0.0)]
    transform: Transform3D = Transform3D()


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
    """A normalized imported mesh reference with explicit local bounds."""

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


def world_vertices(geometry: SceneGeometry) -> tuple[Vec3, ...] | None:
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


def world_bounds(geometry: SceneGeometry) -> Bounds3D | None:
    """Derive axis-aligned site bounds exclusively from supported geometry and transforms."""
    bounds = world_bounds_array(geometry)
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


def world_bounds_array(geometry: SceneGeometry) -> np.ndarray | None:
    """Return one numeric ``[minimum, maximum]`` AABB without model allocation."""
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
