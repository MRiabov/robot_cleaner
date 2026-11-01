"""The neutral appearance of a built residential scene, in one table.

A renderer that draws the built scene needs one colour per `MountingSurfaceMaterial`.
It must not read colour from a semantic id, from a `SceneObjectType`, or from
whether the solver ignores the scene object: those describe identity and
physics, and one of them once drew a timber gate as glass because the letters of
another word sat inside its id.

Renderers that shade for one review camera keep their own colour schemes; this
is the neutral one the MuJoCo window uses.
"""

from __future__ import annotations

from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObjectType

# Every material declares a colour, so a new material cannot fall through to a
# silent default. NEUTRAL is only for an imported asset that names no material.
MATERIAL_ALBEDO: dict[MountingSurfaceMaterial, tuple[float, float, float]] = {
    MountingSurfaceMaterial.BRICK: (0.58, 0.27, 0.16),
    MountingSurfaceMaterial.RENDER: (0.78, 0.68, 0.53),
    MountingSurfaceMaterial.ROUGHCAST: (0.74, 0.71, 0.63),
    MountingSurfaceMaterial.PAINTED_MASONRY: (0.80, 0.78, 0.70),
    MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY: (0.66, 0.65, 0.58),
    MountingSurfaceMaterial.SLATE: (0.16, 0.19, 0.23),
    MountingSurfaceMaterial.CONCRETE: (0.45, 0.45, 0.43),
    MountingSurfaceMaterial.STONE: (0.62, 0.60, 0.55),
    MountingSurfaceMaterial.PAVING: (0.66, 0.62, 0.54),
    MountingSurfaceMaterial.TARMAC: (0.14, 0.15, 0.16),
    MountingSurfaceMaterial.GRAVEL_COMPACT: (0.52, 0.49, 0.44),
    MountingSurfaceMaterial.GRAVEL_LOOSE: (0.55, 0.51, 0.45),
    MountingSurfaceMaterial.DIRT: (0.34, 0.24, 0.15),
    MountingSurfaceMaterial.MUD_RISK: (0.30, 0.22, 0.14),
    MountingSurfaceMaterial.SOIL: (0.30, 0.16, 0.08),
    MountingSurfaceMaterial.GRASS: (0.20, 0.48, 0.18),
    MountingSurfaceMaterial.DECKING: (0.42, 0.30, 0.19),
    MountingSurfaceMaterial.TIMBER: (0.46, 0.30, 0.16),
    MountingSurfaceMaterial.METAL: (0.24, 0.27, 0.30),
    MountingSurfaceMaterial.UPVC: (0.88, 0.88, 0.84),
    MountingSurfaceMaterial.GLASS: (0.25, 0.62, 0.78),
    MountingSurfaceMaterial.INTERIOR_PAINT: (0.80, 0.76, 0.68),
    MountingSurfaceMaterial.TEXTILE: (0.60, 0.52, 0.44),
    MountingSurfaceMaterial.CERAMIC: (0.75, 0.73, 0.69),
    MountingSurfaceMaterial.WARM_LIGHT: (1.00, 0.72, 0.30),
}

NEUTRAL_ALBEDO: tuple[float, float, float] = (0.60, 0.60, 0.60)

# Glass is the one built thing drawn translucent, so a room reads through it.
GLASS_OPACITY = 0.45
_SOILING_OPACITY = 0.55

# The exceptions that follow are the only places a `SceneObjectType` decides
# appearance, and each one is a scene object that names no material at all.
_UNMATERIALED_RGBA: dict[SceneObjectType, tuple[float, float, float, float]] = {
    # The rear greenhouse's glazing and pitched roof name no material; they are
    # glass, and its frame names metal and concrete by itself.
    SceneObjectType.GREENHOUSE: (
        *MATERIAL_ALBEDO[MountingSurfaceMaterial.GLASS],
        GLASS_OPACITY,
    ),
    SceneObjectType.CLUTTER: (1.00, 0.45, 0.10, 1.0),
    SceneObjectType.BICYCLE: (1.00, 0.45, 0.10, 1.0),
    SceneObjectType.VEHICLE: (1.00, 0.45, 0.10, 1.0),
    SceneObjectType.UTILITY: (*NEUTRAL_ALBEDO, 1.0),
}


def material_albedo(
    material: MountingSurfaceMaterial | None,
) -> tuple[float, float, float]:
    """Return one material's declared colour, or the neutral tone when absent."""
    if material is None:
        return NEUTRAL_ALBEDO
    return MATERIAL_ALBEDO[material]


def appearance_rgba(
    material: MountingSurfaceMaterial | None, scene_object_type: SceneObjectType
) -> tuple[float, float, float, float]:
    """Return one scene object's declared colour and the opacity it carries."""
    if scene_object_type is SceneObjectType.PANE_SOILING:
        # A film drawn over a pane must show the pane beneath it.
        return (*MATERIAL_ALBEDO[MountingSurfaceMaterial.SOIL], _SOILING_OPACITY)
    if material is not None:
        opacity = GLASS_OPACITY if material is MountingSurfaceMaterial.GLASS else 1.0
        return (*MATERIAL_ALBEDO[material], opacity)
    return _UNMATERIALED_RGBA.get(scene_object_type, (*NEUTRAL_ALBEDO, 1.0))
