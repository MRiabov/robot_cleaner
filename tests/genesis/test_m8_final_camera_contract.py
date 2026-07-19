"""M8 final-review cameras remain inside the robot-relevant lot envelope."""

from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    M8_FINAL_VIEW_IDS,
    m8_final_camera_poses,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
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
