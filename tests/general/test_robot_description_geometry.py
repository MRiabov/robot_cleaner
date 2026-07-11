"""Drawing-derived geometry contracts for the primitive robot description."""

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


def test_chassis_and_wheels_follow_draft_envelope_without_clipping(
    robot: ElementTree.Element,
) -> None:
    """The 750 x 400 mm body does not intersect any side-mounted wheel."""
    chassis = _link(robot, "chassis")
    chassis_size = _float_tuple(chassis.find("visual/geometry/box"), "size")
    assert chassis_size == pytest.approx((0.75, 0.4, 0.15))

    for side in ("left", "right"):
        for end in ("front", "rear"):
            name = f"wheel_{end}_{side}"
            wheel = _link(robot, name)
            length = float(_required(wheel.find("visual/geometry/cylinder"), "length"))
            joint = _joint(robot, f"{name}_fixed")
            _, center_y, _ = _float_tuple(joint.find("origin"), "xyz")
            assert abs(center_y) - length / 2 > chassis_size[1] / 2


def test_mast_uses_offset_turntable_trunnion_and_linear_actuator(
    robot: ElementTree.Element,
) -> None:
    """The drawing-derived mast base replaces the invalid centered pedestal."""
    yaw_joint = _joint(robot, "mast_yaw")
    yaw_x, _, _ = _float_tuple(yaw_joint.find("origin"), "xyz")
    assert yaw_x == pytest.approx(-0.15)

    yaw_base = _link(robot, "mast_yaw_base")
    yaw_radius = float(_required(yaw_base.find("visual/geometry/cylinder"), "radius"))
    assert yaw_radius == pytest.approx(0.2)
    assert _required(_joint(robot, "mast_elevation").find("parent"), "link") == (
        "mast_trunnion"
    )
    assert {
        "elevation_actuator_body",
        "elevation_actuator_rod",
    }.issubset({_required(link, "name") for link in robot.findall("link")})


def test_all_four_documented_camera_roles_have_distinct_frames(
    robot: ElementTree.Element,
) -> None:
    """Navigation, context, and cleaning views each have a named model frame."""
    links = {_required(link, "name") for link in robot.findall("link")}
    assert {
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    }.issubset(links)
    rear_yaw = _float_tuple(
        _joint(robot, "rear_chassis_camera_fixed").find("origin"), "rpy"
    )[2]
    assert rear_yaw == pytest.approx(3.1416)
    elevated_joint = _joint(robot, "elevated_camera_extension")
    assert _required(elevated_joint, "type") == "prismatic"
    _, elevated_y, _ = _float_tuple(elevated_joint.find("origin"), "xyz")
    assert elevated_y == pytest.approx(0.15)
    assert (
        _required(_joint(robot, "front_chassis_camera_fixed").find("parent"), "link")
        == "chassis"
    )
    assert (
        _required(_joint(robot, "rear_chassis_camera_fixed").find("parent"), "link")
        == "chassis"
    )
    assert _required(elevated_joint.find("parent"), "link") == "chassis"
    assert (
        _required(_joint(robot, "cleaning_head_camera_fixed").find("parent"), "link")
        == "cleaning_head"
    )


def test_front_stabilizers_are_pivoted_crane_legs_with_forward_outward_feet(
    robot: ElementTree.Element,
) -> None:
    """Each support folds over the body and swings down to a mirrored foot."""
    left_joint = _joint(robot, "stabilizer_left")
    right_joint = _joint(robot, "stabilizer_right")
    assert _required(left_joint, "type") == "revolute"
    assert _required(right_joint, "type") == "revolute"
    assert _float_tuple(left_joint.find("axis"), "xyz") == pytest.approx(
        (0.0, 1.0, 0.0)
    )
    assert _float_tuple(right_joint.find("axis"), "xyz") == pytest.approx(
        (0.0, 1.0, 0.0)
    )
    _, left_y, _ = _float_tuple(
        _joint(robot, "stabilizer_left_foot_fixed").find("origin"), "xyz"
    )
    _, right_y, _ = _float_tuple(
        _joint(robot, "stabilizer_right_foot_fixed").find("origin"), "xyz"
    )
    assert left_y == pytest.approx(0.35)
    assert right_y == pytest.approx(-0.35)


def _link(robot: ElementTree.Element, name: str) -> ElementTree.Element:
    return _named_element(robot, "link", name)


def _joint(robot: ElementTree.Element, name: str) -> ElementTree.Element:
    return _named_element(robot, "joint", name)


def _named_element(
    robot: ElementTree.Element, tag: str, name: str
) -> ElementTree.Element:
    for element in robot.findall(tag):
        if element.get("name") == name:
            return element
    raise AssertionError(f"missing {tag} {name}")


def _float_tuple(
    element: ElementTree.Element | None, attribute: str
) -> tuple[float, float, float]:
    values = [float(item) for item in _required(element, attribute).split()]
    if len(values) != 3:
        raise AssertionError(f"{attribute} must contain three values")
    return values[0], values[1], values[2]


def _required(element: ElementTree.Element | None, attribute: str) -> str:
    if element is None:
        raise AssertionError(f"missing element with {attribute}")
    value = element.get(attribute)
    if value is None:
        raise AssertionError(f"missing attribute {attribute}")
    return value
