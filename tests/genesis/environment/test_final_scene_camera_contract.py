"""M8 final-review cameras remain inside the robot-relevant lot envelope."""

from pathlib import Path

import numpy as np

from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    M8_FINAL_VIEW_IDS,
    _runtime_entity_semantics,
    _write_dataset_frame,
    m8_final_camera_poses,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
    materialize_o1_visual_specification,
)


def test_m8_final_views_are_lot_local_and_never_aerial_surveys() -> None:
    specification = materialize_o1_runtime_specification(
        811, "dublin-street-close", frontage_grade_deg=3.0
    )

    poses = m8_final_camera_poses(specification)

    assert tuple(poses) == M8_FINAL_VIEW_IDS
    assert all(position[2] < 4.0 for position, _, _ in poses.values())
    assert all(-2.0 <= position[0] <= 15.0 for position, _, _ in poses.values())
    assert all(-2.0 <= position[1] <= 18.0 for position, _, _ in poses.values())
    assert {
        "lot-entry",
        "front-garden-traverse",
        "cleaning-head-facade",
        "side-access-west",
        "side-access-east",
        "rear-garden-approach",
        "backyard-traverse",
    } <= set(poses)


def test_final_frame_separates_policy_channels_from_training_truth(
    tmp_path: Path,
) -> None:
    resolution = (8, 6)
    rgb = np.full((6, 8, 3), 127, dtype=np.uint8)
    depth = np.full((6, 8), 2.5, dtype=np.float32)
    semantic = np.zeros((6, 8), dtype=np.int16)
    normal = np.zeros((6, 8, 3), dtype=np.float32)

    frame = _write_dataset_frame(
        tmp_path,
        "lot-entry",
        resolution,
        ((1.0, 2.0, 1.2), (1.0, 4.0, 1.0), (0.0, 0.0, 1.0)),
        58.0,
        rgb,
        depth,
        semantic,
        normal,
        {0: "house.window.front.ground.left.pane"},
    )

    assert frame["semantic_granularity"] == "STABLE_RUNTIME_SEMANTIC_ID"
    assert frame["visible_semantic_labels"] == ("house.window.front.ground.left.pane",)
    artifacts = frame["artifacts"]
    assert isinstance(artifacts, dict)
    assert artifacts["rgb"]["relative_path"].startswith("dataset/lot-entry/policy/")
    assert artifacts["semantic"]["relative_path"].startswith(
        "dataset/lot-entry/training-truth/"
    )
    assert np.load(tmp_path / artifacts["depth"]["relative_path"]).shape == (6, 8)


def test_final_views_fall_back_when_optional_second_side_passage_is_absent() -> None:
    specification = materialize_o1_runtime_specification(
        200067,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=-29.1,
    )
    assert not any(
        item.semantic_id == "access.side-passage.secondary"
        for item in specification.objects
    )

    poses = m8_final_camera_poses(specification)

    assert tuple(poses) == M8_FINAL_VIEW_IDS
    assert len(poses["side-access-west"][0]) == 3


def test_steep_lot_entry_camera_clears_the_front_boundary() -> None:
    specification = materialize_o1_runtime_specification(
        200067,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=-29.1,
    )

    position, lookat, _ = m8_final_camera_poses(specification)["lot-entry"]
    local_ground = specification.terrain.height_at_m(position[0], position[1])

    assert position[2] - local_ground >= 3.0
    assert position[1] < lookat[1]


def test_rear_approach_camera_is_aligned_to_the_structural_side_passage() -> None:
    specification = materialize_o1_runtime_specification(
        100041,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=0.1,
    )
    passage = next(
        item
        for item in specification.objects
        if item.semantic_id == "access.side-passage"
    )
    bounds = passage.geometry.world_bounds
    passage_x = (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0

    position, lookat, _ = m8_final_camera_poses(specification)["rear-garden-approach"]

    assert abs(position[0] - passage_x) == 1.0
    assert abs(position[0] - lookat[0]) == 1.0
    assert position[1] > bounds.maximum.y_m
    assert lookat[0] == passage_x
    assert lookat[1] > bounds.maximum.y_m - 0.5
    assert position[2] - lookat[2] >= 1.5


def test_visual_batch_materialization_does_not_require_a_physics_spawn() -> None:
    specification = materialize_o1_visual_specification(
        0,
        "dublin-street-close",
        frontage_grade_deg=1.0,
    )

    heights = np.asarray(specification.terrain.height_samples)
    assert np.ptp(heights) > 0
    assert tuple(m8_final_camera_poses(specification)) == M8_FINAL_VIEW_IDS


def test_shared_terrain_entity_uses_native_runtime_semantic_name() -> None:
    entity = type("Entity", (), {"idx": 3, "name": "terrain.site.heightfield"})()

    semantics = _runtime_entity_semantics(  # type: ignore[arg-type]
        {
            "access.side-passage": entity,
            "terrain.site.heightfield": entity,
        }
    )

    assert semantics == {3: "terrain.site.heightfield"}
