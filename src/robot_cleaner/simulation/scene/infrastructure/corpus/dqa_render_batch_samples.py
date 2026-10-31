"""Simulator-neutral planning for deterministic DQA render shards."""

from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.dqa_render_batch import (
    DqaRenderSample,
)

DEFAULT_DQA_SEED_COUNT = 10
DEFAULT_DQA_IMAGES_PER_SEED = 10
DEFAULT_DQA_PROFILE = "dublin-street-close"


def build_batch_samples(
    *,
    seed_start: int,
    seed_count: int,
    images_per_seed: int,
    profile_id: str,
    shard_index: int,
    shard_count: int,
    camera_ids: tuple[str, ...],
) -> tuple[DqaRenderSample, ...]:
    """Plan one deterministic shard while keeping each seed's views together."""
    if seed_start < 0 or seed_count < 1:
        raise ValueError("DQA_RENDER_SEED_RANGE_INVALID")
    if not camera_ids or len(camera_ids) != len(set(camera_ids)):
        raise ValueError("DQA_RENDER_CAMERA_IDS_INVALID")
    if images_per_seed < 1 or images_per_seed > len(camera_ids):
        raise ValueError("DQA_RENDER_IMAGES_PER_SEED_INVALID")
    if shard_count < 1 or shard_index < 0 or shard_index >= shard_count:
        raise ValueError("DQA_RENDER_SHARD_INVALID")
    if shard_count > seed_count:
        raise ValueError("DQA_RENDER_EMPTY_SHARDS_NOT_ALLOWED")
    samples: list[DqaRenderSample] = []
    for seed_offset in range(seed_count):
        if seed_offset % shard_count != shard_index:
            continue
        seed = seed_start + seed_offset
        grade = frontage_grade_deg(seed)
        view_offset = seed % len(camera_ids)
        group_id = f"scene-seed-{seed:08d}"
        for image_offset in range(images_per_seed):
            camera_id = camera_ids[(view_offset + image_offset) % len(camera_ids)]
            ordinal = seed_offset * images_per_seed + image_offset
            samples.append(
                DqaRenderSample(
                    sample_id=f"sample-{ordinal:08d}-{camera_id}",
                    ordinal=ordinal,
                    seed=seed,
                    profile_id=profile_id,
                    frontage_grade_deg=grade,
                    camera_id=camera_id,
                    reconstruction_group_id=group_id,
                )
            )
    return tuple(samples)


def frontage_grade_deg(seed: int) -> float:
    """Return a bounded non-flat grade reproducibly for one scene seed."""
    magnitude = float(1 + seed % 5)
    return -magnitude if seed % 2 else magnitude


def shard_output_dir(output_dir: Path, shard_index: int, shard_count: int) -> Path:
    """Isolate concurrent shard writes beneath one mergeable artifact root."""
    if shard_count == 1:
        return output_dir
    return output_dir / "shards" / f"{shard_index:04d}-of-{shard_count:04d}"
