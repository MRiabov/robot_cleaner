"""Deterministic planning and accounting for scalable DQA render batches."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.infrastructure.corpus.dqa_render_batch import (
    DqaRenderBatchReport,
    DqaRenderCapture,
    DqaRenderFailure,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.dqa_render_batch_samples import (
    build_batch_samples,
    shard_output_dir,
)

_DIGEST = "0" * 64
_CAMERAS = ("lot-entry", "front-garden-traverse", "front-facade-normal")
_TEN_CAMERAS = tuple(f"camera-{index}" for index in range(10))


def test_default_scale_plan_produces_one_hundred_images_from_ten_seeds() -> None:
    samples = build_batch_samples(
        seed_start=0,
        seed_count=10,
        images_per_seed=10,
        profile_id="dublin-street-close",
        shard_index=0,
        shard_count=1,
        camera_ids=_TEN_CAMERAS,
    )

    assert len(samples) == 100
    assert {sample.seed for sample in samples} == set(range(10))
    assert len({sample.sample_id for sample in samples}) == 100
    assert len({sample.reconstruction_group_id for sample in samples}) == 10
    assert all(
        len({sample.camera_id for sample in samples if sample.seed == seed}) == 10
        for seed in range(10)
    )
    assert all(sample.frontage_grade_deg != 0.0 for sample in samples)


def test_shards_keep_same_scene_multiview_samples_together() -> None:
    shards = tuple(
        build_batch_samples(
            seed_start=100,
            seed_count=10,
            images_per_seed=3,
            profile_id="dublin-street-close",
            shard_index=index,
            shard_count=3,
            camera_ids=_CAMERAS,
        )
        for index in range(3)
    )

    assert sum(len(shard) for shard in shards) == 30
    owner_by_seed = {
        sample.seed: shard_index
        for shard_index, shard in enumerate(shards)
        for sample in shard
    }
    assert all(
        {owner_by_seed[sample.seed] for sample in shard} == {shard_index}
        for shard_index, shard in enumerate(shards)
    )
    assert all(
        len({sample.camera_id for sample in shard if sample.seed == seed}) == 3
        for shard in shards
        for seed in {sample.seed for sample in shard}
    )
    assert shard_output_dir(Path("batch"), 1, 3) == Path("batch/shards/0001-of-0003")


def test_batch_report_requires_exact_unfiltered_sample_accounting() -> None:
    sample = build_batch_samples(
        seed_start=4,
        seed_count=1,
        images_per_seed=1,
        profile_id="dublin-street-close",
        shard_index=0,
        shard_count=1,
        camera_ids=_CAMERAS,
    )[0]
    capture = DqaRenderCapture(
        sample_id=sample.sample_id,
        seed=sample.seed,
        camera_id=sample.camera_id,
        reconstruction_group_id=sample.reconstruction_group_id,
        scene_manifest_digest=_DIGEST,
        render_manifest_relative_path="groups/scene/manifest.json",
        render_manifest_digest=_DIGEST,
        rgb_relative_path="groups/scene/dataset/camera/policy/rgb.png",
        rgb_digest=_DIGEST,
    )

    report = DqaRenderBatchReport(
        renderer_revision="renderer-v1",
        global_seed_start=4,
        global_seed_count=1,
        images_per_seed=1,
        shard_index=0,
        shard_count=1,
        requested_samples=(sample,),
        captures=(capture,),
        failures=(),
        claim_boundary="Static source frames only.",
    )

    assert report.complete
    assert len(report.digest) == 64
    with pytest.raises(ValidationError, match="DQA_RENDER_SAMPLE_ACCOUNTING_MISMATCH"):
        DqaRenderBatchReport(
            renderer_revision="renderer-v1",
            global_seed_start=4,
            global_seed_count=1,
            images_per_seed=1,
            shard_index=0,
            shard_count=1,
            requested_samples=(sample,),
            captures=(),
            failures=(),
            claim_boundary="Static source frames only.",
        )


def test_batch_report_retains_failures_without_replacement() -> None:
    sample = build_batch_samples(
        seed_start=7,
        seed_count=1,
        images_per_seed=1,
        profile_id="dublin-street-close",
        shard_index=0,
        shard_count=1,
        camera_ids=_CAMERAS,
    )[0]

    report = DqaRenderBatchReport(
        renderer_revision="renderer-v1",
        global_seed_start=7,
        global_seed_count=1,
        images_per_seed=1,
        shard_index=0,
        shard_count=1,
        requested_samples=(sample,),
        captures=(),
        failures=(DqaRenderFailure(sample_id=sample.sample_id, reason="FAILED"),),
        claim_boundary="Static source frames only.",
    )

    assert not report.complete
