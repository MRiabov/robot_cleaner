"""Simulator-neutral contracts for derived Genesis collision meshes."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
import trimesh

from robot_cleaner.simulation.geometry.collision_meshes import (
    watertight_collision_mesh_path,
)


def test_open_visual_mesh_gets_conservative_watertight_collision_wrap(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "open-box.glb"
    source = trimesh.creation.box(extents=(1.0, 0.6, 0.4))
    source.update_faces(np.arange(len(source.faces) - 2))
    trimesh.Scene(source).export(source_path)
    source_digest = sha256(source_path.read_bytes()).hexdigest()

    first = watertight_collision_mesh_path(source_path, maximum_faces=900)
    second = watertight_collision_mesh_path(source_path, maximum_faces=900)

    visual = trimesh.load(source_path, force="mesh", process=False)
    collision = trimesh.load(first, force="mesh", process=False)
    assert isinstance(visual, trimesh.Trimesh)
    assert isinstance(collision, trimesh.Trimesh)
    assert not visual.is_watertight
    assert collision.is_watertight
    assert collision.is_winding_consistent
    assert collision.is_volume
    assert len(collision.faces) <= 900
    visual.apply_transform(
        trimesh.transformations.rotation_matrix(np.pi / 2.0, (1.0, 0.0, 0.0))
    )
    assert np.all(collision.bounds[0] <= visual.bounds[0] + 1e-6)
    assert np.all(collision.bounds[1] >= visual.bounds[1] - 1e-6)
    assert first == second
    assert first.suffix == ".obj"
    assert sha256(source_path.read_bytes()).hexdigest() == source_digest


def test_watertight_obj_is_not_rewritten(tmp_path: Path) -> None:
    source_path = tmp_path / "closed.obj"
    trimesh.creation.box(extents=(1.0, 1.0, 1.0)).export(source_path)

    assert watertight_collision_mesh_path(source_path) == source_path


def test_missing_collision_source_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="GENESIS_COLLISION_SOURCE_MISSING"):
        watertight_collision_mesh_path(tmp_path / "missing.glb")


def test_collision_wrap_rejects_budget_above_repository_sdf_ceiling(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "closed.obj"
    trimesh.creation.box().export(source_path)

    with pytest.raises(ValueError, match="GENESIS_COLLISION_FACE_BUDGET_INVALID"):
        watertight_collision_mesh_path(source_path, maximum_faces=50_001)
