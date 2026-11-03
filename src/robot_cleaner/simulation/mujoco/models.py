"""MuJoCo backend revisions, timing constants, and measured-run models."""

from __future__ import annotations

from enum import StrEnum
from math import atan2, hypot, pi
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ENTRY_ELEVATION_RAD,
)
from robot_cleaner.simulation.models import yaw_from_quaternion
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
