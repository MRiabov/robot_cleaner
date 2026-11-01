"""Resolve semantic runtime identifiers against the Genesis mechanism description."""

from typing import cast

from robot_cleaner.simulation.genesis.runtime.conversions import float_matrix
from robot_cleaner.simulation.genesis.runtime.protocols import (
    GenesisEntityProtocol,
    _GenesisJoint,
)
from robot_cleaner.simulation.genesis.runtime.types import JointBinding
from robot_cleaner.simulation.models import ActuatorId, SensorId

MAST_EXTENSION_JOINTS: tuple[str, ...] = (
    "mast_extension",
    "mast_extension_tube_2",
    "mast_extension_tube_3",
    "mast_extension_tube_4",
)


def resolve_joint_bindings(
    robot: GenesisEntityProtocol,
) -> dict[ActuatorId, JointBinding]:
    joint_names = {
        ActuatorId.MAST_YAW: ("mast_yaw",),
        ActuatorId.MAST_ELEVATION: ("mast_elevation",),
        ActuatorId.MAST_EXTENSION: MAST_EXTENSION_JOINTS,
        ActuatorId.STABILIZER_LEFT: ("stabilizer_left",),
        ActuatorId.STABILIZER_RIGHT: ("stabilizer_right",),
        ActuatorId.CAMERA_ELEVATED_EXTENSION: ("elevated_camera_extension",),
    }
    joints = {joint.name: joint for joint in robot.joints}
    bindings: dict[ActuatorId, JointBinding] = {}
    for semantic_id, physical_joint_names in joint_names.items():
        physical_joints = tuple(joints.get(name) for name in physical_joint_names)
        if any(
            joint is None or len(joint.dofs_idx_local) != 1 for joint in physical_joints
        ):
            raise ValueError(
                "Genesis mechanism description missing single-DOF joint(s) "
                + ",".join(physical_joint_names)
            )
        resolved_joints = cast(tuple[_GenesisJoint, ...], physical_joints)
        bindings[semantic_id] = JointBinding(
            dof_indices=tuple(joint.dofs_idx_local[0] for joint in resolved_joints),
            component_limits=tuple(
                (
                    float_matrix(joint.dofs_limit)[0][0],
                    float_matrix(joint.dofs_limit)[0][1],
                )
                for joint in resolved_joints
            ),
        )
    return bindings


def resolve_contact_link_indices(
    robot: GenesisEntityProtocol,
) -> dict[SensorId, int]:
    links = {link.name: link.idx_local for link in robot.links}
    required_frames = {
        SensorId.CAMERA_FRONT_FRAME: "front_chassis_camera",
        SensorId.CAMERA_REAR_FRAME: "rear_chassis_camera",
        SensorId.CAMERA_ELEVATED_FRAME: "elevated_camera",
        SensorId.CAMERA_CLEANING_HEAD_FRAME: "cleaning_head_camera",
    }
    required = {
        SensorId.STABILIZER_LEFT_CONTACT: "stabilizer_left_foot",
        SensorId.STABILIZER_RIGHT_CONTACT: "stabilizer_right_foot",
        SensorId.WHEEL_FRONT_LEFT_CONTACT: "wheel_front_left",
        SensorId.WHEEL_REAR_LEFT_CONTACT: "wheel_rear_left",
        SensorId.WHEEL_FRONT_RIGHT_CONTACT: "wheel_front_right",
        SensorId.WHEEL_REAR_RIGHT_CONTACT: "wheel_rear_right",
        SensorId.CHASSIS_CONTACT: "chassis",
    }
    required_links = {*required.values(), *required_frames.values()}
    if any(link_name not in links for link_name in required_links):
        raise ValueError(
            "Genesis mechanism description missing required semantic links"
        )
    return {sensor_id: links[link_name] for sensor_id, link_name in required.items()}
