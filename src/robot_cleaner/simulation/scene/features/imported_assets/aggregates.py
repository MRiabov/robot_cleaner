"""The opaque imported-asset catalog entry the aggregate compiler consumes."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshReference
from robot_cleaner.simulation.scene.models import InteractionRole


class ImportedAssetTerminal(BaseModel):
    """Opaque catalog entry; its mesh and local bounds are data, not Python classes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    garden_aggregate_id: Annotated[str, Field(min_length=1)]
    region_id: Annotated[str, Field(min_length=1)]
    asset_catalog_id: Annotated[str, Field(min_length=1)]
    geometry: TriangleMeshReference
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE
