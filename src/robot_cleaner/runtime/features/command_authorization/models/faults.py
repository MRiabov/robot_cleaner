"""Stable reason codes for repeatable runtime rejection and fault reporting."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class CommandRejectionReason(StrEnum):
    """Reasons an actuator command cannot be forwarded to a scene adapter."""

    E_STOP_ACTIVE = "E_STOP_ACTIVE"
    INVALID_WORKFLOW_STATE = "INVALID_WORKFLOW_STATE"
    INVALID_PHYSICAL_MODE = "INVALID_PHYSICAL_MODE"
    STALE_ACTUATOR_COMMAND = "STALE_ACTUATOR_COMMAND"
    SEQUENCE_OUT_OF_ORDER = "SEQUENCE_OUT_OF_ORDER"
    UNAUTHORIZED_ACTOR = "UNAUTHORIZED_ACTOR"
    MISSING_SAFETY_INPUTS = "MISSING_SAFETY_INPUTS"
    STALE_SAFETY_INPUTS = "STALE_SAFETY_INPUTS"
    DRIVE_PRECONDITION_FAILED = "DRIVE_PRECONDITION_FAILED"
    MAST_PRECONDITION_FAILED = "MAST_PRECONDITION_FAILED"
    ACTUATOR_COMMAND_EXCEEDS_MECHANISM = "ACTUATOR_COMMAND_EXCEEDS_MECHANISM"
    FRESHNESS_BOUND_EXPIRED = "FRESHNESS_BOUND_EXPIRED"
    MISSING_TILT = "MISSING_TILT"
    STALE_TILT = "STALE_TILT"
    UNSAFE_TILT = "UNSAFE_TILT"


class RuntimeFaultCode(StrEnum):
    """Initial fault codes represented by the runtime foundation."""

    SIMULATED_FAULT = "SIMULATED_FAULT"
    BRUSH_CONTACT_FORCE_LIMIT = "BRUSH_CONTACT_FORCE_LIMIT"
    ACTUATOR_LIMIT = "ACTUATOR_LIMIT"


class CleaningFaultCode(StrEnum):
    """Faults detected by the repeatable single-pane cleaning workflow."""

    CONTACT_LOSS = "CONTACT_LOSS"
    BRUSH_CONTACT_FORCE_LIMIT = "BRUSH_CONTACT_FORCE_LIMIT"
    LOW_WATER = "LOW_WATER"
    ACTUATOR_LIMIT = "ACTUATOR_LIMIT"
    SAFETY_GATE_REJECTED = "SAFETY_GATE_REJECTED"
    E_STOP = "E_STOP"


class RuntimeFault(BaseModel):
    """A bounded, timestamped fault reported across runtime boundaries."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: RuntimeFaultCode
    occurred_at_s: Annotated[float, Field(ge=0.0)]


class CleaningFault(BaseModel):
    """A timestamped cleaning fault carried without simulator-specific details."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: CleaningFaultCode
    occurred_at_s: Annotated[float, Field(ge=0.0)]
    detail: str = ""
