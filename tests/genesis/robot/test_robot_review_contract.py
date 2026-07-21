"""Deterministic contracts for the R1 Genesis visual-review portfolio."""

from pathlib import Path
from xml.etree import ElementTree

from robot_cleaner.simulation.genesis.robot.model.rendering import (
    MAST_EXTENSION_JOINTS,
    NEUTRAL_ROBOT_POSE,
    ROBOT_ARTICULATION_CAMERAS,
    ROBOT_REVIEW_CAMERAS,
    ROBOT_REVIEW_POSES,
    ROBOT_YAW_REVIEW_POSES,
    _write_collision_review_urdf,
)

ROBOT_DESCRIPTION = (
    Path(__file__).parents[3]
    / "src"
    / "robot_cleaner"
    / "simulation"
    / "genesis"
    / "assets"
    / "p0_robot.urdf"
)


def test_review_portfolio_covers_required_canonical_and_detail_views() -> None:
    names = {camera.name for camera in ROBOT_REVIEW_CAMERAS}

    assert {
        "front",
        "rear",
        "left",
        "right",
        "top",
        "bottom",
        "oblique_front_right",
        "oblique_rear_left",
        "chassis_detail",
        "brush_front",
        "brush_side",
        "brush_three_quarter",
    } == names


def test_articulation_review_uses_reach_specific_overview_cameras() -> None:
    assert {camera.name for camera in ROBOT_ARTICULATION_CAMERAS} == {
        "articulation_midpoint",
        "articulation_maximum",
    }


def test_combined_articulation_poses_remain_inside_urdf_limits() -> None:
    robot = ElementTree.parse(ROBOT_DESCRIPTION).getroot()
    joints = {joint.get("name"): joint for joint in robot.findall("joint")}

    assert set(ROBOT_REVIEW_POSES) == {"minimum", "midpoint", "maximum"}
    for targets in ROBOT_REVIEW_POSES.values():
        for name, target in targets:
            expanded_targets = (
                tuple(
                    (stage_name, target / len(MAST_EXTENSION_JOINTS))
                    for stage_name in MAST_EXTENSION_JOINTS
                )
                if name == "mast_extension"
                else ((name, target),)
            )
            for joint_name, joint_target in expanded_targets:
                limit = joints[joint_name].find("limit")
                assert limit is not None
                lower = float(limit.get("lower", "-inf"))
                upper = float(limit.get("upper", "inf"))
                assert lower <= joint_target <= upper


def test_yaw_review_changes_only_the_rotating_turntable_axis() -> None:
    assert set(ROBOT_YAW_REVIEW_POSES) == {"left", "center", "right"}
    assert dict(ROBOT_YAW_REVIEW_POSES["left"])["mast_yaw"] == -1.0
    assert ROBOT_YAW_REVIEW_POSES["center"] == NEUTRAL_ROBOT_POSE
    assert dict(ROBOT_YAW_REVIEW_POSES["right"])["mast_yaw"] == 1.0
    for targets in ROBOT_YAW_REVIEW_POSES.values():
        assert targets[1:] == NEUTRAL_ROBOT_POSE[1:]


def test_collision_review_is_derived_only_from_canonical_collision_geometry(
    tmp_path: Path,
) -> None:
    output = tmp_path / "collision-review.urdf"
    _write_collision_review_urdf(ROBOT_DESCRIPTION, output)

    source = ElementTree.parse(ROBOT_DESCRIPTION).getroot()
    review = ElementTree.parse(output).getroot()
    source_links = {link.get("name"): link for link in source.findall("link")}
    review_links = {link.get("name"): link for link in review.findall("link")}

    assert source_links.keys() == review_links.keys()
    for name, source_link in source_links.items():
        source_geometry = tuple(
            ElementTree.tostring(collision.find("geometry"))
            for collision in source_link.findall("collision")
        )
        review_geometry = tuple(
            ElementTree.tostring(visual.find("geometry"))
            for visual in review_links[name].findall("visual")
        )
        assert review_links[name].find("collision") is None
        assert review_geometry == source_geometry
