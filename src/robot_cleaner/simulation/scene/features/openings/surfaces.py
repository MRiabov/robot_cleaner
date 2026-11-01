"""Declarative pane surface outlines shared by policy and execution routes."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.shared.geometry.primitives.primitives import Transform3D, Vec3


class PaneSurfaceOutline(BaseModel):
    """Exact pane outline and pose delivered to simulator-neutral cleaning policy."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pane_id: Annotated[str, Field(min_length=1)]
    vertices: Annotated[tuple[PanePoint, ...], Field(min_length=3)]
    transform: Transform3D
    outward_normal: Vec3
