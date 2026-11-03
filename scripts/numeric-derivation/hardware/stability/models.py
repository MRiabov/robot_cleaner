"""The outrigger stance's models and constants.

Backs `docs/hardware/stability.md`. Only the shapes and the constants live here;
the measurement that fills them is in `derive.py`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# The deployment the mechanism is designed around. The support pose is the pose
# the legs are pressed to; the interlock is the extension below which the legs
# are not counted as deployed.
SUPPORT_POSE_M = 0.285
INTERLOCK_M = 0.24

# The stance is measured at these deployments, stowed first.
STANCE_EXTENSIONS_M = (0.0, 0.10, 0.20, INTERLOCK_M, SUPPORT_POSE_M)

# Hardware ADR 16's derived mount raise, now carried by the built mechanism.
# The derivation reconstructs the pre-ADR-16 mount from it for the comparison
# row, and refuses to run if the built mount does not carry it.
BUILT_MOUNT_RAISE_M = 0.0504
# The mount height the mechanism carried before ADR 16, in the chassis frame.
LEGACY_MOUNT_Z_M = -0.05

# The scene each row is measured on, and how long the stance is given to settle.
SEED = 801
SPAWN_Z_M = 0.16
FLOATING_Z_M = 1.0
SETTLE_TICKS = 900

# Geometry read from the mechanism and declared here so the report can name it.
WHEEL_RADIUS_M = 0.10
PAD_HALF_HEIGHT_M = 0.030
CHASSIS_HALF_HEIGHT_M = 0.075
BASE_BODY_PREFIXES = ("chassis", "wheel_", "stabilizer_")


class StanceRow(BaseModel):
    """One deployment of the stance, measured on the ground."""

    model_config = ConfigDict(frozen=True)

    extension_m: Annotated[float, Field(ge=0.0)]
    measured_extension_m: float
    pad_clearance_m: float
    pad_load_n: Annotated[float, Field(ge=0.0)]
    chassis_z_m: float
    chassis_rise_m: float
    pitch_deg: float
    front_wheel_load_n: Annotated[float, Field(ge=0.0)]
    rear_wheel_load_n: Annotated[float, Field(ge=0.0)]


class StanceSweep(BaseModel):
    """One mount height's stance at every measured deployment."""

    model_config = ConfigDict(frozen=True)

    mount_raise_m: float
    rows: tuple[StanceRow, ...]


class OutriggerStanceResults(BaseModel):
    """The values the document cites."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    base_mass_kg: float
    support_pose_m: float
    contact_extension_m: float
    pad_drop_at_support_m: float
    pad_drop_before_mount_m: float
    preload_compression_m: float
    built_mount_raise_m: float
    mount_raise_m: float
    pad_x_at_contact_m: float
    pad_x_at_support_m: float
    front_wheel_x_m: float
    stowed_pad_below_chassis_m: float
    built: StanceSweep
    before_mount: StanceSweep
