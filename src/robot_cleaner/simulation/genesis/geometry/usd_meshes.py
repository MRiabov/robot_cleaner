"""Deterministic runtime-mesh resolution for compiled OpenUSD geometry."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Mapping

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecarEntry,
)


def resolved_usd_mesh_path(mesh: UsdGeom.Mesh) -> Path:
    """Cache a deterministic native mesh derived from the resolved USD prim."""
    points = tuple(
        tuple(float(value) for value in point) for point in mesh.GetPointsAttr().Get()
    )
    counts = tuple(int(value) for value in mesh.GetFaceVertexCountsAttr().Get())
    indices = tuple(int(value) for value in mesh.GetFaceVertexIndicesAttr().Get())
    digest = sha256(repr((points, counts, indices)).encode()).hexdigest()
    path = (
        Path(gettempdir()) / "robot-cleaner" / "resolved-usd-meshes" / f"{digest}.obj"
    )
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    faces: list[tuple[int, ...]] = []
    offset = 0
    for count in counts:
        faces.append(tuple(index + 1 for index in indices[offset : offset + count]))
        offset += count
    path.write_text(
        "\n".join(
            (
                *(f"v {x} {y} {z}" for x, y, z in points),
                *("f " + " ".join(map(str, face)) for face in faces),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def runtime_mesh_path(
    root: Usd.Prim,
    entry: UsdSidecarEntry,
    runtime_meshes: Mapping[str, Path] | None,
    *,
    fallback_mesh: UsdGeom.Mesh,
) -> Path:
    """Resolve a generated USD mesh or the exact hash-bound reviewed asset."""
    runtime_digest = root.GetCustomDataByKey("m8:runtime_glb_sha256")
    if runtime_digest is None:
        return resolved_usd_mesh_path(fallback_mesh)
    if not isinstance(runtime_digest, str) or runtime_digest != entry.geometry_digest:
        raise ValueError(f"RUNTIME_ASSET_STAGE_HASH_MISMATCH:{entry.semantic_id}")
    if runtime_meshes is None or runtime_digest not in runtime_meshes:
        raise ValueError(f"RUNTIME_ASSET_MESH_MISSING:{entry.semantic_id}")
    path = runtime_meshes[runtime_digest]
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != runtime_digest:
        raise ValueError(f"RUNTIME_ASSET_MESH_HASH_MISMATCH:{entry.semantic_id}")
    return path
