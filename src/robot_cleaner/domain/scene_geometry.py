"""Shared simulator-neutral geometry and transform kernel for compiled scenes."""

from __future__ import annotations

from math import cos, radians, sin, sqrt
from typing import Annotated, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, model_validator


GEOMETRY_KERNEL_REVISION = "m8-geometry-kernel-v1"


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
    rotation_quaternion: tuple[float, float, float, float] | None = None

    @model_validator(mode="after")
    def validate_rotation_quaternion(self) -> "Transform3D":
        """Require a normalized finite quaternion when composition supplies one."""
        if self.rotation_quaternion is None:
            return self
        magnitude = sqrt(sum(value * value for value in self.rotation_quaternion))
        if magnitude <= 1.0e-12:
            raise ValueError("rotation quaternion must be non-zero")
        if abs(magnitude - 1.0) > 1.0e-9:
            raise ValueError("rotation quaternion must be normalized")
        return self

    def apply(self, point: Vec3) -> Vec3:
        """Transform a local point to parent coordinates using intrinsic XYZ Euler angles."""
        qw, qx, qy, qz = self._quaternion()
        x1 = (1.0 - 2.0 * (qy * qy + qz * qz)) * point.x_m
        x1 += 2.0 * (qx * qy - qz * qw) * point.y_m
        x1 += 2.0 * (qx * qz + qy * qw) * point.z_m
        y1 = 2.0 * (qx * qy + qz * qw) * point.x_m
        y1 += (1.0 - 2.0 * (qx * qx + qz * qz)) * point.y_m
        y1 += 2.0 * (qy * qz - qx * qw) * point.z_m
        z1 = 2.0 * (qx * qz - qy * qw) * point.x_m
        z1 += 2.0 * (qy * qz + qx * qw) * point.y_m
        z1 += (1.0 - 2.0 * (qx * qx + qy * qy)) * point.z_m
        return Vec3(
            x_m=x1 + self.translation.x_m,
            y_m=y1 + self.translation.y_m,
            z_m=z1 + self.translation.z_m,
        )

    def compose(self, child: "Transform3D") -> "Transform3D":
        """Compose a child local transform into this parent frame."""
        translation = self.apply(child.translation)
        parent_qw, parent_qx, parent_qy, parent_qz = self._quaternion()
        child_qw, child_qx, child_qy, child_qz = child._quaternion()
        quaternion = _normalize_quaternion(
            (
                parent_qw * child_qw
                - parent_qx * child_qx
                - parent_qy * child_qy
                - parent_qz * child_qz,
                parent_qw * child_qx
                + parent_qx * child_qw
                + parent_qy * child_qz
                - parent_qz * child_qy,
                parent_qw * child_qy
                - parent_qx * child_qz
                + parent_qy * child_qw
                + parent_qz * child_qx,
                parent_qw * child_qz
                + parent_qx * child_qy
                - parent_qy * child_qx
                + parent_qz * child_qw,
            )
        )
        return Transform3D(
            translation=translation,
            rotation_quaternion=quaternion,
        )

    def _quaternion(self) -> tuple[float, float, float, float]:
        if self.rotation_quaternion is not None:
            return self.rotation_quaternion
        roll, pitch, yaw = map(radians, (self.roll_deg, self.pitch_deg, self.yaw_deg))
        half_roll, half_pitch, half_yaw = roll / 2.0, pitch / 2.0, yaw / 2.0
        return (
            cos(half_roll) * cos(half_pitch) * cos(half_yaw)
            + sin(half_roll) * sin(half_pitch) * sin(half_yaw),
            sin(half_roll) * cos(half_pitch) * cos(half_yaw)
            - cos(half_roll) * sin(half_pitch) * sin(half_yaw),
            cos(half_roll) * sin(half_pitch) * cos(half_yaw)
            + sin(half_roll) * cos(half_pitch) * sin(half_yaw),
            cos(half_roll) * cos(half_pitch) * sin(half_yaw)
            - sin(half_roll) * sin(half_pitch) * cos(half_yaw),
        )


def _normalize_quaternion(
    values: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    magnitude = sqrt(sum(value * value for value in values))
    return tuple(value / magnitude for value in values)  # type: ignore[return-value]


class Bounds3D(BaseModel):
    """Axis-aligned world bounds derived from transformed geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum: Vec3
    maximum: Vec3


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
    height_m: Annotated[float, Field(gt=0.0)]
    transform: Transform3D = Transform3D()

    @model_validator(mode="after")
    def validate_unique_vertices(self) -> "ExtrudedPolygon":
        if len(set(self.vertices_xy_m)) != len(self.vertices_xy_m):
            raise ValueError("extruded polygon vertices must be unique")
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


SceneGeometry: TypeAlias = (
    OrientedBox | ExtrudedPolygon | HeightFieldReference | TriangleMeshReference
)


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
    return None


def world_bounds(geometry: SceneGeometry) -> Bounds3D | None:
    """Derive axis-aligned site bounds exclusively from supported geometry and transforms."""
    vertices = world_vertices(geometry)
    if vertices is None:
        return None
    return Bounds3D(
        minimum=Vec3(
            x_m=min(item.x_m for item in vertices),
            y_m=min(item.y_m for item in vertices),
            z_m=min(item.z_m for item in vertices),
        ),
        maximum=Vec3(
            x_m=max(item.x_m for item in vertices),
            y_m=max(item.y_m for item in vertices),
            z_m=max(item.z_m for item in vertices),
        ),
    )
