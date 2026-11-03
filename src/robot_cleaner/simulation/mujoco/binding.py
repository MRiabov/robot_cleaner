"""Semantic identifiers resolved once against one compiled MuJoCo mechanism.

The binding is the only place mechanism indexes exist. The adapter reads measured
values through it and returns semantic ids, so no index crosses the neutral
contract.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from types import ModuleType
from typing import Any

from robot_cleaner.simulation.models import ActuatorId, SensorId
from robot_cleaner.simulation.mujoco.models import (
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_TOTAL_MAX_M,
    WHEEL_JOINTS,
)

# Body names whose geoms count as a contact channel. A contact is reported when
# any of the body's collidable geoms appears in an active contact pair.
_CONTACT_BODIES: dict[SensorId, str] = {
    SensorId.STABILIZER_LEFT_CONTACT: "stabilizer_left_foot",
    SensorId.STABILIZER_RIGHT_CONTACT: "stabilizer_right_foot",
    SensorId.WHEEL_FRONT_LEFT_CONTACT: "wheel_front_left",
    SensorId.WHEEL_FRONT_RIGHT_CONTACT: "wheel_front_right",
    SensorId.WHEEL_REAR_LEFT_CONTACT: "wheel_rear_left",
    SensorId.WHEEL_REAR_RIGHT_CONTACT: "wheel_rear_right",
    SensorId.CHASSIS_CONTACT: "chassis",
}

_IMU_SENSORS: dict[SensorId, str] = {
    SensorId.CHASSIS_IMU_ACCELEROMETER: "chassis_imu_accelerometer",
    SensorId.CHASSIS_IMU_GYROSCOPE: "chassis_imu_gyroscope",
}

_CAMERA_BODIES: dict[SensorId, str] = {
    SensorId.CAMERA_FRONT_FRAME: "front_chassis_camera",
    SensorId.CAMERA_REAR_FRAME: "rear_chassis_camera",
    SensorId.CAMERA_ELEVATED_FRAME: "elevated_camera",
    SensorId.CAMERA_CLEANING_HEAD_FRAME: "cleaning_head_camera",
}

# One actuator drives each of these joints. Extension is distributed across the
# four telescope stages.
_ACTUATED_JOINTS: dict[ActuatorId, tuple[str, ...]] = {
    ActuatorId.MAST_YAW: ("mast_yaw",),
    ActuatorId.MAST_ELEVATION: ("mast_elevation",),
    ActuatorId.MAST_EXTENSION: MAST_EXTENSION_JOINTS,
    ActuatorId.STABILIZER_LEFT: ("stabilizer_left",),
    ActuatorId.STABILIZER_RIGHT: ("stabilizer_right",),
    ActuatorId.CAMERA_ELEVATED_EXTENSION: ("elevated_camera_extension",),
}


def _is_descendant(body: int, ancestor: int, parent_of: dict[int, int]) -> bool:
    if ancestor == 0:
        return True
    current = body
    while current > 0:
        if current == ancestor:
            return True
        current = parent_of.get(current, 0)
    return False


def _body_id(mechanism: ModuleType, name: str) -> int:
    """Return a body id, or -1 when the optional body is absent."""
    body = mechanism.body(name)
    return -1 if body is None else int(body.id)


def _geom_id(mechanism: ModuleType, name: str) -> int:
    """Return a geom id, or -1 when the optional geom is absent."""
    geom = mechanism.geom(name)
    return -1 if geom is None else int(geom.id)


def _geom_local_position(
    mechanism: ModuleType, geom_id: int
) -> tuple[float, float, float]:
    """Return a geom's position in its body frame."""
    position = mechanism.geom(geom_id).pos
    return (float(position[0]), float(position[1]), float(position[2]))


@dataclass(frozen=True)
class JointAddress:
    """Every qpos address one semantic actuator reads."""

    qpos_addresses: tuple[int, ...]
    dof_addresses: tuple[int, ...]
    limits: tuple[float, float]


@dataclass(frozen=True)
class MuJoCoBinding:
    """Resolved semantic ids for one compiled mechanism."""

    base_qpos_address: int
    base_dof_address: int
    joints: dict[ActuatorId, JointAddress]
    contact_geom_ids: dict[SensorId, frozenset[int]]
    camera_ids: dict[SensorId, int]
    imu_sensor_addresses: dict[SensorId, int]
    wheel_dof_addresses: dict[str, int]
    brush_tuft_qpos_addresses: tuple[int, ...]
    brush_tuft_ranges: tuple[float, ...]
    chassis_body_id: int
    cleaning_head_body_id: int
    mast_pivot_body_id: int
    # The four telescopic section exits, in order from the boom tip outward, and
    # the slide each one travels on. The optical station markers sit on these
    # bodies, and the slides give the rigid axial position of each station.
    mast_station_body_ids: tuple[int, ...]
    mast_station_slide_qpos_addresses: tuple[int, ...]
    mast_station_first_axial_m: float
    # The optical station markers are geoms pinned to those bodies. Their local
    # position is the mount offset the estimator subtracts, so the reported
    # station offset is the bend and not the mount.
    mast_station_marker_geom_ids: tuple[int, ...]
    mast_station_mount_offsets_m: tuple[tuple[float, float, float], ...]
    # The head constellation is four geoms pinned to the cleaning head. Their
    # local positions are the marker offsets the translation solve uses.
    head_marker_geom_ids: tuple[int, ...]
    head_marker_positions_m: tuple[tuple[float, float, float], ...]
    elevated_camera_body_id: int
    beam_hinge_qpos_addresses: tuple[int, ...]
    beam_hinge_segment_lengths_m: tuple[float, ...]

    @property
    def joint_limits(self) -> dict[ActuatorId, tuple[float, float]]:
        return {
            semantic_id: address.limits for semantic_id, address in self.joints.items()
        }

    @classmethod
    def resolve(cls, mechanism: ModuleType) -> "MuJoCoBinding":
        """Resolve every semantic id against a compiled mechanism, failing loudly."""
        base = mechanism.joint("base")
        base_qpos = int(base.qposadr[0])
        base_dof = int(base.dofadr[0])
        joints: dict[ActuatorId, JointAddress] = {}
        for semantic_id, names in _ACTUATED_JOINTS.items():
            try:
                resolved = tuple(mechanism.joint(name) for name in names)
            except KeyError:
                if semantic_id is ActuatorId.MAST_EXTENSION:
                    # The reduced beam has no telescope; the compliance description
                    # does not expose a semantic extension axis.
                    continue
                raise
            qpos_addresses = tuple(int(joint.qposadr[0]) for joint in resolved)
            if semantic_id is ActuatorId.MAST_EXTENSION:
                limits = (0.0, MAST_EXTENSION_TOTAL_MAX_M)
            else:
                first = resolved[0]
                if not bool(first.limited[0]):
                    raise ValueError(f"MUJOCO_JOINT_UNLIMITED:{first.name}")
                limits = (float(first.range[0]), float(first.range[1]))
            joints[semantic_id] = JointAddress(
                qpos_addresses=qpos_addresses,
                dof_addresses=tuple(int(joint.dofadr[0]) for joint in resolved),
                limits=limits,
            )
        contact_geom_ids: dict[SensorId, frozenset[int]] = {}
        parent_of = {
            index: int(mechanism.body_parentid[index])
            for index in range(mechanism.nbody)
        }
        for sensor_id, body_name in _CONTACT_BODIES.items():
            body_id = int(mechanism.body(body_name).id)
            # The chassis is the root of the robot, so its subtree is the whole
            # machine. That channel reports the chassis body's own geoms only,
            # or every wheel contact would also read as chassis contact.
            report_bodies = (
                {body_id}
                if sensor_id is SensorId.CHASSIS_CONTACT
                else {
                    index
                    for index in range(mechanism.nbody)
                    if _is_descendant(index, body_id, parent_of)
                }
            )
            geom_ids = frozenset(
                index
                for index in range(mechanism.ngeom)
                if int(mechanism.geom_bodyid[index]) in report_bodies
                and int(mechanism.geom_contype[index]) != 0
            )
            contact_geom_ids[sensor_id] = geom_ids
        camera_ids: dict[SensorId, int] = {}
        for sensor_id, body_name in _CAMERA_BODIES.items():
            body = mechanism.body(body_name)
            camera_id = next(
                (
                    index
                    for index in range(mechanism.ncam)
                    if int(mechanism.cam_bodyid[index]) == body.id
                ),
                -1,
            )
            camera_ids[sensor_id] = camera_id
        wheel_dof_addresses = {
            name: int(mechanism.joint(name).dofadr[0]) for name in WHEEL_JOINTS
        }
        tuft_joints = [
            mechanism.joint(index)
            for index in range(mechanism.njnt)
            if (mechanism.joint(index).name or "").startswith("tuft_")
        ]
        beam_joints = [
            mechanism.joint(index)
            for index in range(mechanism.njnt)
            if (mechanism.joint(index).name or "").startswith("beam_")
        ]
        mast_station_body_ids = tuple(
            _body_id(mechanism, f"mast_elastic_y_{index}")
            for index in range(1, len(MAST_EXTENSION_JOINTS) + 1)
        )
        mast_station_marker_geom_ids = tuple(
            _geom_id(mechanism, f"pose_marker_mast_{index + 1}")
            for index in range(len(mast_station_body_ids))
        )
        cleaning_head_body_id = int(mechanism.body("cleaning_head").id)
        head_marker_geom_ids = tuple(
            _geom_id(mechanism, f"pose_marker_head_{index + 1}") for index in range(4)
        )
        # A marker that has drifted onto another body would be read from the
        # wrong frame, so ownership is checked once at compile time.
        for body_id, geom_id in zip(
            mast_station_body_ids, mast_station_marker_geom_ids, strict=True
        ):
            if geom_id >= 0 and int(mechanism.geom_bodyid[geom_id]) != body_id:
                raise ValueError(f"MUJOCO_POSE_MARKER_BODY_MISMATCH:{geom_id}")
        for geom_id in head_marker_geom_ids:
            if (
                geom_id >= 0
                and int(mechanism.geom_bodyid[geom_id]) != cleaning_head_body_id
            ):
                raise ValueError(f"MUJOCO_POSE_MARKER_BODY_MISMATCH:{geom_id}")
        return cls(
            base_qpos_address=base_qpos,
            base_dof_address=base_dof,
            joints=joints,
            contact_geom_ids=contact_geom_ids,
            camera_ids=camera_ids,
            imu_sensor_addresses={
                sensor_id: int(mechanism.sensor(name).adr[0])
                for sensor_id, name in _IMU_SENSORS.items()
            },
            wheel_dof_addresses=wheel_dof_addresses,
            brush_tuft_qpos_addresses=tuple(
                int(joint.qposadr[0]) for joint in tuft_joints
            ),
            brush_tuft_ranges=tuple(
                float(joint.range[0]) for joint in tuft_joints if bool(joint.limited[0])
            ),
            chassis_body_id=int(mechanism.body("chassis").id),
            cleaning_head_body_id=cleaning_head_body_id,
            mast_pivot_body_id=_body_id(mechanism, "mast_elastic_y_0"),
            mast_station_body_ids=mast_station_body_ids,
            mast_station_slide_qpos_addresses=tuple(
                int(mechanism.joint(name).qposadr[0])
                for name in MAST_EXTENSION_JOINTS
                if mechanism.joint(name) is not None
            ),
            mast_station_first_axial_m=(
                float(mechanism.body("mast_elastic_y_1").pos[2])
                if _body_id(mechanism, "mast_elastic_y_1") != -1
                else 0.0
            ),
            mast_station_marker_geom_ids=mast_station_marker_geom_ids,
            mast_station_mount_offsets_m=tuple(
                (0.0, 0.0, 0.0)
                if geom_id < 0
                else _geom_local_position(mechanism, geom_id)
                for geom_id in mast_station_marker_geom_ids
            ),
            head_marker_geom_ids=head_marker_geom_ids,
            head_marker_positions_m=tuple(
                (0.0, 0.0, 0.0)
                if geom_id < 0
                else _geom_local_position(mechanism, geom_id)
                for geom_id in head_marker_geom_ids
            ),
            elevated_camera_body_id=_body_id(mechanism, "elevated_camera"),
            beam_hinge_qpos_addresses=tuple(
                int(joint.qposadr[0]) for joint in beam_joints
            ),
            beam_hinge_segment_lengths_m=tuple(
                abs(float(mechanism.body(f"beam_{index}").pos[2]))
                for index in range(1, len(beam_joints) // 2)
                if _body_id(mechanism, f"beam_{index}") != -1
            ),
        )

    @staticmethod
    def wall_return_contacts(
        mechanism: Any, data: Any, wall_return_ids: Sequence[str]
    ) -> tuple[str, ...]:
        """Return the named scene geoms touching the head or a tuft.

        `wall_return_ids` are the scene object ids a caller treats as wall returns.
        Only the head's box and the tuft spheres are reported, so a contact with
        another robot part is not mistaken for a cleaning contact.
        """
        wanted = set(wall_return_ids)
        touched: set[str] = set()
        for index in range(int(data.ncon)):
            contact = data.contact[index]
            for geom, other in (
                (contact.geom1, contact.geom2),
                (contact.geom2, contact.geom1),
            ):
                name = mechanism.geom(int(geom)).name
                if name not in wanted:
                    continue
                body = int(mechanism.geom_bodyid[int(other)])
                body_name = mechanism.body(body).name or ""
                if body_name.startswith(("cleaning_head", "tuft_")):
                    touched.add(name)
        return tuple(sorted(touched))
