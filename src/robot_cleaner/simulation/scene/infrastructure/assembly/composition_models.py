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
    """One scene object contact expected to rest on a named central support geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_object_id: Annotated[str, Field(min_length=1)]
    support_geometry_id: Annotated[str, Field(min_length=1)]
    contact_point: Vec3
    tolerance_m: Annotated[float, Field(gt=0.0)] = 0.02


class ClearanceExpectation(BaseModel):
    """A required generic geometric clearance between two compiled objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_scene_object_id: Annotated[str, Field(min_length=1)]
    second_scene_object_id: Annotated[str, Field(min_length=1)]
    minimum_clearance_m: Annotated[float, Field(ge=0.0)]


class AdjacencyExpectation(BaseModel):
    """Require a scene object to remain beside a named wall or storage support."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scene_object_id: Annotated[str, Field(min_length=1)]
    support_scene_object_id: Annotated[str, Field(min_length=1)]
    maximum_standoff_m: Annotated[float, Field(ge=0.0)]


class SceneCompositionContract(BaseModel):
    """Kept aggregate and interface contract validated before any consumer runs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    compiled_scene_object_ids: tuple[Annotated[str, Field(min_length=1)], ...]
    anchors: tuple[ResidentialAnchor, ...] = ()
    connections: tuple[AnchorConnection, ...] = ()
    support_expectations: tuple[SupportExpectation, ...] = ()
    exclusive_scene_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    clearance_expectations: tuple[ClearanceExpectation, ...] = ()
    adjacency_expectations: tuple[AdjacencyExpectation, ...] = ()
    context_scene_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
