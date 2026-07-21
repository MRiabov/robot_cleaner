"""Ordinary-CI terrain collision proxy contracts."""

from pathlib import Path

import numpy as np
import pytest
import trimesh

from robot_cleaner.simulation.genesis.geometry import terrain_proxy

pytestmark = pytest.mark.genesis


def test_ci_terrain_mesh_preserves_sampled_heights_extent_and_watertightness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    field = np.arange(49, dtype=np.int16).reshape(7, 7)
    monkeypatch.setattr(terrain_proxy, "gettempdir", lambda: str(tmp_path))

    path, horizontal_scale = terrain_proxy.write_ci_heightfield_mesh(
        field,
        horizontal_scale_m=0.25,
        vertical_scale_m=0.1,
        grid_size=4,
    )

    mesh = trimesh.load_mesh(path, process=False)
    assert mesh.is_watertight
    assert horizontal_scale == pytest.approx(0.5)
    top = mesh.vertices[mesh.vertices[:, 2] > mesh.vertices[:, 2].min()]
    assert tuple(top[:, :2].min(axis=0)) == pytest.approx((0.0, 0.0))
    assert tuple(top[:, :2].max(axis=0)) == pytest.approx((1.5, 1.5))
    expected = field[np.ix_((0, 2, 4, 6), (0, 2, 4, 6))].ravel() * 0.1
    assert sorted(set(top[:, 2])) == pytest.approx(sorted(set(expected)))
