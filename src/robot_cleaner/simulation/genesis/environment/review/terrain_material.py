"""Fixed-seed material raster for the one native residential terrain."""

from __future__ import annotations

import numpy as np

from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

_MATERIAL_COLOURS: dict[MountingSurfaceMaterial, tuple[int, int, int]] = {
    MountingSurfaceMaterial.GRASS: (53, 106, 43),
    MountingSurfaceMaterial.SOIL: (85, 57, 36),
    MountingSurfaceMaterial.DIRT: (112, 77, 45),
    MountingSurfaceMaterial.GRAVEL_COMPACT: (112, 105, 90),
    MountingSurfaceMaterial.GRAVEL_LOOSE: (132, 124, 105),
    MountingSurfaceMaterial.MUD_RISK: (78, 62, 45),
    MountingSurfaceMaterial.CONCRETE: (109, 108, 103),
    MountingSurfaceMaterial.TARMAC: (36, 38, 41),
    MountingSurfaceMaterial.PAVING: (121, 113, 99),
    MountingSurfaceMaterial.DECKING: (103, 79, 57),
    MountingSurfaceMaterial.STONE: (103, 101, 94),
}


def o1_terrain_material_texture(specification: ResidentialSceneSpec) -> np.ndarray:
    """Build a Genesis image whose UV origin matches the terrain's lower-left."""
    material_masks = o1_terrain_material_masks(specification)
    terrain = specification.terrain
    x_count, y_count = np.asarray(terrain.height_samples).shape
    texture = np.full(
        (x_count, y_count, 3),
        _MATERIAL_COLOURS[MountingSurfaceMaterial.GRASS],
        dtype=np.uint8,
    )
    for material, inside in material_masks.items():
        texture[inside] = _MATERIAL_COLOURS[material]
    return _to_genesis_texture(texture)


def o1_terrain_material_masks(
    specification: ResidentialSceneSpec,
) -> dict[MountingSurfaceMaterial, np.ndarray]:
    """Return disjoint material masks in the terrain's native x/y grid order."""
    terrain = specification.terrain
    x_count, y_count = np.asarray(terrain.height_samples).shape
    material_codes = np.full((x_count, y_count), 0, dtype=np.uint8)
    ordered_materials = tuple(_MATERIAL_COLOURS)
    material_code = {
        material: index for index, material in enumerate(ordered_materials)
    }
    x_m = terrain.origin_x_m + np.arange(x_count) * terrain.horizontal_scale_m
    y_m = terrain.origin_y_m + np.arange(y_count) * terrain.horizontal_scale_m
    grid_x_m, grid_y_m = np.meshgrid(x_m, y_m, indexing="ij")
    if specification.garden is not None:
        broad_region_ids = {
            "garden.drive",
            "garden.lawn",
            "garden.water-exclusion",
        }
        regions = sorted(
            specification.garden.regions.regions,
            key=lambda region: (
                0
                if region.region_id == "job-site"
                else 1
                if region.region_id in broad_region_ids
                else 2
            ),
        )
        for region in regions:
            code = material_code.get(region.material)
            if code is None:
                continue
            vertices = region.polygon.vertices
            inside = np.zeros((x_count, y_count), dtype=bool)
            previous = vertices[-1]
            for current in vertices:
                crosses = (current.y_m > grid_y_m) != (previous.y_m > grid_y_m)
                crossing_x_m = (previous.x_m - current.x_m) * (
                    grid_y_m - current.y_m
                ) / (previous.y_m - current.y_m + 1e-12) + current.x_m
                inside ^= crosses & (grid_x_m < crossing_x_m)
                previous = current
            material_codes[inside] = code

    objects = {item.semantic_id: item for item in specification.objects}
    for semantic_id in (
        "reference.garden.lawn",
        "reference.terrain.gravel",
        "reference.access.side-drive",
        "job_site.road",
        "reference.street.side-road",
        "job_site.driveway.crossing",
        "terrain.driveway",
    ):
        item = objects.get(semantic_id)
        if item is None:
            continue
        bounds = item.geometry.world_frame_bounds
        inside = (
            (grid_x_m >= bounds.minimum.x_m)
            & (grid_x_m <= bounds.maximum.x_m)
            & (grid_y_m >= bounds.minimum.y_m)
            & (grid_y_m <= bounds.maximum.y_m)
        )
        if item.material in material_code:
            material_codes[inside] = material_code[item.material]
    return {
        material: material_codes == code
        for material, code in material_code.items()
        if np.any(material_codes == code)
    }


def _to_genesis_texture(texture: np.ndarray) -> np.ndarray:
    """Convert native x/y grid order to Genesis image row/column orientation."""
    # The material grid follows HeightFieldTerrain's [x_index, y_index]
    # contract. Genesis emits terrain UVs as (u=x, v=y), while ImageTexture
    # row zero is the image top. Convert x/y to row/column and reverse the row
    # direction so the terrain's minimum y maps to the image bottom.
    return np.flip(np.transpose(texture, (1, 0, 2)), axis=0).copy()
