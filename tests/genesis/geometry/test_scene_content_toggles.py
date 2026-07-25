"""Pure contracts for scene content toggles and terrain collision cropping."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import trimesh

from robot_cleaner.simulation.genesis.geometry import terrain_proxy
from robot_cleaner.simulation.genesis.geometry.openusd import SceneContentToggles

# These assertions never initialize Genesis (dataclass presets + trimesh geometry
# only), but they import genesis-package modules, so they belong to the Genesis
# test tier rather than the simulator-neutral general tier.
pytestmark = pytest.mark.genesis


def test_default_toggles_preserve_full_dressing() -> None:
    default = SceneContentToggles()
    assert default.include_kinematic_visuals is True
    assert default.include_textures is True
    assert default.include_surround_terrain_visual is True
    assert SceneContentToggles.rendering() == default


def test_physics_eval_only_drops_every_visual_source() -> None:
    lean = SceneContentToggles.physics_eval_only()
    assert lean.include_kinematic_visuals is False
    assert lean.include_textures is False
    assert lean.include_surround_terrain_visual is False


def test_fast_rendering_keeps_textures_and_visuals() -> None:
    fast = SceneContentToggles.fast_rendering()
    assert fast.include_textures is True
    assert fast.include_kinematic_visuals is True


def test_presets_are_field_overridable() -> None:
    lean_but_textured = replace(
        SceneContentToggles.physics_eval_only(), include_textures=True
    )
    assert lean_but_textured.include_textures is True
    assert lean_but_textured.include_kinematic_visuals is False


def test_crop_index_window_covers_span_and_clamps() -> None:
    # 193 samples, origin -16, scale 0.25 -> extent [-16, 32].
    start, stop = terrain_proxy.crop_index_window(193, -16.0, 0.25, 0.0, 4.0)
    # Window must fully contain [0, 4]: floor((0 - -16)/0.25)=64,
    # ceil((4 - -16)/0.25)=80.
    assert start == 64 and stop == 80
    world_min = -16.0 + start * 0.25
    world_max = -16.0 + stop * 0.25
    assert world_min <= 0.0 and world_max >= 4.0


def test_crop_index_window_clamps_to_field_extent() -> None:
    start, stop = terrain_proxy.crop_index_window(193, -16.0, 0.25, -100.0, 100.0)
    assert start == 0 and stop == 192


def test_cropped_mesh_is_watertight_and_smaller_than_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(terrain_proxy, "gettempdir", lambda: str(tmp_path))
    field = np.zeros((41, 41), dtype=np.int16)
    field[10:31, 10:31] = 5  # a raised central plateau
    full_path, _ = terrain_proxy.write_ci_heightfield_mesh(
        field, horizontal_scale_m=0.25, vertical_scale_m=0.1, grid_size=41
    )
    crop_path, crop_origin = terrain_proxy.write_cropped_heightfield_mesh(
        field,
        horizontal_scale_m=0.25,
        vertical_scale_m=0.1,
        origin_x_m=-5.0,
        origin_y_m=-5.0,
        bounds_xy_m=(-2.0, -2.0, 2.0, 2.0),
    )
    full_mesh = trimesh.load_mesh(full_path, process=False)
    crop_mesh = trimesh.load_mesh(crop_path, process=False)
    assert crop_mesh.is_watertight
    # The crop preserves exact samples, so it must have strictly fewer faces
    # than the full field it was carved from.
    assert len(crop_mesh.faces) < len(full_mesh.faces)
    # The returned origin snaps outward to whole samples containing the request.
    assert crop_origin[0] <= -2.0 and crop_origin[1] <= -2.0
