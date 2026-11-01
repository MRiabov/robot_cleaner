"""Explicit actuator command execution outcomes from a scene adapter."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class ActuatorCommandResultStatus(StrEnum):
    """Stable adapter outcome independent of a simulator's exception types."""

    SUCCEEDED = "SUCCEEDED"
    REJECTED = "REJECTED"


class DriveActuatorCommandResult(BaseModel):
    """The adapter acknowledgement for an executed semantic actuator command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    actuator_command_sequence_id: Annotated[int, Field(gt=0)]
    completed_at_s: Annotated[float, Field(ge=0.0)]
    applied_linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    applied_angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]
    status: ActuatorCommandResultStatus = ActuatorCommandResultStatus.SUCCEEDED
    failure_reason: str | None = None


class ActuatorCommandResult(BaseModel):
    """Acknowledgement for a non-drive semantic actuator command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    actuator_command_sequence_id: Annotated[int, Field(gt=0)]
    completed_at_s: Annotated[float, Field(ge=0.0)]
    actuator_command_type: str
    status: ActuatorCommandResultStatus = ActuatorCommandResultStatus.SUCCEEDED
    failure_reason: str | None = None
