#!/usr/bin/env python3
"""Validate a restored multi-shard DQA render acceptance batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from robot_cleaner.evaluation.infrastructure.corpus.dqa_render_batch import (
    DqaRenderBatchReport,
    DqaRenderCapture,
)

_CHANNELS = frozenset({"rgb", "depth", "semantic", "normal"})
_CALIBRATION_FIELDS = frozenset(
    {
        "resolution_px",
        "job_site_position_m",
        "job_site_lookat_m",
        "job_site_up",
        "vertical_fov_deg",
        "focal_length_px",
        "principal_point_px",
        "near_plane_m",
        "far_plane_m",
    }
)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _child(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise RuntimeError("DQA_ACCEPTANCE_PATH_ESCAPES_ROOT") from None
    return path


def _validate_capture(shard_root: Path, capture: DqaRenderCapture) -> int:
    manifest_path = _child(shard_root, capture.render_manifest_relative_path)
    if (
        not manifest_path.is_file()
        or _digest(manifest_path) != capture.render_manifest_digest
    ):
        raise RuntimeError("DQA_ACCEPTANCE_RENDER_MANIFEST_INVALID")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    frames = manifest.get("dataset_frames")
    if not isinstance(frames, list):
        raise RuntimeError("DQA_ACCEPTANCE_DATASET_FRAMES_INVALID")
    matching = [
        frame for frame in frames if frame.get("camera_id") == capture.camera_id
    ]
    if len(matching) != 1:
        raise RuntimeError("DQA_ACCEPTANCE_CAMERA_FRAME_INVALID")
    frame = matching[0]
    if not _CALIBRATION_FIELDS.issubset(frame):
        raise RuntimeError("DQA_ACCEPTANCE_CALIBRATION_MISSING")
    artifacts = frame.get("artifacts")
    if not isinstance(artifacts, dict) or set(artifacts) != _CHANNELS:
        raise RuntimeError("DQA_ACCEPTANCE_CHANNEL_SET_INVALID")
    for channel in sorted(_CHANNELS):
        scene_artifact = artifacts[channel]
        if not isinstance(scene_artifact, dict):
            raise RuntimeError("DQA_ACCEPTANCE_CHANNEL_INVALID")
        relative_path = scene_artifact.get("relative_path")
        digest = scene_artifact.get("digest")
        if not isinstance(relative_path, str) or not isinstance(digest, str):
            raise RuntimeError("DQA_ACCEPTANCE_CHANNEL_INVALID")
        channel_path = _child(manifest_path.parent, relative_path)
        if not channel_path.is_file() or _digest(channel_path) != digest:
            raise RuntimeError("DQA_ACCEPTANCE_CHANNEL_DIGEST_INVALID")
        if channel == "rgb":
            expected_rgb = _child(shard_root, capture.rgb_relative_path)
            if channel_path != expected_rgb or digest != capture.rgb_digest:
                raise RuntimeError("DQA_ACCEPTANCE_RGB_IDENTITY_INVALID")
    return len(artifacts)


def validate_acceptance(
    root: Path,
    *,
    seed_start: int = 0,
    seed_count: int = 10,
    images_per_seed: int = 10,
    shard_count: int = 4,
) -> dict[str, Any]:
    """Validate exact accounting, whole-seed ownership, and restored channels."""
    report_paths = sorted(root.glob("**/dqa-render-batch-shard-*.json"))
    if len(report_paths) != shard_count:
        raise RuntimeError("DQA_ACCEPTANCE_REPORT_COUNT_INVALID")
    reports = tuple(
        DqaRenderBatchReport.model_validate_json(path.read_text(encoding="utf-8"))
        for path in report_paths
    )
    if {report.shard_index for report in reports} != set(range(shard_count)):
        raise RuntimeError("DQA_ACCEPTANCE_SHARD_PANE_COVERAGE_INVALID")
    expected_seeds = set(range(seed_start, seed_start + seed_count))
    owners: dict[int, set[int]] = defaultdict(set)
    samples_per_seed: Counter[int] = Counter()
    requested_ids: set[str] = set()
    captured_ids: set[str] = set()
    channel_files = 0
    for path, report in zip(report_paths, reports, strict=True):
        if (
            report.global_seed_start != seed_start
            or report.global_seed_count != seed_count
            or report.images_per_seed != images_per_seed
            or report.shard_count != shard_count
        ):
            raise RuntimeError("DQA_ACCEPTANCE_BATCH_IDENTITY_INVALID")
        if report.failures or not report.complete:
            raise RuntimeError("DQA_ACCEPTANCE_SHARD_INCOMPLETE")
        for sample in report.requested_samples:
            if sample.sample_id in requested_ids:
                raise RuntimeError("DQA_ACCEPTANCE_SAMPLE_DUPLICATE")
            requested_ids.add(sample.sample_id)
            owners[sample.seed].add(report.shard_index)
            samples_per_seed[sample.seed] += 1
        for capture in report.captures:
            if capture.sample_id in captured_ids:
                raise RuntimeError("DQA_ACCEPTANCE_CAPTURE_DUPLICATE")
            captured_ids.add(capture.sample_id)
            channel_files += _validate_capture(path.parent, capture)
    expected_samples = seed_count * images_per_seed
    if (
        requested_ids != captured_ids
        or len(requested_ids) != expected_samples
        or set(owners) != expected_seeds
        or any(len(shards) != 1 for shards in owners.values())
        or any(samples_per_seed[seed] != images_per_seed for seed in expected_seeds)
        or any(
            owners[seed] != {(seed - seed_start) % shard_count}
            for seed in expected_seeds
        )
    ):
        raise RuntimeError("DQA_ACCEPTANCE_GLOBAL_ACCOUNTING_INVALID")
    return {
        "status": "success",
        "requested": len(requested_ids),
        "captured": len(captured_ids),
        "failures": 0,
        "channel_files": channel_files,
        "seeds": sorted(owners),
        "seed_shards": {str(seed): next(iter(owners[seed])) for seed in sorted(owners)},
        "report_digests": {
            str(report.shard_index): report.digest for report in reports
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    summary = validate_acceptance(arguments.root)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(arguments.output)  # noqa: T201 - run output
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
