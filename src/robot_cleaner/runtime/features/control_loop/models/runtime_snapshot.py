"""Typed runtime state snapshot used when authorizing actuator commands."""

from math import pi
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)


class RuntimeStateSnapshot(BaseModel):
    """The minimum current run state needed for the Milestone 1 drive gate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    # Monotonic revision incremented whenever authoritative run state changes.
    sequence_id: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    workflow_state: WorkflowState
    physical_mode: PhysicalMode
    e_stop_active: bool


class SafetyInputs(BaseModel):
    """Fresh safety telemetry with a fixed freshness bound required before actuator authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    observed_at_s: Annotated[float, Field(ge=0.0)]
    mast_head_mobility_safe: bool = True
    stabilizers_retracted: bool = True
    chassis_stationary: bool = True
    drive_hold_engaged: bool = False
    front_stabilizers_deployed: bool = False
    left_support_load_n: Annotated[float, Field(ge=0.0)] = 0.0
    right_support_load_n: Annotated[float, Field(ge=0.0)] = 0.0
    # The measured chassis tilt (hardware ADR 17) and when the IMU supplied it.
    # `None` means the machine has no measurement, which is a refusal; a level
    # default would satisfy the gate with a stance the machine is not in.
    tilt_roll_rad: Annotated[float, Field(ge=-pi / 2.0, le=pi / 2.0)] = 0.0
    tilt_pitch_rad: Annotated[float, Field(ge=-pi / 2.0, le=pi / 2.0)] = 0.0
    tilt_observed_at_s: Annotated[float, Field(ge=0.0)] | None = None
