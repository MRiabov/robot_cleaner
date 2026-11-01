"""Every surface material declares one colour, and appearance ignores identity."""

from __future__ import annotations

from robot_cleaner.simulation.infrastructure.rendering.appearance import (
    GLASS_OPACITY,
    MATERIAL_ALBEDO,
    NEUTRAL_ALBEDO,
    appearance_rgba,
    material_albedo,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObjectType


def test_every_surface_material_declares_a_colour() -> None:
    """A new material must declare its appearance rather than inherit a default."""
    assert set(MATERIAL_ALBEDO) == set(MountingSurfaceMaterial)


def test_a_missing_material_takes_the_neutral_tone() -> None:
    assert material_albedo(None) == NEUTRAL_ALBEDO
    assert (
        material_albedo(MountingSurfaceMaterial.TIMBER)
        == MATERIAL_ALBEDO[MountingSurfaceMaterial.TIMBER]
    )


def test_only_glass_is_translucent() -> None:
    """A timber gate is timber, not glass, whatever its semantic id says."""
    assert appearance_rgba(MountingSurfaceMaterial.GLASS, SceneObjectType.PANE) == (
        *MATERIAL_ALBEDO[MountingSurfaceMaterial.GLASS],
        GLASS_OPACITY,
    )
    assert appearance_rgba(MountingSurfaceMaterial.TIMBER, SceneObjectType.FENCE) == (
        *MATERIAL_ALBEDO[MountingSurfaceMaterial.TIMBER],
        1.0,
    )
    assert appearance_rgba(MountingSurfaceMaterial.SLATE, SceneObjectType.ROOF) == (
        *MATERIAL_ALBEDO[MountingSurfaceMaterial.SLATE],
        1.0,
    )


def test_a_soiled_film_shows_the_pane_it_covers() -> None:
    red, green, blue, opacity = appearance_rgba(
        MountingSurfaceMaterial.SOIL, SceneObjectType.PANE_SOILING
    )

    assert (red, green, blue) == MATERIAL_ALBEDO[MountingSurfaceMaterial.SOIL]
    assert 0.0 < opacity < 1.0


def test_an_imported_asset_without_a_material_still_gets_a_colour() -> None:
    assert appearance_rgba(None, SceneObjectType.GREENHOUSE) == (
        *MATERIAL_ALBEDO[MountingSurfaceMaterial.GLASS],
        GLASS_OPACITY,
    )
    assert appearance_rgba(None, SceneObjectType.CLUTTER)[3] == 1.0
