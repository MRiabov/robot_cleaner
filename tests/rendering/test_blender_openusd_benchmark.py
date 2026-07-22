from __future__ import annotations

import json
from pathlib import Path
from shutil import which

import pytest
from PIL import Image, ImageStat
from pxr import Usd, UsdGeom

from robot_cleaner.evaluation.blender_openusd_benchmark import (
    BlenderWorkerResult,
    camera_matrix_world,
    run_blender_worker,
)

pytestmark = [
    pytest.mark.rendering,
    pytest.mark.skipif(which("blender") is None, reason="Blender is not installed"),
]


def test_blender_worker_reuses_one_scene_and_emits_nonblank_sensor_passes(
    tmp_path: Path,
) -> None:
    stage_path = tmp_path / "fixture.usda"
    semantic_ids = ("fixture.one", "fixture.two", "terrain.site.heightfield")
    _write_fixture_stage(stage_path)
    worker = (
        Path(__file__).resolve().parents[2]
        / "scripts/blender/m8_openusd_benchmark_worker.py"
    )
    blender = Path(which("blender") or "blender")
    cache_path = tmp_path / "cache.blend"
    camera = {
        "view_id": "fixture",
        "variant_id": "canonical",
        "position_m": [5.0, -5.0, 4.0],
        "look_at_m": [0.0, 0.0, 0.5],
        "up": [0.0, 0.0, 1.0],
        "vertical_fov_deg": 50.0,
        "matrix_world": camera_matrix_world(
            (5.0, -5.0, 4.0), (0.0, 0.0, 0.5), (0.0, 0.0, 1.0)
        ),
    }
    common = {
        "stage_path": str(stage_path),
        "package_digest": "a" * 64,
        "cache_key": "b" * 64,
        "cache_path": str(cache_path),
        "semantic_ids": semantic_ids,
        "resolution": [96, 64],
        "samples": 1,
        "cameras": [camera],
        "video": {"enabled": True, "frames": 1, "fps": 30},
    }
    prepare = _run(tmp_path, blender, worker, common, "prepare")
    benchmark = _run(tmp_path, blender, worker, common, "benchmark")

    assert cache_path.is_file()
    assert not prepare.cache_hit
    assert benchmark.cache_hit
    assert prepare.semantic_ids == benchmark.semantic_ids == tuple(sorted(semantic_ids))
    assert prepare.counts["reused_mesh_instances"] >= 1
    assert benchmark.counts["unique_meshes"] == prepare.counts["unique_meshes"]
    assert prepare.semantic_bounds_m == benchmark.semantic_bounds_m
    assert benchmark.counts["video_frames"] == 1
    assert benchmark.counts["video_frame_zero_transform_mismatches"] == 0
    video_path = Path(
        next(path for path in benchmark.output_files if path.endswith("frame-0000.png"))
    )
    assert any(
        value is not None for value in benchmark.render_samples[0]["depth_landmarks_m"]
    )
    rgb_path = Path(str(benchmark.render_samples[0]["output_files"][0]))
    with Image.open(rgb_path) as image, Image.open(video_path) as video_image:
        rgb = image.convert("RGB")
        assert max(ImageStat.Stat(rgb).var) > 1.0
        assert video_image.size == image.size
    assert all(Path(path).is_file() for path in benchmark.output_files)
    assert not tuple(tmp_path.rglob("*.tmp"))


def _run(
    root: Path,
    blender: Path,
    worker: Path,
    common: dict[str, object],
    mode: str,
) -> BlenderWorkerResult:
    result_path = root / f"{mode}-result.json"
    config = {
        **common,
        "mode": mode,
        "result_path": str(result_path),
        "output_dir": str(root / mode),
    }
    config_path = root / f"{mode}-config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    run_blender_worker(blender, worker, config_path, timeout_s=120.0)
    return BlenderWorkerResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )


def _write_fixture_stage(path: Path) -> None:
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    root = UsdGeom.Xform.Define(stage, "/M8Render")
    stage.SetDefaultPrim(root.GetPrim())
    for semantic_id, x_m in (("fixture.one", -1.0), ("fixture.two", 1.0)):
        owner = UsdGeom.Xform.Define(stage, f"/M8Render/{_escape(semantic_id)}")
        owner.AddTranslateOp().Set((x_m, 0.0, 1.0))
        cube = UsdGeom.Cube.Define(stage, f"{owner.GetPath()}/geometry")
        cube.GetSizeAttr().Set(1.0)
    terrain = UsdGeom.Xform.Define(stage, "/M8Render/Terrain")
    terrain_cube = UsdGeom.Cube.Define(stage, "/M8Render/Terrain/geometry")
    terrain_cube.GetSizeAttr().Set(2.0)
    terrain_cube.AddScaleOp().Set((3.0, 3.0, 0.05))
    terrain.AddTranslateOp().Set((0.0, 0.0, -0.05))
    stage.GetRootLayer().Save()


def _escape(semantic_id: str) -> str:
    return "s_" + semantic_id.encode().hex()
