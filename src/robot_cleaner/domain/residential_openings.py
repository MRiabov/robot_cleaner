"""Exact simulator-neutral truth for residential pane surfaces."""

from __future__ import annotations

from enum import StrEnum
from math import isclose, sqrt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.domain.cleaning import PaneSurfaceBoundary
from robot_cleaner.domain.scene_geometry import Vec3


class PaneCleanability(StrEnum):
    """Geometry-backed O3 disposition, independent of legacy reachability flags."""

    CLEANABLE = "CLEANABLE"
    MANUAL = "MANUAL"
    NON_TARGET = "NON_TARGET"


class ResidentialPaneSurface(BaseModel):
    """One pane's exact local boundary and ownership in the site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    window_id: Annotated[str, Field(min_length=1)]
    facade_id: Annotated[str, Field(min_length=1)]
    boundary: PaneSurfaceBoundary
    approach_vector: Vec3
    cleanability: PaneCleanability

    @model_validator(mode="after")
    def validate_surface_frame(self) -> "ResidentialPaneSurface":
        """Require coherent identity and an outward unit approach direction."""
        if self.boundary.pane_id != self.pane_id:
            raise ValueError("O3_PANE_BOUNDARY_ID_MISMATCH")
        normal_length = _length(self.boundary.outward_normal)
        approach_length = _length(self.approach_vector)
        if not isclose(normal_length, 1.0, abs_tol=1.0e-6):
            raise ValueError("O3_PANE_NORMAL_NOT_UNIT")
        if not isclose(approach_length, 1.0, abs_tol=1.0e-6):
            raise ValueError("O3_PANE_APPROACH_NOT_UNIT")
        dot = (
            self.boundary.outward_normal.x_m * self.approach_vector.x_m
            + self.boundary.outward_normal.y_m * self.approach_vector.y_m
            + self.boundary.outward_normal.z_m * self.approach_vector.z_m
        )
        if dot < 1.0 - 1.0e-6:
            raise ValueError("O3_PANE_APPROACH_REVERSED")
        return self


def _length(vector: Vec3) -> float:
    return sqrt(vector.x_m**2 + vector.y_m**2 + vector.z_m**2)
