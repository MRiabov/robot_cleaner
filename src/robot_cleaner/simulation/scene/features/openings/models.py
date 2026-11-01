"""Exact simulator-neutral truth for residential pane surfaces."""

from __future__ import annotations

from enum import StrEnum
from math import isclose, sqrt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.features.openings.surfaces import (
    PaneSurfaceOutline,
)


class PaneCleanability(StrEnum):
    """Geometry-backed O3 disposition, independent of legacy reachability flags."""

    CLEANABLE = "CLEANABLE"
    MANUAL = "MANUAL"
    NON_TARGET = "NON_TARGET"


class PaneSoilingClass(StrEnum):
    """Visual proxy classes used for M8 generation and later M9 labels."""

    LIGHT_FILM = "LIGHT_FILM"
    MODERATE_FILM = "MODERATE_FILM"
    HEAVY_FILM = "HEAVY_FILM"
    ADHERED_SPOT = "ADHERED_SPOT"


class PaneSoilingRegion(BaseModel):
    """One axis-aligned soiled box in unit-fraction pane-local coordinates."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    u_min: Annotated[float, Field(ge=0.0, lt=1.0)]
    v_min: Annotated[float, Field(ge=0.0, lt=1.0)]
    u_max: Annotated[float, Field(gt=0.0, le=1.0)]
    v_max: Annotated[float, Field(gt=0.0, le=1.0)]

    @model_validator(mode="after")
    def validate_region(self) -> "PaneSoilingRegion":
        """Keep generated supervision finite, non-degenerate, and PR-172 bounded."""
        if self.u_max <= self.u_min or self.v_max <= self.v_min:
            raise ValueError("PANE_SOILING_REGION_DEGENERATE")
        if self.area_fraction > 0.25:
            raise ValueError("PANE_SOILING_REGION_AREA_EXCEEDED")
        return self

    @property
    def area_fraction(self) -> float:
        return (self.u_max - self.u_min) * (self.v_max - self.v_min)


class ResidentialPaneSoiling(BaseModel):
    """Exact M8 visual-soiling truth kept separate from cleanable geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    generation_seed: Annotated[int, Field(ge=0)]
    pane_id: Annotated[str, Field(min_length=1)]
    window_id: Annotated[str, Field(min_length=1)]
    soiling_class: PaneSoilingClass
    severity: Annotated[float, Field(gt=0.0, le=1.0)]
    regions: Annotated[tuple[PaneSoilingRegion, ...], Field(min_length=1)]
    extra_pass_count: Annotated[int, Field(ge=1, le=2)]
    extra_scrub_required: bool = False
    visual_scene_object_ids: Annotated[tuple[str, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_treatment_label(self) -> "ResidentialPaneSoiling":
        """Bind adhered-spot truth to scrub intent without owning its motion."""
        adhered = self.soiling_class is PaneSoilingClass.ADHERED_SPOT
        if self.extra_scrub_required is not adhered:
            raise ValueError("PANE_SOILING_SCRUB_LABEL_MISMATCH")
        if adhered and len(self.visual_scene_object_ids) != len(self.regions):
            raise ValueError("PANE_SOILING_REGION_VISUAL_COUNT_MISMATCH")
        if len(self.visual_scene_object_ids) != len(set(self.visual_scene_object_ids)):
            raise ValueError("PANE_SOILING_DUPLICATE_VISUAL")
        return self


class ResidentialPaneSurface(BaseModel):
    """One pane's exact local outline and ownership in the job-site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    window_id: Annotated[str, Field(min_length=1)]
    elevation_id: Annotated[str, Field(min_length=1)]
    pane_surface_outline: PaneSurfaceOutline
    approach_vector: Vec3
    cleanability: PaneCleanability

    @model_validator(mode="after")
    def validate_pane_surface_frame(self) -> "ResidentialPaneSurface":
        """Require coherent identity and an outward unit approach direction."""
        if self.pane_surface_outline.pane_id != self.pane_id:
            raise ValueError("O3_PANE_OUTLINE_ID_MISMATCH")
        normal_length = _length(self.pane_surface_outline.outward_normal)
        approach_length = _length(self.approach_vector)
        if not isclose(normal_length, 1.0, abs_tol=1.0e-6):
            raise ValueError("O3_PANE_NORMAL_NOT_UNIT")
        if not isclose(approach_length, 1.0, abs_tol=1.0e-6):
            raise ValueError("O3_PANE_APPROACH_NOT_UNIT")
        dot = (
            self.pane_surface_outline.outward_normal.x_m * self.approach_vector.x_m
            + self.pane_surface_outline.outward_normal.y_m * self.approach_vector.y_m
            + self.pane_surface_outline.outward_normal.z_m * self.approach_vector.z_m
        )
        if dot < 1.0 - 1.0e-6:
            raise ValueError("O3_PANE_APPROACH_REVERSED")
        return self


def _length(vector: Vec3) -> float:
    return sqrt(vector.x_m**2 + vector.y_m**2 + vector.z_m**2)
