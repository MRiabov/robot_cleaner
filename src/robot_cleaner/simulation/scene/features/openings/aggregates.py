"""The window assembly graph the aggregate compiler consumes."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.scene.infrastructure.geometry import SceneGeometry
from robot_cleaner.simulation.scene.models import InteractionRole


class WindowMember(BaseModel):
    """A bounded local window-assembly member, such as a frame or pane."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class WindowMemberLink(BaseModel):
    """An aggregate-local relation between two window members."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    source_member_id: Annotated[str, Field(min_length=1)]
    target_member_id: Annotated[str, Field(min_length=1)]


class WindowAssemblyInput(BaseModel):
    """Bounded graph attached to one explicit structural house member."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    house_aggregate_id: Annotated[str, Field(min_length=1)]
    host_member_id: Annotated[str, Field(min_length=1)]
    members: tuple[WindowMember, ...]
    links: tuple[WindowMemberLink, ...] = ()
    maximum_members: Annotated[int, Field(ge=1, le=64)] = 32
    maximum_links: Annotated[int, Field(ge=0, le=256)] = 96
