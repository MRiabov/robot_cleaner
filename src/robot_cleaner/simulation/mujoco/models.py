"""MuJoCo backend revisions, timing constants, and measured-run models."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from math import atan2, hypot, pi
from typing import Annotated, Any

import numpy as np
import structlog
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_ENTRY_ELEVATION_RAD,
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
)
from robot_cleaner.simulation.hardware_definition.kinematics import (
    MAST_ARRIVAL_TOLERANCE_ELEVATION_RAD,
    MAST_ARRIVAL_TOLERANCE_EXTENSION_M,
    MAST_ARRIVAL_TOLERANCE_YAW_RAD,
    MAST_LEAD_ELEVATION_RAD,
    MAST_LEAD_EXTENSION_M,
    MAST_LEAD_YAW_RAD,
    limit_mast_lead,
)
from robot_cleaner.simulation.models import ActuatorId, yaw_from_quaternion
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

# One backend revision names the pinned library. A change to the solver
# configuration is a new revision, not a tuning option.
MUJOCO_BACKEND_REVISION = "mujoco-3.17.0-cpu"

# [simulation ADR 09] fixes the control tick at 10 ms and the physics substep at
# no more than 2 ms, so MuJoCo takes exactly five substeps per tick.
CONTROL_TICK_S = 0.01
PHYSICS_SUBSTEP_S = 0.002
SUBSTEPS_PER_TICK = 5
CONTROL_TICK_HZ = 100

# A settled reset is part of the contract. One second of simulated time is
# enough for the free base to reach its support and the springs to relax.
SETTLE_TICKS = 100

WHEEL_RADIUS_M = 0.10
WHEEL_HALF_TRACK_M = 0.275
DRIVE_VELOCITY_GAIN = 20.0
WHEEL_ACTUATOR_FORCE_N = 35.0
# The versioned wheel parameter set bounds the target ramp at 10 rad/s^2. A
# target applied in one tick pitches the rigid chassis enough to lift the front
# casters, so the backend walks the target to the setpoint at that bound.
MAXIMUM_WHEEL_ACCELERATION_RAD_S2 = 10.0
WHEEL_ACCELERATION_MPS2 = MAXIMUM_WHEEL_ACCELERATION_RAD_S2 * WHEEL_RADIUS_M

# The simulated drive is differential: the rear pair is driven as a left and a
# right wheel, and the front pair swivels freely on a vertical axis
# (hardware-definition ADR 06). The four rolling joints stay one tuple because
# every wheel keeps its contact reading and its hold brake.
DRIVEN_WHEEL_JOINTS: tuple[str, ...] = (
    "wheel_rear_left",
    "wheel_rear_right",
)
WHEEL_JOINTS: tuple[str, ...] = (
    "wheel_front_left",
    "wheel_front_right",
    *DRIVEN_WHEEL_JOINTS,
)

MAST_EXTENSION_JOINTS: tuple[str, ...] = (
    "mast_extension",
    "mast_extension_section_2",
    "mast_extension_section_3",
    "mast_extension_section_4",
)
MAST_EXTENSION_PER_SECTION_MAX_M = 1.25
MAST_EXTENSION_TOTAL_MAX_M = 5.0


class MastRepresentation(StrEnum):
    """Which passive-mast representation a MuJoCo mechanism is built with.

    `URDF_STATIONS` keeps the five spring stations the URDF describes. It is the
    telescoping comparison mechanism and is what wheel, mast, and cleaning runs use.
    `REDUCED_BEAM` is the accepted 26-segment reduced beam from the
    hardware-definition ADR; it is a fixed-length boom and is used for the
    compliance measurement, not for a telescoping cleaning run.
    """

    URDF_STATIONS = "URDF_STATIONS"
    REDUCED_BEAM = "REDUCED_BEAM"


class BrushRepresentation(StrEnum):
    """How the cleaning head carries its compliant contact volume."""

    NONE = "NONE"
    TUFT_ARRAY = "TUFT_ARRAY"


class RobotBuildOptions(BaseModel):
    """Build-time robot settings; no MJCF is checked in."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    mast_representation: MastRepresentation = MastRepresentation.URDF_STATIONS
    reduced_beam_segments: Annotated[int, Field(ge=4, le=64)] = 26
    brush_representation: BrushRepresentation = BrushRepresentation.TUFT_ARRAY
    brush_revision: Annotated[str, Field(min_length=1)] = "m3-r4-mujoco-tuft-v1"
    include_cameras: bool = True
    tank_fill_fraction: Annotated[float, Field(ge=0.0, le=1.0)] = 1.0


class MuJoCoSceneStats(BaseModel):
    """One build's measured shape and cost, reported with the change."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_id: str
    seed: Annotated[int, Field(ge=0)]
    scene_object_count: Annotated[int, Field(ge=0)]
    static_geom_count: Annotated[int, Field(ge=0)]
    dynamic_body_count: Annotated[int, Field(ge=0)]
    visual_geom_count: Annotated[int, Field(ge=0)]
    terrain_region_count: Annotated[int, Field(ge=0)]
    mesh_count: Annotated[int, Field(ge=0)]
    body_count: Annotated[int, Field(ge=0)]
    geom_count: Annotated[int, Field(ge=0)]
    degree_of_freedom_count: Annotated[int, Field(ge=0)]
    compile_seconds: Annotated[float, Field(ge=0.0)]


class MuJoCoRunMeasurement(BaseModel):
    """Wall-clock and contact measurement for one recorded MuJoCo run."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    backend_revision: str = MUJOCO_BACKEND_REVISION
    seed: Annotated[int, Field(ge=0)]
    ticks: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    wall_time_s: Annotated[float, Field(ge=0.0)]
    real_time_factor: Annotated[float, Field(ge=0.0)]
    mean_contacts: Annotated[float, Field(ge=0.0)]
    maximum_contacts: Annotated[int, Field(ge=0)]


# Hardware ADR 17: the accelerometer supplies the steady gravity direction and
# the gyroscope the transient, fused with this weight toward the gyroscope.
TILT_GYRO_WEIGHT = 0.98


class TiltFilter:
    """Fuse the chassis IMU into the measured tilt hardware ADR 17 requires.

    The accelerometer gives the steady gravity direction in the chassis frame;
    the gyroscope integrates the transient, because contact, leg deployment, and
    mast acceleration corrupt the accelerometer alone. A reading too small to be
    gravity (free fall) keeps the previous estimate rather than dividing by
    noise.
    """

    def __init__(self) -> None:
        self.roll_rad = 0.0
        self.pitch_rad = 0.0
        self.observed_at_s = 0.0

    def update(
        self,
        acceleration: np.ndarray,
        gyroscope: np.ndarray,
        *,
        observed_at_s: float,
        dt_s: float,
    ) -> None:
        """Fuse one IMU sample; `dt_s` zero seeds the filter from rest."""
        magnitude = float(np.linalg.norm(acceleration))
        if not np.isfinite(magnitude) or magnitude < 1.0:
            return
        acceleration_roll = atan2(float(acceleration[1]), float(acceleration[2]))
        acceleration_pitch = atan2(
            -float(acceleration[0]),
            hypot(float(acceleration[1]), float(acceleration[2])),
        )
        if dt_s > 0.0:
            predicted_roll = self.roll_rad + float(gyroscope[0]) * dt_s
            predicted_pitch = self.pitch_rad + float(gyroscope[1]) * dt_s
            self.roll_rad = (
                TILT_GYRO_WEIGHT * predicted_roll
                + (1.0 - TILT_GYRO_WEIGHT) * acceleration_roll
            )
            self.pitch_rad = (
                TILT_GYRO_WEIGHT * predicted_pitch
                + (1.0 - TILT_GYRO_WEIGHT) * acceleration_pitch
            )
        else:
            self.roll_rad = acceleration_roll
            self.pitch_rad = acceleration_pitch
        self.roll_rad = max(-pi / 2.0, min(pi / 2.0, self.roll_rad))
        self.pitch_rad = max(-pi / 2.0, min(pi / 2.0, self.pitch_rad))
        self.observed_at_s = observed_at_s


# The chassis centre sits this high above the support when its wheels rest.
BASE_CLEARANCE_M = 0.160


class MuJoCoSpawn(BaseModel):
    """A validated spawn pose and initial mechanism values."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    x_m: float
    y_m: float
    # Absolute height in the world frame, so it is not bounded below: a
    # raised-basement
    # terrace drops to a street level below the scene origin.
    z_m: float
    yaw_rad: float = 0.0
    # The chassis attitude the wheels and terrain hold it in; the plan's prior,
    # not a measurement. A scene on a slope spawns matching the slope.
    roll_rad: float = 0.0
    pitch_rad: float = 0.0
    mast_yaw_rad: float = 0.0
    mast_elevation_rad: Annotated[float, Field(ge=0.0, le=MAST_ELEVATION_MAX_RAD)] = (
        MAST_ENTRY_ELEVATION_RAD
    )
    mast_extension_m: Annotated[float, Field(ge=0.0, le=5.0)] = 0.0
    stabilizer_m: Annotated[float, Field(ge=0.0, le=0.3)] = 0.0

    @classmethod
    def for_scene(cls, scene: ResidentialSceneSpec) -> "MuJoCoSpawn":
        """Use the scene's qualified spawn candidate, with its initial joints."""
        candidate = scene.access_plan.spawn_candidates[0]
        pose = candidate.initial_pose
        x, y, z, w = pose.quaternion_xyzw
        yaw = yaw_from_quaternion((w, x, y, z))
        positions = pose.actuator_positions
        return cls(
            x_m=pose.position_job_site_m.x_m,
            y_m=pose.position_job_site_m.y_m,
            z_m=scene.terrain.height_at_m(
                pose.position_job_site_m.x_m, pose.position_job_site_m.y_m
            )
            + BASE_CLEARANCE_M,
            yaw_rad=yaw,
            mast_yaw_rad=positions.get("mast.yaw", 0.0),
            mast_elevation_rad=positions.get("mast.elevation", 0.26),
            mast_extension_m=positions.get("mast.extension", 0.0),
            stabilizer_m=positions.get("stabilizer.left", 0.0),
        )

    @classmethod
    def in_front_of_window(
        cls,
        *,
        x_m: float,
        y_m: float,
        ground_z_m: float,
        heading_rad: float,
        standoff_m: float = 0.0,
        mast_extension_m: float = 0.0,
        mast_elevation_rad: float = MAST_ENTRY_ELEVATION_RAD,
    ) -> "MuJoCoSpawn":
        """Return a setup pose on the window's outward normal.

        `standoff_m` is signed toward the front elevation; zero is the qualified approach
        pose. The base is not teleported during a run: this is where a job starts.
        """
        normal_x = float(np.cos(heading_rad))
        normal_y = float(np.sin(heading_rad))
        return cls(
            x_m=x_m + normal_x * standoff_m,
            y_m=y_m + normal_y * standoff_m,
            z_m=ground_z_m + BASE_CLEARANCE_M,
            yaw_rad=heading_rad,
            mast_yaw_rad=0.0,
            mast_elevation_rad=mast_elevation_rad,
            mast_extension_m=mast_extension_m,
        )


class MuJoCoCamera(BaseModel):
    """A free-camera view used by recordings and review frames."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    lookat: tuple[float, float, float]
    distance_m: Annotated[float, Field(gt=0.0)] = 4.0
    azimuth_deg: float = 130.0
    elevation_deg: float = -20.0


class MuJoCoSimulationClock:
    """Simulator-owned time; only a step advances it."""

    def __init__(self, time_step_s: float = CONTROL_TICK_S) -> None:
        self.time_step_s = time_step_s
        self._now_s = 0.0

    @property
    def now_s(self) -> float:
        return self._now_s

    def reset(self) -> None:
        self._now_s = 0.0

    def advanced(self, ticks: int = 1) -> None:
        self._now_s = round(self._now_s + ticks * self.time_step_s, 12)


def spawn_quaternion(spawn: MuJoCoSpawn) -> tuple[float, float, float, float]:
    """Return the `Rz(yaw) Ry(pitch) Rx(roll)` quaternion of a spawn."""
    half_yaw, half_pitch, half_roll = (
        spawn.yaw_rad / 2.0,
        spawn.pitch_rad / 2.0,
        spawn.roll_rad / 2.0,
    )
    cos_yaw, sin_yaw = np.cos(half_yaw), np.sin(half_yaw)
    cos_pitch, sin_pitch = np.cos(half_pitch), np.sin(half_pitch)
    cos_roll, sin_roll = np.cos(half_roll), np.sin(half_roll)
    return (
        float(cos_yaw * cos_pitch * cos_roll + sin_yaw * sin_pitch * sin_roll),
        float(cos_yaw * cos_pitch * sin_roll - sin_yaw * sin_pitch * cos_roll),
        float(cos_yaw * sin_pitch * cos_roll + sin_yaw * cos_pitch * sin_roll),
        float(sin_yaw * cos_pitch * cos_roll - cos_yaw * sin_pitch * sin_roll),
    )


# -- the mast pose an actuator command drives --------------------------------


logger = structlog.get_logger(__name__)

MAST_AXES: tuple[ActuatorId, ...] = (
    ActuatorId.MAST_YAW,
    ActuatorId.MAST_ELEVATION,
    ActuatorId.MAST_EXTENSION,
)
MAST_BLOCKED_CONFIRM_TICKS = 5
MAST_BLOCKED_STALL_EPS = 1.0e-5
MAST_LEAD_EPSILON = 1.0e-6

# Per axis, in the order of `MAST_AXES`.
_LEADS = (
    MAST_LEAD_YAW_RAD,
    MAST_LEAD_ELEVATION_RAD,
    MAST_LEAD_EXTENSION_M,
)
_TOLERANCES = (
    MAST_ARRIVAL_TOLERANCE_YAW_RAD,
    MAST_ARRIVAL_TOLERANCE_ELEVATION_RAD,
    MAST_ARRIVAL_TOLERANCE_EXTENSION_M,
)
_LIMITS = (
    (MAST_YAW_MIN_RAD, MAST_YAW_MAX_RAD),
    (MAST_ELEVATION_MIN_RAD, MAST_ELEVATION_MAX_RAD),
    (MAST_EXTENSION_MIN_M, MAST_EXTENSION_MAX_M),
)
_RATES = (
    MAXIMUM_MAST_YAW_RADPS,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
)


def measured_mast(binding: Any, data: Any) -> tuple[float, float, float]:
    """Return the measured yaw, elevation, and total extension."""
    addresses = (ActuatorId.MAST_YAW, ActuatorId.MAST_ELEVATION)
    values = {
        semantic_id: sum(
            float(data.qpos[address])
            for address in binding.joints[semantic_id].qpos_addresses
        )
        for semantic_id in addresses
    }
    extension_binding = binding.joints.get(ActuatorId.MAST_EXTENSION)
    extension = (
        sum(float(data.qpos[address]) for address in extension_binding.qpos_addresses)
        if extension_binding is not None
        else 0.0
    )
    return (
        values[ActuatorId.MAST_YAW],
        values[ActuatorId.MAST_ELEVATION],
        extension,
    )


@dataclass
class MastPose:
    """The pose an actuator command drives, and the bound it keeps against the joints."""

    target: tuple[float, float, float]
    applied: tuple[float, float, float]
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0)
    # A mast velocity command is integrated into the target, and a mast pose
    # actuator command names it. The distinction survives a full release so the
    # released axes can restart from the measurement.
    velocity_driven: bool = False
    push: tuple[int, int, int] = (0, 0, 0)
    measured_previous: tuple[float, float, float] | None = None
    blocked_ticks: dict[ActuatorId, int] = field(
        default_factory=lambda: {axis: 0 for axis in MAST_AXES}
    )
    blocked: tuple[ActuatorId, ...] = ()

    @classmethod
    def at(cls, pose: tuple[float, float, float]) -> MastPose:
        return cls(target=pose, applied=pose, measured_previous=pose)

    def reset(self, measured: tuple[float, float, float]) -> None:
        """Hold where the joints are and forget every actuator command and report."""
        self.velocity = (0.0, 0.0, 0.0)
        self.velocity_driven = False
        self.push = (0, 0, 0)
        self.target = measured
        self.applied = measured
        self.measured_previous = measured
        self.blocked_ticks = {axis: 0 for axis in MAST_AXES}
        self.blocked = ()

    def install_position(self, pose: tuple[float, float, float]) -> None:
        self.velocity_driven = False
        self.velocity = (0.0, 0.0, 0.0)
        self.target = pose

    def install_velocity(self, velocity: tuple[float, float, float]) -> None:
        """Install a mast velocity command, or release a velocity-driven axis.

        A zero vector stops the axes a mast velocity command was pushing, but it
        is not a mast pose command's release: a pose setpoint that is still
        walking keeps the axis it was given until another mast pose command
        replaces it.
        """
        self.velocity = velocity
        if self.velocity_driven or any(value != 0.0 for value in velocity):
            self.velocity_driven = True

    def advance(
        self, measured: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        """Advance one control tick, bounded against the measured joints.

        A mast velocity command integrates into the target and moves the applied
        pose with it. A mast pose command walks the applied pose toward its
        setpoint at the axis rates. Neither may lead the measurement by more
        than the bound, and neither is pulled back toward it while the push
        continues. A released or reversed axis that had reached its lead is
        re-based onto the measurement first, so the lead never outlives its
        push and a reversal moves from the next tick.
        """
        self._rebase_changed_push(measured)
        if any(value != 0.0 for value in self.velocity):
            previous = self.target
            moved = (
                _clamp(previous[0] + self.velocity[0] * CONTROL_TICK_S, *_LIMITS[0]),
                _clamp(previous[1] + self.velocity[1] * CONTROL_TICK_S, *_LIMITS[1]),
                _clamp(previous[2] + self.velocity[2] * CONTROL_TICK_S, *_LIMITS[2]),
            )
            self.target = (
                limit_mast_lead(moved[0], previous[0], measured[0], lead=_LEADS[0]),
                limit_mast_lead(moved[1], previous[1], measured[1], lead=_LEADS[1]),
                limit_mast_lead(moved[2], previous[2], measured[2], lead=_LEADS[2]),
            )
            self.applied = self.target
        else:
            previous = self.applied
            self.applied = (
                limit_mast_lead(
                    _approach(previous[0], self.target[0], _RATES[0] * CONTROL_TICK_S),
                    previous[0],
                    measured[0],
                    lead=_LEADS[0],
                ),
                limit_mast_lead(
                    _approach(previous[1], self.target[1], _RATES[1] * CONTROL_TICK_S),
                    previous[1],
                    measured[1],
                    lead=_LEADS[1],
                ),
                limit_mast_lead(
                    _approach(previous[2], self.target[2], _RATES[2] * CONTROL_TICK_S),
                    previous[2],
                    measured[2],
                    lead=_LEADS[2],
                ),
            )
        return self.applied

    def _rebase_changed_push(self, measured: tuple[float, float, float]) -> None:
        """Drop a lead that a release or reversal has taken the push away from.

        The lead is a prediction of where the arm would be, so it exists only
        while the actuator command keeps pushing the axis in the same direction. A lead
        that has not reached its bound is tracking lag, not a press, and the
        ordinary ramp already returns it, so it is left alone; that keeps a path
        that turns around mid-stroke on the contact its setpoint asks for.
        Re-basing moves the applied pose toward the joints and asks for no
        displacement, and a target integrated from a mast velocity command
        restarts from the same place.
        """
        applied = list(self.applied)
        target = list(self.target)
        push = list(self.push)
        for index in range(3):
            direction = self._push_direction(index, measured)
            if push[index] != 0 and direction != push[index]:
                if self._at_lead(index, measured, push[index]):
                    applied[index] = measured[index]
                    if self.velocity_driven:
                        target[index] = measured[index]
            push[index] = direction
        self.applied = (applied[0], applied[1], applied[2])
        self.target = (target[0], target[1], target[2])
        self.push = (push[0], push[1], push[2])

    def _push_direction(self, index: int, measured: tuple[float, float, float]) -> int:
        """Return which way the current actuator command asks one axis to travel."""
        if self.velocity_driven:
            return _sign(self.velocity[index])
        asked = self.target[index] - measured[index]
        if abs(asked) <= _TOLERANCES[index]:
            return 0
        return _sign(asked)

    def _at_lead(
        self, index: int, measured: tuple[float, float, float], direction: int
    ) -> bool:
        return direction * (self.applied[index] - measured[index]) >= (
            _LEADS[index] - MAST_LEAD_EPSILON
        )

    def update_blocked(
        self, measured: tuple[float, float, float], now_s: float
    ) -> tuple[ActuatorId, ...]:
        """Confirm an axis pressed at its lead without moving, per tick.

        An axis is blocked when the actuator command pushes it outward, the applied pose
        sits at the lead, and the joint stays where it is. One tick is not
        enough: a servo takes a few ticks to start, so the condition is
        confirmed over `MAST_BLOCKED_CONFIRM_TICKS` before it is reported. The
        report never takes control away, so the active operator can back off.
        """
        previous = self.measured_previous or measured
        blocked: list[ActuatorId] = []
        for index, axis in enumerate(MAST_AXES):
            pressed = self.push[index] != 0 and self._at_lead(
                index, measured, self.push[index]
            )
            stalled = abs(measured[index] - previous[index]) <= MAST_BLOCKED_STALL_EPS
            if pressed and stalled:
                self.blocked_ticks[axis] += 1
            else:
                self.blocked_ticks[axis] = 0
            if self.blocked_ticks[axis] >= MAST_BLOCKED_CONFIRM_TICKS:
                blocked.append(axis)
        self.measured_previous = measured
        self._report(tuple(blocked), now_s)
        return self.blocked

    def reached(self, measured: tuple[float, float, float]) -> bool:
        """Whether the joints have measured their way to the commanded pose."""
        if self.blocked:
            return False
        return all(
            abs(measured[index] - self.target[index]) <= _TOLERANCES[index]
            for index in range(3)
        )

    def _report(self, blocked: tuple[ActuatorId, ...], now_s: float) -> None:
        if blocked == self.blocked:
            return
        previous = self.blocked
        self.blocked = blocked
        if blocked:
            logger.warning(
                "simulation.mast_axis_blocked",
                axes=[axis.value for axis in blocked],
                simulation_time_s=now_s,
            )
        else:
            logger.info(
                "simulation.mast_axis_released",
                axes=[axis.value for axis in previous],
                simulation_time_s=now_s,
            )


def _sign(value: float) -> int:
    return 0 if value == 0.0 else (1 if value > 0.0 else -1)


def _clamp(value: float, lower: float, upper: float) -> float:
    return min(upper, max(lower, value))


def _approach(value: float, target: float, maximum_step: float) -> float:
    if target > value:
        return min(target, value + maximum_step)
    return max(target, value - maximum_step)
