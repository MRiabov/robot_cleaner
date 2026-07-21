"""Explicit command-execution outcomes from an environment adapter."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.contracts.jobs.cleaning import MastTargetPose


class CommandResultStatus(StrEnum):
    """Stable adapter outcome independent of a simulator's exception types."""

    SUCCEEDED = "SUCCEEDED"
    REJECTED = "REJECTED"


class CommandResult(BaseModel):
    """The adapter acknowledgement for an executed semantic command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    command_sequence_id: Annotated[int, Field(gt=0)]
    completed_at_s: Annotated[float, Field(ge=0.0)]
    applied_linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    applied_angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]
    status: CommandResultStatus = CommandResultStatus.SUCCEEDED
    failure_reason: str | None = None


class ActuatorCommandResult(BaseModel):
    """Acknowledgement for a non-drive semantic command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    command_sequence_id: Annotated[int, Field(gt=0)]
    completed_at_s: Annotated[float, Field(ge=0.0)]
    command_type: str
    status: CommandResultStatus = CommandResultStatus.SUCCEEDED
    failure_reason: str | None = None
    measured_mast_pose: MastTargetPose | None = None
