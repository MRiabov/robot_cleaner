"""O6 side, rear, and backyard scene object assemblies."""

from __future__ import annotations

from math import cos, radians, tan

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    Point2D,
    Polygon2D,
    Vec3,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.construction.rear_garden import (
    REAR_GROUND_EDGE_M,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_MINIMUM_STRUCTURAL_ACCESS_WIDTH_M = 1.05
_GREENHOUSE_EAVE_HEIGHT_M = 1.75
_GREENHOUSE_ROOF_PITCH_DEG = 25.0
_GREENHOUSE_ROOF_OVERHANG_M = 0.06
_GREENHOUSE_MEMBER_M = 0.07
_REAR_DRESS_CLEARANCE_M = 0.30
_WATER_EXCLUSION_SIZE_X_M = 1.8
_WATER_EXCLUSION_SIZE_Y_M = 1.8


def has_attached_west(objects: list[SceneObject]) -> bool:
    """Return whether the subject house shares its west wall with a neighbour."""
    return any(item.semantic_id == "house.party-wall.west" for item in objects)


def build_backyard_objects(
    objects: list[SceneObject],
    topology: ResidentialJobSiteTopology,
    *,
    seed: int,
) -> tuple[SceneObject, ...]:
    """Build O6 assemblies and seeded physical access outcomes."""
    by_id = {item.semantic_id: item for item in objects}
    house = _box(by_id, "house.main")
    deck = _box(by_id, "garden.deck")
    rear_ground = _box(by_id, "garden.rear-ground")
    shed = _box(by_id, "rear.shed")
    greenhouse = _box(by_id, "rear.greenhouse")
    utility = _box(by_id, "rear.utility")
    result: list[SceneObject] = []
    result.extend(
        _side_passage(topology, house, seed, attached_west=has_attached_west(objects))
    )
    result.extend(_rear_fence(topology, seed))
    result.extend(_deck_or_patio(deck, seed))
    result.extend(_shed_assembly(shed))
    result.extend(_greenhouse_assembly(greenhouse))
    attachment = _rear_attachment_bounds_m(objects)
    # The raised beds are placed before the pergola so the pergola can stand in
    # the space they leave.  The rear tree is not built until the vegetation
    # pass, but its fixed position is derived from the topology, so reserve it
    # here as well.
    result.extend(_raised_beds(rear_ground, seed))
    tree_x_m = topology.lot_origin.x_m + 8.5 - topology.house_translation.x_m
    tree_y_m = topology.lot_origin.y_m + 18.0 - topology.house_translation.y_m
    obstacles = tuple(item.geometry.world_frame_bounds for item in result) + (
        *((attachment,) if attachment is not None else ()),
        Bounds3D(
            minimum=Vec3(x_m=tree_x_m - 0.9, y_m=tree_y_m - 0.9, z_m=0.0),
            maximum=Vec3(x_m=tree_x_m + 0.9, y_m=tree_y_m + 0.9, z_m=3.0),
        ),
    )
    result.extend(_pergola(rear_ground, seed, attachment, obstacles))
    result.extend(_clothesline(rear_ground, attachment))
    result.extend(_storage_and_compost(rear_ground, shed, seed))
    result.extend(_utility_assembly(utility))
    result.extend(_water_exclusion(greenhouse))
    return tuple(result)


def _rear_fence(
    topology: ResidentialJobSiteTopology, seed: int
) -> tuple[SceneObject, ...]:
    """Close the property owner's garden with grounded, variable-height timber panels."""
    lot_min_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    lot_max_x_m = lot_min_x_m + topology.lot_width_m
    rear_y_m = (
        topology.lot_origin.y_m
        - topology.house_translation.y_m
        + topology.lot_depth_m
        - 0.06
    )
    height_m = 1.65 + 0.12 * (seed % 3)
    post_width_m = 0.12
    panel_count = max(3, round(topology.lot_width_m / 1.8))
    bay_width_m = topology.lot_width_m / panel_count
    objects: list[SceneObject] = []
    for index in range(panel_count):
        panel_width_m = max(bay_width_m - post_width_m, 0.40)
        objects.append(
            _scene_object(
                f"job_site_edge.rear.fence.panel.{index + 1}",
                SceneObjectType.FENCE,
                InteractionRole.STATIC_COLLIDABLE,
                lot_min_x_m + (index + 0.5) * bay_width_m,
                rear_y_m,
                height_m / 2.0,
                panel_width_m,
                0.10,
                height_m,
                MountingSurfaceMaterial.TIMBER,
                "property_owner",
                tags=(
                    "job_site_edge",
                    "rear-job_site_edge",
                    "timber-panel",
                    f"height-variant:{seed % 3}",
                ),
            )
        )
    for index in range(panel_count + 1):
        post_x_m = min(
            max(
                lot_min_x_m + index * bay_width_m,
                lot_min_x_m + post_width_m / 2.0,
            ),
            lot_max_x_m - post_width_m / 2.0,
        )
        objects.append(
            _scene_object(
                f"job_site_edge.rear.fence.post.{index + 1}",
                SceneObjectType.FENCE,
                InteractionRole.STATIC_COLLIDABLE,
                post_x_m,
                rear_y_m,
                (height_m + 0.10) / 2.0,
                post_width_m,
                0.14,
                height_m + 0.10,
                MountingSurfaceMaterial.TIMBER,
                "property_owner",
                tags=("job_site_edge", "rear-job_site_edge", "fence-post"),
            )
        )
    return tuple(objects)


def water_exclusion_no_go(objects: tuple[SceneObject, ...]) -> Polygon2D:
    """Return the protected O6 water envelope with a conservative chassis buffer."""
    bounds = next(
        item for item in objects if item.semantic_id == "garden.water-exclusion"
    ).geometry.world_frame_bounds
    return Polygon2D(
        vertices=(
            Point2D(x_m=bounds.minimum.x_m - 0.2, y_m=bounds.minimum.y_m - 0.2),
            Point2D(x_m=bounds.maximum.x_m + 0.2, y_m=bounds.minimum.y_m - 0.2),
            Point2D(x_m=bounds.maximum.x_m + 0.2, y_m=bounds.maximum.y_m + 0.2),
            Point2D(x_m=bounds.minimum.x_m - 0.2, y_m=bounds.maximum.y_m + 0.2),
        )
    )


def _side_passage(
    topology: ResidentialJobSiteTopology,
    house: BoxGeometry,
    seed: int,
    *,
    attached_west: bool,
) -> tuple[SceneObject, ...]:
    local_lot_min_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    local_lot_max_x_m = local_lot_min_x_m + topology.lot_width_m
    west_width_m = house.world_frame_bounds.minimum.x_m - local_lot_min_x_m
    east_width_m = local_lot_max_x_m - house.world_frame_bounds.maximum.x_m
    candidates = sorted(
        (("west", west_width_m), ("east", east_width_m)),
        key=lambda item: (-item[1], item[0]),
    )
    # An attached house shares its west wall with the adjoining house.  The
    # strip west of the house is the neighbour's footprint, not a side passage,
    # even when the lot polygon still includes it.
    if attached_west:
        candidates = [item for item in candidates if item[0] != "west"]
    viable = tuple(
        item
        for item in candidates
        if _usable_passage_width(item[1]) >= _MINIMUM_STRUCTURAL_ACCESS_WIDTH_M
    )
    selected = viable if viable else (candidates[0],)
    result: list[SceneObject] = []
    for index, (side, measured_clearance_m) in enumerate(selected):
        result.extend(
            _side_passage_on_side(
                topology,
                house,
                seed,
                side=side,
                measured_clearance_m=max(measured_clearance_m, 0.0),
                suffix="" if index == 0 else ".secondary",
                structurally_usable=bool(viable),
                apply_seeded_obstacle=index == 0,
            )
        )
    return tuple(result)


def _usable_passage_width(measured_clearance_m: float) -> float:
    return max(measured_clearance_m - 0.22, measured_clearance_m * 0.5)


def _side_passage_on_side(
    topology: ResidentialJobSiteTopology,
    house: BoxGeometry,
    seed: int,
    *,
    side: str,
    measured_clearance_m: float,
    suffix: str,
    structurally_usable: bool,
    apply_seeded_obstacle: bool,
) -> tuple[SceneObject, ...]:
    local_lot_min_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    local_lot_max_x_m = local_lot_min_x_m + topology.lot_width_m
    use_west = side == "west"
    # A flush party-wall condition still needs a small, inspectable blocked
    # envelope.  Keep that envelope inside the lot; its 0.04 m usable strip is
    # deliberately far below robot clearance and therefore cannot become a
    # false executable route.
    corridor_width_m = max(measured_clearance_m, 0.08)
    corridor_x_m = (
        local_lot_min_x_m + corridor_width_m / 2.0 + 0.11
        if use_west
        else local_lot_max_x_m - corridor_width_m / 2.0 - 0.11
    )
    front_y_m = house.world_frame_bounds.minimum.y_m - 0.3
    rear_y_m = house.world_frame_bounds.maximum.y_m + 1.0
    # Keep the physical passage inside the measured lot/house clearance even
    # when that clearance is too narrow for the robot.  The earlier 0.42 m
    # floor fabricated geometry outside narrow lots instead of recording the
    # intended blocked access outcome.
    natural_width_m = _usable_passage_width(corridor_width_m)
    usable_width_m = min(natural_width_m, 1.25) if seed % 4 == 1 else natural_width_m
    result: list[SceneObject] = [
        _scene_object(
            f"access.side-passage{suffix}",
            SceneObjectType.PATH,
            InteractionRole.STATIC_COLLIDABLE,
            corridor_x_m,
            (front_y_m + rear_y_m) / 2.0,
            0.035,
            usable_width_m,
            rear_y_m - front_y_m,
            0.07,
            MountingSurfaceMaterial.PAVING
            if seed % 2 == 0
            else MountingSurfaceMaterial.GRAVEL_COMPACT,
            "property_owner",
            tags=(
                "side-access",
                "west" if use_west else "east",
                "structural-backyard-access"
                if structurally_usable
                else "blocked-strip-detail",
                f"access-variant:{seed % 4}",
            ),
        )
    ]
    # A wall-mounted cabinet narrows a passage that exists.  On a flush
    # party-wall lot the strip is a 0.04 m blocked envelope that the house
    # overhangs, so a cabinet hung on the house wall would stand outside the
    # strip the garden owns.  The strip already records the blocked outcome.
    if apply_seeded_obstacle and structurally_usable and seed % 4 in {2, 3}:
        protrusion_depth_m = (
            max(usable_width_m - 0.9, 0.08) if seed % 4 == 2 else usable_width_m * 0.9
        )
        protrusion_x_m = (
            house.world_frame_bounds.minimum.x_m - protrusion_depth_m / 2.0
            if use_west
            else house.world_frame_bounds.maximum.x_m + protrusion_depth_m / 2.0
        )
        result.append(
            _scene_object(
                f"access.side-passage{suffix}.protrusion",
                SceneObjectType.UTILITY,
                InteractionRole.STATIC_COLLIDABLE,
                protrusion_x_m,
                house.center_y_m + 0.5,
                0.55,
                protrusion_depth_m,
                0.38,
                1.1,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                protected=True,
                tags=(
                    "side-access-protrusion",
                    "wall-mounted-utility-cabinet",
                    "adjacent-support:house.main",
                    "deliberate-blocker" if seed % 4 == 3 else "narrowing",
                ),
            )
        )
    if apply_seeded_obstacle and seed % 6 == 5:
        result.append(
            _scene_object(
                f"access.side-passage{suffix}.split-level-step",
                SceneObjectType.STEP,
                InteractionRole.STATIC_COLLIDABLE,
                corridor_x_m,
                rear_y_m - 0.8,
                0.12,
                usable_width_m,
                0.45,
                0.24,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                tags=("side-access", "split-level", "non-drivable"),
            )
        )
    return tuple(result)


def _deck_or_patio(deck: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    result: list[SceneObject] = []
    if seed % 3 == 0:
        slat_count = 9
        for index in range(slat_count):
            result.append(
                _scene_object(
                    f"garden.deck.board.{index + 1}",
                    SceneObjectType.PATIO,
                    InteractionRole.STATIC_COLLIDABLE,
                    deck.world_frame_bounds.minimum.x_m
                    + (index + 0.5) * deck.size_x_m / slat_count,
                    deck.center_y_m,
                    deck.world_frame_bounds.maximum.z_m + 0.018,
                    max(deck.size_x_m / slat_count - 0.018, 0.08),
                    deck.size_y_m,
                    0.036,
                    MountingSurfaceMaterial.DECKING,
                    "property_owner",
                    parent_id="garden.deck",
                    tags=("deck-board", "physical-joint"),
                )
            )
    else:
        slab_count = 6
        for index in range(slab_count):
            column = index % 3
            row = index // 3
            result.append(
                _scene_object(
                    f"garden.deck.paving-slab.{index + 1}",
                    SceneObjectType.PATIO,
                    InteractionRole.STATIC_COLLIDABLE,
                    deck.world_frame_bounds.minimum.x_m
                    + (column + 0.5) * deck.size_x_m / 3,
                    deck.world_frame_bounds.minimum.y_m
                    + (row + 0.5) * deck.size_y_m / 2,
                    deck.world_frame_bounds.maximum.z_m + 0.015,
                    deck.size_x_m / 3 - 0.025,
                    deck.size_y_m / 2 - 0.025,
                    0.03,
                    MountingSurfaceMaterial.PAVING,
                    "property_owner",
                    parent_id="garden.deck",
                    tags=("patio-slab", "physical-joint"),
                )
            )
    result.append(
        _scene_object(
            "garden.deck.access-step",
            SceneObjectType.STEP,
            InteractionRole.STATIC_COLLIDABLE,
            deck.center_x_m,
            deck.world_frame_bounds.minimum.y_m - 0.22,
            deck.world_frame_bounds.maximum.z_m / 2.0,
            1.25,
            0.44,
            max(deck.world_frame_bounds.maximum.z_m, 0.08),
            MountingSurfaceMaterial.STONE,
            "property_owner",
            parent_id="garden.deck",
            tags=("rear-access", "deck-step"),
        )
    )
    return tuple(result)


def _shed_assembly(shed: BoxGeometry) -> tuple[SceneObject, ...]:
    width_m, depth_m = shed.size_x_m, shed.size_y_m
    wall_height_m = 1.9
    base_z_m = shed.world_frame_bounds.maximum.z_m
    result: list[SceneObject] = []
    for side, x_m, y_m, size_x_m, size_y_m in (
        ("front", shed.center_x_m, shed.world_frame_bounds.minimum.y_m, width_m, 0.09),
        ("rear", shed.center_x_m, shed.world_frame_bounds.maximum.y_m, width_m, 0.09),
        ("west", shed.world_frame_bounds.minimum.x_m, shed.center_y_m, 0.09, depth_m),
        ("east", shed.world_frame_bounds.maximum.x_m, shed.center_y_m, 0.09, depth_m),
    ):
        result.append(
            _scene_object(
                f"rear.shed.wall.{side}",
                SceneObjectType.SHED,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                base_z_m + wall_height_m / 2.0,
                size_x_m,
                size_y_m,
                wall_height_m,
                MountingSurfaceMaterial.TIMBER,
                "property_owner",
                parent_id="rear.shed",
                tags=("outbuilding", "shed-wall", side),
            )
        )
    result.append(
        _scene_object(
            "rear.shed.door",
            SceneObjectType.DOOR,
            InteractionRole.STATIC_COLLIDABLE,
            shed.center_x_m,
            shed.world_frame_bounds.minimum.y_m - 0.055,
            base_z_m + 0.85,
            width_m * 0.48,
            0.06,
            1.7,
            MountingSurfaceMaterial.TIMBER,
            "property_owner",
            parent_id="rear.shed",
            tags=("outbuilding-door", "non-target"),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        result.append(
            _scene_object(
                f"rear.shed.roof.{side}",
                SceneObjectType.ROOF,
                InteractionRole.STATIC_COLLIDABLE,
                shed.center_x_m + direction * width_m * 0.245,
                shed.center_y_m,
                base_z_m + wall_height_m + 0.22,
                width_m * 0.58,
                depth_m + 0.28,
                0.11,
                MountingSurfaceMaterial.SLATE,
                "property_owner",
                parent_id="rear.shed",
                protected=True,
                tags=("outbuilding", "pitched-roof", side),
                pitch_deg=direction * 24.0,
            )
        )
    return tuple(result)


def _greenhouse_assembly(greenhouse: BoxGeometry) -> tuple[SceneObject, ...]:
    """Frame and glaze one lean-to ridged greenhouse, base to ridge.

    Glass alone reads as an open tub: a 45 %-opacity pane has no edge, so a
    reviewer cannot tell a glazed roof from a missing one, and nothing closes the
    joint at the ridge, the eaves, or the skirt. Every pane therefore sits in a
    metal member: the walls run from the base to the eave and stop there, the two
    roof panes run eave to ridge, and each joint carries a member that covers it.
    """
    base_z_m = greenhouse.world_frame_bounds.maximum.z_m
    eave_z_m = base_z_m + _GREENHOUSE_EAVE_HEIGHT_M
    rise_m = greenhouse.size_x_m / 2.0 * tan(radians(_GREENHOUSE_ROOF_PITCH_DEG))
    slope_m = greenhouse.size_x_m / 2.0 / cos(radians(_GREENHOUSE_ROOF_PITCH_DEG))
    result: list[SceneObject] = []
    corners = (
        (
            "south-west",
            greenhouse.world_frame_bounds.minimum.x_m,
            greenhouse.world_frame_bounds.minimum.y_m,
        ),
        (
            "south-east",
            greenhouse.world_frame_bounds.maximum.x_m,
            greenhouse.world_frame_bounds.minimum.y_m,
        ),
        (
            "north-west",
            greenhouse.world_frame_bounds.minimum.x_m,
            greenhouse.world_frame_bounds.maximum.y_m,
        ),
        (
            "north-east",
            greenhouse.world_frame_bounds.maximum.x_m,
            greenhouse.world_frame_bounds.maximum.y_m,
        ),
    )
    wall_height_m = eave_z_m - base_z_m
    for name, x_m, y_m in corners:
        result.append(
            _scene_object(
                f"rear.greenhouse.frame.post.{name}",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                base_z_m + wall_height_m / 2.0,
                0.055,
                0.055,
                wall_height_m,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="rear.greenhouse",
                protected=True,
                tags=("greenhouse-frame", name),
            )
        )
    # The glazing runs the full storey and starts on the base: a pane that stops
    # short of the eave leaves a slot under the roof, and one that starts above
    # the base leaves an open skirt.
    for side, x_m, y_m, size_x_m, size_y_m in (
        (
            "west",
            greenhouse.world_frame_bounds.minimum.x_m,
            greenhouse.center_y_m,
            0.035,
            greenhouse.size_y_m,
        ),
        (
            "east",
            greenhouse.world_frame_bounds.maximum.x_m,
            greenhouse.center_y_m,
            0.035,
            greenhouse.size_y_m,
        ),
        (
            "front",
            greenhouse.center_x_m,
            greenhouse.world_frame_bounds.minimum.y_m,
            greenhouse.size_x_m,
            0.035,
        ),
        (
            "rear",
            greenhouse.center_x_m,
            greenhouse.world_frame_bounds.maximum.y_m,
            greenhouse.size_x_m,
            0.035,
        ),
    ):
        result.append(
            _scene_object(
                f"rear.greenhouse.glazing.{side}",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                base_z_m + wall_height_m / 2.0,
                size_x_m,
                size_y_m,
                wall_height_m,
                None,
                "property_owner",
                parent_id="rear.greenhouse",
                protected=True,
                reachable=False,
                tags=("greenhouse-glazing", "non-target", side),
            )
        )
    for member, side, x_m, y_m, size_x_m, size_y_m in (
        (
            "eave.west",
            "west",
            greenhouse.world_frame_bounds.minimum.x_m,
            greenhouse.center_y_m,
            _GREENHOUSE_MEMBER_M,
            greenhouse.size_y_m + _GREENHOUSE_MEMBER_M,
        ),
        (
            "eave.east",
            "east",
            greenhouse.world_frame_bounds.maximum.x_m,
            greenhouse.center_y_m,
            _GREENHOUSE_MEMBER_M,
            greenhouse.size_y_m + _GREENHOUSE_MEMBER_M,
        ),
        (
            "wall-plate.front",
            "front",
            greenhouse.center_x_m,
            greenhouse.world_frame_bounds.minimum.y_m,
            greenhouse.size_x_m + _GREENHOUSE_MEMBER_M,
            _GREENHOUSE_MEMBER_M,
        ),
        (
            "wall-plate.rear",
            "rear",
            greenhouse.center_x_m,
            greenhouse.world_frame_bounds.maximum.y_m,
            greenhouse.size_x_m + _GREENHOUSE_MEMBER_M,
            _GREENHOUSE_MEMBER_M,
        ),
    ):
        result.append(
            _scene_object(
                f"rear.greenhouse.frame.{member}",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                eave_z_m,
                size_x_m,
                size_y_m,
                _GREENHOUSE_MEMBER_M,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="rear.greenhouse",
                protected=True,
                tags=("greenhouse-frame", "eave-member", side),
            )
        )
    result.append(
        _scene_object(
            "rear.greenhouse.frame.ridge",
            SceneObjectType.GREENHOUSE,
            InteractionRole.STATIC_COLLIDABLE,
            greenhouse.center_x_m,
            greenhouse.center_y_m,
            eave_z_m + rise_m,
            _GREENHOUSE_MEMBER_M * 1.6,
            greenhouse.size_y_m + _GREENHOUSE_MEMBER_M,
            _GREENHOUSE_MEMBER_M,
            MountingSurfaceMaterial.METAL,
            "property_owner",
            parent_id="rear.greenhouse",
            protected=True,
            tags=("greenhouse-frame", "ridge-member"),
        )
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        result.append(
            _scene_object(
                f"rear.greenhouse.roof.{side}",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                greenhouse.center_x_m
                + direction * slope_m / 2.0 * cos(radians(_GREENHOUSE_ROOF_PITCH_DEG)),
                greenhouse.center_y_m,
                eave_z_m + rise_m / 2.0,
                slope_m,
                greenhouse.size_y_m + _GREENHOUSE_ROOF_OVERHANG_M,
                0.035,
                None,
                "property_owner",
                parent_id="rear.greenhouse",
                protected=True,
                tags=("greenhouse-glazing", "pitched-roof", side),
                pitch_deg=direction * _GREENHOUSE_ROOF_PITCH_DEG,
            )
        )
        # One glazing bar per slope splits the roof into readable panes and gives
        # an edge-on pane something to sit against.
        result.append(
            _scene_object(
                f"rear.greenhouse.frame.roof-bar.{side}",
                SceneObjectType.GREENHOUSE,
                InteractionRole.STATIC_COLLIDABLE,
                greenhouse.center_x_m
                + direction * slope_m / 2.0 * cos(radians(_GREENHOUSE_ROOF_PITCH_DEG)),
                greenhouse.center_y_m,
                eave_z_m + rise_m / 2.0 + _GREENHOUSE_MEMBER_M / 2.0,
                _GREENHOUSE_MEMBER_M,
                greenhouse.size_y_m + _GREENHOUSE_ROOF_OVERHANG_M,
                _GREENHOUSE_MEMBER_M,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="rear.greenhouse",
                protected=True,
                tags=("greenhouse-frame", "roof-bar", side),
                pitch_deg=direction * _GREENHOUSE_ROOF_PITCH_DEG,
            )
        )
    return tuple(result)


def _rear_attachment_bounds_m(objects: list[SceneObject]) -> Bounds3D | None:
    """Return the plan bounds of the rear structures already standing in the garden.

    The rear extension is attached to the house before the garden dress is
    placed, and a profile may attach a conservatory in front of it. Both stand on
    the rear ground, so the dress has to know they are there.
    """
    members = [
        item.geometry.world_frame_bounds
        for item in objects
        if item.semantic_id in {"rear.extension", "house.conservatory.foundation"}
    ]
    if not members:
        return None
    return Bounds3D(
        minimum=Vec3(
            x_m=min(bounds.minimum.x_m for bounds in members),
            y_m=min(bounds.minimum.y_m for bounds in members),
            z_m=min(bounds.minimum.z_m for bounds in members),
        ),
        maximum=Vec3(
            x_m=max(bounds.maximum.x_m for bounds in members),
            y_m=max(bounds.maximum.y_m for bounds in members),
            z_m=max(bounds.maximum.z_m for bounds in members),
        ),
    )


def _dress_centre_y_m(
    rear_ground: BoxGeometry,
    attachment: Bounds3D | None,
    *,
    minimum_x_m: float,
    maximum_x_m: float,
    depth_m: float,
    default_centre_y_m: float,
    clearance_m: float = _REAR_DRESS_CLEARANCE_M,
) -> float | None:
    """Return where a rear dress assembly can stand, or None when it cannot fit.

    An assembly that reaches the attachment's lateral span moves out past it
    with a clearance; the garden's own edge bounds how far it may go. Plain
    offset placement put the pergola half inside the rear extension and its
    rafters, and the clothesline's wires, straight through a glazed
    conservatory's walls.
    """
    if (
        attachment is None
        or maximum_x_m <= attachment.minimum.x_m
        or minimum_x_m >= attachment.maximum.x_m
    ):
        return default_centre_y_m
    placement_start_y_m = attachment.maximum.y_m + clearance_m + depth_m / 2.0
    if (
        placement_start_y_m + depth_m / 2.0
        > rear_ground.world_frame_bounds.maximum.y_m - REAR_GROUND_EDGE_M
    ):
        return None
    return placement_start_y_m


def _pergola(
    rear_ground: BoxGeometry,
    seed: int,
    attachment: Bounds3D | None,
    obstacles: tuple[Bounds3D, ...],
) -> tuple[SceneObject, ...]:
    """Place an open pergola in clear ground, or omit it when nothing fits.

    The old fixed offset put the pergola through the raised beds and the rear
    tree.  Try a few plausible sizes at the drawn centre, then move it aside
    until none of its posts or rafters meets a built footprint.
    """
    height_m = 2.25
    ground = rear_ground.world_frame_bounds
    default_centre_x_m = rear_ground.center_x_m + 0.1
    default_centre_y_m = max(
        ground.minimum.y_m + 1.15,
        (attachment.maximum.y_m + _REAR_DRESS_CLEARANCE_M + 1.15)
        if attachment is not None
        else ground.minimum.y_m + 1.15,
    )
    sizes = ((2.8, 1.8), (2.8, 1.4), (2.1, 1.4), (2.1, 1.2))
    x_offsets = (0.0, -0.3, 0.3, -0.6, 0.6, -0.9, 0.9, -1.2, 1.2)

    def clear(
        centre_x_m: float, centre_y_m: float, width_m: float, depth_m: float
    ) -> bool:
        half_x_m = width_m / 2.0 + 0.05
        half_y_m = depth_m / 2.0 + 0.05
        return all(
            centre_x_m + half_x_m <= obstacle.minimum.x_m
            or centre_x_m - half_x_m >= obstacle.maximum.x_m
            or centre_y_m + half_y_m <= obstacle.minimum.y_m
            or centre_y_m - half_y_m >= obstacle.maximum.y_m
            for obstacle in obstacles
        )

    placement: tuple[float, float, float, float] | None = None
    for width_m, depth_m in sizes:
        minimum_x_m = ground.minimum.x_m + width_m / 2.0 + 0.1
        maximum_x_m = ground.maximum.x_m - width_m / 2.0 - 0.1
        minimum_y_m = ground.minimum.y_m + depth_m / 2.0 + 0.1
        maximum_y_m = ground.maximum.y_m - depth_m / 2.0 - 0.1
        if minimum_x_m > maximum_x_m or minimum_y_m > maximum_y_m:
            continue
        start_y_m = min(max(default_centre_y_m, minimum_y_m), maximum_y_m)
        y_candidates = [start_y_m]
        step_m = 0.1
        while start_y_m + step_m <= maximum_y_m + 1.0e-9:
            y_candidates.append(start_y_m + step_m)
            step_m += 0.1
        step_m = 0.1
        while start_y_m - step_m >= minimum_y_m - 1.0e-9:
            y_candidates.append(start_y_m - step_m)
            step_m += 0.1
        for centre_y_m in y_candidates:
            for offset_m in x_offsets:
                centre_x_m = min(
                    max(default_centre_x_m + offset_m, minimum_x_m), maximum_x_m
                )
                if clear(centre_x_m, centre_y_m, width_m, depth_m):
                    placement = (centre_x_m, centre_y_m, width_m, depth_m)
                    break
            if placement is not None:
                break
        if placement is not None:
            break
    if placement is None:
        return ()
    centre_x_m, centre_y_m, width_m, depth_m = placement
    result: list[SceneObject] = []
    for name, x_sign, y_sign in (
        ("south-west", -1.0, -1.0),
        ("south-east", 1.0, -1.0),
        ("north-west", -1.0, 1.0),
        ("north-east", 1.0, 1.0),
    ):
        result.append(
            _scene_object(
                f"rear.pergola.post.{name}",
                SceneObjectType.PERGOLA,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m + x_sign * width_m / 2.0,
                centre_y_m + y_sign * depth_m / 2.0,
                height_m / 2.0,
                0.12,
                0.12,
                height_m,
                MountingSurfaceMaterial.TIMBER,
                "property_owner",
                protected=True,
                tags=("pergola", "overhead", name),
            )
        )
    for index in range(5):
        result.append(
            _scene_object(
                f"rear.pergola.rafter.{index + 1}",
                SceneObjectType.PERGOLA,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m - width_m / 2.0 + index * width_m / 4.0,
                centre_y_m,
                height_m,
                0.1,
                depth_m + 0.25,
                0.14,
                MountingSurfaceMaterial.TIMBER,
                "property_owner",
                protected=True,
                tags=("pergola", "overhead", "mast-exclusion"),
            )
        )
    return tuple(result)


def _raised_beds(rear_ground: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    result: list[SceneObject] = []
    for index in range(2):
        centre_x_m = rear_ground.world_frame_bounds.minimum.x_m + 3.5 + index * 2.0
        centre_y_m = rear_ground.world_frame_bounds.maximum.y_m - 0.65
        width_m = 1.45 + ((seed + index) % 2) * 0.25
        result.append(
            _scene_object(
                f"garden.raised-bed.{index + 1}",
                SceneObjectType.RAISED_BED,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m,
                centre_y_m,
                0.24,
                width_m,
                0.9,
                0.48,
                MountingSurfaceMaterial.SOIL,
                "property_owner",
                protected=True,
                tags=("raised-bed", "rear-garden"),
            )
        )
        for side, x_m, y_m, size_x_m, size_y_m in (
            ("west", centre_x_m - width_m / 2.0, centre_y_m, 0.1, 0.9),
            ("east", centre_x_m + width_m / 2.0, centre_y_m, 0.1, 0.9),
            ("front", centre_x_m, centre_y_m - 0.45, width_m, 0.1),
            ("rear", centre_x_m, centre_y_m + 0.45, width_m, 0.1),
        ):
            result.append(
                _scene_object(
                    f"garden.raised-bed.{index + 1}.wall.{side}",
                    SceneObjectType.RAISED_BED,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    y_m,
                    0.27,
                    size_x_m,
                    size_y_m,
                    0.54,
                    MountingSurfaceMaterial.TIMBER,
                    "property_owner",
                    parent_id=f"garden.raised-bed.{index + 1}",
                    protected=True,
                    tags=("raised-bed", "retaining", side),
                )
            )
    return tuple(result)


def _clothesline(
    rear_ground: BoxGeometry,
    attachment: Bounds3D | None,
) -> tuple[SceneObject, ...]:
    x_west_m = rear_ground.center_x_m - 2.1
    x_east_m = rear_ground.center_x_m + 2.1
    placed_y_m = _dress_centre_y_m(
        rear_ground,
        attachment,
        minimum_x_m=x_west_m,
        maximum_x_m=x_east_m,
        depth_m=0.30,
        default_centre_y_m=rear_ground.center_y_m + 0.25,
        # A line you can walk up to, not one hung against the glass.
        clearance_m=_REAR_DRESS_CLEARANCE_M * 2.0,
    )
    if placed_y_m is None:
        return ()
    y_m = placed_y_m
    result: list[SceneObject] = []
    for side, x_m in (("west", x_west_m), ("east", x_east_m)):
        result.append(
            _scene_object(
                f"rear.clothesline.post.{side}",
                SceneObjectType.CLOTHESLINE,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                1.15,
                0.07,
                0.07,
                2.3,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                protected=True,
                tags=("clothesline", "overhead", side),
            )
        )
    for index in range(3):
        result.append(
            _scene_object(
                f"rear.clothesline.line.{index + 1}",
                SceneObjectType.CLOTHESLINE,
                InteractionRole.STATIC_COLLIDABLE,
                (x_west_m + x_east_m) / 2.0,
                y_m + (index - 1) * 0.14,
                2.15,
                x_east_m - x_west_m,
                0.018,
                0.018,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                protected=True,
                tags=("clothesline", "overhead", "mast-exclusion"),
            )
        )
    return tuple(result)


def _storage_and_compost(
    rear_ground: BoxGeometry, shed: BoxGeometry, seed: int
) -> tuple[SceneObject, ...]:
    """Place the stores in the first clear placement strip the structures leave.

    The storage box used to sit at a fixed rear-ground offset that ran through
    the shed's rear wall. It now starts one clearance behind that wall and only
    falls back towards the yard edge when the garden is too shallow to hold it.
    """
    storage_size_y_m = 0.65
    rear_ground_bounds = rear_ground.world_frame_bounds
    storage_centre_y_m = min(
        shed.world_frame_bounds.maximum.y_m
        + _REAR_DRESS_CLEARANCE_M
        + storage_size_y_m / 2.0,
        rear_ground_bounds.maximum.y_m - 0.1 - storage_size_y_m / 2.0,
    )
    return (
        _scene_object(
            "rear.storage-box",
            SceneObjectType.STORAGE,
            InteractionRole.STATIC_COLLIDABLE,
            rear_ground_bounds.minimum.x_m + 0.8,
            storage_centre_y_m,
            0.42,
            1.1,
            storage_size_y_m,
            0.84,
            MountingSurfaceMaterial.TIMBER,
            "property_owner",
            protected=True,
            tags=("rear-storage", f"seed-variant:{seed % 3}"),
        ),
        _scene_object(
            "rear.compost-bin",
            SceneObjectType.COMPOST,
            InteractionRole.STATIC_COLLIDABLE,
            rear_ground_bounds.maximum.x_m - 0.75,
            rear_ground_bounds.maximum.y_m - 0.55,
            0.5,
            0.8,
            0.8,
            1.0,
            MountingSurfaceMaterial.TIMBER,
            "property_owner",
            protected=True,
            tags=("compost", "rear-storage"),
        ),
    )


def _utility_assembly(utility: BoxGeometry) -> tuple[SceneObject, ...]:
    return (
        _scene_object(
            "rear.utility.meter-face",
            SceneObjectType.UTILITY,
            InteractionRole.STATIC_COLLIDABLE,
            utility.center_x_m,
            utility.world_frame_bounds.minimum.y_m - 0.03,
            utility.center_z_m + 0.16,
            utility.size_x_m * 0.72,
            0.04,
            utility.size_z_m * 0.42,
            MountingSurfaceMaterial.METAL,
            "property_owner",
            parent_id="rear.utility",
            protected=True,
            tags=("utility-meter", "fixed-fixture"),
        ),
        _scene_object(
            "rear.utility.tap",
            SceneObjectType.WATER_SOURCE,
            InteractionRole.STATIC_COLLIDABLE,
            utility.center_x_m + 0.22,
            utility.world_frame_bounds.minimum.y_m - 0.12,
            0.68,
            0.12,
            0.18,
            0.12,
            MountingSurfaceMaterial.METAL,
            "property_owner",
            parent_id="rear.utility",
            protected=True,
            tags=("water-source", "tap", "hose-anchor"),
        ),
        _scene_object(
            "rear.utility.hose-source-anchor",
            SceneObjectType.WATER_SOURCE,
            InteractionRole.STATIC_COLLIDABLE,
            utility.center_x_m + 0.22,
            utility.world_frame_bounds.minimum.y_m - 0.15,
            0.52,
            0.1,
            0.1,
            0.1,
            MountingSurfaceMaterial.METAL,
            "property_owner",
            parent_id="rear.utility",
            protected=True,
            tags=("water-source", "hose-anchor", "connectivity-not-proven"),
        ),
    )


def _water_exclusion(greenhouse: BoxGeometry) -> tuple[SceneObject, ...]:
    """Build the protected water region behind the greenhouse and its edges.

    It is a refused region, not a finish: the fixed offset that put it under the
    greenhouse let the stone rim and the grass pad show through the glazing.
    Behind the greenhouse is the first clear placement strip the rear structures
    leave free at every sampled garden depth.
    """
    greenhouse_bounds = greenhouse.world_frame_bounds
    centre_y_m = (
        greenhouse_bounds.maximum.y_m
        + _REAR_DRESS_CLEARANCE_M
        + _WATER_EXCLUSION_SIZE_Y_M / 2.0
    )
    water = _scene_object(
        "garden.water-exclusion",
        SceneObjectType.WATER_EXCLUSION,
        InteractionRole.STATIC_COLLIDABLE,
        greenhouse.center_x_m,
        centre_y_m,
        0.02,
        _WATER_EXCLUSION_SIZE_X_M,
        _WATER_EXCLUSION_SIZE_Y_M,
        0.04,
        MountingSurfaceMaterial.GRASS,
        "property_owner",
        protected=True,
        tags=("garden-region", "water-exclusion"),
    )
    bounds = water.geometry.world_frame_bounds
    result: list[SceneObject] = [water]
    for side, x_m, y_m, size_x_m, size_y_m in (
        ("west", bounds.minimum.x_m, centre_y_m, 0.12, _WATER_EXCLUSION_SIZE_Y_M),
        ("east", bounds.maximum.x_m, centre_y_m, 0.12, _WATER_EXCLUSION_SIZE_Y_M),
        (
            "front",
            greenhouse.center_x_m,
            bounds.minimum.y_m,
            _WATER_EXCLUSION_SIZE_X_M,
            0.12,
        ),
        (
            "rear",
            greenhouse.center_x_m,
            bounds.maximum.y_m,
            _WATER_EXCLUSION_SIZE_X_M,
            0.12,
        ),
    ):
        result.append(
            _scene_object(
                f"garden.water-exclusion.edge.{side}",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                0.15,
                size_x_m,
                size_y_m,
                0.3,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                parent_id="garden.water-exclusion",
                protected=True,
                tags=("water-exclusion", "physical-edge", side),
            )
        )
    return tuple(result)


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    geometry = by_id[semantic_id].geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"O6_BACKYARD_REQUIRES_BOX:{semantic_id}")
    return geometry
