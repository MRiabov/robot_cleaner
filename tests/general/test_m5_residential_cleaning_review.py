"""Contracts for binding M5 review evidence to exact M8 window geometry."""

from json import loads
from pathlib import Path

import pytest

from robot_cleaner.domain.procedural_environment import BoxGeometry
from robot_cleaner.policy.pane_cleaning import PaneCleaningResult, WaterState
from robot_cleaner.simulation.brush import BrushCapabilityMode
from robot_cleaner.simulation.genesis.robot.cleaning.review import (
    build_m5_residential_review_scene,
    render_m5_residential_cleaning_review,
)
from robot_cleaner.simulation.scenarios.single_pane import (
    SinglePaneMotionEvidence,
    SinglePaneScenarioRun,
    single_pane_manifest,
)


def test_review_scene_reuses_exact_m8_pane_and_window_assembly() -> None:
    review = build_m5_residential_review_scene(
        701, "dublin-zero-setback-bay", "house.window.front.left.pane"
    )
    source = review.source_pane.geometry

    assert isinstance(source, BoxGeometry)
    assert review.target.geometry.width_m == source.size_x_m
    assert review.target.geometry.height_m == source.size_z_m
    assert "house.window.front.left.frame.west" in review.context_semantic_ids
    assert "house.window.front.left.mullion.center" in review.context_semantic_ids
    assert "house.facade.front.band.1.pier.0" in review.context_semantic_ids

    colliders = tuple(asset for asset in review.assets if asset.collision)
    assert len(colliders) == 1
    assert colliders[0].name.endswith("house.window.front.left.pane")
    assert colliders[0].center_m[0] - source.size_y_m / 2.0 == pytest.approx(0.60)
    assert colliders[0].center_m[2] == pytest.approx(2.50)
    assert review.pane_provider.mapping.pane_front_x_m == pytest.approx(0.60)
    assert review.target.cleaning_start_pose.extension_m > 0.0


def test_review_scene_fails_when_requested_pane_is_not_cleanable() -> None:
    with pytest.raises(ValueError, match="M5_REVIEW_PANE_NOT_CLEANABLE"):
        build_m5_residential_review_scene(
            701, "dublin-zero-setback-bay", "house.bay.front.pane"
        )


def test_review_scene_fails_when_requested_pane_does_not_exist() -> None:
    with pytest.raises(ValueError, match="M5_REVIEW_PANE_NOT_FOUND"):
        build_m5_residential_review_scene(
            701, "dublin-zero-setback-bay", "house.window.missing.pane"
        )


def test_renderer_retains_video_when_physics_episode_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fail_with_recording(*_args: object, **kwargs: object) -> None:
        video_path = kwargs["video_path"]
        assert isinstance(video_path, Path)
        video_path.write_bytes(b"retained-failure-video")
        raise RuntimeError("GENESIS_SINGLE_PANE_COMPRESSION_OUT_OF_BOUNDS:0.033")

    monkeypatch.setattr(
        "robot_cleaner.simulation.genesis.robot.cleaning.review."
        "run_single_pane_genesis_scenario",
        fail_with_recording,
    )

    manifest_path = render_m5_residential_cleaning_review(
        701, "dublin-zero-setback-bay", tmp_path
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["scenario_status"] == "FAIL"
    assert manifest["review_status"] == "NOT_ACCEPTABLE"
    assert manifest["target_pane_source_geometry"]["size_y_m"] == 0.035
    assert "COMPRESSION_OUT_OF_BOUNDS" in manifest["failure"]
    assert (tmp_path / "m5-residential-cleaning.mp4").is_file()


def test_renderer_separates_planned_measured_and_visual_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def complete_with_recording(
        *_args: object, **kwargs: object
    ) -> SinglePaneScenarioRun:
        video_path = kwargs["video_path"]
        planner = kwargs["planner_override"]
        target = kwargs["target_override"]
        assert isinstance(video_path, Path)
        assert planner.include_edge_or_rinse_pass is False
        video_path.write_bytes(b"review-video")
        return SinglePaneScenarioRun(
            manifest=single_pane_manifest(
                701,
                "p0-feasibility-v1",
                planner,
                scenario_id="single-pane-genesis-v1",
                target=target,
            ),
            result=PaneCleaningResult(
                pane_id=target.geometry.pane_id,
                planned_coverage_ratio=1.0,
                coverage_ratio=1.0,
                completed_passes=4,
                edge_or_rinse_completed=False,
                water_state=WaterState.AVAILABLE,
            ),
            events=(),
            motion_evidence=SinglePaneMotionEvidence(
                brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
                brush_revision="brush-v1",
                articulation_controller_revision="controller-v1",
                sample_count=4,
                maximum_compression_m=0.01,
                recovery_error_m=0.001,
                final_yaw_rad=0.0,
                final_elevation_rad=0.08,
                final_extension_m=0.0,
            ),
        )

    monkeypatch.setattr(
        "robot_cleaner.simulation.genesis.robot.cleaning.review."
        "run_single_pane_genesis_scenario",
        complete_with_recording,
    )

    manifest_path = render_m5_residential_cleaning_review(
        701, "dublin-zero-setback-bay", tmp_path
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["scenario_status"] == "PASS"
    assert manifest["review_status"] == "PENDING_HUMAN_REVIEW"
    assert manifest["result"] == {
        "confirmed_stroke_count": 4,
        "edge_or_rinse_completed": False,
        "measured_executed_coverage_ratio": 1.0,
        "pane_id": "house.window.front.left.pane",
        "planned_coverage_ratio": 1.0,
        "visual_completion_status": "PENDING_HUMAN_REVIEW",
        "water_state": "AVAILABLE",
    }
    assert manifest["task_local_transform"]["target_pane_front_x_m"] == 0.60
