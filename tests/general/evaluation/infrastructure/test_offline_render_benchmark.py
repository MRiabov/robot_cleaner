from __future__ import annotations

from pathlib import Path

import pytest

from robot_cleaner.evaluation.infrastructure.render_benchmark import (
    BENCHMARK_CAMERA_IDS,
    BenchmarkPreset,
    _video_frame,
    benchmark_camera_variants,
    select_benchmark_scenes,
)


def test_benchmark_presets_select_the_fixed_one_three_and_twenty_scenes() -> None:
    plan = (
        Path(__file__).resolve().parents[4]
        / "config/procedural-environments/m8-synthesis-plan-v1.json"
    )

    smoke = select_benchmark_scenes(BenchmarkPreset.SMOKE, plan)
    representative = select_benchmark_scenes(BenchmarkPreset.REPRESENTATIVE, plan)
    full = select_benchmark_scenes(BenchmarkPreset.FULL, plan)

    assert len(smoke) == 1
    assert len(representative) == 3
    assert len(full) == 20
    assert smoke[0] == representative[0] == full[0]
    assert smoke[0].scene_id == "811-dublin-street-close-grade-3"
    assert len({scene.profile_id for scene in full}) == 20
    assert {scene.profile_id for scene in representative[1:]} == {
        "dublin-raised-basement-terrace",
        "tralee-mature-tree-gravel",
    }


@pytest.mark.parametrize(("variants", "expected"), ((1, 10), (5, 50)))
def test_camera_groups_expand_into_deterministic_pose_variants(
    variants: int, expected: int
) -> None:
    poses = {
        camera_id: (
            (float(index), -8.0, 4.0),
            (float(index), 0.0, 1.5),
            (0.0, 0.0, 1.0),
        )
        for index, camera_id in enumerate(BENCHMARK_CAMERA_IDS)
    }

    first = benchmark_camera_variants(
        poses,
        resolution_px=(960, 540),
        variants_per_group=variants,
    )
    second = benchmark_camera_variants(
        poses,
        resolution_px=(960, 540),
        variants_per_group=variants,
    )

    assert len(first) == expected
    assert first == second
    assert len({camera.camera_id for camera in first}) == expected
    assert first[0].camera_id == "lot-entry--canonical"
    assert first[0].resolution_px == (960, 540)


def test_video_frame_zero_is_exactly_static() -> None:
    frame = _video_frame((), frame_index=0, frame_count=120, fps=30)

    assert frame.frame_index == 0
    assert frame.time_s == 0.0
    assert frame.semantic_transforms == {}
    assert frame.semantic_visibility == {}


def test_camera_variant_count_fails_closed() -> None:
    poses = {
        camera_id: ((0.0, -8.0, 4.0), (0.0, 0.0, 1.5), (0.0, 0.0, 1.0))
        for camera_id in BENCHMARK_CAMERA_IDS
    }

    with pytest.raises(ValueError, match="VARIANT_COUNT_UNSUPPORTED"):
        benchmark_camera_variants(
            poses,
            resolution_px=(960, 540),
            variants_per_group=2,
        )
