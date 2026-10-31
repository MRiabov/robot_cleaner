"""Simulator-neutral surface material semantics shared by scene contracts."""

from enum import StrEnum


class SurfaceMaterial(StrEnum):
    """P0 terrain material semantics, not a calibrated physical soil model."""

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
    ROUGHCAST = "ROUGHCAST"
    PAINTED_MASONRY = "PAINTED_MASONRY"
    WEATHERED_PAINTED_MASONRY = "WEATHERED_PAINTED_MASONRY"
    SLATE = "SLATE"
    GLASS = "GLASS"
    TIMBER = "TIMBER"
    METAL = "METAL"
    UPVC = "UPVC"
    INTERIOR_PAINT = "INTERIOR_PAINT"
    TEXTILE = "TEXTILE"
    CERAMIC = "CERAMIC"
    WARM_LIGHT = "WARM_LIGHT"
