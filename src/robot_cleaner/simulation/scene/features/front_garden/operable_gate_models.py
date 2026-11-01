"""Simulator-neutral operating truth for residential gate leaves."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import OrientedBox


class GateHingeEdge(StrEnum):
    """Supported vertical hinge edges in the job-site-local frontage plane."""

    WEST = "WEST"
    EAST = "EAST"


class OperableGateMotion(BaseModel):
    """One hinged gate opening panel, its pose, travel limit, and moving assembly."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    gate_id: Annotated[str, Field(min_length=1)]
    hinge_edge: GateHingeEdge
    hinge_x_m: float
    hinge_y_m: float
    opening_angle_deg: Annotated[float, Field(ge=0.0, le=110.0)]
    maximum_opening_angle_deg: Annotated[float, Field(gt=0.0, le=110.0)]
    motion_envelope: OrientedBox
    moving_member_ids: Annotated[tuple[str, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_mechanism(self) -> "OperableGateMotion":
        """Require a bounded opening panel pose and an assembly rooted at the gate ID."""
        if self.opening_angle_deg > self.maximum_opening_angle_deg:
            raise ValueError("O5_GATE_OPENING_LIMIT_EXCEEDED")
        if self.gate_id not in self.moving_member_ids:
            raise ValueError("O5_GATE_MOVING_ASSEMBLY_MISSING_OPENING_PANEL")
        if len(set(self.moving_member_ids)) != len(self.moving_member_ids):
            raise ValueError("O5_GATE_MOVING_ASSEMBLY_DUPLICATE")
        return self
