"""Typed runtime state used when authorizing commands."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)


class RuntimeObservation(BaseModel):
    """The minimum current state needed for the Milestone 1 drive gate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    # Monotonic revision incremented whenever authoritative runtime state changes.
    sequence_id: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    workflow_state: WorkflowState
    physical_mode: PhysicalMode
    e_stop_active: bool


class SafetyInputs(BaseModel):
    """Fresh deterministic safety telemetry required before actuator authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    observed_at_s: Annotated[float, Field(ge=0.0)]
    mast_head_mobility_safe: bool = True
    stabilizers_retracted: bool = True
    chassis_stationary: bool = True
    drive_hold_engaged: bool = False
    front_stabilizers_deployed: bool = False
    left_support_load_n: Annotated[float, Field(ge=0.0)] = 0.0
    right_support_load_n: Annotated[float, Field(ge=0.0)] = 0.0
