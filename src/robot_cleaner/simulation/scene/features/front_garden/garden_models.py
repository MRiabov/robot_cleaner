"""Repeatable garden composition inputs and ownership-safe placement data."""

from __future__ import annotations

from enum import StrEnum
from random import Random

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.scene.features.front_garden.regions import (
    CompiledResidentialRegionTree,
    ResidentialRegion,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)


class GardenContentCategory(StrEnum):
    """Bounded content families placed by the garden composition primitive grammar."""

    STRUCTURE = "STRUCTURE"
    VEGETATION = "VEGETATION"
    UTILITY = "UTILITY"
    CLUTTER = "CLUTTER"
    EXCLUSION = "EXCLUSION"


class GardenConnectionType(StrEnum):
    """Meaningful access relation expected between composed garden regions."""

    WALKABLE = "WALKABLE"
    GATED = "GATED"
    BLOCKED = "BLOCKED"


class GardenPlacement(BaseModel):
    """One scene object, its owning region, and the mounting surface under it."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str = Field(min_length=1)
    region_id: str = Field(min_length=1)
    category: GardenContentCategory
    placement_type: str = Field(min_length=1)
    support_material: MountingSurfaceMaterial
    connection_type: GardenConnectionType
    deliberately_blocks_access: bool = False


class ResidentialGardenComposition(BaseModel):
    """Compiled regions plus placement ownership and deliberate access intent."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    regions: CompiledResidentialRegionTree
    placements: tuple[GardenPlacement, ...]

    def region(self, region_id: str) -> ResidentialRegion:
        """Find the owning region without exposing a mutable lookup table."""
        return next(
            item for item in self.regions.regions if item.region_id == region_id
        )

    def validate_placement_ownership(self) -> None:
        """Reject unowned, unsupported, or silently blocking garden contents."""
        region_ids = {item.region_id for item in self.regions.regions}
        for placement in self.placements:
            if placement.region_id not in region_ids:
                raise ValueError(
                    f"missing owning garden region: {placement.semantic_id}"
                )
            region = self.region(placement.region_id)
            if region.material is not placement.support_material:
                raise ValueError(f"support material mismatch: {placement.semantic_id}")
            if (
                placement.connection_type is GardenConnectionType.BLOCKED
                and not placement.deliberately_blocks_access
            ):
                raise ValueError(f"silent blocked access: {placement.semantic_id}")


def select_garden_variants(seed: int) -> tuple[MountingSurfaceMaterial, ...]:
    """Choose repeatable non-visual material variation for a garden sample."""
    random = Random(f"m8-site3-garden:{seed}")
    return (
        MountingSurfaceMaterial.GRASS,
        random.choice((MountingSurfaceMaterial.SOIL, MountingSurfaceMaterial.DIRT)),
        random.choice(
            (
                MountingSurfaceMaterial.PAVING,
                MountingSurfaceMaterial.CONCRETE,
                MountingSurfaceMaterial.DECKING,
            )
        ),
        random.choice(
            (
                MountingSurfaceMaterial.GRAVEL_COMPACT,
                MountingSurfaceMaterial.GRAVEL_LOOSE,
                MountingSurfaceMaterial.MUD_RISK,
            )
        ),
    )
