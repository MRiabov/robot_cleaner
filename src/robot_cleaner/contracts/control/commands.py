"""Bounded semantic commands sent to a simulator-neutral environment."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CommandAuthority(StrEnum):
    """Actor proposing a bounded command."""

    LOCAL = "LOCAL"
    REMOTE = "REMOTE"
    AUTONOMY = "AUTONOMY"


class SemanticCommand(BaseModel):
    """Metadata shared by every runtime-authorized semantic command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(gt=0)]
    issued_at_s: Annotated[float, Field(ge=0.0)]
    authority: CommandAuthority = CommandAuthority.LOCAL


class DriveVelocityCommand(SemanticCommand):
    """A bounded chassis velocity request, including an explicit stop at zero."""

    linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]


class MastPositionCommand(SemanticCommand):
    """Bounded mast pose request, valid only in mast-operation mode."""

    yaw_rad: Annotated[float, Field(ge=-3.14, le=3.14)]
    elevation_rad: Annotated[float, Field(ge=0.0, le=1.57)]
    extension_m: Annotated[float, Field(ge=0.0, le=6.0)]


class MastVelocityCommand(SemanticCommand):
    """Bounded manual mast velocity request, including an explicit hold at zero."""

    yaw_velocity_radps: Annotated[float, Field(ge=-0.30, le=0.30)]
    elevation_velocity_radps: Annotated[float, Field(ge=-0.20, le=0.20)]
    extension_velocity_mps: Annotated[float, Field(ge=-0.60, le=0.60)]
    hold_duration_s: Annotated[float | None, Field(ge=0.01, le=1.0)] = None

    @model_validator(mode="after")
    def require_zero_velocity_for_timed_hold(self) -> "MastVelocityCommand":
        if self.hold_duration_s is not None and any(
            value != 0.0
            for value in (
                self.yaw_velocity_radps,
                self.elevation_velocity_radps,
                self.extension_velocity_mps,
            )
        ):
            raise ValueError("timed mast hold requires zero velocity")
        return self


class WaterSetCommand(SemanticCommand):
    """Explicit water-flow request, valid only during mast operation."""

    enabled: bool
