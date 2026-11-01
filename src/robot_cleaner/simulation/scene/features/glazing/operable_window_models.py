"""Simulator-neutral operating truth for residential window sections."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import OrientedBox


class WindowOperatingStyle(StrEnum):
    """Operating mechanisms explicitly supported by the current O4 slice."""

    SIDE_HUNG_CASEMENT = "SIDE_HUNG_CASEMENT"
    TOP_HUNG_AWNING = "TOP_HUNG_AWNING"
    VERTICAL_SLIDING_SASH = "VERTICAL_SLIDING_SASH"


class WindowHingeEdge(StrEnum):
    LEFT = "LEFT"
    RIGHT = "RIGHT"
    TOP = "TOP"


class OperableWindowMotion(BaseModel):
    """One open pane section, its travel limit, envelope, and real hardware."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    pane_id: Annotated[str, Field(min_length=1)]
    style: WindowOperatingStyle
    hinge_edge: WindowHingeEdge | None = None
    opening_angle_deg: Annotated[float | None, Field(ge=0.0, le=90.0)] = None
    maximum_opening_angle_deg: Annotated[float | None, Field(gt=0.0, le=90.0)] = None
    travel_m: Annotated[float | None, Field(ge=0.0)] = None
    maximum_travel_m: Annotated[float | None, Field(gt=0.0)] = None
    motion_envelope: OrientedBox
    hardware_ids: Annotated[tuple[str, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def validate_mechanism(self) -> "OperableWindowMotion":
        """Keep rotational and sliding positions mutually exclusive and bounded."""
        if self.style is WindowOperatingStyle.VERTICAL_SLIDING_SASH:
            if self.hinge_edge is not None or self.opening_angle_deg is not None:
                raise ValueError("O4_SLIDING_SASH_CANNOT_DECLARE_HINGE_ROTATION")
            if self.travel_m is None or self.maximum_travel_m is None:
                raise ValueError("O4_SLIDING_SASH_TRAVEL_REQUIRED")
            if self.travel_m > self.maximum_travel_m:
                raise ValueError("O4_SLIDING_SASH_TRAVEL_LIMIT_EXCEEDED")
            return self
        if self.hinge_edge is None:
            raise ValueError("O4_HINGED_WINDOW_HINGE_REQUIRED")
        if self.opening_angle_deg is None or self.maximum_opening_angle_deg is None:
            raise ValueError("O4_HINGED_WINDOW_ANGLE_REQUIRED")
        if self.opening_angle_deg > self.maximum_opening_angle_deg:
            raise ValueError("O4_WINDOW_OPENING_LIMIT_EXCEEDED")
        if self.travel_m is not None or self.maximum_travel_m is not None:
            raise ValueError("O4_HINGED_WINDOW_CANNOT_DECLARE_SLIDING_TRAVEL")
        if (
            self.style is WindowOperatingStyle.TOP_HUNG_AWNING
            and self.hinge_edge is not WindowHingeEdge.TOP
        ):
            raise ValueError("O4_TOP_HUNG_WINDOW_REQUIRES_TOP_HINGE")
        if (
            self.style is WindowOperatingStyle.SIDE_HUNG_CASEMENT
            and self.hinge_edge
            not in {
                WindowHingeEdge.LEFT,
                WindowHingeEdge.RIGHT,
            }
        ):
            raise ValueError("O4_SIDE_HUNG_WINDOW_REQUIRES_SIDE_HINGE")
        return self
