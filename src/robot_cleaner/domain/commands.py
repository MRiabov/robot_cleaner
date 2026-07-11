"""Bounded semantic commands sent to a simulator-neutral environment."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class DriveVelocityCommand(BaseModel):
    """A bounded chassis velocity request, including an explicit stop at zero."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(gt=0)]
    issued_at_s: Annotated[float, Field(ge=0.0)]
    linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]
