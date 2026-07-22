"""Batch immutable collision-disabled USD geometry for the Genesis raster path."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import cos, radians, sin
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Protocol

import numpy as np
import trimesh
from pxr import Usd, UsdGeom

from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.evaluation.artifact_contracts import UsdSidecarEntry

VISUAL_BATCH_REVISION = "m9-static-visual-geometry-batch-v2"


class UvMapping(Protocol):
    physical_size_m: tuple[float, float]
    rotation_quadrants: int
    offset_u: float
    offset_v: float


@dataclass(frozen=True)
class VisualBatchResult:
    """Materialized batch entities and stable semantic triangle locators."""

    entities: Mapping[str, object]
    locators: Mapping[str, str]
    batch_count: int

    @property
    def semantic_ids(self) -> frozenset[str]:
        return frozenset(self.entities)


@dataclass(frozen=True)
class _GeometryMember:
    entry: UsdSidecarEntry
    vertices: np.ndarray
    texture_coordinates: tuple[tuple[float, float], ...]
    faces: tuple[tuple[int, int, int], ...]


def add_static_visual_batches(
    gs: Any,
    scene: Any,
    stage: Usd.Stage,
    entries: tuple[UsdSidecarEntry, ...],
    *,
    aggregate_semantic_ids: frozenset[str],
    excluded_semantic_ids: frozenset[str],
    selected_semantic_ids: frozenset[str] | None,
    batch_key_resolver: Callable[[str], str | None],
    surface_resolver: Callable[[Any, str, bool], Any] | None,
    uv_resolver: Callable[[str], UvMapping | None] | None,
    runtime_meshes: Mapping[str, Path] | None = None,
    runtime_textures: Mapping[str, Path] | None = None,
    runtime_surface_resolver: Callable[[Any, Path], Any] | None = None,
    visual_context_as_rigid: bool = False,
) -> VisualBatchResult:
    """Create one solver-type-preserving mesh per fixed appearance group."""
    groups: dict[tuple[str, str, bool, bool], list[_GeometryMember]] = defaultdict(list)
    for entry in entries:
        if entry.semantic_id in excluded_semantic_ids:
            continue
        if (
            selected_semantic_ids is not None
            and entry.semantic_id not in selected_semantic_ids
        ):
            continue
        if (
            entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            and entry.semantic_id not in aggregate_semantic_ids
        ):
            continue
        root = stage.GetPrimAtPath(entry.prim_path)
        prim = stage.GetPrimAtPath(entry.geometry_prim_path)
        texture_path = (
            runtime_textures.get(entry.geometry_digest)
            if runtime_textures is not None
            else None
        )
        if texture_path is not None:
            key = f"runtime-texture:{texture_path}"
            surface_mode = str(texture_path)
        else:
            key = batch_key_resolver(entry.semantic_id)
            surface_mode = "resolved"
        if key is None:
            continue
        values = {
            op.GetOpName().split(":")[-1]: op.Get()
            for op in UsdGeom.Xformable(root).GetOrderedXformOps()
        }
        uv_mapping = uv_resolver(entry.semantic_id) if uv_resolver is not None else None
        position = _float_tuple(values.get("translate", (0.0, 0.0, 0.0)))
        euler_degrees = _float_tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0)))
        scale = _float_tuple(values.get("scale", (1.0, 1.0, 1.0)))
        geometry = (
            _cube_geometry(prim, position, euler_degrees, uv_mapping)
            if prim.IsA(UsdGeom.Cube)
            else _mesh_geometry(
                root,
                UsdGeom.Mesh(prim),
                position,
                euler_degrees,
                scale,
                uv_mapping,
                runtime_meshes.get(entry.geometry_digest)
                if runtime_meshes is not None
                else None,
            )
            if prim.IsA(UsdGeom.Mesh)
            and not (
                root.GetCustomDataByKey("m8:runtime_glb_sha256") is not None
                and texture_path is None
            )
            else None
        )
        if geometry is None:
            continue
        vertices, texture_coordinates, faces = geometry
        supports_uv = uv_mapping is not None or texture_path is not None
        context_member = entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
        groups[(key, surface_mode, supports_uv, context_member)].append(
            _GeometryMember(entry, vertices, texture_coordinates, faces)
        )

    entities: dict[str, object] = {}
    locators: dict[str, str] = {}
    sorted_groups = sorted(groups.items())
    for batch_index, (
        (_, surface_mode, supports_uv, context_member),
        members,
    ) in enumerate(sorted_groups):
        path, member_locators = _write_batch(tuple(members), batch_index)
        representative_id = members[0].entry.semantic_id
        entity = scene.add_entity(
            gs.morphs.Mesh(
                file=str(path),
                fixed=True,
                collision=False,
                convexify=False,
                watertighten=0,
            ),
            material=(
                gs.materials.Rigid()
                if visual_context_as_rigid and context_member
                else gs.materials.Kinematic()
            ),
            surface=(
                runtime_surface_resolver(gs, Path(surface_mode))
                if surface_mode != "resolved" and runtime_surface_resolver is not None
                else surface_resolver(gs, representative_id, supports_uv)
                if surface_resolver is not None
                else None
            ),
            name=f"m8.visual-batch.{batch_index:03d}",
        )
        for member in members:
            semantic_id = member.entry.semantic_id
            entities[semantic_id] = entity
            locators[semantic_id] = member_locators[semantic_id]
    return VisualBatchResult(entities, locators, len(groups))


def _write_batch(
    members: tuple[_GeometryMember, ...], batch_index: int
) -> tuple[Path, dict[str, str]]:
    hasher = sha256(VISUAL_BATCH_REVISION.encode())
    for member in members:
        hasher.update(member.entry.semantic_id.encode())
        hasher.update(member.vertices.tobytes())
        hasher.update(np.asarray(member.texture_coordinates).tobytes())
        hasher.update(np.asarray(member.faces).tobytes())
    digest = hasher.hexdigest()
    path = Path(gettempdir()) / "robot-cleaner" / "visual-batches" / f"{digest}.obj"
    locators: dict[str, str] = {}
    lines = [f"# {VISUAL_BATCH_REVISION}"]
    vertex_offset = 0
    triangle_offset = 0
    for member_index, member in enumerate(members):
        lines.append(f"g semantic_{member_index:06d}")
        lines.extend(f"v {x:.9f} {y:.9f} {z:.9f}" for x, y, z in member.vertices)
        lines.extend(f"vt {u:.9f} {v:.9f}" for u, v in member.texture_coordinates)
        lines.extend(
            "f "
            + " ".join(
                f"{index + vertex_offset + 1}/{index + vertex_offset + 1}"
                for index in face
            )
            for face in member.faces
        )
        locators[member.entry.semantic_id] = (
            f"genesis.entity:m8.visual-batch.{batch_index:03d}::"
            f"triangles::{triangle_offset:06d}-"
            f"{triangle_offset + len(member.faces) - 1:06d}"
        )
        vertex_offset += len(member.vertices)
        triangle_offset += len(member.faces)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path, locators


def _cube_geometry(
    prim: UsdGeom.Imageable,
    position: tuple[float, float, float],
    euler_degrees: tuple[float, float, float],
    mapping: UvMapping | None,
) -> tuple[
    np.ndarray, tuple[tuple[float, float], ...], tuple[tuple[int, int, int], ...]
]:
    scale = next(
        op.Get()
        for op in UsdGeom.Xformable(prim).GetOrderedXformOps()
        if op.GetOpName().split(":")[-1] == "scale"
    )
    half_x, half_y, half_z = (float(value) for value in scale)
    corners = np.asarray(
        (
            (-half_x, -half_y, -half_z),
            (-half_x, -half_y, half_z),
            (-half_x, half_y, -half_z),
            (-half_x, half_y, half_z),
            (half_x, -half_y, -half_z),
            (half_x, -half_y, half_z),
            (half_x, half_y, -half_z),
            (half_x, half_y, half_z),
        ),
        dtype=np.float64,
    )
    source_faces = (
        (0, 1, 3, 2),
        (4, 6, 7, 5),
        (0, 4, 5, 1),
        (2, 3, 7, 6),
        (0, 2, 6, 4),
        (1, 5, 7, 3),
    )
    vertices = np.asarray([corners[index] for face in source_faces for index in face])
    vertices = vertices @ _rotation_matrix(euler_degrees).T
    vertices += np.asarray(position)
    uv = _texture_coordinates(corners, source_faces, mapping)
    faces = tuple(
        triangle
        for offset in range(0, len(vertices), 4)
        for triangle in (
            (offset, offset + 1, offset + 2),
            (offset, offset + 2, offset + 3),
        )
    )
    return vertices, uv, faces


def _mesh_geometry(
    root: Usd.Prim,
    mesh: UsdGeom.Mesh,
    position: tuple[float, float, float],
    euler_degrees: tuple[float, float, float],
    scale: tuple[float, float, float],
    mapping: UvMapping | None,
    runtime_mesh: Path | None,
) -> (
    tuple[np.ndarray, tuple[tuple[float, float], ...], tuple[tuple[int, int, int], ...]]
    | None
):
    del root
    if runtime_mesh is not None:
        template = _runtime_mesh_template(
            str(runtime_mesh), runtime_mesh.stat().st_mtime_ns
        )
        if template is None:
            return None
        template_vertices, texture_coordinates, faces = template
        vertices = template_vertices.copy()
    else:
        vertices, texture_coordinates, faces = _usd_mesh_geometry(mesh, mapping)
    vertices *= np.asarray(scale, dtype=np.float64)
    vertices = vertices @ _rotation_matrix(euler_degrees).T
    vertices += np.asarray(position, dtype=np.float64)
    return vertices, texture_coordinates, faces


@lru_cache(maxsize=64)
def _runtime_mesh_template(
    path: str, modified_ns: int
) -> (
    tuple[np.ndarray, tuple[tuple[float, float], ...], tuple[tuple[int, int, int], ...]]
    | None
):
    """Decode one immutable imported visual template per file revision."""
    del modified_ns
    loaded = trimesh.load_mesh(path, process=False)
    if isinstance(loaded, trimesh.Scene):
        loaded = loaded.to_geometry()
    if not isinstance(loaded, trimesh.Trimesh):
        return None
    vertices = np.asarray(loaded.vertices, dtype=np.float64).copy()
    vertices.setflags(write=False)
    faces = tuple(tuple(int(index) for index in face) for face in loaded.faces)
    source_uv = getattr(loaded.visual, "uv", None)
    texture_coordinates = (
        tuple(tuple(float(value) for value in uv) for uv in source_uv)
        if source_uv is not None and len(source_uv) == len(vertices)
        else ((0.0, 0.0),) * len(vertices)
    )
    return vertices, texture_coordinates, faces


def _usd_mesh_geometry(
    mesh: UsdGeom.Mesh, mapping: UvMapping | None
) -> tuple[
    np.ndarray, tuple[tuple[float, float], ...], tuple[tuple[int, int, int], ...]
]:
    points = np.asarray(mesh.GetPointsAttr().Get(), dtype=np.float64)
    counts = tuple(int(value) for value in mesh.GetFaceVertexCountsAttr().Get())
    indices = tuple(int(value) for value in mesh.GetFaceVertexIndicesAttr().Get())
    vertices: list[tuple[float, float, float]] = []
    texture_coordinates: list[tuple[float, float]] = []
    triangles: list[tuple[int, int, int]] = []
    source_offset = 0
    for count in counts:
        face = points[np.asarray(indices[source_offset : source_offset + count])]
        source_offset += count
        vertex_offset = len(vertices)
        vertices.extend(tuple(float(value) for value in point) for point in face)
        texture_coordinates.extend(_face_texture_coordinates(face, mapping))
        triangles.extend(
            (vertex_offset, vertex_offset + index, vertex_offset + index + 1)
            for index in range(1, count - 1)
        )
    return np.asarray(vertices), tuple(texture_coordinates), tuple(triangles)


def _face_texture_coordinates(
    face: np.ndarray, mapping: UvMapping | None
) -> tuple[tuple[float, float], ...]:
    if mapping is None or len(face) < 3:
        return ((0.0, 0.0),) * len(face)
    normal = np.cross(face[1] - face[0], face[2] - face[0])
    dominant_axis = int(np.argmax(np.abs(normal)))
    axes = (0, 1) if dominant_axis == 2 else (0, 2) if dominant_axis == 1 else (1, 2)
    projected = face[:, axes]
    u = projected[:, 0] / mapping.physical_size_m[0]
    v = projected[:, 1] / mapping.physical_size_m[1]
    for _ in range(mapping.rotation_quadrants):
        u, v = v, -u
    return tuple(
        (float(value_u + mapping.offset_u), float(value_v + mapping.offset_v))
        for value_u, value_v in zip(u, v, strict=True)
    )


def _texture_coordinates(
    corners: np.ndarray,
    source_faces: tuple[tuple[int, int, int, int], ...],
    mapping: UvMapping | None,
) -> tuple[tuple[float, float], ...]:
    if mapping is None:
        return ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)) * 6
    output: list[tuple[float, float]] = []
    for source_face in source_faces:
        points = corners[np.asarray(source_face)]
        constant_axis = int(np.argmin(np.ptp(points, axis=0)))
        axes = (
            (1, 2) if constant_axis == 0 else (0, 2) if constant_axis == 1 else (0, 1)
        )
        projected = points[:, axes]
        projected -= projected.min(axis=0)
        face_uv = tuple(
            (
                float(point[0] / mapping.physical_size_m[0]),
                float(point[1] / mapping.physical_size_m[1]),
            )
            for point in projected
        )
        for _ in range(mapping.rotation_quadrants):
            face_uv = tuple((v, -u) for u, v in face_uv)
        output.extend((u + mapping.offset_u, v + mapping.offset_v) for u, v in face_uv)
    return tuple(output)


def _rotation_matrix(euler_degrees: tuple[float, float, float]) -> np.ndarray:
    x, y, z = (radians(value) for value in euler_degrees)
    rx = np.asarray(((1, 0, 0), (0, cos(x), -sin(x)), (0, sin(x), cos(x))))
    ry = np.asarray(((cos(y), 0, sin(y)), (0, 1, 0), (-sin(y), 0, cos(y))))
    rz = np.asarray(((cos(z), -sin(z), 0), (sin(z), cos(z), 0), (0, 0, 1)))
    return rz @ ry @ rx


def _float_tuple(values: object) -> tuple[float, float, float]:
    return tuple(float(value) for value in values)  # type: ignore[arg-type,return-value]
