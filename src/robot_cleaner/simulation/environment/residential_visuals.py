"""Deterministic neutral visual selection for M8 residential environments."""

from hashlib import sha256

from robot_cleaner.domain.procedural_environment import SceneObject
from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.domain.visual_rendering import (
    ResidentialVisualSpecification,
    RuntimeRenderProfile,
    SceneVisualBinding,
    TextureUvTransform,
)

VISUAL_CATALOG_REVISION = "m8-residential-visual-catalog-v1"
TEXTURE_CATALOG_REVISION = "m8-residential-polyhaven-textures-v1"

POLYHAVEN_TEXTURE_SET_IDS: dict[SurfaceMaterial, str] = {
    SurfaceMaterial.CONCRETE: "polyhaven.concrete-floor-02",
    SurfaceMaterial.TARMAC: "polyhaven.asphalt-02",
    SurfaceMaterial.PAVING: "polyhaven.concrete-pavers-02",
    SurfaceMaterial.STONE: "polyhaven.rustic-stone-wall-02",
    SurfaceMaterial.GRAVEL_COMPACT: "polyhaven.gravel-road",
    SurfaceMaterial.GRAVEL_LOOSE: "polyhaven.gravel-floor-02",
    SurfaceMaterial.DIRT: "polyhaven.dirt-floor",
    SurfaceMaterial.MUD_RISK: "polyhaven.muddy-tracks",
    SurfaceMaterial.GRASS: "polyhaven.leafy-grass",
    SurfaceMaterial.SOIL: "polyhaven.brown-mud",
    SurfaceMaterial.DECKING: "polyhaven.wood-planks-grey",
    SurfaceMaterial.BRICK: "polyhaven.red-brick-03",
    SurfaceMaterial.RENDER: "polyhaven.beige-wall-001",
    SurfaceMaterial.SLATE: "polyhaven.roof-slates-02",
    SurfaceMaterial.TIMBER: "polyhaven.wood-plank-wall",
    SurfaceMaterial.METAL: "polyhaven.metal-plate-02",
}


def build_residential_visual_specification(
    seed: int,
    terrain_semantic_id: str,
    objects: tuple[SceneObject, ...],
    *,
    renderer_profile: RuntimeRenderProfile = RuntimeRenderProfile.REVIEW,
) -> ResidentialVisualSpecification:
    """Bind every visible semantic root without changing task or physics truth."""
    bindings = [
        SceneVisualBinding(
            semantic_id=terrain_semantic_id,
            surface_profile_id="residential.terrain-mixed-pbr",
            texture_set_ids=tuple(sorted(POLYHAVEN_TEXTURE_SET_IDS.values())),
            uv_transform=_uv_transform(seed, terrain_semantic_id),
        )
    ]
    bindings.extend(_object_binding(seed, item) for item in objects)
    return ResidentialVisualSpecification(
        visual_catalog_revision=VISUAL_CATALOG_REVISION,
        texture_catalog_revision=TEXTURE_CATALOG_REVISION,
        renderer_profile=renderer_profile,
        lighting_profile_id="irish-overcast-review-v1",
        bindings=tuple(sorted(bindings, key=lambda binding: binding.semantic_id)),
    )


def _object_binding(seed: int, item: SceneObject) -> SceneVisualBinding:
    texture_set_id = POLYHAVEN_TEXTURE_SET_IDS.get(item.material)
    if item.material is SurfaceMaterial.GLASS:
        surface_profile_id = "residential.glass-clear"
    elif item.material is SurfaceMaterial.UPVC:
        surface_profile_id = "residential.upvc-smooth"
    elif item.material is SurfaceMaterial.METAL:
        surface_profile_id = "residential.metal-weathered"
    elif texture_set_id is not None:
        surface_profile_id = "residential.pbr-rough"
    else:
        surface_profile_id = "residential.neutral-diagnostic"
    return SceneVisualBinding(
        semantic_id=item.semantic_id,
        surface_profile_id=surface_profile_id,
        texture_set_ids=() if texture_set_id is None else (texture_set_id,),
        uv_transform=_uv_transform(seed, item.semantic_id),
    )


def _uv_transform(seed: int, semantic_id: str) -> TextureUvTransform:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    return TextureUvTransform(
        rotation_quadrants=digest[0] % 4,
        offset_u=digest[1] / 256.0,
        offset_v=digest[2] / 256.0,
    )
