"""Acceptance checks for restored multi-shard DQA render output."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from robot_cleaner.evaluation.infrastructure.corpus.dqa_render_batch import (
    DqaRenderBatchReport,
    DqaRenderCapture,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.dqa_render_batch_samples import (
    build_batch_samples,
)
from scripts.qualification.validate_dqa_render_acceptance import validate_acceptance


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_shard(root: Path, shard_index: int) -> Path:
    shard_root = root / f"shard-{shard_index}"
    sample = build_batch_samples(
        seed_start=0,
        seed_count=4,
        images_per_seed=1,
        profile_id="dublin-street-close",
        shard_index=shard_index,
        shard_count=4,
        camera_ids=("camera-0",),
    )[0]
    group = shard_root / "groups" / sample.estimated_map_group_id
    relative_paths = {
        "rgb": "dataset/camera-0/policy/rgb.png",
        "depth": "dataset/camera-0/policy/depth.npy",
        "semantic": "dataset/camera-0/training-truth/semantic.npy",
        "normal": "dataset/camera-0/training-truth/normal.npy",
    }
    artifacts: dict[str, dict[str, str]] = {}
    for channel, relative in relative_paths.items():
        path = group / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"{channel}-{shard_index}".encode())
        artifacts[channel] = {"relative_path": relative, "digest": _digest(path)}
    manifest = group / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "dataset_frames": [
                    {
                        "camera_id": sample.camera_id,
                        "resolution_px": [1280, 720],
                        "job_site_position_m": [0.0, 0.0, 1.0],
                        "job_site_lookat_m": [0.0, 1.0, 1.0],
                        "job_site_up": [0.0, 0.0, 1.0],
                        "vertical_fov_deg": 45.0,
                        "focal_length_px": [800.0, 800.0],
                        "principal_point_px": [639.5, 359.5],
                        "near_plane_m": 0.05,
                        "far_plane_m": 220.0,
                        "artifacts": artifacts,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    rgb = group / relative_paths["rgb"]
    report = DqaRenderBatchReport(
        renderer_revision="renderer-v1",
        global_seed_start=0,
        global_seed_count=4,
        images_per_seed=1,
        shard_index=shard_index,
        shard_count=4,
        requested_samples=(sample,),
        captures=(
            DqaRenderCapture(
                sample_id=sample.sample_id,
                seed=sample.seed,
                camera_id=sample.camera_id,
                estimated_map_group_id=sample.estimated_map_group_id,
                scene_manifest_digest="0" * 64,
                render_manifest_relative_path=manifest.relative_to(
                    shard_root
                ).as_posix(),
                render_manifest_digest=_digest(manifest),
                rgb_relative_path=rgb.relative_to(shard_root).as_posix(),
                rgb_digest=_digest(rgb),
            ),
        ),
        failures=(),
        claim_limits="Static source frames only.",
    )
    report_path = shard_root / (
        f"dqa-render-batch-shard-{shard_index:04d}-of-0004.json"
    )
    report_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return group / relative_paths["normal"]


def test_acceptance_validates_exact_shards_seeds_and_all_channel_files(
    tmp_path: Path,
) -> None:
    for index in range(4):
        _write_shard(tmp_path, index)

    summary = validate_acceptance(
        tmp_path, seed_count=4, images_per_seed=1, shard_count=4
    )

    assert summary["requested"] == 4
    assert summary["captured"] == 4
    assert summary["failures"] == 0
    assert summary["channel_files"] == 16
    assert summary["seeds"] == [0, 1, 2, 3]
    assert set(summary["seed_shards"].values()) == {0, 1, 2, 3}


def test_acceptance_rejects_missing_aligned_channel(tmp_path: Path) -> None:
    normal = _write_shard(tmp_path, 0)
    for index in range(1, 4):
        _write_shard(tmp_path, index)
    normal.unlink()

    with pytest.raises(RuntimeError, match="DQA_ACCEPTANCE_CHANNEL_DIGEST_INVALID"):
        validate_acceptance(tmp_path, seed_count=4, images_per_seed=1, shard_count=4)
