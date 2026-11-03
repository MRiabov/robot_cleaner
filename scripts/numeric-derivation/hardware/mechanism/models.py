"""The mast kinematics' models and constants.

Backs `docs/hardware/mechanism.md` and simulation hardware-definition ADR 11.
Only the shapes and the constants live here; the measurement that fills them is
in `derive.py`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# The pose grid the kinematics are checked on: the working elevation band, the
# whole telescope travel, the two yaws a cleaning stile sits at, and a wider
# sweep either side.
ELEVATIONS_RAD = (0.35, 0.50, 0.65, 0.80, 0.95, 1.10)
EXTENSIONS_M = (0.0, 0.5, 1.0, 1.5, 2.0)
YAWS_RAD = (-0.5, -0.22, -0.18, 0.0, 0.18, 0.22, 0.5)


class YawError(BaseModel):
    """How far the kinematics miss the measured tip at one yaw.

    Each error is the worst over the elevation and extension grid, so a value
    that stays put across yaw is a yaw-only geometry fault and not a length
    fault.
    """

    model_config = ConfigDict(frozen=True)

    yaw_rad: float
    fixed_pivot_error_m: Annotated[float, Field(ge=0.0)]
    turned_pivot_error_m: Annotated[float, Field(ge=0.0)]


class MastKinematicsResults(BaseModel):
    """The values the documents cite."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    pivot_world_frame: tuple[float, float, float]
    yaw_axis_point_world_frame: tuple[float, float, float]
    yaw_axis_direction_world_frame: tuple[float, float, float]
    pivot_offset_m: Annotated[float, Field(ge=0.0)]
    reference_yaw_rad: float
    rows: tuple[YawError, ...]
