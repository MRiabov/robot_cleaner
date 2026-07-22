from __future__ import annotations

from pathlib import Path
from subprocess import CalledProcessError

import pytest

from robot_cleaner.evaluation import blender_openusd_benchmark as benchmark
from robot_cleaner.evaluation.blender_openusd_benchmark import (
    BlenderBenchmarkPreset,
    BlenderWorkerResult,
    blender_cache_key,
    camera_matrix_world,
    camera_pose_variants,
    run_blender_worker,
    select_benchmark_scenes,
    validate_worker_accounting,
)

SYNTHESIS_PLAN = Path("config/procedural-environments/m8-synthesis-plan-v1.json")


def test_scene_presets_select_contrasting_exact_workloads() -> None:
    smoke = select_benchmark_scenes(BlenderBenchmarkPreset.SMOKE, SYNTHESIS_PLAN)
    representative = select_benchmark_scenes(
        BlenderBenchmarkPreset.REPRESENTATIVE, SYNTHESIS_PLAN
    )
    full = select_benchmark_scenes(BlenderBenchmarkPreset.FULL, SYNTHESIS_PLAN)

    assert len(smoke) == 1
    assert len(representative) == 3
    assert len(full) == 20
    assert smoke[0].seed == 811
    assert {scene.profile_id for scene in representative} == {
        "dublin-street-close",
        "dublin-raised-basement-terrace",
        "tralee-mature-tree-gravel",
    }
    assert len({scene.profile_id for scene in full}) == 20


def test_scene_selection_rejects_missing_synthesis_plan(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        select_benchmark_scenes(
            BlenderBenchmarkPreset.REPRESENTATIVE, tmp_path / "missing.json"
        )


def test_camera_groups_expand_to_fifty_deterministic_views() -> None:
    poses = {
        view_id: ((0.0, -4.0, 2.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0))
        for view_id in benchmark.BLENDER_BENCHMARK_CAMERA_IDS
    }
    fovs = {view_id: 46.0 for view_id in poses}

    records = camera_pose_variants(poses, fovs, variants_per_group=5)

    assert len(records) == 50
    assert len({(record.view_id, record.variant_id) for record in records}) == 50
    assert records[0].variant_id == "canonical"
    assert records[0].matrix_world == camera_matrix_world(
        records[0].position_m, records[0].look_at_m, records[0].up
    )


def test_cache_key_invalidates_every_render_affecting_revision() -> None:
    baseline = blender_cache_key(
        package_digest="a" * 64,
        blender_version="Blender 5.2.0",
        worker_sha256="b" * 64,
        resolution=(960, 540),
        samples=32,
    )

    changed = {
        blender_cache_key(
            package_digest="c" * 64,
            blender_version="Blender 5.2.0",
            worker_sha256="b" * 64,
            resolution=(960, 540),
            samples=32,
        ),
        blender_cache_key(
            package_digest="a" * 64,
            blender_version="Blender 5.2.1",
            worker_sha256="b" * 64,
            resolution=(960, 540),
            samples=32,
        ),
        blender_cache_key(
            package_digest="a" * 64,
            blender_version="Blender 5.2.0",
            worker_sha256="d" * 64,
            resolution=(960, 540),
            samples=32,
        ),
        blender_cache_key(
            package_digest="a" * 64,
            blender_version="Blender 5.2.0",
            worker_sha256="b" * 64,
            resolution=(640, 360),
            samples=32,
        ),
        blender_cache_key(
            package_digest="a" * 64,
            blender_version="Blender 5.2.0",
            worker_sha256="b" * 64,
            resolution=(960, 540),
            samples=16,
        ),
    }
    assert baseline not in changed
    assert len(changed) == 5


def test_worker_accounting_rejects_missing_or_duplicate_views() -> None:
    result = _worker_result(({"camera_key": "one"}, {"camera_key": "one"}))

    with pytest.raises(ValueError, match="RENDER_ACCOUNTING_MISMATCH"):
        validate_worker_accounting(result, {"one", "two"})


def test_failed_blender_execution_preserves_process_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "config.json"
    config.write_text('{"result_path":"missing.json"}', encoding="utf-8")

    def fail(*args: object, **kwargs: object) -> None:
        raise CalledProcessError(
            17, ("blender",), output="worker stdout", stderr="boom"
        )

    monkeypatch.setattr(benchmark, "run", fail)

    with pytest.raises(RuntimeError, match="WORKER_FAILED:17") as error:
        run_blender_worker(Path("blender"), Path("worker.py"), config)
    assert "boom" in str(error.value)


def _worker_result(samples: tuple[dict[str, object], ...]) -> BlenderWorkerResult:
    return BlenderWorkerResult(
        schema_revision="m8-blender-worker-result-v1",
        worker_revision="test",
        mode="benchmark",
        status="SUCCEEDED",
        blender_version="test",
        render_engine="BLENDER_EEVEE",
        render_backend="OPENGL",
        package_digest="a" * 64,
        cache_key="b" * 64,
        cache_hit=True,
        timings_s={},
        counts={},
        semantic_ids=("fixture",),
        semantic_bounds_m={"fixture": ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))},
        camera_matrices={},
        render_samples=samples,
        peak_rss_bytes=0,
        output_files=(),
    )
