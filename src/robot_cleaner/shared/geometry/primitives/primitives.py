"""The simulator-neutral geometry primitives every epic composes from."""

from __future__ import annotations

from math import asin, atan2, cos, radians, sin, sqrt
from typing import Annotated, Literal, TypeAlias, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Point2D(BaseModel):
    """A point in metres in the local, right-handed job site XY frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float


class Polygon2D(BaseModel):
    """A simple closed polygon represented by its non-repeated vertices."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    vertices: tuple[Point2D, ...]

    @model_validator(mode="after")
    def validate_simple_polygon(self) -> "Polygon2D":
        """Reject degenerate and self-intersecting region definitions at the polygon edge."""
        if len(self.vertices) < 3:
            raise ValueError("a polygon requires at least three vertices")
        if len({(point.x_m, point.y_m) for point in self.vertices}) != len(
            self.vertices
        ):
            raise ValueError("polygon vertices must be unique")
        if abs(_signed_area(self.vertices)) <= 1.0e-9:
            raise ValueError("polygon must enclose a non-zero area")
        edges = tuple(_edges(self.vertices))
        for index, first in enumerate(edges):
            for other_index, second in enumerate(edges[index + 1 :], start=index + 1):
                if _edges_are_adjacent(index, other_index, len(edges)):
                    continue
                if _segments_intersect(*first, *second):
                    raise ValueError("polygon edges must not self-intersect")
        return self


class Vec3(BaseModel):
    """A job site frame Cartesian point or vector in metres."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float
    z_m: float


class Transform3D(BaseModel):
    """Intrinsic XYZ local-to-parent transform; the job site frame uses right-handed metres."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    translation: Vec3 = Vec3(x_m=0.0, y_m=0.0, z_m=0.0)
    roll_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    pitch_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    def apply(self, point: Vec3) -> Vec3:
        """Transform a local point to parent coordinates using extrinsic XYZ Euler angles."""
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
        """Rotate a local normal and turn it into a unit vector under this rigid transform."""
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
    """Return the canonical extrinsic-XYZ rotation (Rz * Ry * Rx) without allocating."""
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
    return cast(
        RotationMatrix,
        tuple(
            tuple(
                sum(first[row][index] * second[index][column] for index in range(3))
                for column in range(3)
            )
            for row in range(3)
        ),
    )


def _transpose_rotation(rotation: RotationMatrix) -> RotationMatrix:
    return cast(
        RotationMatrix,
        tuple(tuple(rotation[column][row] for column in range(3)) for row in range(3)),
    )


def _euler_xyz_from_rotation(rotation: RotationMatrix) -> tuple[float, float, float]:
    """Recover an equivalent extrinsic-XYZ Euler triplet from a rigid rotation.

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
    """Axis-aligned world-frame bounds derived from transformed geometry."""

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


def _signed_area(vertices: tuple[Point2D, ...]) -> float:
    return (
        sum(
            start.x_m * end.y_m - end.x_m * start.y_m for start, end in _edges(vertices)
        )
        / 2.0
    )


def _edges(vertices: tuple[Point2D, ...]) -> tuple[tuple[Point2D, Point2D], ...]:
    return tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)])
        for index in range(len(vertices))
    )


def _edges_are_adjacent(first: int, second: int, count: int) -> bool:
    return second == first + 1 or (first == 0 and second == count - 1)


def _segments_intersect(
    first_start: Point2D,
    first_end: Point2D,
    second_start: Point2D,
    second_end: Point2D,
) -> bool:
    def orientation(origin: Point2D, first: Point2D, second: Point2D) -> float:
        return (first.x_m - origin.x_m) * (second.y_m - origin.y_m) - (
            first.y_m - origin.y_m
        ) * (second.x_m - origin.x_m)

    first = orientation(first_start, first_end, second_start)
    second = orientation(first_start, first_end, second_end)
    third = orientation(second_start, second_end, first_start)
    fourth = orientation(second_start, second_end, first_end)
    return first * second < 0.0 and third * fourth < 0.0
