"""The house structural tree the aggregate compiler consumes."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.scene.infrastructure.geometry import SceneGeometry
from robot_cleaner.simulation.scene.models import InteractionRole


class HouseStructuralMember(BaseModel):
    """One structural member in a single-parent house ownership tree."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    child_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class HouseAggregateInput(BaseModel):
    """Rooted structural tree for one house aggregate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    root_member_id: Annotated[str, Field(min_length=1)]
    members: tuple[HouseStructuralMember, ...]
