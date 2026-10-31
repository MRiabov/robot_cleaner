"""Bounded low-resolution procedural meshes for recognisable M8 vegetation."""

from __future__ import annotations

from math import cos, pi, sin
from random import Random

from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3
from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshGeometry


def build_vegetation_mesh(
    *,
    form: str,
    size_m: tuple[float, float, float],
    variation_seed: int,
    transform: Transform3D,
) -> TriangleMeshGeometry:
    """Return a deterministic watertight component mesh inside declared bounds."""
    random = Random(variation_seed)
    vertices: list[Vec3] = []
    faces: list[tuple[int, int, int]] = []
    sx_m, sy_m, sz_m = size_m
    if form in {"TRUNK", "BRANCH"}:
        _append_frustum(
            vertices,
            faces,
            bottom_radius_m=min(sx_m, sy_m) * (0.50 if form == "TRUNK" else 0.46),
            top_radius_m=min(sx_m, sy_m) * (0.34 if form == "TRUNK" else 0.18),
            height_m=sz_m,
            segments=10,
        )
    elif form == "ROOT":
        _append_ellipsoid(vertices, faces, (0.0, 0.0, -0.12 * sz_m), size_m, 12)
        for index in range(6):
            angle = index * pi / 3.0 + random.uniform(-0.12, 0.12)
            _append_ellipsoid(
                vertices,
                faces,
                (0.27 * sx_m * cos(angle), 0.27 * sy_m * sin(angle), 0.0),
                (0.54 * sx_m, 0.22 * sy_m, 0.54 * sz_m),
                8,
            )
    elif form == "HEDGE":
        along_x = sx_m >= sy_m
        length_m = sx_m if along_x else sy_m
        depth_m = sy_m if along_x else sx_m
        count = max(3, round(length_m / max(0.45, depth_m * 0.72)))
        for index in range(count):
            offset_m = ((index + 0.5) / count - 0.5) * length_m * 0.92
            centre = (offset_m if along_x else 0.0, 0.0 if along_x else offset_m, 0.0)
            width = length_m / count * random.uniform(1.08, 1.28)
            component = (
                width if along_x else depth_m,
                depth_m if along_x else width,
                sz_m * random.uniform(0.88, 1.0),
            )
            _append_ellipsoid(vertices, faces, centre, component, 8)
    else:
        cluster_count = {"CANOPY": 7, "SHRUB": 4, "TOPIARY": 3, "PLANT": 6}[form]
        for index in range(cluster_count):
            if form == "TOPIARY":
                fraction = index / max(1, cluster_count - 1)
                centre = (0.0, 0.0, (fraction - 0.5) * sz_m * 0.58)
                component = (sx_m, sy_m, sz_m * 0.48)
            elif form == "PLANT":
                angle = index * 2.0 * pi / cluster_count
                centre = (
                    cos(angle) * sx_m * 0.20,
                    sin(angle) * sy_m * 0.20,
                    -sz_m * 0.08 + (index % 2) * sz_m * 0.12,
                )
                component = (sx_m * 0.46, sy_m * 0.26, sz_m * 0.72)
            else:
                angle = index * 2.0 * pi / cluster_count
                centre = (
                    cos(angle) * sx_m * random.uniform(0.08, 0.22),
                    sin(angle) * sy_m * random.uniform(0.08, 0.22),
                    random.uniform(-0.12, 0.14) * sz_m,
                )
                component = (
                    sx_m * random.uniform(0.48, 0.68),
                    sy_m * random.uniform(0.48, 0.68),
                    sz_m * random.uniform(0.52, 0.72),
                )
            _append_ellipsoid(vertices, faces, centre, component, 10)
    # Every index is emitted by the bounded builders above.  Avoid recursively
    # revalidating hundreds of already-typed Vec3 records in this trusted,
    # scene-scale hot path; external mesh inputs still use normal Pydantic
    # validation at their boundary.
    return TriangleMeshGeometry.model_construct(
        vertices=tuple(vertices), faces=tuple(faces), transform=transform
    )


def _append_frustum(
    vertices: list[Vec3],
    faces: list[tuple[int, int, int]],
    *,
    bottom_radius_m: float,
    top_radius_m: float,
    height_m: float,
    segments: int,
) -> None:
    start = len(vertices)
    half_height_m = height_m / 2.0
    for z_m, radius_m in (
        (-half_height_m, bottom_radius_m),
        (half_height_m, top_radius_m),
    ):
        vertices.extend(
            Vec3(
                x_m=radius_m * cos(index * 2.0 * pi / segments),
                y_m=radius_m * sin(index * 2.0 * pi / segments),
                z_m=z_m,
            )
            for index in range(segments)
        )
    bottom = len(vertices)
    vertices.append(Vec3(x_m=0.0, y_m=0.0, z_m=-half_height_m))
    top = len(vertices)
    vertices.append(Vec3(x_m=0.0, y_m=0.0, z_m=half_height_m))
    for index in range(segments):
        following = (index + 1) % segments
        low, next_low = start + index, start + following
        high, next_high = start + segments + index, start + segments + following
        faces.extend(
            (
                (bottom, next_low, low),
                (top, high, next_high),
                (low, next_low, next_high),
                (low, next_high, high),
            )
        )


def _append_ellipsoid(
    vertices: list[Vec3],
    faces: list[tuple[int, int, int]],
    centre_m: tuple[float, float, float],
    size_m: tuple[float, float, float],
    segments: int,
) -> None:
    start = len(vertices)
    cx_m, cy_m, cz_m = centre_m
    rx_m, ry_m, rz_m = (dimension / 2.0 for dimension in size_m)
    rings = 3
    vertices.append(Vec3(x_m=cx_m, y_m=cy_m, z_m=cz_m - rz_m))
    for ring in range(1, rings + 1):
        latitude = -pi / 2.0 + ring * pi / (rings + 1)
        vertices.extend(
            Vec3(
                x_m=cx_m + rx_m * cos(latitude) * cos(index * 2.0 * pi / segments),
                y_m=cy_m + ry_m * cos(latitude) * sin(index * 2.0 * pi / segments),
                z_m=cz_m + rz_m * sin(latitude),
            )
            for index in range(segments)
        )
    top = len(vertices)
    vertices.append(Vec3(x_m=cx_m, y_m=cy_m, z_m=cz_m + rz_m))
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((start, start + 1 + following, start + 1 + index))
        for ring in range(rings - 1):
            low = start + 1 + ring * segments + index
            next_low = start + 1 + ring * segments + following
            high, next_high = low + segments, next_low + segments
            faces.extend(((low, next_low, next_high), (low, next_high, high)))
        last = start + 1 + (rings - 1) * segments
        faces.append((top, last + index, last + following))
