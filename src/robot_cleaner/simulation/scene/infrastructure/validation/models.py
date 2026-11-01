"""Scene validation reasons, findings, and the kept report."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class SceneValidationReason(StrEnum):
    """Stable failures emitted before a generated scene reaches a backend or policy."""

    DUPLICATE_IDENTIFIER = "DUPLICATE_IDENTIFIER"
    VISUAL_ROLE_INTERSECTION = "VISUAL_ROLE_INTERSECTION"
    MISSING_PARENT = "MISSING_PARENT"
    PANE_OUTSIDE_ELEVATION = "PANE_OUTSIDE_ELEVATION"
    INVALID_APPROACH_POSE = "INVALID_APPROACH_POSE"
    INVALID_PANE_OWNERSHIP = "INVALID_PANE_OWNERSHIP"
    INVALID_PANE_GEOMETRY = "INVALID_PANE_GEOMETRY"
    INCOMPLETE_PANE_PARTITION = "INCOMPLETE_PANE_PARTITION"
    MISSING_REACHABLE_PANE = "MISSING_REACHABLE_PANE"
    MISSING_UNREACHABLE_PANE = "MISSING_UNREACHABLE_PANE"
    INVALID_POLYGON = "INVALID_POLYGON"
    COMPOSITION_CYCLE = "COMPOSITION_CYCLE"
    MISSING_REFERENCE = "MISSING_REFERENCE"
    LOT_CONTEXT_ESCAPE = "LOT_CONTEXT_ESCAPE"
    UNSUPPORTED_SCENE_OBJECT = "UNSUPPORTED_SCENE_OBJECT"
    FLOATING_SCENE_OBJECT = "FLOATING_SCENE_OBJECT"
    UNINTENDED_INTERSECTION = "UNINTENDED_INTERSECTION"
    CLEARANCE_FAILURE = "CLEARANCE_FAILURE"
    INCOHERENT_JOIN = "INCOHERENT_JOIN"
    INVALID_PARTIAL_SCENE = "INVALID_PARTIAL_SCENE"
    INVALID_GARDEN_PLACEMENT = "INVALID_GARDEN_PLACEMENT"
    INVALID_ACCESS_PLAN = "INVALID_ACCESS_PLAN"
    INVALID_VEGETATION_ASSEMBLY = "INVALID_VEGETATION_ASSEMBLY"
    INVALID_INTERIOR_BACKGROUND = "INVALID_INTERIOR_BACKGROUND"
    INVALID_SCENE_OBJECT_ADJACENCY = "INVALID_SCENE_OBJECT_ADJACENCY"


class SceneValidationFinding(BaseModel):
    """Structured reason, involved IDs, and numeric values for a composition check."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reason: SceneValidationReason
    involved_ids: tuple[str, ...]
    numeric_values: dict[str, float] = Field(default_factory=dict)


class SceneValidationReport(BaseModel):
    """Machine-readable validation outcome retained with the generated manifest."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    valid: bool
    reasons: tuple[SceneValidationReason, ...] = ()
    validation_results: tuple[SceneValidationFinding, ...] = ()
    promoted_visual_ids: tuple[str, ...] = ()
