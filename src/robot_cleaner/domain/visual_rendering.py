"""Simulator-neutral visual selections for generated residential scenes."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RuntimeRenderProfile(StrEnum):
    """Versioned renderer consumers with distinct deterministic cost points."""

    CI_FAST = "ci_fast"
    REVIEW = "review"
    PERCEPTION_EVAL = "perception_eval"


class TextureUvTransform(BaseModel):
    """Seeded appearance-only UV variation, independent of scene geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    rotation_quadrants: Annotated[int, Field(ge=0, le=3)] = 0
    offset_u: Annotated[float, Field(ge=0.0, lt=1.0)] = 0.0
    offset_v: Annotated[float, Field(ge=0.0, lt=1.0)] = 0.0


class SceneVisualBinding(BaseModel):
    """One semantic root's exact visual-catalog selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    surface_profile_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    texture_set_ids: tuple[
        Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")], ...
    ] = ()
    render_mesh_lod_id: Annotated[str, Field(pattern=r"^lod[0-9]+$")] = "lod0"
    visual_variant_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")] = "default"
    uv_transform: TextureUvTransform = TextureUvTransform()


class ResidentialVisualSpecification(BaseModel):
    """Ordered visual contract carried by the neutral residential scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    visual_catalog_revision: Annotated[str, Field(min_length=1)]
    texture_catalog_revision: Annotated[str, Field(min_length=1)]
    renderer_profile: RuntimeRenderProfile
    lighting_profile_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    bindings: Annotated[tuple[SceneVisualBinding, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def require_unique_ordered_bindings(self) -> "ResidentialVisualSpecification":
        identifiers = tuple(binding.semantic_id for binding in self.bindings)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("M8_TEXTURE_BINDING_DUPLICATE")
        if identifiers != tuple(sorted(identifiers)):
            raise ValueError("M8_TEXTURE_BINDING_ORDER_INVALID")
        return self
