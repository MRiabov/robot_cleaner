"""Residential garden composition policy."""

from math import cos, radians

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.scene.features.front_garden.garden_models import (
    GardenConnectionType,
    GardenContentCategory,
    GardenPlacement,
    ResidentialGardenComposition,
)
from robot_cleaner.simulation.scene.features.front_garden.regions import (
    DeliberateRegionConnection,
    RegionUse,
    ResidentialRegion,
    ResidentialRegionTree,
    compile_region_tree,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.terrain.models import (
    VerticalExtentBand,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import SceneObject


def _garden_composition(
    topology: ResidentialJobSiteTopology,
    objects: tuple[SceneObject, ...],
    materials: tuple[MountingSurfaceMaterial, ...],
) -> ResidentialGardenComposition:
    """Compile garden composition region ownership and support data for one job job_site."""
    grass, bed_material, deck_material, rear_material = materials

    def rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
        return Polygon2D(
            vertices=(
                Point2D(x_m=left, y_m=bottom),
                Point2D(x_m=right, y_m=bottom),
                Point2D(x_m=right, y_m=top),
                Point2D(x_m=left, y_m=top),
            )
        )

    by_id = {item.semantic_id: item for item in objects}
    driveway = by_id.get("terrain.driveway")
    drive_material = grass
    if driveway is not None:
        if driveway.material is None:
            raise ValueError("driveway must declare a supporting material")
        drive_material = driveway.material
    side_passage = by_id["access.side-passage"]
    side_gate = by_id.get("access.side-gate")
    if side_passage.material is None:
        raise ValueError("side passage must declare a supporting material")

    def item_rectangle(semantic_id: str, *, margin_m: float = 0.0) -> Polygon2D:
        """Return a region that follows one compiled, topology-shifted item."""
        item = by_id[semantic_id]
        bounds = item.geometry.world_frame_bounds
        minimum_y_m = (
            item.geometry.center_y_m
            - item.geometry.size_y_m * cos(radians(item.geometry.roll_deg)) / 2.0
            if isinstance(item.geometry, BoxGeometry)
            else bounds.minimum.y_m
        )
        maximum_y_m = (
            item.geometry.center_y_m
            + item.geometry.size_y_m * cos(radians(item.geometry.roll_deg)) / 2.0
            if isinstance(item.geometry, BoxGeometry)
            else bounds.maximum.y_m
        )
        return rectangle(
            bounds.minimum.x_m - margin_m,
            minimum_y_m - margin_m,
            bounds.maximum.x_m + margin_m,
            maximum_y_m + margin_m,
        )

    lot_x = tuple(point.x_m for point in topology.active_lot.vertices)
    lot_y = tuple(point.y_m for point in topology.active_lot.vertices)
    parent_inset_m = 1.0e-4

    def clip_to_lot(left: float, bottom: float, right: float, top: float) -> Polygon2D:
        """Clip a nominal world-frame region to its property-owner lot."""
        return rectangle(
            max(left, min(lot_x) + parent_inset_m),
            max(bottom, min(lot_y) + parent_inset_m),
            min(right, max(lot_x) - parent_inset_m),
            min(top, max(lot_y) - parent_inset_m),
        )

    def group_rectangle(
        prefixes: tuple[str, ...], *, margin_m: float = 0.02
    ) -> Polygon2D:
        """Bound a physical assembly while clipping it to its property-owner lot."""
        members = tuple(
            item
            for identifier, item in by_id.items()
            if identifier.startswith(prefixes)
        )
        if not members:
            raise ValueError(f"missing garden assembly: {prefixes}")
        return clip_to_lot(
            min(item.geometry.world_frame_bounds.minimum.x_m for item in members)
            - margin_m,
            min(item.geometry.world_frame_bounds.minimum.y_m for item in members)
            - margin_m,
            max(item.geometry.world_frame_bounds.maximum.x_m for item in members)
            + margin_m,
            max(item.geometry.world_frame_bounds.maximum.y_m for item in members)
            + margin_m,
        )

    regions = (
        ResidentialRegion(
            region_id="garden.bed",
            parent_region_id="job-site",
            polygon=group_rectangle(("garden.bed",)),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=bed_material,
            use=RegionUse.BED,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.deck",
            parent_region_id="job-site",
            polygon=group_rectangle(("garden.deck", "access.rear-door-landing")),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=deck_material,
            use=RegionUse.DECK
            if deck_material is MountingSurfaceMaterial.DECKING
            else RegionUse.PATIO,
            traversable=True,
            anchor_ids=("deck.rear",),
        ),
        ResidentialRegion(
            region_id="garden.drive",
            parent_region_id="job-site",
            # A nominal drive rather than one compiled patch; a party-wall lot
            # starts east of the sampled west edge.
            polygon=clip_to_lot(0.8, 0.0, 5.8, 7.2),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=drive_material,
            use=RegionUse.DRIVE,
            traversable=True,
            anchor_ids=("drive.entry",),
        ),
        ResidentialRegion(
            region_id="garden.front-access",
            parent_region_id="job-site",
            polygon=group_rectangle(
                (
                    "terrain.entrance-path",
                    "access.entrance",
                    "garden.planter.front",
                    "garden.lightwell",
                )
            ),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=MountingSurfaceMaterial.PAVING,
            use=RegionUse.PATH,
            traversable=True,
        ),
        ResidentialRegion(
            region_id="garden.front-gate",
            parent_region_id="job-site",
            polygon=group_rectangle(("access.front-gate",)),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.SIDE,
            traversable=True,
        ),
        ResidentialRegion(
            region_id="garden.lawn",
            parent_region_id="job-site",
            polygon=group_rectangle(("garden.lawn.front",)),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.LAWN,
            traversable=True,
        ),
        ResidentialRegion(
            region_id="garden.path",
            parent_region_id="job-site",
            # The entry path follows the physical house frontage, whose
            # topology placement can move by a terrain-grid adjustment.  Its
            # ownership region must follow the compiled path rather than a
            # nominal world-frame rectangle.
            polygon=group_rectangle(
                ("terrain.entrance-path", "terrain.front-gate-path"),
                margin_m=0.1 if driveway is not None else 0.0,
            ),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=MountingSurfaceMaterial.PAVING,
            use=RegionUse.PATH,
            traversable=True,
            anchor_ids=("path.door",),
        ),
        ResidentialRegion(
            region_id="garden.rear-ground",
            parent_region_id="job-site",
            polygon=group_rectangle(
                (
                    "garden.rear-ground",
                    "garden.raised-bed",
                    "rear.shed",
                    "rear.greenhouse",
                    "rear.pergola",
                    "rear.clothesline",
                    "rear.storage-box",
                    "rear.compost-bin",
                    "rear.utility",
                )
            ),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=rear_material,
            use=RegionUse.GRAVEL,
            traversable=rear_material is not MountingSurfaceMaterial.MUD_RISK,
        ),
        ResidentialRegion(
            region_id="garden.retaining-zone",
            parent_region_id="job-site",
            polygon=group_rectangle(("garden.retaining-edge",), margin_m=0.0),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=MountingSurfaceMaterial.STONE,
            use=RegionUse.RETAINING,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.side-access",
            parent_region_id="job-site",
            polygon=group_rectangle(("access.side-passage",)),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=side_passage.material,
            use=RegionUse.SIDE,
            traversable=True,
            anchor_ids=("side.front", "side.rear"),
        ),
        *(
            (
                ResidentialRegion(
                    region_id="garden.side-gate",
                    parent_region_id="job-site",
                    polygon=group_rectangle(("access.side-gate",)),
                    vertical_extent_band=VerticalExtentBand(
                        minimum_z_m=0.0, maximum_z_m=0.0
                    ),
                    material=grass,
                    use=RegionUse.SIDE,
                    traversable=True,
                ),
            )
            if side_gate is not None
            else ()
        ),
        ResidentialRegion(
            region_id="garden.structure",
            parent_region_id="job-site",
            polygon=clip_to_lot(0.8, 7.0, 11.2, 13.6),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=MountingSurfaceMaterial.STONE,
            use=RegionUse.STRUCTURE,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="garden.water-exclusion",
            parent_region_id="job-site",
            polygon=group_rectangle(("garden.water-exclusion",)),
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.WATER_EXCLUSION,
            traversable=False,
        ),
        ResidentialRegion(
            region_id="job-site",
            polygon=topology.active_lot,
            vertical_extent_band=VerticalExtentBand(minimum_z_m=0.0, maximum_z_m=0.0),
            material=grass,
            use=RegionUse.FRONT,
            traversable=False,
        ),
    )
    tree = compile_region_tree(
        ResidentialRegionTree(
            root_region_id="job-site",
            regions=regions,
            connections=(
                DeliberateRegionConnection(
                    connection_id="garden.drive-path",
                    source_region_id="garden.drive",
                    target_region_id="garden.path",
                    source_anchor_id="drive.entry",
                    target_anchor_id="path.door",
                ),
            )
            if driveway is not None
            else (),
        )
    )

    def placement(
        semantic_id: str,
        region_id: str,
        category: GardenContentCategory,
        connection_type: GardenConnectionType = GardenConnectionType.WALKABLE,
        *,
        deliberately_blocks_access: bool = False,
    ) -> GardenPlacement:
        item = by_id[semantic_id]
        region = next(
            region for region in tree.regions if region.region_id == region_id
        )
        return GardenPlacement(
            semantic_id=semantic_id,
            region_id=region_id,
            category=category,
            placement_type=item.scene_object_type.value,
            support_material=region.material,
            connection_type=connection_type,
            deliberately_blocks_access=deliberately_blocks_access,
        )

    def placements_for_prefixes(
        prefixes: tuple[str, ...],
        region_id: str,
        category: GardenContentCategory,
    ) -> tuple[GardenPlacement, ...]:
        return tuple(
            placement(identifier, region_id, category)
            for identifier in sorted(by_id)
            if identifier.startswith(prefixes)
        )

    composition = ResidentialGardenComposition(
        regions=tree,
        placements=(
            *(
                (
                    placement(
                        "terrain.driveway",
                        "garden.drive",
                        GardenContentCategory.STRUCTURE,
                    ),
                )
                if driveway is not None
                else ()
            ),
            placement(
                "terrain.entrance-path", "garden.path", GardenContentCategory.STRUCTURE
            ),
            placement(
                "terrain.front-gate-path",
                "garden.path",
                GardenContentCategory.STRUCTURE,
            ),
            placement("garden.bed", "garden.bed", GardenContentCategory.VEGETATION),
            *placements_for_prefixes(
                ("garden.bed.edging.",),
                "garden.bed",
                GardenContentCategory.STRUCTURE,
            ),
            placement("garden.deck", "garden.deck", GardenContentCategory.STRUCTURE),
            placement(
                "access.rear-door-landing",
                "garden.deck",
                GardenContentCategory.STRUCTURE,
            ),
            *placements_for_prefixes(
                ("garden.deck.",),
                "garden.deck",
                GardenContentCategory.STRUCTURE,
            ),
            placement(
                "garden.lawn.front", "garden.lawn", GardenContentCategory.VEGETATION
            ),
            *placements_for_prefixes(
                ("access.entrance", "garden.planter.front", "garden.lightwell"),
                "garden.front-access",
                GardenContentCategory.STRUCTURE,
            ),
            placement(
                "access.front-gate",
                "garden.front-gate",
                GardenContentCategory.STRUCTURE,
            ),
            *(
                (
                    placement(
                        "access.side-gate",
                        "garden.side-gate",
                        GardenContentCategory.STRUCTURE,
                    ),
                )
                if side_gate is not None
                else ()
            ),
            *placements_for_prefixes(
                ("access.front-gate.",),
                "garden.front-gate",
                GardenContentCategory.STRUCTURE,
            ),
            *(
                placements_for_prefixes(
                    ("access.side-gate.",),
                    "garden.side-gate",
                    GardenContentCategory.STRUCTURE,
                )
                if side_gate is not None
                else ()
            ),
            *placements_for_prefixes(
                ("access.side-passage",),
                "garden.side-access",
                GardenContentCategory.STRUCTURE,
            ),
            *placements_for_prefixes(
                ("job_site_edge.",),
                "job-site",
                GardenContentCategory.STRUCTURE,
            ),
            placement(
                "garden.rear-ground",
                "garden.rear-ground",
                GardenContentCategory.EXCLUSION,
            ),
            placement(
                "garden.retaining-edge",
                "garden.retaining-zone",
                GardenContentCategory.STRUCTURE,
            ),
            placement(
                "garden.water-exclusion",
                "garden.water-exclusion",
                GardenContentCategory.EXCLUSION,
            ),
            *placements_for_prefixes(
                ("garden.water-exclusion.edge.",),
                "garden.water-exclusion",
                GardenContentCategory.EXCLUSION,
            ),
            *placements_for_prefixes(
                ("garden.raised-bed.",),
                "garden.rear-ground",
                GardenContentCategory.VEGETATION,
            ),
            placement(
                "tree.front.trunk", "garden.lawn", GardenContentCategory.VEGETATION
            ),
            *placements_for_prefixes(
                ("front.clutter.",),
                "garden.lawn",
                GardenContentCategory.CLUTTER,
            ),
            placement(
                "rear.shed", "garden.rear-ground", GardenContentCategory.STRUCTURE
            ),
            placement(
                "rear.greenhouse", "garden.rear-ground", GardenContentCategory.STRUCTURE
            ),
            placement(
                "rear.utility", "garden.rear-ground", GardenContentCategory.UTILITY
            ),
            *placements_for_prefixes(
                (
                    "rear.shed.",
                    "rear.greenhouse.",
                    "rear.pergola.",
                    "rear.clothesline.",
                    "rear.storage-box",
                    "rear.compost-bin",
                    "rear.utility.",
                ),
                "garden.rear-ground",
                GardenContentCategory.STRUCTURE,
            ),
            placement("clutter.1", "garden.rear-ground", GardenContentCategory.CLUTTER),
        ),
    )
    composition.validate_placement_ownership()
    return composition
