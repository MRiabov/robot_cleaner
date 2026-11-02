"""MuJoCo backend revisions, timing constants, and measured-run models."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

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
