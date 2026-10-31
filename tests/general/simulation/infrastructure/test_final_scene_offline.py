"""Argument-guard tests for the offline M8 render entry.

A full render is exercised by the rendering-tier smoke; these cover the
fail-closed guards that do not require Blender or the distributed asset closure.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from robot_cleaner.simulation.infrastructure.rendering.blender import (
    BlenderOfflineRenderer,
)
from robot_cleaner.simulation.infrastructure.rendering.final_scene_offline import (
    render_m8_final_scene_offline,
)


def _renderer(tmp_path: Path) -> BlenderOfflineRenderer:
    return BlenderOfflineRenderer(
        blender_executable=Path("blender"),
        worker_path=tmp_path / "worker.py",
        cache_dir=tmp_path / "cache",
    )


def _call(tmp_path: Path, **overrides: object) -> Path:
    kwargs: dict[str, object] = {
        "seed": 811,
        "profile_id": "dublin-street-close",
        "frontage_grade_deg": 3.0,
        "output_dir": tmp_path / "out",
        "renderer": _renderer(tmp_path),
        "texture_catalog": None,
        "o7_asset_root": tmp_path / "o7",
        "o8_asset_root": tmp_path / "o8",
        "sky_environment_path": tmp_path / "sky.png",
    }
    kwargs.update(overrides)
    return render_m8_final_scene_offline(**kwargs)  # type: ignore[arg-type]


def test_flat_frontage_grade_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="NON_FLAT_FRONTAGE_GRADE"):
        _call(tmp_path, frontage_grade_deg=0.0)


def test_resolution_too_small_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="RESOLUTION_TOO_SMALL"):
        _call(tmp_path, resolution=(64, 64))


def test_duplicate_view_ids_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="VIEW_DUPLICATE"):
        _call(tmp_path, view_ids=("lot-entry", "lot-entry"))
