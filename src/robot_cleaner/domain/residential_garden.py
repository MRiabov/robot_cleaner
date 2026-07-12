"""Typed provenance for generated garden surfaces, contents, and access cases."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, model_validator

from robot_cleaner.domain.residential_regions import (
    CompiledResidentialRegionTree,
    ResidentialRegionTree,
    compile_region_tree,
)


class GardenContentCategory(StrEnum):
    """Bounded P0 content categories placed on an owning garden region."""

    STRUCTURE = "STRUCTURE"
    VEGETATION = "VEGETATION"
    CLUTTER = "CLUTTER"
    UTILITY = "UTILITY"
    WATER_EXCLUSION = "WATER_EXCLUSION"


class GardenAccessOutcome(StrEnum):
    """Declared result of the garden's required side/rear access connection."""

    CLEAR = "CLEAR"
    BLOCKED_REQUIRES_RECOVERY = "BLOCKED_REQUIRES_RECOVERY"


class GardenContentPlacement(BaseModel):
    """One object-to-region/support relation retained independently of render tags."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_id: str
    region_id: str
    support_region_id: str
    category: GardenContentCategory


class GardenComposition(BaseModel):
    """Immutable, validated region and content provenance for one generated site."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    tree: ResidentialRegionTree
    compiled_tree: CompiledResidentialRegionTree
    placements: tuple[GardenContentPlacement, ...]
    access_outcome: GardenAccessOutcome
    recovery_contract: str | None = None

    @model_validator(mode="after")
    def validate_compilation_and_access_contract(self) -> "GardenComposition":
        """Keep composition evidence tied to the exact validated input tree."""
        if compile_region_tree(self.tree) != self.compiled_tree:
            raise ValueError("garden compiled tree does not match its input tree")
        region_ids = {region.region_id for region in self.compiled_tree.regions}
        if len({item.object_id for item in self.placements}) != len(self.placements):
            raise ValueError("garden placements must have unique object identifiers")
        if any(
            item.region_id not in region_ids or item.support_region_id not in region_ids
            for item in self.placements
        ):
            raise ValueError("garden placement must reference compiled regions")
        if (
            self.access_outcome is GardenAccessOutcome.BLOCKED_REQUIRES_RECOVERY
            and not self.recovery_contract
        ):
            raise ValueError("blocked garden access requires a recovery contract")
        if (
            self.access_outcome is GardenAccessOutcome.CLEAR
            and self.recovery_contract is not None
        ):
            raise ValueError("clear garden access cannot carry a recovery contract")
        return self
