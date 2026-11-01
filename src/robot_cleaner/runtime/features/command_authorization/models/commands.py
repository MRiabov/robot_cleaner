"""Bounded semantic actuator commands sent to a simulator-neutral backend."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class ActuatorCommandAuthority(StrEnum):
    """Actor proposing a bounded actuator command."""

    LOCAL = "LOCAL"
    REMOTE = "REMOTE"
    AUTONOMY = "AUTONOMY"


class SemanticActuatorCommand(BaseModel):
    """Metadata shared by every runtime-authorized semantic actuator command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(gt=0)]
    issued_at_s: Annotated[float, Field(ge=0.0)]
    authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL


class DriveVelocityActuatorCommand(SemanticActuatorCommand):
    """A bounded chassis velocity request, including an explicit stop at zero."""

    linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]


class MastPositionActuatorCommand(SemanticActuatorCommand):
    """Bounded mast pose request, valid only in mast-operation mode."""

    yaw_rad: Annotated[float, Field(ge=-3.14, le=3.14)]
    elevation_rad: Annotated[float, Field(ge=0.0, le=1.57)]
    extension_m: Annotated[float, Field(ge=0.0, le=6.0)]


class MastVelocityActuatorCommand(SemanticActuatorCommand):
    """Bounded manual mast velocity request, including an explicit hold at zero."""

    yaw_velocity_radps: Annotated[float, Field(ge=-0.30, le=0.30)]
    elevation_velocity_radps: Annotated[float, Field(ge=-0.20, le=0.20)]
    extension_velocity_mps: Annotated[float, Field(ge=-0.60, le=0.60)]


class WaterSetActuatorCommand(SemanticActuatorCommand):
    """Explicit water-flow request, valid only during mast operation."""

    enabled: bool
