"""Contracts for binding M5 review evidence to exact M8 window geometry."""

from json import loads
from pathlib import Path

import pytest

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokePhase,
    CleaningTreatmentMode,
)
from robot_cleaner.orchestration.jobs.pane_cleaning import WaterState
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    WindowCleaningResult,
)
from robot_cleaner.orchestration.qualification.residential_cleaning import (
    M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
    build_m5_residential_review_scene,
    render_m5_residential_cleaning_review,
)
from robot_cleaner.orchestration.scenarios.single_pane import SinglePaneMotionEvidence
from robot_cleaner.orchestration.scenarios.window_cleaning import (
    WindowCleaningScenarioManifest,
    WindowCleaningScenarioRun,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.scene.model.residential.environment import BoxGeometry
from robot_cleaner.scene.model.residential.openings import PaneSoilingClass
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode


def test_review_scene_reuses_exact_m8_pane_and_window_assembly() -> None:
    review = build_m5_residential_review_scene(
        701, "dublin-zero-setback-bay", "house.window.front.left.pane"
    )
    source = review.source_window_anchor

    assert isinstance(source, BoxGeometry)
    assert len(review.source_panes) == 2
    assert review.target.geometry.width_m == pytest.approx(1.268)
    assert review.target.geometry.width_m == source.size_x_m
    assert review.target.geometry.height_m == source.size_z_m
    assert review.target.geometry.top_frame_contact_y_m == pytest.approx(1.445)
    assert (
        review.target.geometry.top_frame_contact_y_m > review.target.geometry.height_m
    )
    assert "house.window.front.left.frame.west" in review.context_semantic_ids
    assert "house.window.front.left.mullion.center" in review.context_semantic_ids
    assert "house.facade.front.band.1.pier.0" in review.context_semantic_ids
    assert "tree.front.trunk" in review.context_semantic_ids
    assert "tree.front.canopy" in review.context_semantic_ids
    assert "garden.planter.front.east.plant" in review.context_semantic_ids

    colliders = tuple(asset for asset in review.assets if asset.collision)
    collider_names = {asset.name.removeprefix("m8-review::") for asset in colliders}
    assert "house.window.front.left.pane" in collider_names
    assert "house.window.front.left.pane.column.1" in collider_names
    assert "house.window.front.left.mullion.center" in collider_names
    assert "house.window.front.left.sill" in collider_names
    assert "tree.front.canopy" not in collider_names
    assert review.window_provider.mapping.pane_front_x_m == pytest.approx(0.82)
    assert review.window_provider.mapping.pane_center_y_m == pytest.approx(0.25)
    assert review.target.cleaning_start_pose.extension_m > 0.0


def test_review_top_frame_pass_targets_exact_frame_contact_line_above_glass() -> None:
    review = build_m5_residential_review_scene(
        701, "dublin-zero-setback-bay", "house.window.front.left.pane"
    )
    planner = TopFirstWindowPlanner(brush_width_m=0.35, brush_height_m=0.12)
    plan = planner.plan(review.target.geometry, reachable_lower_y_m=0.286)
    first = plan.strokes[0]

    assert first.phase is CleaningStrokePhase.TOP_FRAME_PASS
    assert first.start.y_m == pytest.approx(1.445)
    assert first.start.y_m > review.target.geometry.height_m
    head = review.window_provider.contact_head_target_for(
        review.target,
        first.start,
    )

    assert head[2] > review.window_provider.mapping.pane_center_z_m + (
        review.target.geometry.height_m / 2.0
    )


def test_default_review_partitions_m8_soiling_into_mutable_brush_cells() -> None:
    review = build_m5_residential_review_scene(701, "dublin-zero-setback-bay")

    assert review.target.geometry.window_id == "house.window.front.upper.left"
    assert len(review.target_soiling) == 2
    assert {item.soiling_class for item in review.target_soiling} == {
        PaneSoilingClass.LIGHT_FILM
    }
    assert review.soiling_visual_cells
    assert {cell.panel_id for cell in review.soiling_visual_cells} == {
        panel.panel_id for panel in review.target.geometry.panels
    }
    assert {cell.required_passes for cell in review.soiling_visual_cells} == {2}
    cell_assets = {
        asset.name: asset
        for asset in review.assets
        if asset.name in {cell.asset_name for cell in review.soiling_visual_cells}
    }
    assert len(cell_assets) == len(review.soiling_visual_cells)
    assert all(asset.runtime_mutable for asset in cell_assets.values())
    assert not any(asset.collision for asset in cell_assets.values())
    assert not any(
        asset.name == f"m8-review::{visual_id}"
        for assignment in review.target_soiling
        for visual_id in assignment.visual_object_ids
        for asset in review.assets
    )


def test_heavy_m8_soiling_requires_three_confirmed_brush_passes() -> None:
    review = build_m5_residential_review_scene(
        701,
        "dublin-zero-setback-bay",
        "house.window.front.upper.right.pane",
    )

    assert {item.soiling_class for item in review.target_soiling} == {
        PaneSoilingClass.HEAVY_FILM
    }
    assert {cell.required_passes for cell in review.soiling_visual_cells} == {3}


def test_adhered_m8_soiling_uses_irregular_scrub_only_cells() -> None:
    review = build_m5_residential_review_scene(
        701,
        "dublin-zero-setback-bay",
        "house.window.rear.upper.west.pane",
    )

    assert {item.soiling_class for item in review.target_soiling} == {
        PaneSoilingClass.ADHERED_SPOT
    }
    assert review.soiling_visual_cells
    assert {cell.required_treatment for cell in review.soiling_visual_cells} == {
        CleaningTreatmentMode.SCRUB
    }
    assert {cell.required_passes for cell in review.soiling_visual_cells} == {2}
    assert all(not asset.collision for asset in review.assets if asset.runtime_mutable)
    assert all(
        0.0 <= cell.lower_x_m < cell.upper_x_m <= review.target.geometry.width_m
        and 0.0 <= cell.lower_y_m < cell.upper_y_m <= review.target.geometry.height_m
        for cell in review.soiling_visual_cells
    )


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
        "robot_cleaner.orchestration.qualification.residential_cleaning."
        "run_window_cleaning_genesis_scenario",
        fail_with_recording,
    )

    manifest_path = render_m5_residential_cleaning_review(
        701, "dublin-zero-setback-bay", tmp_path
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["scenario_status"] == "FAIL"
    assert manifest["review_status"] == "NOT_ACCEPTABLE"
    assert manifest["target_window_source_geometry"]["size_x_m"] == pytest.approx(1.268)
    assert "COMPRESSION_OUT_OF_BOUNDS" in manifest["failure"]
    assert (
        manifest["executor"]["clearance_parameter_revision"]
        == "m5-mounted-clearance-exact-m8-review-v2"
    )
    assert manifest["executor"]["contact_compression_bounds_m"] == [0.002, 0.02]
    assert manifest["executor"]["target_contact_compression_m"] == 0.01
    assert manifest["executor"]["contact_target_tolerance_m"] == 0.001
    assert manifest["executor"]["contact_regulation_bounds_m"] == [0.005, 0.015]
    assert manifest["executor"]["contact_motion_waypoint_spacing_m"] == 0.05
    assert manifest["executor"]["contact_tangential_tolerance_m"] == 0.005
    assert manifest["executor"]["contact_approach_waypoint_spacing_m"] == 0.005
    assert manifest["executor"]["maximum_contact_recovery_attempts"] == 2
    assert manifest["executor"]["maximum_contact_release_steps"] == 32
    assert (tmp_path / "m5-residential-cleaning.mp4").is_file()


def test_renderer_separates_planned_measured_and_visual_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def complete_with_recording(
        *_args: object, **kwargs: object
    ) -> WindowCleaningScenarioRun:
        video_path = kwargs["video_path"]
        planner = kwargs["planner"]
        target = kwargs["target"]
        assert kwargs["clearance_parameters"] is M5_EXACT_SCENE_CLEARANCE_PARAMETERS
        assert kwargs["reachable_lower_y_m"] == pytest.approx(0.136)
        assert isinstance(video_path, Path)
        assert planner.top_sweep_count == 5
        video_path.write_bytes(b"review-video")
        cells = kwargs["soiling_visual_cells"]
        removed = (cells[0].asset_name,)
        remaining = tuple(cell.asset_name for cell in cells[1:])
        return WindowCleaningScenarioRun(
            manifest=WindowCleaningScenarioManifest(
                seed=701,
                safety_parameter_revision="p0-feasibility-v1",
                window_id=target.geometry.window_id,
                panel_ids=tuple(panel.panel_id for panel in target.geometry.panels),
                width_m=target.geometry.width_m,
                height_m=target.geometry.height_m,
                top_sweep_count=5,
                minimum_coverage_ratio=0.8,
                episode_step_budget=671,
            ),
            result=WindowCleaningResult(
                window_id=target.geometry.window_id,
                planned_coverage_ratio=1.0,
                measured_executed_coverage_ratio=1.0,
                confirmed_stroke_count=30,
                confirmed_top_stroke_count=20,
                panel_transition_count=6,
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
            removed_soiling_visual_asset_names=removed,
            remaining_soiling_visual_asset_names=remaining,
        )

    monkeypatch.setattr(
        "robot_cleaner.orchestration.qualification.residential_cleaning."
        "run_window_cleaning_genesis_scenario",
        complete_with_recording,
    )

    manifest_path = render_m5_residential_cleaning_review(
        701, "dublin-zero-setback-bay", tmp_path
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["scenario_status"] == "PASS"
    assert manifest["review_status"] == "PENDING_HUMAN_REVIEW"
    assert manifest["result"] == {
        "confirmed_stroke_count": 30,
        "confirmed_top_stroke_count": 20,
        "measured_executed_coverage_ratio": 1.0,
        "panel_transition_count": 6,
        "planned_coverage_ratio": 1.0,
        "visual_completion_status": "PENDING_HUMAN_REVIEW",
        "water_state": "AVAILABLE",
        "window_id": "house.window.front.upper.left",
    }
    assert manifest["removed_soiling_visual_cell_count"] == 1
    assert manifest["remaining_soiling_visual_cell_count"] > 0
    assert manifest["executor"]["episode_step_budget"] == 671
    assert manifest["task_local_transform"]["target_window_front_x_m"] == 0.82
    assert manifest["task_local_transform"]["target_window_center_y_m"] == 0.25
    assert (
        manifest["executor"]["clearance_parameter_revision"]
        == "m5-mounted-clearance-exact-m8-review-v2"
    )
    assert manifest["executor"]["contact_compression_bounds_m"] == [0.002, 0.02]
    assert manifest["executor"]["target_contact_compression_m"] == 0.01
    assert manifest["executor"]["contact_target_tolerance_m"] == 0.001
    assert manifest["executor"]["contact_regulation_bounds_m"] == [0.005, 0.015]
    assert manifest["executor"]["contact_motion_waypoint_spacing_m"] == 0.05
    assert manifest["executor"]["contact_tangential_tolerance_m"] == 0.005
    assert manifest["executor"]["contact_approach_waypoint_spacing_m"] == 0.005
    assert manifest["executor"]["maximum_contact_recovery_attempts"] == 2
    assert manifest["executor"]["maximum_contact_release_steps"] == 32
