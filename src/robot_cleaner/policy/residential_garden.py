"""Deterministic, region-owned P0 garden composition for residential scenes."""

from __future__ import annotations

from random import Random

from robot_cleaner.domain.navigation import Point2D, Polygon2D
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    EnvironmentDifficulty,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.domain.residential_garden import (
    GardenAccessOutcome,
    GardenComposition,
    GardenContentCategory,
    GardenContentPlacement,
)
from robot_cleaner.domain.residential_regions import (
    DeliberateRegionConnection,
    ElevationBand,
    RegionConnectionType,
    RegionUse,
    ResidentialRegion,
    ResidentialRegionTree,
    compile_region_tree,
)
from robot_cleaner.domain.residential_topology import ResidentialSiteTopology
from robot_cleaner.domain.surface_materials import SurfaceMaterial


def compose_garden(
    seed: int,
    topology: ResidentialSiteTopology,
    house_translation: Point2D,
    difficulty: EnvironmentDifficulty,
) -> tuple[GardenComposition, tuple[SceneObject, ...]]:
    """Build seeded surfaces and placed contents from one validated region tree."""
    random = Random(f"m8-garden:{seed}:{topology.settlement_family}")
    left, right = (
        topology.lot_origin.x_m,
        topology.lot_origin.x_m + topology.lot_width_m,
    )
    bottom, top = (
        topology.lot_origin.y_m,
        topology.lot_origin.y_m + topology.lot_depth_m,
    )
    front_end = house_translation.y_m + 6.5
    rear_start = house_translation.y_m + 13.5
    surface_use, surface_material = random.choice(
        (
            (RegionUse.GRAVEL, SurfaceMaterial.GRAVEL_COMPACT),
            (RegionUse.GRAVEL, SurfaceMaterial.GRAVEL_LOOSE),
            (RegionUse.DIRT, SurfaceMaterial.DIRT),
            (RegionUse.MUD_RISK, SurfaceMaterial.MUD_RISK),
            (RegionUse.DECK, SurfaceMaterial.DECKING),
        )
    )
    blocked = difficulty.access >= 3 and seed % 5 == 0
    regions = (
        _region(
            "garden.front.drive",
            "garden.site",
            _rectangle(left + 0.8, bottom + 0.6, left + 4.8, front_end),
            RegionUse.DRIVE,
            SurfaceMaterial.PAVING,
            anchors=("front-access",),
        ),
        _region(
            "garden.front.lawn",
            "garden.site",
            _rectangle(left + 5.0, bottom + 0.6, right - 0.7, front_end),
            RegionUse.LAWN,
            SurfaceMaterial.GRASS,
            traversable=False,
        ),
        _region(
            "garden.rear.bed",
            "garden.rear.lawn",
            _rectangle(left + 2.0, rear_start + 3.0, left + 3.5, rear_start + 4.2),
            RegionUse.PLANTED,
            SurfaceMaterial.SOIL,
            traversable=False,
        ),
        _region(
            "garden.rear.lawn",
            "garden.site",
            _rectangle(left + 1.5, rear_start + 2.1, right - 0.7, top - 0.6),
            RegionUse.LAWN,
            SurfaceMaterial.GRASS,
            traversable=False,
        ),
        _region(
            "garden.rear.patio",
            "garden.site",
            _rectangle(left + 3.0, rear_start, right - 3.0, rear_start + 2.0),
            RegionUse.PATIO,
            SurfaceMaterial.PAVING,
            elevation=0.12,
            anchors=("rear-access",),
        ),
        _region(
            "garden.rear.surface",
            "garden.rear.lawn",
            _rectangle(right - 3.0, rear_start + 3.0, right - 1.0, rear_start + 4.5),
            surface_use,
            surface_material,
            traversable=surface_use not in {RegionUse.MUD_RISK},
        ),
        _region(
            "garden.side.access",
            "garden.site",
            _rectangle(left + 0.45, front_end, left + 1.35, rear_start),
            RegionUse.SIDE,
            SurfaceMaterial.PAVING,
            anchors=("side-gate",),
        ),
        _region(
            "garden.site",
            None,
            _rectangle(left, bottom, right, top),
            RegionUse.FRONT,
            SurfaceMaterial.GRASS,
        ),
    )
    connection_type = tuple(RegionConnectionType)[seed % len(RegionConnectionType)]
    connection = DeliberateRegionConnection(
        connection_id=f"connection.{connection_type.lower()}.side-to-rear",
        source_region_id="garden.side.access",
        target_region_id="garden.rear.patio",
        source_anchor_id="side-gate",
        target_anchor_id="rear-access",
        connection_type=connection_type,
        permits_traversal=not blocked,
        blocks_visibility=blocked,
    )
    tree = ResidentialRegionTree(
        root_region_id="garden.site",
        regions=tuple(sorted(regions, key=lambda item: item.region_id)),
        connections=(connection,),
    )
    selected_categories = _selected_categories(seed, difficulty)
    if blocked and GardenContentCategory.CLUTTER not in selected_categories:
        selected_categories = (
            *selected_categories[:-1],
            GardenContentCategory.CLUTTER,
        )
    placements, content_objects = _content_objects(
        seed, selected_categories, left, right, rear_start, top, blocked
    )
    surface_objects = tuple(_region_object(region) for region in regions)
    composition = GardenComposition(
        tree=tree,
        compiled_tree=compile_region_tree(tree),
        placements=placements,
        access_outcome=(
            GardenAccessOutcome.BLOCKED_REQUIRES_RECOVERY
            if blocked
            else GardenAccessOutcome.CLEAR
        ),
        recovery_contract=(
            "manual-reposition-or-clear-obstruction" if blocked else None
        ),
    )
    return composition, tuple(
        sorted((*surface_objects, *content_objects), key=lambda item: item.semantic_id)
    )


def _region(
    region_id: str,
    parent_id: str | None,
    polygon: Polygon2D,
    use: RegionUse,
    material: SurfaceMaterial,
    *,
    traversable: bool = True,
    elevation: float = 0.0,
    anchors: tuple[str, ...] = (),
) -> ResidentialRegion:
    return ResidentialRegion(
        region_id=region_id,
        parent_region_id=parent_id,
        polygon=polygon,
        elevation_band=ElevationBand(minimum_z_m=elevation, maximum_z_m=elevation),
        material=material,
        use=use,
        traversable=traversable,
        anchor_ids=anchors,
    )


def _rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=left, y_m=bottom),
            Point2D(x_m=right, y_m=bottom),
            Point2D(x_m=right, y_m=top),
            Point2D(x_m=left, y_m=top),
        )
    )


def _region_object(region: ResidentialRegion) -> SceneObject:
    xs = tuple(point.x_m for point in region.polygon.vertices)
    ys = tuple(point.y_m for point in region.polygon.vertices)
    return SceneObject(
        semantic_id=region.region_id,
        kind={
            RegionUse.DRIVE: SceneObjectKind.DRIVEWAY,
            RegionUse.PATIO: SceneObjectKind.PATIO,
            RegionUse.DECK: SceneObjectKind.PATIO,
            RegionUse.GRAVEL: SceneObjectKind.GRAVEL,
            RegionUse.PLANTED: SceneObjectKind.SOIL_BED,
            RegionUse.WATER: SceneObjectKind.WATER_EXCLUSION,
        }.get(region.use, SceneObjectKind.LAWN),
        interaction_role=InteractionRole.STATIC_COLLIDABLE,
        geometry=BoxGeometry(
            center_x_m=(min(xs) + max(xs)) / 2.0,
            center_y_m=(min(ys) + max(ys)) / 2.0,
            center_z_m=max(region.elevation_band.maximum_z_m, 0.0) + 0.025,
            size_x_m=max(xs) - min(xs),
            size_y_m=max(ys) - min(ys),
            size_z_m=0.05,
        ),
        material=region.material,
        owner="customer",
        parent_id=region.parent_region_id,
        tags=("garden-region", f"region-use:{region.use}"),
    )


def _selected_categories(
    seed: int, difficulty: EnvironmentDifficulty
) -> tuple[GardenContentCategory, ...]:
    """Keep one bounded structure while rotating the remaining content categories."""
    categories = tuple(
        item
        for item in GardenContentCategory
        if item is not GardenContentCategory.STRUCTURE
    )
    count = min(len(GardenContentCategory), 2 + difficulty.clutter)
    return (GardenContentCategory.STRUCTURE,) + tuple(
        categories[(seed + index) % len(categories)] for index in range(count - 1)
    )


def _content_objects(
    seed: int,
    categories: tuple[GardenContentCategory, ...],
    left: float,
    right: float,
    rear_start: float,
    top: float,
    blocked: bool,
) -> tuple[tuple[GardenContentPlacement, ...], tuple[SceneObject, ...]]:
    placements: list[GardenContentPlacement] = []
    objects: list[SceneObject] = []
    structure = (
        (
            "garden.content.shed",
            SceneObjectKind.SHED,
            left + 4.6,
            rear_start + 3.0,
            1.2,
            1.8,
            1.4,
            2.4,
        ),
        (
            "garden.content.greenhouse",
            SceneObjectKind.GREENHOUSE,
            left + 5.0,
            rear_start + 4.0,
            1.1,
            1.8,
            1.4,
            2.2,
        ),
        (
            "garden.content.pergola",
            SceneObjectKind.PERGOLA,
            left + 5.2,
            rear_start + 3.5,
            1.3,
            2.2,
            1.6,
            2.6,
        ),
        (
            "garden.content.raised-bed",
            SceneObjectKind.RAISED_BED,
            left + 2.7,
            rear_start + 3.6,
            0.3,
            1.2,
            1.0,
            0.6,
        ),
        (
            "garden.content.conservatory",
            SceneObjectKind.EXTENSION,
            left + 6.2,
            rear_start + 3.0,
            1.4,
            2.5,
            1.6,
            2.8,
        ),
    )[seed % 5]
    utility = (
        (
            "garden.content.compost",
            SceneObjectKind.COMPOST,
            left + 2.1,
            top - 1.2,
            0.5,
            0.8,
            0.8,
            1.0,
        ),
        (
            "garden.content.clothesline",
            SceneObjectKind.CLOTHESLINE,
            left + 4.0,
            top - 1.2,
            1.0,
            2.4,
            0.2,
            2.0,
        ),
        (
            "garden.content.storage",
            SceneObjectKind.UTILITY,
            left + 2.4,
            top - 1.2,
            0.7,
            0.9,
            0.8,
            1.4,
        ),
    )[seed % 3]
    definitions = {
        GardenContentCategory.STRUCTURE: (
            *structure,
            "garden.rear.lawn",
        ),
        GardenContentCategory.VEGETATION: (
            "garden.content.shrub",
            SceneObjectKind.SHRUB,
            right - 2.0,
            top - 1.4,
            0.6,
            1.0,
            1.0,
            1.2,
            "garden.rear.lawn",
        ),
        GardenContentCategory.CLUTTER: (
            "garden.content.planter",
            SceneObjectKind.PLANTER,
            left + 6.0,
            rear_start + 1.0,
            0.35,
            0.6,
            0.6,
            0.7,
            "garden.rear.patio",
        ),
        GardenContentCategory.UTILITY: (
            *utility,
            "garden.rear.lawn",
        ),
        GardenContentCategory.WATER_EXCLUSION: (
            "garden.content.water",
            SceneObjectKind.WATER_EXCLUSION,
            right - 2.0,
            rear_start + 2.2,
            0.08,
            1.2,
            1.0,
            0.16,
            "garden.rear.lawn",
        ),
    }
    for category in categories:
        identifier, kind, x_m, y_m, z_m, sx_m, sy_m, sz_m, region_id = definitions[
            category
        ]
        if blocked and category is GardenContentCategory.CLUTTER:
            identifier, x_m, y_m, region_id = (
                "garden.content.access-blockage",
                left + 0.9,
                rear_start - 0.2,
                "garden.side.access",
            )
        objects.append(
            SceneObject(
                semantic_id=identifier,
                kind=kind,
                interaction_role=InteractionRole.STATIC_COLLIDABLE,
                geometry=BoxGeometry(
                    center_x_m=x_m,
                    center_y_m=y_m,
                    center_z_m=z_m,
                    size_x_m=sx_m,
                    size_y_m=sy_m,
                    size_z_m=sz_m,
                ),
                material=None,
                owner="customer",
                parent_id=region_id,
                protected=category is GardenContentCategory.WATER_EXCLUSION,
                tags=("garden-content", f"garden-category:{category}"),
            )
        )
        placements.append(
            GardenContentPlacement(
                object_id=identifier,
                region_id=region_id,
                support_region_id=region_id,
                category=category,
            )
        )
    return tuple(placements), tuple(objects)
