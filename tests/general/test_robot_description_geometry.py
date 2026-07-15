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
    """Every load-bearing or working rigid R1 assembly has collision and inertia."""
    required_collidable = {
        "chassis",
        "mast_yaw_base",
        "mast_trunnion",
        "elevation_actuator_body",
        "elevation_actuator_rod",
        "mast_boom",
        "mast_extension_stage",
        "cleaning_head",
        "elevated_camera_sleeve",
        "elevated_camera_mast",
        "stabilizer_left_leg",
        "stabilizer_right_leg",
        "stabilizer_left_foot",
        "stabilizer_right_foot",
    }
    for name in required_collidable:
        link = _named(robot, "link", name)
        assert link.find("visual") is not None, name
        assert link.find("collision") is not None, name
        inertial = link.find("inertial")
        assert inertial is not None, name
        assert inertial.find("origin") is not None, name

    visual_only_links = {
        "brush_tuft_face",
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    }
    for name in visual_only_links:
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
    """The tuft face is visible but cannot pre-empt the R4 compliant volume."""
    carrier = _named(robot, "link", "cleaning_head")
    brush = _named(robot, "link", "brush_tuft_face")
    assert len(carrier.findall("visual")) >= 2
    assert len(brush.findall("visual")) >= 8
    assert brush.find("collision") is None


def test_retracted_mast_stage_is_nested_and_matches_travel_length(
    robot: ElementTree.Element,
) -> None:
    """The zero-extension pose is nested instead of stacking two full stages."""
    boom = _named(robot, "link", "mast_boom")
    stage = _named(robot, "link", "mast_extension_stage")
    boom_length = float(_required(boom.find("visual/geometry/box"), "size").split()[2])
    stage_length = float(
        _required(stage.find("visual/geometry/box"), "size").split()[2]
    )
    stage_origin_z = _float_tuple(
        _named(robot, "joint", "mast_extension").find("origin"), "xyz"
    )[2]
    retracted_stage_top = stage_origin_z + stage_length

    extension_joint = _named(robot, "joint", "mast_extension")
    extension_limit = extension_joint.find("limit")
    maximum_extension = float(_required(extension_limit, "upper"))
    head_origin_z = _float_tuple(
        _named(robot, "joint", "cleaning_head_fixed").find("origin"), "xyz"
    )[2]
    head_height = _float_tuple(
        _named(robot, "link", "cleaning_head").find("visual/geometry/box"), "size"
    )[2]

    assert boom_length == pytest.approx(1.5)
    assert stage_length < boom_length
    assert retracted_stage_top <= boom_length + 0.1
    assert stage_origin_z < boom_length - stage_length / 2
    assert maximum_extension == pytest.approx(0.5)
    assert stage_origin_z + maximum_extension + head_origin_z + head_height / 2 <= 2.0


def test_retracted_stabilizers_are_attached_and_inside_chassis_shell(
    robot: ElementTree.Element,
) -> None:
    """The neutral support geometry does not float beyond its folded envelope."""
    chassis = _named(robot, "link", "chassis")
    chassis_size = _float_tuple(chassis.find("visual/geometry/box"), "size")

    for side in ("left", "right"):
        leg_name = f"stabilizer_{side}_leg"
        joint = _named(robot, "joint", f"stabilizer_{side}")
        leg = _named(robot, "link", leg_name)
        foot_joint = _named(robot, "joint", f"stabilizer_{side}_foot_fixed")
        joint_origin = _float_tuple(joint.find("origin"), "xyz")
        leg_size = _float_tuple(leg.find("visual/geometry/box"), "size")
        leg_center = _float_tuple(leg.find("visual/origin"), "xyz")
        foot_origin = _float_tuple(foot_joint.find("origin"), "xyz")
        foot = _named(robot, "link", f"stabilizer_{side}_foot")
        foot_radius = float(
            _required(foot.find("visual/geometry/cylinder"), "radius")
        )

        deployment_limit = float(_required(joint.find("limit"), "upper"))
        assert foot_origin == pytest.approx((0.0, 0.0, 0.0))
        assert leg_center == pytest.approx((-leg_size[0] / 2, 0.0, 0.0))
        assert _float_tuple(joint.find("axis"), "xyz") == pytest.approx((1, 0, 0))
        assert deployment_limit == pytest.approx(leg_size[0])
        assert joint_origin[0] + foot_origin[0] + foot_radius <= chassis_size[0] / 2
        assert abs(joint_origin[1]) + foot_radius <= chassis_size[1] / 2


def test_elevated_camera_slider_retains_overlap_at_full_extension(
    robot: ElementTree.Element,
) -> None:
    """The visible camera pole cannot leave a gap above its sleeve."""
    sleeve = _named(robot, "link", "elevated_camera_sleeve")
    mast = _named(robot, "link", "elevated_camera_mast")
    joint = _named(robot, "joint", "elevated_camera_extension")
    sleeve_cylinder = sleeve.find("visual[2]/geometry/cylinder")
    mast_cylinder = mast.find("visual/geometry/cylinder")
    sleeve_length = float(_required(sleeve_cylinder, "length"))
    mast_length = float(_required(mast_cylinder, "length"))
    mast_center_z = _float_tuple(mast.find("visual/origin"), "xyz")[2]
    maximum_extension = float(_required(joint.find("limit"), "upper"))
    mast_bottom_at_max = maximum_extension + mast_center_z - mast_length / 2

    assert mast_bottom_at_max < sleeve_length


def _required(element: ElementTree.Element | None, attribute: str) -> str:
    if element is None:
        raise AssertionError(f"missing element with {attribute}")
    value = element.get(attribute)
    if value is None:
        raise AssertionError(f"missing attribute {attribute}")
    return value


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
