"""Structural contracts for the R1 Genesis robot assembly."""

from math import atan2, cos, hypot, sin
from pathlib import Path
from xml.etree import ElementTree

import pytest

from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    ArticulationParameters,
)
from robot_cleaner.simulation.robot.brush import BrushParameters

ROBOT_DESCRIPTION = (
    Path(__file__).parents[3]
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
    """R1 exposes four actual wheels outside the drawing-backed chassis shell."""
    chassis = _named(robot, "link", "chassis")
    chassis_size = _float_tuple(chassis.find("visual/geometry/box"), "size")
    assert chassis_size == pytest.approx((0.75, 0.4, 0.15))

    for name in (
        "wheel_front_left",
        "wheel_front_right",
        "wheel_rear_left",
        "wheel_rear_right",
    ):
        link = _named(robot, "link", name)
        assert link.find("inertial") is not None
        collision = link.find("collision/geometry/cylinder")
        assert collision is not None
        joint = _named(robot, "joint", name)
        assert joint.get("type") == "continuous"
        assert _float_tuple(joint.find("axis"), "xyz") == pytest.approx((0, 1, 0))
        wheel_width_m = float(_required(collision, "length"))
        wheel_center_y_m = _float_tuple(joint.find("origin"), "xyz")[1]
        assert abs(wheel_center_y_m) - wheel_width_m / 2 > chassis_size[1] / 2


def test_mast_preserves_turntable_and_attachment_contracts(
    robot: ElementTree.Element,
) -> None:
    """The articulated R1 mast retains its reviewed offset turntable assembly."""
    yaw_joint = _named(robot, "joint", "mast_yaw")
    assert _float_tuple(yaw_joint.find("origin"), "xyz")[0] == pytest.approx(-0.15)

    yaw_base = _named(robot, "link", "mast_yaw_base")
    for geometry_path in (
        "visual/geometry/cylinder",
        "collision/geometry/cylinder",
    ):
        radius_m = float(_required(yaw_base.find(geometry_path), "radius"))
        assert radius_m == pytest.approx(0.19)

    elevation_joint = _named(robot, "joint", "mast_elevation")
    assert _required(elevation_joint.find("parent"), "link") == "mast_trunnion"
    links = {item.get("name") for item in robot.findall("link")}
    assert {"elevation_actuator_body", "elevation_actuator_rod"} <= links


def test_r3_controller_limits_match_each_controlled_urdf_joint(
    robot: ElementTree.Element,
) -> None:
    """Grouped public coordinates must not conceal a physical limit mismatch."""
    for axis in ArticulationParameters().axes:
        for joint_name, (expected_lower, expected_upper) in zip(
            axis.joint_names, axis.physical_limits, strict=True
        ):
            limit = _named(robot, "joint", joint_name).find("limit")

            assert float(_required(limit, "lower")) == pytest.approx(expected_lower)
            assert float(_required(limit, "upper")) == pytest.approx(expected_upper)


def test_telescope_has_one_powered_leader_and_three_equal_travel_followers(
    robot: ElementTree.Element,
) -> None:
    """Nested geometry remains articulated without inventing four actuators."""
    parameters = ArticulationParameters().extension

    assert parameters.actuator_joint_names == ("mast_extension",)
    assert _named(robot, "joint", "mast_extension").find("mimic") is None
    for joint_name in parameters.joint_names[1:]:
        mimic = _named(robot, "joint", joint_name).find("mimic")

        assert _required(mimic, "joint") == "mast_extension"
        assert float(_required(mimic, "multiplier")) == pytest.approx(1.0)
        assert float(_required(mimic, "offset")) == pytest.approx(0.0)


def test_complete_r1_inventory_has_visible_and_collision_assemblies(
    robot: ElementTree.Element,
) -> None:
    """Every load-bearing or working rigid R1 assembly has collision and inertia."""
    required_collidable = {
        "chassis",
        "mast_yaw_base",
        "mast_trunnion",
        "mast_boom",
        "mast_extension_stage",
        "mast_extension_stage_2",
        "mast_extension_stage_3",
        "mast_extension_stage_4",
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
        "elevation_actuator_body",
        "elevation_actuator_rod",
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    }
    for name in visual_only_links:
        link = _named(robot, "link", name)
        assert link.find("visual") is not None
        assert link.find("collision") is None


def test_compliant_brush_overhangs_the_rigid_cleaning_head_carrier(
    robot: ElementTree.Element,
) -> None:
    """Rigid carrier geometry must not make cleanable pane edges unreachable."""
    cleaning_head = _named(robot, "link", "cleaning_head")
    carrier_size = _float_tuple(cleaning_head.find("collision/geometry/box"), "size")
    carrier_origin = _float_tuple(cleaning_head.find("collision/origin"), "xyz")
    brush_size = BrushParameters().brush_size_m

    assert carrier_size == pytest.approx((0.06, 0.24, 0.06))
    assert carrier_size[1] < brush_size[1]
    assert carrier_size[2] < brush_size[2]
    assert carrier_origin == pytest.approx((0.0, 0.0, -0.03))
    assert carrier_origin[2] + carrier_size[2] / 2.0 == pytest.approx(0.0)


def test_chassis_has_no_unapproved_visual_equipment_deck(
    robot: ElementTree.Element,
) -> None:
    chassis = _named(robot, "link", "chassis")
    visual_box_sizes = {
        box.get("size")
        for visual in chassis.findall("visual")
        if (box := visual.find("geometry/box")) is not None
    }
    assert "0.58 0.31 0.04" not in visual_box_sizes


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

    expected_parents = {
        "front_chassis_camera_fixed": "chassis",
        "rear_chassis_camera_fixed": "chassis",
        "elevated_camera_sleeve_fixed": "chassis",
        "elevated_camera_extension": "elevated_camera_sleeve",
        "elevated_camera_fixed": "elevated_camera_mast",
        "cleaning_head_camera_fixed": "cleaning_head",
    }
    for joint_name, parent_name in expected_parents.items():
        joint = _named(robot, "joint", joint_name)
        assert _required(joint.find("parent"), "link") == parent_name

    rear_joint = _named(robot, "joint", "rear_chassis_camera_fixed")
    assert _float_tuple(rear_joint.find("origin"), "rpy")[2] == pytest.approx(3.1416)
    elevated_joint = _named(robot, "joint", "elevated_camera_extension")
    assert elevated_joint.get("type") == "prismatic"
    sleeve_offset = _float_tuple(
        _named(robot, "joint", "elevated_camera_sleeve_fixed").find("origin"),
        "xyz",
    )
    assert sleeve_offset[0] != 0.0
    assert sleeve_offset[1] != 0.0


def test_hidden_servo_drives_the_exterior_yaw_plate(
    robot: ElementTree.Element,
) -> None:
    yaw_joint = _named(robot, "joint", "mast_yaw")
    assert yaw_joint.get("type") == "revolute"
    assert yaw_joint.find("parent").get("link") == "chassis"
    assert yaw_joint.find("child").get("link") == "mast_yaw_base"
    assert yaw_joint.find("axis").get("xyz") == "0 0 1"
    assert not any(
        item.get("name") == "mast_yaw_servo" for item in robot.findall("link")
    )


def test_neutral_elevation_actuator_pieces_share_one_axis(
    robot: ElementTree.Element,
) -> None:
    neutral_elevation_rad = 0.26
    body_joint = _named(robot, "joint", "elevation_actuator_body_fixed")
    rod_joint = _named(robot, "joint", "elevation_actuator_rod_fixed")
    body_origin = _float_tuple(body_joint.find("origin"), "xyz")
    rod_origin = _float_tuple(rod_joint.find("origin"), "xyz")
    trunnion_origin = _float_tuple(
        _named(robot, "joint", "mast_trunnion_fixed").find("origin"), "xyz"
    )
    boom_origin = _float_tuple(
        _named(robot, "joint", "mast_elevation").find("origin"), "xyz"
    )
    body_angle = _float_tuple(body_joint.find("origin"), "rpy")[1]
    rod_angle = _float_tuple(rod_joint.find("origin"), "rpy")[1]
    neutral_rod_anchor_x = (
        trunnion_origin[0]
        + boom_origin[0]
        + rod_origin[0] * cos(neutral_elevation_rad)
        + rod_origin[2] * sin(neutral_elevation_rad)
    )
    neutral_rod_anchor_z = (
        trunnion_origin[2]
        + boom_origin[2]
        - rod_origin[0] * sin(neutral_elevation_rad)
        + rod_origin[2] * cos(neutral_elevation_rad)
    )
    endpoint_angle = atan2(
        neutral_rod_anchor_x - body_origin[0],
        neutral_rod_anchor_z - body_origin[2],
    )
    rod = _named(robot, "link", "elevation_actuator_rod")
    rod_length = float(_required(rod.find("visual/geometry/box"), "size").split()[2])
    base_to_anchor = hypot(
        neutral_rod_anchor_x - body_origin[0],
        neutral_rod_anchor_z - body_origin[2],
    )

    assert body_angle == pytest.approx(neutral_elevation_rad + rod_angle)
    assert body_angle == pytest.approx(endpoint_angle, abs=5.0e-4)
    assert rod_length < base_to_anchor


def test_brush_face_has_depth_and_coarse_tuft_rows(robot: ElementTree.Element) -> None:
    """The lateral brush remains facade-facing without pre-empting R4 compliance."""
    carrier = _named(robot, "link", "cleaning_head")
    brush = _named(robot, "link", "brush_tuft_face")
    assert len(carrier.findall("visual")) >= 2
    assert len(brush.findall("visual")) >= 8
    assert brush.find("collision") is None
    head_size = _float_tuple(carrier.find("visual/geometry/box"), "size")
    assert head_size[1] > head_size[0]
    camera_joint = _named(robot, "joint", "cleaning_head_camera_fixed")
    camera_origin = _float_tuple(camera_joint.find("origin"), "xyz")
    assert camera_origin == pytest.approx((0.025, 0.0, -0.03))


def test_retracted_mast_stages_are_nested_and_retain_overlap_at_full_travel(
    robot: ElementTree.Element,
) -> None:
    """Four nested stages provide bounded travel without separating at full reach."""
    boom = _named(robot, "link", "mast_boom")
    boom_length = float(_required(boom.find("visual/geometry/box"), "size").split()[2])
    assert boom_length == pytest.approx(1.5)

    stage_names = (
        "mast_extension_stage",
        "mast_extension_stage_2",
        "mast_extension_stage_3",
        "mast_extension_stage_4",
    )
    joint_names = (
        "mast_extension",
        "mast_extension_stage_2",
        "mast_extension_stage_3",
        "mast_extension_stage_4",
    )
    expected_powered_parents = (
        "mast_boom",
        "mast_extension_stage",
        "mast_extension_stage_2",
        "mast_extension_stage_3",
    )
    for station, (stage_name, joint_name, expected_parent) in enumerate(
        zip(stage_names, joint_names, expected_powered_parents, strict=True),
        start=1,
    ):
        stage = _named(robot, "link", stage_name)
        stage_length = float(
            _required(stage.find("visual/geometry/box"), "size").split()[2]
        )
        joint = _named(robot, "joint", joint_name)
        maximum_extension = float(_required(joint.find("limit"), "upper"))

        assert stage_length == pytest.approx(1.45)
        assert stage_length <= boom_length
        assert maximum_extension == pytest.approx(1.25)
        assert stage_length - maximum_extension == pytest.approx(0.20)
        assert _required(joint.find("parent"), "link") == expected_parent
        assert _required(joint.find("child"), "link") == f"mast_elastic_y_{station}"
        y_joint = _named(robot, "joint", f"mast_elastic_y_{station}")
        x_joint = _named(robot, "joint", f"mast_elastic_x_{station}")
        assert _required(y_joint.find("child"), "link") == (f"mast_elastic_x_{station}")
        assert _required(x_joint.find("child"), "link") == stage_name

    head_joint = _named(robot, "joint", "cleaning_head_fixed")
    first_stage_joint = _named(robot, "joint", joint_names[0])
    contracted_reach = (
        _float_tuple(first_stage_joint.find("origin"), "xyz")[2]
        + _float_tuple(head_joint.find("origin"), "xyz")[2]
    )
    maximum_reach = contracted_reach + 4 * 1.25
    assert _required(head_joint.find("parent"), "link") == stage_names[-1]
    assert _float_tuple(head_joint.find("origin"), "xyz")[2] == pytest.approx(1.45)
    assert contracted_reach == pytest.approx(1.5)
    assert maximum_reach == pytest.approx(6.5)


def test_r5e_passive_bending_stations_are_fixed_topology_and_two_axis(
    robot: ElementTree.Element,
) -> None:
    """Every represented tube enters through passive x/y bending joints."""
    elevation = _named(robot, "joint", "mast_elevation")
    assert _required(elevation.find("child"), "link") == "mast_elastic_y_0"

    for station in range(5):
        y_joint = _named(robot, "joint", f"mast_elastic_y_{station}")
        x_joint = _named(robot, "joint", f"mast_elastic_x_{station}")
        assert y_joint.get("type") == x_joint.get("type") == "revolute"
        assert _required(y_joint.find("axis"), "xyz") == "0 1 0"
        assert _required(x_joint.find("axis"), "xyz") == "1 0 0"
        for joint in (y_joint, x_joint):
            limit = joint.find("limit")
            assert float(_required(limit, "lower")) == pytest.approx(-0.20)
            assert float(_required(limit, "upper")) == pytest.approx(0.20)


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
        foot_radius = float(_required(foot.find("visual/geometry/cylinder"), "radius"))

        deployment_limit = float(_required(joint.find("limit"), "upper"))
        pitch = _float_tuple(joint.find("origin"), "rpy")[1]
        center_z = joint_origin[2] - sin(pitch) * leg_center[0]
        half_vertical_extent = (
            abs(sin(pitch)) * leg_size[0] + cos(pitch) * leg_size[2]
        ) / 2.0
        assert foot_origin == pytest.approx((0.0, 0.0, 0.0))
        assert leg_center == pytest.approx((-leg_size[0] / 2, 0.0, 0.0))
        assert _float_tuple(joint.find("axis"), "xyz") == pytest.approx((1, 0, 0))
        assert leg_size[0] == pytest.approx(0.3)
        assert deployment_limit == pytest.approx(0.3)
        assert joint_origin[0] + foot_origin[0] + foot_radius <= chassis_size[0] / 2
        assert abs(joint_origin[1]) + foot_radius <= chassis_size[1] / 2
        assert center_z + half_vertical_extent <= chassis_size[2] / 2.0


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
