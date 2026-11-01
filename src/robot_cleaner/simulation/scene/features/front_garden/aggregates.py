"""The garden containment tree the aggregate compiler consumes."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.scene.infrastructure.geometry import SceneGeometry
from robot_cleaner.simulation.scene.models import InteractionRole


class GardenRegion(BaseModel):
    """A region in the rooted garden/job-site containment tree."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    child_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class GardenAggregateInput(BaseModel):
    """Rooted containment tree for a garden or job-site area."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    root_region_id: Annotated[str, Field(min_length=1)]
    regions: tuple[GardenRegion, ...]
