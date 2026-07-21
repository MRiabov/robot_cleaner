"""Typed measured and runtime state used when authorizing commands."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState


class ToolPoseFaultCode(StrEnum):
    """Reasons a measured tool pose cannot authorize motion."""

    NON_FINITE = "NON_FINITE"
    INVALID_QUATERNION = "INVALID_QUATERNION"


class MeasuredToolPose(BaseModel):
    """Measured descendant-link pose after articulation and elastic dynamics."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )

    reference_frame: str
    observed_at_s: Annotated[float, Field(ge=0.0)]
    position_m: tuple[float, float, float] | None
    quaternion_wxyz: tuple[float, float, float, float] | None
    linear_velocity_m_s: tuple[float, float, float] | None
    angular_velocity_rad_s: tuple[float, float, float] | None
    position_error_bound_m: Annotated[float, Field(ge=0.0)]
    orientation_error_bound_rad: Annotated[float, Field(ge=0.0)]
    state_valid: bool
    faults: tuple[ToolPoseFaultCode, ...] = ()


class MastGeometryFaultCode(StrEnum):
    """Reasons measured flexible mast geometry cannot authorize motion."""

    NON_FINITE = "NON_FINITE"
    ELASTIC_STATE_INVALID = "ELASTIC_STATE_INVALID"


class MeasuredMastGeometry(BaseModel):
    """Measured world-frame centerline after articulation and elastic dynamics."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )

    reference_frame: str
    observed_at_s: Annotated[float, Field(ge=0.0)]
    centerline_positions_m: tuple[tuple[float, float, float], ...] | None
    position_error_bound_m: Annotated[float, Field(ge=0.0)]
    state_valid: bool
    faults: tuple[MastGeometryFaultCode, ...] = ()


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
