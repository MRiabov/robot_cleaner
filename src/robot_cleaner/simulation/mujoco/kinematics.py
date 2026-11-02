"""Measure the neutral mast kinematics from one built MuJoCo backend."""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.models import ActuatorId


def measure_mast_kinematics(backend: Any) -> MastKinematics:
    """Return the pivot, base rotation, and brush offsets of a built mechanism.

    The chassis attitude comes from the measured tilt (hardware ADR 17), not
    from the simulator's body matrix: a physical machine has the IMU and does
    not have the matrix. The heading is the remaining part of the base pose,
    because a gravity sensor measures no yaw.
    """
    data = backend.data
    pivot = np.asarray(
        data.xpos[backend.binding.mast_pivot_body_id], dtype=float
    ).copy()
    head = np.asarray(
        data.xpos[backend.binding.cleaning_head_body_id], dtype=float
    ).copy()
    brush = _brush_center(backend)
    snapshot = backend.observe()
    if snapshot.chassis_tilt is None:
        raise ValueError("MAST_KINEMATICS_NEEDS_A_MEASURED_TILT")
    rotation = _chassis_rotation(
        yaw_rad=_yaw_from_quaternion(snapshot.chassis_quaternion_wxyz),
        pitch_rad=snapshot.chassis_tilt.pitch_rad,
        roll_rad=snapshot.chassis_tilt.roll_rad,
    )
    joints = backend.observe_joint_positions()
    yaw = joints.get(ActuatorId.MAST_YAW, 0.0)
    elevation = joints.get(ActuatorId.MAST_ELEVATION, 0.0)
    extension = joints.get(ActuatorId.MAST_EXTENSION, 0.0)
    axis = _boom_axis(rotation, yaw, elevation)
    side = _boom_side(rotation, yaw, elevation)
    return MastKinematics(
        pivot_world_frame=(float(pivot[0]), float(pivot[1]), float(pivot[2])),
        chassis_rotation=(
            (float(rotation[0][0]), float(rotation[0][1]), float(rotation[0][2])),
            (float(rotation[1][0]), float(rotation[1][1]), float(rotation[1][2])),
            (float(rotation[2][0]), float(rotation[2][1]), float(rotation[2][2])),
        ),
        along_offset_m=float((head - pivot) @ axis),
        side_offset_m=float((brush - pivot) @ side),
        reference_extension_m=float(extension),
    )


def _yaw_from_quaternion(quaternion_wxyz: tuple[float, float, float, float]) -> float:
    """Return the ZYX heading of a base quaternion."""
    w, x, y, z = quaternion_wxyz
    return float(np.arctan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z)))


def _chassis_rotation(yaw_rad: float, pitch_rad: float, roll_rad: float) -> np.ndarray:
    """Return `Rz(yaw) Ry(pitch) Rx(roll)` for the measured chassis attitude."""
    cy, sy = np.cos(yaw_rad), np.sin(yaw_rad)
    cp, sp = np.cos(pitch_rad), np.sin(pitch_rad)
    cr, sr = np.cos(roll_rad), np.sin(roll_rad)
    return np.array(
        [
            [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
            [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
            [-sp, cp * sr, cp * cr],
        ]
    )


def _brush_center(backend: Any) -> np.ndarray:
    data = backend.data
    mechanism = backend.mechanism
    positions = [
        np.asarray(data.geom_xpos[index], dtype=float)
        for index in range(int(mechanism.ngeom))
        if (mechanism.body(int(mechanism.geom_bodyid[index])).name or "").startswith(
            "tuft_"
        )
    ]
    if not positions:
        return np.asarray(
            data.xpos[backend.binding.cleaning_head_body_id], dtype=float
        ).copy()
    return np.mean(positions, axis=0)


def _boom_axis(rotation: np.ndarray, yaw: float, elevation: float) -> np.ndarray:
    local = np.array(
        [
            np.sin(elevation) * np.cos(yaw),
            np.sin(elevation) * np.sin(yaw),
            np.cos(elevation),
        ]
    )
    return rotation @ local


def _boom_side(rotation: np.ndarray, yaw: float, elevation: float) -> np.ndarray:
    local = np.array(
        [
            np.cos(elevation) * np.cos(yaw),
            np.cos(elevation) * np.sin(yaw),
            -np.sin(elevation),
        ]
    )
    return rotation @ local
