"""Structural contracts for the R1 Genesis robot assembly."""

from pathlib import Path
from xml.etree import ElementTree

import pytest

ROBOT_DESCRIPTION = (
    Path(__file__).parents[2]
    / "src"
    / "robot_cleaner"
    / "simulation"
    / "genesis"
    / "assets"
    / "p0_robot.urdf"
)


@pytest.fixture(scope="module")
def robot() -> ElementTree.Element:
    return ElementTree.parse(ROBOT_DESCRIPTION).getroot()


def test_drive_wheels_are_collidable_inertial_continuous_joints(
    robot: ElementTree.Element,
) -> None:
    """R1 exposes four actual wheel assemblies, not fixed visual cylinders."""
    for name in (
        "wheel_front_left",
        "wheel_front_right",
        "wheel_rear_left",
        "wheel_rear_right",
    ):
        link = _named(robot, "link", name)
        assert link.find("inertial") is not None
        assert link.find("collision/geometry/cylinder") is not None
        joint = _named(robot, "joint", name)
        assert joint.get("type") == "continuous"
        assert _float_tuple(joint.find("axis"), "xyz") == pytest.approx((0, 1, 0))


def test_complete_r1_inventory_has_visible_and_collision_assemblies(
    robot: ElementTree.Element,
) -> None:
    """Every load-bearing or working R1 assembly has collision geometry."""
    required_collidable = {
        "chassis",
        "mast_yaw_base",
        "mast_trunnion",
        "elevation_actuator_body",
        "elevation_actuator_rod",
        "mast_boom",
        "mast_extension_stage",
        "cleaning_head",
        "brush_tuft_face",
        "stabilizer_left_leg",
        "stabilizer_right_leg",
        "stabilizer_left_foot",
        "stabilizer_right_foot",
    }
    for name in required_collidable:
        link = _named(robot, "link", name)
        assert link.find("visual") is not None, name
        assert link.find("collision") is not None, name

    visual_only_cameras = {
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    }
    for name in visual_only_cameras:
        link = _named(robot, "link", name)
        assert link.find("visual") is not None
        assert link.find("collision") is None


def test_articulation_and_camera_frames_keep_stable_semantic_names(
    robot: ElementTree.Element,
) -> None:
    """R1 preserves the semantic boundary required by later runtime batches."""
    joints = {item.get("name") for item in robot.findall("joint")}
    assert {
        "mast_yaw",
        "mast_elevation",
        "mast_extension",
        "stabilizer_left",
        "stabilizer_right",
        "elevated_camera_extension",
    }.issubset(joints)
    links = {item.get("name") for item in robot.findall("link")}
    assert {
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    }.issubset(links)


def test_brush_face_has_depth_and_coarse_tuft_rows(robot: ElementTree.Element) -> None:
    """The rigid carrier and visible brush face are distinguishable before R4."""
    carrier = _named(robot, "link", "cleaning_head")
    brush = _named(robot, "link", "brush_tuft_face")
    assert len(carrier.findall("visual")) >= 2
    assert len(brush.findall("visual")) >= 4
    assert brush.find("collision") is not None


def _named(robot: ElementTree.Element, tag: str, name: str) -> ElementTree.Element:
    for element in robot.findall(tag):
        if element.get("name") == name:
            return element
    raise AssertionError(f"missing {tag} {name}")


def _float_tuple(
    element: ElementTree.Element | None, attribute: str
) -> tuple[float, float, float]:
    if element is None or element.get(attribute) is None:
        raise AssertionError(f"missing {attribute}")
    values = tuple(float(value) for value in element.get(attribute, "").split())
    if len(values) != 3:
        raise AssertionError(f"{attribute} must contain three values")
    return values
