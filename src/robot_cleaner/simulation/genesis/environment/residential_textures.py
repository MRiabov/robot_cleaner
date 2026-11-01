"""Poly Haven PBR materials for the existing M8 Genesis review scenes."""

from collections.abc import Callable
from hashlib import sha256
from typing import Any

import numpy as np
from PIL import Image

from robot_cleaner.simulation.genesis.environment.review.terrain_material import (
    _to_genesis_texture,
    o1_terrain_material_masks,
)
from robot_cleaner.simulation.genesis.geometry.openusd import ReviewUvMapping
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
    PreparedTextureSet,
    TextureChannel,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

_HALF_TURN_ONLY_MATERIALS = frozenset(
    {
        MountingSurfaceMaterial.BRICK,
        MountingSurfaceMaterial.PAVING,
        MountingSurfaceMaterial.DECKING,
        MountingSurfaceMaterial.SLATE,
        MountingSurfaceMaterial.TIMBER,
    }
)
_JOINED_WALL_MATERIALS = frozenset(
    {
        MountingSurfaceMaterial.BRICK,
        MountingSurfaceMaterial.RENDER,
        MountingSurfaceMaterial.ROUGHCAST,
        MountingSurfaceMaterial.PAINTED_MASONRY,
        MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY,
    }
)
_REVIEW_GLASS_OPACITY = 0.28
_REVIEW_PRIVACY_GLASS_OPACITY = 0.58
_PARAMETER_ONLY_MATERIALS = frozenset(
    {
        MountingSurfaceMaterial.INTERIOR_PAINT,
        MountingSurfaceMaterial.TEXTILE,
        MountingSurfaceMaterial.CERAMIC,
        MountingSurfaceMaterial.WARM_LIGHT,
    }
)
_TEXTILE_COLOURS = (
    (0.78, 0.75, 0.68),  # oatmeal
    (0.68, 0.70, 0.68),  # warm grey
    (0.72, 0.77, 0.72),  # muted sage
    (0.63, 0.70, 0.75),  # dusty blue
    (0.82, 0.80, 0.74),  # linen
    (0.66, 0.52, 0.34),  # muted ochre
)


def resolve_genesis_material(
    gs: Any,
    material: MountingSurfaceMaterial | None,
    catalog: PreparedResidentialTextureCatalog | None,
    *,
    opacity: float | None = None,
    privacy_glazing: bool = False,
) -> Any:
    """Resolve appearance without granting collision or physical authority."""
    if material is MountingSurfaceMaterial.GLASS:
        # Genesis 1.2.2's raster path forces Glass to alpha 1.0, including when
        # its opacity field is set. Smooth retains the explicit alpha needed by
        # shaded review renders; the scene object remains semantically GLASS.
        return gs.surfaces.Smooth(
            color=(0.80, 0.88, 0.90) if privacy_glazing else (0.72, 0.86, 0.94),
            opacity=(
                _REVIEW_PRIVACY_GLASS_OPACITY
                if privacy_glazing
                else _REVIEW_GLASS_OPACITY
            )
            if opacity is None
            else opacity,
            roughness=0.46 if privacy_glazing else 0.08,
            ior=1.5,
            double_sided=True,
        )
    if material is MountingSurfaceMaterial.UPVC:
        return gs.surfaces.Smooth(
            color=(0.88, 0.89, 0.86), roughness=0.22, opacity=opacity
        )
    if material is None:
        return gs.surfaces.Default(color=(0.55, 0.40, 0.65), opacity=opacity)
    if catalog is None:
        raise ValueError("a prepared texture catalog is required for PBR materials")
    texture_set = catalog.for_material(material)
    arguments = _texture_arguments(gs, texture_set)
    if material is MountingSurfaceMaterial.METAL:
        return gs.surfaces.Metal(
            metal_type="iron", roughness=None, opacity=opacity, **arguments
        )
    return gs.surfaces.Rough(roughness=None, opacity=opacity, **arguments)


def genesis_review_material_resolver(
    specification: ResidentialSceneSpec,
    catalog: PreparedResidentialTextureCatalog | None,
) -> Any:
    """Resolve materials for the review scene without replacing its geometry."""
    objects = {item.semantic_id: item for item in specification.objects}

    def resolve(gs: Any, semantic_id: str, supports_uv: bool) -> Any | None:
        item = objects.get(semantic_id)
        # Imported O7/O8 visuals are derived sidecar members rather than
        # authored SceneObjects. Returning None deliberately hands them back to
        # the loader so their verified GLB texture/material can remain active.
        if item is None:
            return None
        material = item.material
        if material in (MountingSurfaceMaterial.GLASS, MountingSurfaceMaterial.UPVC):
            return resolve_genesis_material(
                gs,
                material,
                catalog,
                privacy_glazing="privacy-glazing" in item.tags,
            )
        if (
            catalog is None
            or material is None
            or material in _PARAMETER_ONLY_MATERIALS
            or not supports_uv
        ):
            return _parameter_material(
                gs,
                material,
                colour=_seeded_parameter_colour(specification.seed, item),
            )
        return resolve_genesis_material(gs, material, catalog)

    return resolve


def genesis_review_visual_batch_key_resolver(
    specification: ResidentialSceneSpec,
    catalog: PreparedResidentialTextureCatalog | None,
) -> Callable[[str], str | None]:
    """Group fixed visual geometry only when appearance is identical."""
    objects = {item.semantic_id: item for item in specification.objects}

    def resolve(semantic_id: str) -> str | None:
        item = objects.get(semantic_id)
        if item is None:
            return "unresolved"
        material = item.material
        if material is MountingSurfaceMaterial.GLASS:
            return f"glass:privacy={'privacy-glazing' in item.tags}"
        if material is MountingSurfaceMaterial.UPVC:
            return "upvc"
        if catalog is None or material is None or material in _PARAMETER_ONLY_MATERIALS:
            colour = _seeded_parameter_colour(specification.seed, item)
            return f"parameter:{material}:{colour!r}"
        return f"pbr:{material}"

    return resolve


def genesis_review_uv_resolver(
    specification: ResidentialSceneSpec,
    catalog: PreparedResidentialTextureCatalog,
) -> Any:
    """Resolve per-semantic physical tiling without changing compiled geometry."""
    objects = {item.semantic_id: item for item in specification.objects}

    def resolve(semantic_id: str) -> ReviewUvMapping | None:
        item = objects.get(semantic_id)
        if item is None:
            return None
        material = item.material
        if (
            material is None
            or material
            in (
                MountingSurfaceMaterial.GLASS,
                MountingSurfaceMaterial.UPVC,
            )
            or material in _PARAMETER_ONLY_MATERIALS
        ):
            return None
        texture_set = catalog.for_material(material)
        if (
            item.scene_object_type
            in {SceneObjectType.ELEVATION_WALL, SceneObjectType.GABLE}
            and material in _JOINED_WALL_MATERIALS
        ):
            return _joined_wall_uv_mapping(specification.seed, item, texture_set)
        transform = _seeded_uv_transform(
            specification.seed,
            semantic_id,
            half_turn_only=material in _HALF_TURN_ONLY_MATERIALS,
        )
        return ReviewUvMapping(
            physical_size_m=texture_set.visual_size_m,
            rotation_quadrants=transform[0],
            offset_u=transform[1],
            offset_v=transform[2],
        )

    return resolve


def _joined_wall_uv_mapping(
    seed: int, item: SceneObject, texture_set: PreparedTextureSet
) -> ReviewUvMapping:
    """Anchor joined wall members to one world-frame metric wall texture phase."""
    bounds = item.geometry.world_frame_bounds
    width_x_m = bounds.maximum.x_m - bounds.minimum.x_m
    width_y_m = bounds.maximum.y_m - bounds.minimum.y_m
    # Aperture walls are assembled from bands and piers.  A narrow front pier
    # can be thinner in X than the wall is deep in Y, so dimensions alone
    # cannot identify the wall's horizontal texture axis.
    horizontal_origin_m = (
        bounds.minimum.x_m
        if "front-elevation" in item.tags or "rear-elevation" in item.tags
        else bounds.minimum.y_m
        if "east-elevation" in item.tags or "west-elevation" in item.tags
        else bounds.minimum.x_m
        if width_x_m >= width_y_m
        else bounds.minimum.y_m
    )
    phase = _seeded_uv_transform(
        seed, f"joined-elevation:{item.material}", half_turn_only=True
    )
    return ReviewUvMapping(
        physical_size_m=texture_set.visual_size_m,
        rotation_quadrants=0,
        offset_u=horizontal_origin_m / texture_set.visual_size_m[0] + phase[1],
        offset_v=bounds.minimum.z_m / texture_set.visual_size_m[1] + phase[2],
    )


def genesis_terrain_material(
    gs: Any,
    specification: ResidentialSceneSpec,
    catalog: PreparedResidentialTextureCatalog,
) -> Any:
    """Composite mixed material regions onto the one canonical terrain."""
    diffuse, roughness, normal = terrain_pbr_textures(specification, catalog)
    return gs.surfaces.Rough(
        roughness=None,
        diffuse_texture=gs.textures.ImageTexture(image_array=diffuse, encoding="srgb"),
        roughness_texture=gs.textures.ImageTexture(
            image_array=roughness, encoding="linear"
        ),
        normal_texture=gs.textures.ImageTexture(image_array=normal, encoding="linear"),
        double_sided=True,
    )


def terrain_pbr_textures(
    specification: ResidentialSceneSpec,
    catalog: PreparedResidentialTextureCatalog,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sample physical-scale source tiles into the native terrain x/y grid."""
    terrain = specification.terrain
    x_count, y_count = np.asarray(terrain.height_samples).shape
    output_x_count = catalog.texture_max_px
    output_y_count = catalog.texture_max_px
    x_m = np.linspace(
        terrain.origin_x_m,
        terrain.origin_x_m + (x_count - 1) * terrain.horizontal_scale_m,
        output_x_count,
    )
    y_m = np.linspace(
        terrain.origin_y_m,
        terrain.origin_y_m + (y_count - 1) * terrain.horizontal_scale_m,
        output_y_count,
    )
    grid_x_m, grid_y_m = np.meshgrid(x_m, y_m, indexing="ij")
    transform = _seeded_uv_transform(
        specification.seed, terrain.semantic_id, half_turn_only=True
    )
    outputs = [
        np.zeros((output_x_count, output_y_count, 3), dtype=np.uint8) for _ in range(3)
    ]
    channels = (TextureChannel.DIFFUSE, TextureChannel.ROUGHNESS, TextureChannel.NORMAL)
    for material, native_mask in o1_terrain_material_masks(specification).items():
        mask = _resize_native_mask(native_mask, output_x_count, output_y_count)
        texture_set = catalog.for_material(material)
        u, v = _world_frame_uv(grid_x_m, grid_y_m, texture_set, transform)
        for output, channel in zip(outputs, channels, strict=True):
            source = _rgb(texture_set, channel)
            rows = np.floor((1.0 - v) * (source.shape[0] - 1)).astype(np.intp)
            columns = np.floor(u * (source.shape[1] - 1)).astype(np.intp)
            output[mask] = source[rows[mask], columns[mask]]
    return tuple(_to_genesis_texture(output) for output in outputs)  # type: ignore[return-value]


def _resize_native_mask(
    mask: np.ndarray, output_x_count: int, output_y_count: int
) -> np.ndarray:
    """Upsample only visual region ownership without changing terrain geometry."""
    image = Image.fromarray(np.transpose(mask.astype(np.uint8) * 255, (1, 0)))
    resized = image.resize(
        (output_x_count, output_y_count), resample=Image.Resampling.NEAREST
    )
    return np.transpose(np.asarray(resized) > 0, (1, 0))


def _texture_arguments(gs: Any, texture_set: PreparedTextureSet) -> dict[str, Any]:
    return {
        "diffuse_texture": _image_texture(gs, texture_set, TextureChannel.DIFFUSE),
        "roughness_texture": _image_texture(gs, texture_set, TextureChannel.ROUGHNESS),
        "normal_texture": _image_texture(gs, texture_set, TextureChannel.NORMAL),
    }


def _parameter_material(
    gs: Any,
    material: MountingSurfaceMaterial | None,
    *,
    colour: tuple[float, float, float] | None = None,
) -> Any:
    colours = {
        MountingSurfaceMaterial.BRICK: (0.46, 0.22, 0.13),
        MountingSurfaceMaterial.RENDER: (0.78, 0.72, 0.61),
        MountingSurfaceMaterial.SLATE: (0.18, 0.20, 0.22),
        MountingSurfaceMaterial.TIMBER: (0.32, 0.22, 0.14),
        MountingSurfaceMaterial.METAL: (0.35, 0.37, 0.39),
        MountingSurfaceMaterial.INTERIOR_PAINT: (0.73, 0.69, 0.62),
        MountingSurfaceMaterial.TEXTILE: (0.44, 0.16, 0.24),
        MountingSurfaceMaterial.CERAMIC: (0.38, 0.57, 0.58),
        MountingSurfaceMaterial.WARM_LIGHT: (1.0, 0.72, 0.28),
    }
    return gs.surfaces.Rough(color=colour or colours.get(material, (0.48, 0.48, 0.46)))


def _seeded_parameter_colour(
    seed: int, item: SceneObject
) -> tuple[float, float, float] | None:
    """Select stable interior colourways without changing semantic material truth."""
    if item.material is not MountingSurfaceMaterial.TEXTILE:
        return None
    opening = next(
        (tag for tag in item.tags if tag.startswith("opening:")),
        None,
    )
    if opening is not None:
        colour_group = f"curtain:{opening}"
    elif "sofa" in item.tags:
        colour_group = item.semantic_id.rsplit(".", 1)[0]
    else:
        colour_group = item.semantic_id
    digest = sha256(f"{seed}:textile:{colour_group}".encode()).digest()
    return _TEXTILE_COLOURS[digest[0] % len(_TEXTILE_COLOURS)]


def _image_texture(
    gs: Any, texture_set: PreparedTextureSet, channel: TextureChannel
) -> Any:
    prepared = texture_set.channel(channel)
    return gs.textures.ImageTexture(
        image_path=str(prepared.path), encoding=prepared.encoding
    )


def _rgb(texture_set: PreparedTextureSet, channel: TextureChannel) -> np.ndarray:
    with Image.open(texture_set.channel(channel).path) as image:
        return np.asarray(image.convert("RGB"))


def _world_frame_uv(
    x_m: np.ndarray,
    y_m: np.ndarray,
    texture_set: PreparedTextureSet,
    transform: tuple[int, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    u = x_m / texture_set.visual_size_m[0]
    v = y_m / texture_set.visual_size_m[1]
    for _ in range(transform[0]):
        u, v = v, -u
    return (u + transform[1]) % 1.0, (v + transform[2]) % 1.0


def _seeded_uv_transform(
    seed: int, semantic_id: str, *, half_turn_only: bool = False
) -> tuple[int, float, float]:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    rotation = (digest[0] % 2) * 2 if half_turn_only else digest[0] % 4
    return rotation, digest[1] / 256.0, digest[2] / 256.0
