"""The contact, clearance, and adjacency expectations of one composition."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.infrastructure.anchors import (
    AnchorConnection,
    ResidentialAnchor,
)


class SupportExpectation(BaseModel):
    """One object contact expected to rest on a named central support surface."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_id: Annotated[str, Field(min_length=1)]
    support_geometry_id: Annotated[str, Field(min_length=1)]
    contact_point: Vec3
    tolerance_m: Annotated[float, Field(gt=0.0)] = 0.02


class ClearanceExpectation(BaseModel):
    """A required generic geometric clearance between two compiled objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_object_id: Annotated[str, Field(min_length=1)]
    second_object_id: Annotated[str, Field(min_length=1)]
    minimum_clearance_m: Annotated[float, Field(ge=0.0)]


class AdjacencyExpectation(BaseModel):
    """Require an object to remain beside a named wall or storage support."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_id: Annotated[str, Field(min_length=1)]
    support_object_id: Annotated[str, Field(min_length=1)]
    maximum_standoff_m: Annotated[float, Field(ge=0.0)]


class SceneCompositionEvidence(BaseModel):
    """Immutable aggregate and interface evidence validated before any consumer runs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    compiled_object_ids: tuple[Annotated[str, Field(min_length=1)], ...]
    anchors: tuple[ResidentialAnchor, ...] = ()
    connections: tuple[AnchorConnection, ...] = ()
    support_expectations: tuple[SupportExpectation, ...] = ()
    exclusive_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    clearance_expectations: tuple[ClearanceExpectation, ...] = ()
    adjacency_expectations: tuple[AdjacencyExpectation, ...] = ()
    context_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
