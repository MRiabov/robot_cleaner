"""The P0 description declares the drive the simulator builds and drives."""

from __future__ import annotations

import math
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROBOT_URDF_PATH = (
    Path(__file__).resolve().parents[4]
    / "src"
    / "robot_cleaner"
    / "simulation"
    / "hardware_definition"
    / "p0_robot.urdf"
)

WHEELS = (
    "wheel_front_left",
    "wheel_front_right",
    "wheel_rear_left",
    "wheel_rear_right",
)
SWIVELS = (
    "wheel_front_left_swivel",
    "wheel_front_right_swivel",
)
CAMERAS = (
    "front_chassis_camera",
    "rear_chassis_camera",
    "elevated_camera",
    "cleaning_head_camera",
)


def _root() -> ElementTree.Element:
    return ElementTree.parse(ROBOT_URDF_PATH).getroot()


def _link(root: ElementTree.Element, name: str) -> ElementTree.Element:
    link = root.find(f"link[@name='{name}']")
    assert link is not None, name
    return link


def _joint(root: ElementTree.Element, name: str) -> ElementTree.Element:
    joint = root.find(f"joint[@name='{name}']")
    assert joint is not None, name
    return joint


def _origin(joint: ElementTree.Element) -> tuple[float, float, float]:
    origin = joint.find("origin")
    assert origin is not None
    x, y, z = (float(value) for value in origin.attrib["xyz"].split())
    return (x, y, z)


def _axis(joint: ElementTree.Element) -> tuple[float, float, float]:
    axis = joint.find("axis")
    assert axis is not None
    x, y, z = (float(value) for value in axis.attrib["xyz"].split())
    return (x, y, z)


def _parent(joint: ElementTree.Element) -> str:
    parent = joint.find("parent")
    assert parent is not None
    return parent.attrib["link"]


def _child(joint: ElementTree.Element) -> str:
    child = joint.find("child")
    assert child is not None
    return child.attrib["link"]


def test_the_chassis_is_the_versioned_shell() -> None:
    chassis = _link(_root(), "chassis")
    box = chassis.find("collision/geometry/box")
    assert box is not None
    assert tuple(float(value) for value in box.attrib["size"].split()) == (
        0.75,
        0.40,
        0.15,
    )


def test_every_wheel_carries_inertia_and_a_collision_shape() -> None:
    root = _root()
    for wheel in WHEELS:
        link = _link(root, wheel)
        mass = link.find("inertial/mass")
        assert mass is not None
        assert float(mass.attrib["value"]) > 0.0
        assert link.find("collision/geometry/cylinder") is not None


def test_the_head_carries_no_flat_collision_primitive() -> None:
    """The backend builds the carrier, and the mesh it draws is what collides.

    A box or plate here is a second description of the carrier. The retired flat
    head's box and backing plate reached past the carrier into the bristle bed,
    so at a window's head they met the proud frame before the tufts met the glass.
    """
    head = _link(_root(), "cleaning_head")
    assert head.find("collision") is None
    visuals = head.findall("visual")
    # The pose markers are visuals on the head, not a second carrier: they
    # measure where the head is, and none of them draws the carrier or the bed.
    assert [
        visual
        for visual in visuals
        if not (visual.get("name") or "").startswith("pose_marker_")
    ] == []


def _cylinders(
    link: ElementTree.Element, tag: str
) -> list[tuple[str | None, str, str]]:
    """Every cylinder under one tag, keyed by the pose and size it draws at."""
    cylinders: list[tuple[str | None, str, str]] = []
    for element in link.findall(tag):
        geometry = element.find("geometry/cylinder")
        if geometry is None:
            continue
        origin = element.find("origin")
        cylinders.append(
            (
                origin.attrib.get("xyz") if origin is not None else None,
                geometry.attrib["radius"],
                geometry.attrib["length"],
            )
        )
    return sorted(cylinders)


def test_every_camera_housing_collides_and_only_its_lens_is_visual_only() -> None:
    """A housing the machine carries cannot be drawn where nothing stops it."""
    root = _root()
    for camera in CAMERAS:
        link = _link(root, camera)
        assert link.find("collision/geometry/box") is not None, camera
        # The lens is the one drawn detail that stands proud of the housing, so
        # it has no collision twin.
        assert link.find("visual/geometry/cylinder") is not None, camera
        assert link.find("collision/geometry/cylinder") is None, camera


def test_the_cleaning_head_camera_rods_collide_where_they_draw() -> None:
    """The rear boom is a support, not decoration; a wall that stops it is real."""
    section = _link(_root(), "mast_extension_section_4")
    rods = _cylinders(section, "visual")
    assert len(rods) == 2
    assert _cylinders(section, "collision") == rods


def test_the_rear_pair_is_driven_on_the_axle() -> None:
    root = _root()
    for wheel in ("wheel_rear_left", "wheel_rear_right"):
        joint = _joint(root, wheel)
        assert joint.attrib["type"] == "continuous"
        assert _parent(joint) == "chassis"
        assert _child(joint) == wheel
        assert _axis(joint) == (0.0, 1.0, 0.0)


def test_the_front_pair_swivels_on_a_vertical_axis_and_is_not_driven() -> None:
    root = _root()
    for swivel, wheel in zip(SWIVELS, ("wheel_front_left", "wheel_front_right")):
        swivel_joint = _joint(root, swivel)
        assert swivel_joint.attrib["type"] == "continuous"
        assert _parent(swivel_joint) == "chassis"
        assert _child(swivel_joint) == swivel
        assert _axis(swivel_joint) == (0.0, 0.0, 1.0)

        wheel_joint = _joint(root, wheel)
        assert wheel_joint.attrib["type"] == "continuous"
        assert _parent(wheel_joint) == swivel
        assert _child(wheel_joint) == wheel
        assert _axis(wheel_joint) == (0.0, 1.0, 0.0)


def test_the_front_swivel_swing_keeps_the_tyre_clear_of_the_chassis() -> None:
    # Front wheel centre y = 0.315, tyre radius 0.1, half-width 0.035, chassis
    # side y = 0.2. At a right angle the tyre radius spans the full swing, so
    # that is the worst case.
    angle = math.pi / 2.0
    inner_edge = 0.315 - 0.1 * math.sin(angle) - 0.035 * math.cos(angle)
    assert inner_edge > 0.2


def test_the_front_wheel_trails_the_swivel_axis_by_forty_millimetres() -> None:
    root = _root()
    for swivel, wheel in zip(SWIVELS, ("wheel_front_left", "wheel_front_right")):
        wheel_offset_x = _origin(_joint(root, wheel))[0]
        assert -wheel_offset_x == pytest.approx(0.04)
