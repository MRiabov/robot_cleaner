"""Simulator-neutral identifiers, faults, policy observations, and episode replay results."""

from enum import StrEnum
from math import cos, sin
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastFaultCode,
)


class ActuatorId(StrEnum):
    """Stable semantic actuator identifiers used outside simulator adapters."""

    CHASSIS_LINEAR = "chassis.linear"
    CHASSIS_ANGULAR = "chassis.angular"
    MAST_YAW = "mast.yaw"
    MAST_ELEVATION = "mast.elevation"
    MAST_EXTENSION = "mast.extension"
    STABILIZER_LEFT = "stabilizer.left"
    STABILIZER_RIGHT = "stabilizer.right"
    CAMERA_ELEVATED_EXTENSION = "camera.elevated.extension"


class SensorId(StrEnum):
    """Stable semantic sensor identifiers exposed by simulation."""

    CHASSIS_POSE = "chassis.pose"
    CHASSIS_VELOCITY = "chassis.velocity"
    CHASSIS_IMU_ACCELEROMETER = "chassis.imu.accelerometer"
    CHASSIS_IMU_GYROSCOPE = "chassis.imu.gyroscope"
    JOINT_POSITIONS = "joints.position"
    STABILIZER_LEFT_CONTACT = "stabilizer.left.contact"
    STABILIZER_RIGHT_CONTACT = "stabilizer.right.contact"
    WHEEL_FRONT_LEFT_CONTACT = "wheel.front_left.contact"
    WHEEL_REAR_LEFT_CONTACT = "wheel.rear_left.contact"
    WHEEL_FRONT_RIGHT_CONTACT = "wheel.front_right.contact"
    WHEEL_REAR_RIGHT_CONTACT = "wheel.rear_right.contact"
    CHASSIS_CONTACT = "chassis.contact"
    CAMERA_FRONT_FRAME = "camera.front.frame"
    CAMERA_REAR_FRAME = "camera.rear.frame"
    CAMERA_ELEVATED_FRAME = "camera.elevated.frame"
    CAMERA_CLEANING_HEAD_FRAME = "camera.cleaning_head.frame"


class SimulationFaultCode(StrEnum):
    """Stable faults mapped from backend-specific failures."""

    JOINT_LIMIT = "JOINT_LIMIT"
    ACTUATOR_LIMIT = "ACTUATOR_LIMIT"
    MECHANISM_CONTRACT = "MECHANISM_CONTRACT"
    ELASTIC_MAST_EXCESSIVE_DEFLECTION = "ELASTIC_MAST_EXCESSIVE_DEFLECTION"
    ELASTIC_MAST_INVALID_MECHANICS = "ELASTIC_MAST_INVALID_MECHANICS"
    ELASTIC_MAST_NON_RECOVERY = "ELASTIC_MAST_NON_RECOVERY"


class SimulationFault(BaseModel):
    """Typed simulation fault without simulator exception leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: SimulationFaultCode
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    semantic_id: ActuatorId | None = None
    detail: str


class ChassisTilt(BaseModel):
    """The measured chassis attitude from the IMU, in the chassis frame.

    `pitch_rad` is positive nose-down about `+Y` and `roll_rad` is positive
    about `+X`, matching the ZYX rotation `Rz(yaw) Ry(pitch) Rx(roll)`. The
    accelerometer supplies the steady gravity direction and the gyroscope the
    transient, so the value is a measurement rather than a simulator pose.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    roll_rad: Annotated[float, Field(ge=-np.pi / 2.0, le=np.pi / 2.0)]
    pitch_rad: Annotated[float, Field(ge=-np.pi / 2.0, le=np.pi / 2.0)]
    observed_at_s: Annotated[float, Field(ge=0.0)]


class SimulationRuntimeStateSnapshot(BaseModel):
    """A repeatable simulator-neutral snapshot of the primitive robot."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    chassis_position_m: tuple[float, float, float]
    chassis_quaternion_wxyz: tuple[float, float, float, float]
    chassis_velocity: tuple[float, float, float, float, float, float]
    # The measured gravity direction, fused from the chassis IMU. A machine that
    # cannot measure its tilt reports none rather than a level default.
    chassis_tilt: ChassisTilt | None = None
    joint_positions: dict[ActuatorId, float]
    joint_limits: dict[ActuatorId, tuple[float, float]]
    # Actuator effort at each joint, in newtons or newton-metres. The telescope
    # reports its tip section, which carries the head load in series.
    joint_efforts: dict[ActuatorId, float] = Field(default_factory=dict)
    contacts: dict[SensorId, bool]
    water_enabled: bool
    brush_capability_mode: BrushCapabilityMode = BrushCapabilityMode.VISUAL_ONLY
    brush_revision: str | None = None
    brush_compression_m: float | None = None
    # The deepest tuft, because the mean hides an edge-loaded bed.
    maximum_brush_compression_m: float | None = None
    elastic_mast_revision: str | None = None
    elastic_mast_deflection_m: tuple[float, float, float] | None = None
    elastic_mast_deflection_magnitude_m: float | None = None
    elastic_mast_maximum_curvature_rad_m: float | None = None
    elastic_mast_head_speed_m_s: float | None = None
    elastic_mast_measurement_valid: bool = False
    elastic_mast_faults: tuple[ElasticMastFaultCode, ...] = ()
    # [runtime ADR 04] The applied mast pose sits beside the measured joints, so
    # the actuator command lead and a blocked axis are readable from any step.
    mast_applied_pose: tuple[float, float, float] | None = None
    blocked_mast_axes: tuple[ActuatorId, ...] = ()


Vec3Tuple = tuple[float, float, float]


class BrushCarrierPose(BaseModel):
    """The rigid carrier the tufts stand on, in the world frame.

    The carrier is a sector of a cylinder: `root_radius_m` about an axis through
    `axis_point`, spanning `half_arc_rad` either side of `face_direction`, and
    `half_length_m` either side of the point along `axis_direction`. It is the
    part a carrier-clearance bound measures, because it is rigid and the tufts
    are not (cleaning ADR 06).
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    axis_point: Vec3Tuple
    axis_direction: Vec3Tuple
    face_direction: Vec3Tuple
    root_radius_m: Annotated[float, Field(gt=0.0, lt=1.0)]
    half_arc_rad: Annotated[float, Field(gt=0.0, le=np.pi / 2.0)]
    half_length_m: Annotated[float, Field(ge=0.0, lt=1.0)]

    def closest_point_to_plane(
        self, plane_point: Vec3Tuple, plane_normal: Vec3Tuple
    ) -> tuple[Vec3Tuple, float]:
        """Return the carrier point nearest a plane and its signed clearance.

        `plane_normal` points out of the pane surface toward the machine, so a
        positive clearance is a carrier in front of the pane surface. The nearest
        point on the sector lies along the normal's component across the axis
        when that direction is inside the arc, and on the nearer arc edge when
        it is not; along the axis it is the end nearer the plane.
        """
        normal = np.asarray(plane_normal, dtype=float)
        axis = np.asarray(self.axis_direction, dtype=float)
        face = np.asarray(self.face_direction, dtype=float)
        across = -normal - float(-normal @ axis) * axis
        candidates = [
            _rotate_about(face, axis, self.half_arc_rad),
            _rotate_about(face, axis, -self.half_arc_rad),
        ]
        length = float(np.linalg.norm(across))
        if length > 1.0e-9:
            direction = across / length
            if float(direction @ face) >= cos(self.half_arc_rad) - 1.0e-12:
                candidates.append(direction)
        radial = min(candidates, key=lambda candidate: float(candidate @ normal))
        along = (
            -self.half_length_m if float(axis @ normal) > 0.0 else self.half_length_m
        )
        point = (
            np.asarray(self.axis_point, dtype=float)
            + along * axis
            + self.root_radius_m * radial
        )
        clearance = float((point - np.asarray(plane_point, dtype=float)) @ normal)
        return (float(point[0]), float(point[1]), float(point[2])), clearance


def _rotate_about(vector: np.ndarray, axis: np.ndarray, angle_rad: float) -> np.ndarray:
    """Rotate a vector about a unit axis (Rodrigues)."""
    return (
        vector * cos(angle_rad)
        + np.cross(axis, vector) * sin(angle_rad)
        + axis * float(axis @ vector) * (1.0 - cos(angle_rad))
    )


def yaw_from_quaternion(quaternion_wxyz: tuple[float, float, float, float]) -> float:
    """Return the ZYX heading of a chassis quaternion."""
    w, x, y, z = quaternion_wxyz
    return float(np.arctan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z)))


class ReviewBox(BaseModel):
    """One box a review window draws over the scene.

    Presentation only: the box enters no mechanism description, carries no
    mass, and takes part in no contact. A viewer rebuilds the boxes on the frame
    that shows them, so they follow a plan that changes while a run progresses.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    box_id: Annotated[str, Field(min_length=1)]
    centre_m: tuple[float, float, float]
    quaternion_wxyz: tuple[float, float, float, float]
    half_size_m: tuple[
        Annotated[float, Field(gt=0.0)],
        Annotated[float, Field(gt=0.0)],
        Annotated[float, Field(gt=0.0)],
    ]
    rgba: tuple[
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
    ]


class ReviewMarker(BaseModel):
    """One sphere a review window draws over the scene.

    Presentation only, for the same reason as `ReviewBox`: it enters no
    mechanism description, carries no mass, and takes part in no contact.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    marker_id: Annotated[str, Field(min_length=1)]
    centre_m: tuple[float, float, float]
    radius_m: Annotated[float, Field(gt=0.0)]
    rgba: tuple[
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
        Annotated[float, Field(ge=0.0, le=1.0)],
    ]


class EpisodeReplayResult(BaseModel):
    """Compact repeatable result from the fixed-seed smoke scenario."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    steps: Annotated[int, Field(gt=0)]
    final_runtime_snapshot: SimulationRuntimeStateSnapshot
    faults: tuple[SimulationFault, ...]
