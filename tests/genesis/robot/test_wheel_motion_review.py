"""Executable rendered-evidence contract for M3 R2."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.genesis.robot.locomotion.review import (
    R2_FRAME_PHASES,
    WheelMotionReviewManifest,
    render_wheel_motion_review,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="R2 review renders the standalone unmerged robot topology"
    ),
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.rendering,
    pytest.mark.xdist_group(name="genesis"),
]


def test_r2_review_writes_passing_metrics_and_ordered_motion_frames(
    tmp_path: Path,
) -> None:
    manifest_path = render_wheel_motion_review(tmp_path)
    manifest = WheelMotionReviewManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )

    assert manifest.suite_numeric_acceptance_pass
    assert manifest.fixed_seed_replay_pass
    assert manifest.visual_review_status == "PENDING_VISUAL_INSPECTION"
    assert set(manifest.cases) == {
        "forward",
        "reverse",
        "left_curve",
        "right_curve",
    }
    for case in manifest.cases.values():
        assert case.numeric_acceptance_pass
        assert tuple(case.frames) == R2_FRAME_PHASES
        assert tuple(case.frame_sha256) == R2_FRAME_PHASES
        for relative_path in case.frames.values():
            path = tmp_path / relative_path
            assert path.is_file()
            assert path.stat().st_size > 0
