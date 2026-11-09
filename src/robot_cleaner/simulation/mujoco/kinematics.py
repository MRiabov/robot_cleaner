"""Measure the neutral mast kinematics from one built MuJoCo backend."""

from __future__ import annotations

from math import asin
from typing import Any, NamedTuple

import numpy as np

from robot_cleaner.simulation.hardware_definition.kinematics import (
    MastKinematics,
    mast_extension_section_targets,
    sequence_mast_extension_sections,
)
from robot_cleaner.simulation.hardware_definition.mast_bodies import (
    mast_body_geometry,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationRuntimeStateSnapshot,
    yaw_from_quaternion,
)
from robot_cleaner.simulation.mujoco.models import (
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_PER_SECTION_MAX_M,
)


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
    brush = np.asarray(backend.brush_center_world_frame(), dtype=float)
    rotation = measured_chassis_rotation(backend.observe())
    # [simulation hardware-definition ADR 12] The turret axis and the point it
    # passes through are part of the measured description, like the tilt: the
    # elevation pivot stands off that axis, so a yaw carries it around a circle.
    yaw_joint = backend.mechanism.joint("mast_yaw")
    yaw_joint_id = int(yaw_joint.id)
    yaw_axis_point = np.asarray(data.xanchor[yaw_joint_id], dtype=float)
    yaw_axis_direction = np.asarray(data.xaxis[yaw_joint_id], dtype=float)
    joints = backend.observe_joint_positions()
    yaw = joints.get(ActuatorId.MAST_YAW, 0.0)
    elevation = joints.get(ActuatorId.MAST_ELEVATION, 0.0)
    extension = joints.get(ActuatorId.MAST_EXTENSION, 0.0)
    axis = _boom_axis(rotation, yaw, elevation)
    side = _boom_side(rotation, yaw, elevation)
    mechanism = backend.mechanism
    boom_body_id = int(mechanism.body("mast_boom").id)
    return MastKinematics(
        pivot_world_frame=pivot,
        chassis_rotation=rotation,
        along_offset_m=float((head - pivot) @ axis),
        side_offset_m=float((brush - pivot) @ side),
        reference_extension_m=float(extension),
        yaw_axis_point_world_frame=yaw_axis_point.copy(),
        yaw_axis_direction_world_frame=yaw_axis_direction.copy(),
        reference_yaw_rad=float(yaw),
        bodies=mast_body_geometry(
            backend.brush_parameters,
            # The joint description treats the boom as one rigid reach, so the boom
            # length is the measured reach at zero extension, not the nominal
            # tube length: the difference is the mast's measured bend.
            boom_length_m=float((head - pivot) @ axis) - float(extension),
            boom_half_width_m=_body_cross_half_width(mechanism, boom_body_id),
        ),
    )


def measured_chassis_rotation(snapshot: SimulationRuntimeStateSnapshot) -> np.ndarray:
    """Return the scene-from-chassis rotation the machine can measure.

    The attitude comes from the IMU (hardware ADR 17) and the heading from the
    measured yaw, because a gravity sensor measures no yaw.
    """
    if snapshot.chassis_tilt is None:
        raise ValueError("MAST_KINEMATICS_NEEDS_A_MEASURED_TILT")
    return _chassis_rotation(
        yaw_rad=yaw_from_quaternion(snapshot.chassis_quaternion_wxyz),
        pitch_rad=snapshot.chassis_tilt.pitch_rad,
        roll_rad=snapshot.chassis_tilt.roll_rad,
    )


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


# A telescoping joint can only tilt until the tube it carries meets the wall of
# the tube it slides in. The limit is the clearance angle of the overlap, and
# the fraction keeps a joint that reaches it off the contact itself.
MAST_HINGE_LIMIT_FRACTION = 0.90
# The overlap never reaches zero; a small floor keeps the limit finite at the
# travel end, where the mechanism's own stop binds first.
MINIMUM_MAST_OVERLAP_M = 0.05
# One elastic station sits at the tube exit of each telescoping section: the
# bending hinge pair, and the slide that section travels on.
_MAST_STATIONS: tuple[tuple[str, str], ...] = (
    ("mast_elastic_y_1", "mast_extension"),
    ("mast_elastic_y_2", "mast_extension_section_2"),
    ("mast_elastic_y_3", "mast_extension_section_3"),
    ("mast_elastic_y_4", "mast_extension_section_4"),
)


class MastStation(NamedTuple):
    """One bending hinge pair, its slide, and the geometry that bounds it."""

    yaw_joint_id: int
    pitch_joint_id: int
    slide_qpos_address: int
    clearance_m: float
    tube_length_m: float


def resolve_mast_stations(mechanism: Any) -> tuple[MastStation, ...]:
    """Read each station's clearance and tube length from the compiled mechanism."""
    stations: list[MastStation] = []
    lower_body_id = int(mechanism.body("mast_boom").id)
    for hinge, slide in _MAST_STATIONS:
        y_joint = mechanism.joint(hinge)
        x_joint = mechanism.joint(hinge.replace("_y_", "_x_"))
        slide_joint = mechanism.joint(slide)
        if y_joint is None or x_joint is None or slide_joint is None:
            continue
        upper_body_id = int(mechanism.jnt_bodyid[int(slide_joint.id)])
        upper = _tube_size(mechanism, upper_body_id)
        lower = _tube_size(mechanism, lower_body_id)
        stations.append(
            MastStation(
                yaw_joint_id=int(y_joint.id),
                pitch_joint_id=int(x_joint.id),
                slide_qpos_address=int(mechanism.jnt_qposadr[int(slide_joint.id)]),
                clearance_m=lower[0] - upper[0],
                tube_length_m=2.0 * upper[2],
            )
        )
        lower_body_id = upper_body_id
    return tuple(stations)


def _tube_size(mechanism: Any, body_id: int) -> tuple[float, float, float]:
    """The longest geom on a body: its tube, not the collar on its end."""
    tube = max(
        (
            index
            for index in range(int(mechanism.ngeom))
            if int(mechanism.geom_bodyid[index]) == body_id
        ),
        key=lambda index: float(mechanism.geom_size[index][2]),
    )
    size = mechanism.geom_size[tube]
    return float(size[0]), float(size[1]), float(size[2])


def _body_cross_half_width(mechanism: Any, body_id: int) -> float:
    """The widest half-width any geom on a body presents across its axis."""
    return max(
        float(max(mechanism.geom_size[index][:2]))
        for index in range(int(mechanism.ngeom))
        if int(mechanism.geom_bodyid[index]) == body_id
    )


def limit_mast_hinges(
    mechanism: Any, data: Any, stations: tuple[MastStation, ...]
) -> None:
    """Bound each station by the clearance of the overlap it has now.

    A section slides out of the one below it, so the overlap shrinks with
    extension and the tilt it can take grows. Stacked, the joint is effectively
    rigid; fully extended, it takes a couple of degrees. The bound is
    `asin(clearance / overlap)` from the measured slide, so it holds at every
    extension rather than at the one it was tuned on.
    """
    for station in stations:
        slide = float(data.qpos[station.slide_qpos_address])
        overlap = max(station.tube_length_m - slide, MINIMUM_MAST_OVERLAP_M)
        angle = MAST_HINGE_LIMIT_FRACTION * asin(
            min(station.clearance_m / overlap, 1.0)
        )
        for joint_id in (station.yaw_joint_id, station.pitch_joint_id):
            mechanism.jnt_range[joint_id] = (-angle, angle)


def extension_section_targets(total_m: float) -> tuple[float, ...]:
    """Name each extension joint's share of one semantic extension."""
    return mast_extension_section_targets(
        total_m,
        section_count=len(MAST_EXTENSION_JOINTS),
        section_stroke_m=MAST_EXTENSION_PER_SECTION_MAX_M,
    )


def sequenced_extension_section_targets(
    total_m: float,
    *,
    measured: tuple[float, ...],
    held: tuple[float, ...],
) -> tuple[float, ...]:
    """Split an extension and hold a section until the one above has arrived.

    Retraction is free: when the commanded total is below the measured total,
    the split is applied directly. A section blocked short would otherwise fail
    its own arrival test and hold the sections under it, so the telescope could
    not back off an obstruction.
    """
    commanded = extension_section_targets(total_m)
    if total_m < sum(measured) - 1.0e-6:
        return commanded
    return sequence_mast_extension_sections(commanded, measured, held)


def assign_extension(mechanism: Any, data: Any, total_m: float) -> None:
    """Write the per-section share of one semantic extension to the joints."""
    for name, target in zip(
        MAST_EXTENSION_JOINTS, extension_section_targets(total_m), strict=True
    ):
        joint = mechanism.joint(name)
        if joint is not None:
            data.qpos[int(joint.qposadr[0])] = target
