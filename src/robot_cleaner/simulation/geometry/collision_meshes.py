"""Deterministic watertight collision meshes for rigid SDF inputs."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir

import numpy as np
import trimesh

COLLISION_REPAIR_REVISION = "genesis-collision-component-repair-v4"
_VOXEL_RESOLUTIONS = (48, 40, 32, 24, 20, 16, 14, 12, 10, 8, 6, 4)
_MAXIMUM_COLLISION_FACES = 50_000


def watertight_collision_mesh_path(
    source_path: Path, *, maximum_faces: int = _MAXIMUM_COLLISION_FACES
) -> Path:
    """Return a Genesis-supported watertight collision mesh for one visual mesh.

    OBJ inputs that are already watertight remain byte-for-byte untouched. Other
    formats are translated to OBJ because Genesis' preferred URDF parser cannot
    decode GLB mesh elements. Valid closed components are retained, meaningful
    open components are closed conservatively, and zero-volume debris is
    discarded. Bounded voxel wrapping is the fallback; the reviewed source mesh
    remains the render asset.
    """
    if not source_path.is_file():
        raise ValueError("GENESIS_COLLISION_SOURCE_MISSING")
    if maximum_faces < 4 or maximum_faces > _MAXIMUM_COLLISION_FACES:
        raise ValueError("GENESIS_COLLISION_FACE_BUDGET_INVALID")
    source_digest = sha256(source_path.read_bytes()).hexdigest()
    source = _load_mesh(source_path)
    if source_path.suffix.lower() in {".glb", ".gltf"}:
        # glTF is Y-up by specification and Genesis applies this same +90-degree
        # X rotation when a Mesh morph is rendered. The derived OBJ must bake
        # that conversion because OBJ inputs are interpreted as Z-up.
        source.apply_transform(
            trimesh.transformations.rotation_matrix(np.pi / 2.0, (1.0, 0.0, 0.0))
        )
    if (
        source_path.suffix.lower() == ".obj"
        and source.is_watertight
        and len(source.faces) <= maximum_faces
    ):
        return source_path

    cache_digest = sha256(
        f"{COLLISION_REPAIR_REVISION}:{maximum_faces}:{source_digest}".encode()
    ).hexdigest()
    output_path = (
        Path(gettempdir())
        / "robot-cleaner"
        / "watertight-collision-meshes"
        / f"{cache_digest}.obj"
    )
    if output_path.is_file():
        try:
            _validate_collision_mesh(
                _load_mesh(output_path), source, maximum_faces=maximum_faces
            )
        except ValueError:
            output_path.unlink()
        else:
            return output_path

    if source.is_watertight and len(source.faces) <= maximum_faces:
        collision = source
    else:
        collision = _repair_components(source)
        try:
            _validate_collision_mesh(collision, source, maximum_faces=maximum_faces)
        except ValueError:
            collision = _conservative_voxel_wrap(source, maximum_faces=maximum_faces)
    _validate_collision_mesh(collision, source, maximum_faces=maximum_faces)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_obj_text(collision), encoding="utf-8")
    _validate_collision_mesh(
        _load_mesh(output_path), source, maximum_faces=maximum_faces
    )
    return output_path


def _repair_components(source: trimesh.Trimesh) -> trimesh.Trimesh:
    """Preserve valid closed components and repair only meaningful open ones."""
    volume_tolerance = max(float(source.scale) ** 3 * 1e-9, 1e-12)
    repaired: list[trimesh.Trimesh] = []
    for source_component in source.split(only_watertight=False):
        component = source_component.copy()
        vertices = np.asarray(component.vertices, dtype=np.float64)
        if (
            len(vertices) < 4
            or np.linalg.matrix_rank(vertices - np.mean(vertices, axis=0)) < 3
        ):
            continue
        if not component.is_watertight:
            component = component.convex_hull
        volume = float(component.volume)
        if not np.isfinite(volume) or abs(volume) <= volume_tolerance:
            continue
        if volume < 0.0:
            component.invert()
        repaired.append(component)
    if not repaired:
        raise ValueError("GENESIS_COLLISION_COMPONENT_REPAIR_EMPTY")
    return trimesh.util.concatenate(repaired)


def _load_mesh(path: Path) -> trimesh.Trimesh:
    loaded = trimesh.load(path, force="scene", process=False)
    if not isinstance(loaded, trimesh.Scene) or not loaded.geometry:
        raise ValueError("GENESIS_COLLISION_SOURCE_EMPTY")
    mesh = loaded.to_geometry()
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
        raise ValueError("GENESIS_COLLISION_SOURCE_EMPTY")
    return mesh


def _conservative_voxel_wrap(
    source: trimesh.Trimesh, *, maximum_faces: int
) -> trimesh.Trimesh:
    maximum_extent = float(np.max(source.extents))
    if not np.isfinite(maximum_extent) or maximum_extent <= 0.0:
        raise ValueError("GENESIS_COLLISION_SOURCE_DEGENERATE")
    for resolution in _VOXEL_RESOLUTIONS:
        pitch = maximum_extent / resolution
        voxels = source.voxelized(pitch).fill()
        collision = voxels.marching_cubes
        collision.apply_transform(voxels.transform)
        if collision.is_watertight and len(collision.faces) <= maximum_faces:
            return collision
    raise ValueError("GENESIS_COLLISION_WRAP_FACE_BUDGET_EXCEEDED")


def _validate_collision_mesh(
    collision: trimesh.Trimesh,
    source: trimesh.Trimesh,
    *,
    maximum_faces: int,
) -> None:
    if not collision.is_watertight or not collision.is_winding_consistent:
        raise ValueError("GENESIS_COLLISION_MESH_NOT_WATERTIGHT")
    if not collision.is_volume:
        raise ValueError("GENESIS_COLLISION_MESH_NOT_VOLUME")
    if len(collision.faces) > maximum_faces:
        raise ValueError("GENESIS_COLLISION_WRAP_FACE_BUDGET_EXCEEDED")
    tolerance = max(float(np.max(source.extents)) * 1e-6, 1e-9)
    if np.any(collision.bounds[0] > source.bounds[0] + tolerance) or np.any(
        collision.bounds[1] < source.bounds[1] - tolerance
    ):
        raise ValueError("GENESIS_COLLISION_WRAP_NOT_CONSERVATIVE")


def _obj_text(mesh: trimesh.Trimesh) -> str:
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    return (
        "\n".join(
            (
                f"# {COLLISION_REPAIR_REVISION}",
                *(f"v {x:.12f} {y:.12f} {z:.12f}" for x, y, z in vertices),
                *(f"f {a + 1} {b + 1} {c + 1}" for a, b, c in faces),
            )
        )
        + "\n"
    )
