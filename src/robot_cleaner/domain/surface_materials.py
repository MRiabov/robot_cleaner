"""Simulator-neutral P0 surface semantics shared by scene and region contracts."""

from enum import StrEnum


class SurfaceMaterial(StrEnum):
    """P0 surface semantics, not calibrated physical-soil parameters."""

    CONCRETE = "CONCRETE"
    TARMAC = "TARMAC"
    PAVING = "PAVING"
    STONE = "STONE"
    GRAVEL_COMPACT = "GRAVEL_COMPACT"
    GRAVEL_LOOSE = "GRAVEL_LOOSE"
    DIRT = "DIRT"
    MUD_RISK = "MUD_RISK"
    GRASS = "GRASS"
    SOIL = "SOIL"
    DECKING = "DECKING"
    BRICK = "BRICK"
    RENDER = "RENDER"
    SLATE = "SLATE"
    GLASS = "GLASS"
    TIMBER = "TIMBER"
    METAL = "METAL"
    UPVC = "UPVC"
