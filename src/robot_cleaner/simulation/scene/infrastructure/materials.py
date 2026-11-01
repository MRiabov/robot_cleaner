"""Simulator-neutral pane and ground material semantics shared by scene contracts."""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class MountingSurfaceMaterial(StrEnum):
    """P0 terrain material semantics, not a calibrated physical soil description."""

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


class MaterialPhysics(BaseModel):
    """One material's P0 contact and density estimate.

    These are estimates, not calibrated measurements: they exist so a simulator
    builder reads the scene's own table instead of inventing `mass=8.0` or a
    single global friction. The revision is part of a scene's identity.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    friction: Annotated[
        tuple[float, float, float],
        Field(min_length=3, max_length=3),
    ] = (0.8, 0.005, 0.0001)
    restitution: Annotated[float, Field(ge=0.0, le=1.0)] = 0.0
    density_kg_m3: Annotated[float, Field(gt=0.0, le=30_000.0)] = 600.0
    # MuJoCo solref/solimp contact-softness pair. A backend may map it to its
    # own contact description, but it may not choose different numbers per scene.
    contact_solref: tuple[float, float] = (-0.02, -1.0)
    contact_solimp: tuple[float, float, float, float, float] = (
        0.9,
        0.95,
        0.001,
        0.5,
        2.0,
    )


class ScenePhysicsParameters(BaseModel):
    """The versioned P0 scene-side physics table.

    Every dynamic scene object's mass follows from its geometry and its density;
    every contact pair's friction follows from the two materials. A backend that
    wants different numbers proposes a new revision here, so two simulators
    cannot disagree about the same scene.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)] = "p0-scene-physics-v1"
    default: MaterialPhysics = MaterialPhysics()
    materials: Mapping[MountingSurfaceMaterial, MaterialPhysics] = Field(
        default_factory=dict
    )

    def for_material(self, material: MountingSurfaceMaterial | None) -> MaterialPhysics:
        """Return the declared parameters for a material, or the default."""
        if material is None:
            return self.default
        return self.materials.get(material, self.default)


def _physics(
    *,
    friction: tuple[float, float, float],
    density_kg_m3: float,
    restitution: float = 0.0,
) -> MaterialPhysics:
    return MaterialPhysics(
        friction=friction,
        density_kg_m3=density_kg_m3,
        restitution=restitution,
    )


P0_SCENE_PHYSICS = ScenePhysicsParameters(
    materials=MappingProxyType(
        {
            MountingSurfaceMaterial.CONCRETE: _physics(
                friction=(0.90, 0.005, 0.0001), density_kg_m3=2300.0
            ),
            MountingSurfaceMaterial.TARMAC: _physics(
                friction=(0.95, 0.005, 0.0001), density_kg_m3=2200.0
            ),
            MountingSurfaceMaterial.PAVING: _physics(
                friction=(0.90, 0.005, 0.0001), density_kg_m3=2100.0
            ),
            MountingSurfaceMaterial.STONE: _physics(
                friction=(0.85, 0.005, 0.0001), density_kg_m3=2500.0
            ),
            MountingSurfaceMaterial.GRAVEL_COMPACT: _physics(
                friction=(0.70, 0.005, 0.0001), density_kg_m3=1800.0
            ),
            MountingSurfaceMaterial.GRAVEL_LOOSE: _physics(
                friction=(0.45, 0.005, 0.0001), density_kg_m3=1600.0
            ),
            MountingSurfaceMaterial.DIRT: _physics(
                friction=(0.60, 0.005, 0.0001), density_kg_m3=1500.0
            ),
            MountingSurfaceMaterial.MUD_RISK: _physics(
                friction=(0.30, 0.005, 0.0001), density_kg_m3=1500.0
            ),
            MountingSurfaceMaterial.GRASS: _physics(
                friction=(0.65, 0.005, 0.0001), density_kg_m3=1400.0
            ),
            MountingSurfaceMaterial.SOIL: _physics(
                friction=(0.60, 0.005, 0.0001), density_kg_m3=1400.0
            ),
            MountingSurfaceMaterial.DECKING: _physics(
                friction=(0.60, 0.005, 0.0001), density_kg_m3=600.0
            ),
            MountingSurfaceMaterial.BRICK: _physics(
                friction=(0.85, 0.005, 0.0001), density_kg_m3=2000.0
            ),
            MountingSurfaceMaterial.RENDER: _physics(
                friction=(0.80, 0.005, 0.0001), density_kg_m3=1800.0
            ),
            MountingSurfaceMaterial.ROUGHCAST: _physics(
                friction=(0.80, 0.005, 0.0001), density_kg_m3=1800.0
            ),
            MountingSurfaceMaterial.PAINTED_MASONRY: _physics(
                friction=(0.80, 0.005, 0.0001), density_kg_m3=1900.0
            ),
            MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY: _physics(
                friction=(0.78, 0.005, 0.0001), density_kg_m3=1900.0
            ),
            MountingSurfaceMaterial.SLATE: _physics(
                friction=(0.75, 0.005, 0.0001), density_kg_m3=2700.0
            ),
            MountingSurfaceMaterial.GLASS: _physics(
                friction=(0.30, 0.005, 0.0001), density_kg_m3=2500.0, restitution=0.05
            ),
            MountingSurfaceMaterial.TIMBER: _physics(
                friction=(0.55, 0.005, 0.0001), density_kg_m3=550.0
            ),
            MountingSurfaceMaterial.METAL: _physics(
                friction=(0.35, 0.005, 0.0001), density_kg_m3=7800.0
            ),
            MountingSurfaceMaterial.UPVC: _physics(
                friction=(0.40, 0.005, 0.0001), density_kg_m3=1400.0
            ),
            MountingSurfaceMaterial.INTERIOR_PAINT: _physics(
                friction=(0.70, 0.005, 0.0001), density_kg_m3=1500.0
            ),
            MountingSurfaceMaterial.TEXTILE: _physics(
                friction=(0.60, 0.005, 0.0001), density_kg_m3=300.0
            ),
            MountingSurfaceMaterial.CERAMIC: _physics(
                friction=(0.55, 0.005, 0.0001), density_kg_m3=2400.0
            ),
            MountingSurfaceMaterial.WARM_LIGHT: _physics(
                friction=(0.80, 0.005, 0.0001), density_kg_m3=800.0
            ),
        }
    )
)
