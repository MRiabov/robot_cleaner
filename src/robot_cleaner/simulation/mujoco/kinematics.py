"""Measure the neutral mast kinematics from one built MuJoCo backend."""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.models import ActuatorId


def measure_mast_kinematics(backend: Any) -> MastKinematics:
    """Return the pivot, base rotation, and brush offsets of a built mechanism."""
    data = backend.data
    pivot = np.asarray(
        data.xpos[backend.binding.mast_pivot_body_id], dtype=float
    ).copy()
    head = np.asarray(
        data.xpos[backend.binding.cleaning_head_body_id], dtype=float
    ).copy()
    brush = _brush_center(backend)
    rotation = np.asarray(
        data.xmat[backend.binding.chassis_body_id], dtype=float
    ).reshape(3, 3)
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
