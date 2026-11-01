"""Ordinary scene object clutter drawn from the imported asset catalog."""

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_O8_CLUTTER = (
    (
        "hose-reel",
        SceneObjectType.CLUTTER,
        InteractionRole.STATIC_COLLIDABLE,
        (0.52, 0.38, 0.56),
        (4.7, 14.98),
    ),
    (
        "patio-chair",
        SceneObjectType.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.64, 0.63, 0.88),
        (8.0, 15.25),
    ),
    (
        "bicycle",
        SceneObjectType.BICYCLE,
        InteractionRole.DYNAMIC_RIGID,
        (0.64, 1.82, 1.18),
        (4.2, 15.20),
    ),
    (
        "bench",
        SceneObjectType.CLUTTER,
        InteractionRole.STATIC_COLLIDABLE,
        (1.16, 0.50, 0.89),
        (8.1, 16.2),
    ),
    (
        "toy-ball",
        SceneObjectType.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.22, 0.22, 0.22),
        (9.4, 15.0),
    ),
    (
        "watering-can",
        SceneObjectType.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.19, 0.45, 0.20),
        (4.3, 16.2),
    ),
    (
        "planter-pot",
        SceneObjectType.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.27, 0.27, 0.22),
        (9.5, 16.4),
    ),
    (
        "garden-gloves",
        SceneObjectType.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.23, 0.30, 0.08),
        (7.3, 15.8),
    ),
)

_O8_CLUTTER_COUNTS = (1, 2, 4, 8)

# These three declare `adjacent-support:rear.extension` and must stay at its wall.
_O8_LEANING_FAMILIES = frozenset({"hose-reel", "patio-chair", "bicycle"})

# A garden item stands on open ground, not inside a wall, a glazed room, or a
# store: the built footprints are expanded by this much before the item is placed.
_O8_STRUCTURE_CLEARANCE_M = 0.15
_O8_PLACEMENT_STEP_M = 0.05
# An item that leans on the rear extension keeps this gap from its wall, which is
# well inside the 0.25 m standoff the scene contract allows.
_O8_WALL_GAP_M = 0.03

_O8_OCCUPIED_SEMANTIC_IDS = (
    "rear.extension",
    "house.conservatory.foundation",
    "rear.shed",
    "rear.greenhouse",
    "garden.water-exclusion",
    "rear.storage-box",
    "rear.compost-bin",
    "rear.utility",
)

_O8_OCCUPIED_PREFIXES = (
    "rear.pergola",
    "garden.raised-bed",
    "garden.clothesline",
    "rear.shed.",
    "rear.greenhouse.",
)

_O8_EXTENSION_SEMANTIC_ID = "rear.extension"


def _o8_footprint_m(
    family: str, size: tuple[float, float, float]
) -> tuple[float, float]:
    """Return the plan footprint of one item, honouring the bicycle's quarter turn."""
    return (size[1], size[0]) if family == "bicycle" else (size[0], size[1])


def _o8_rear_ground(objects: list[SceneObject]) -> BoxGeometry:
    """Return the rear garden's declared ground region."""
    ground = next(item for item in objects if item.semantic_id == "garden.rear-ground")
    if not isinstance(ground.geometry, BoxGeometry):
        raise TypeError("garden.rear-ground must use box geometry")
    return ground.geometry


def _o8_occupied_bounds(objects: list[SceneObject]) -> dict[str, Bounds3D]:
    """Return the built footprints a garden item may not stand inside."""
    return {
        item.semantic_id: item.geometry.world_frame_bounds
        for item in objects
        if item.semantic_id in _O8_OCCUPIED_SEMANTIC_IDS
        or item.semantic_id.startswith(_O8_OCCUPIED_PREFIXES)
    }


def _o8_blocked(
    x_m: float,
    y_m: float,
    footprint_m: tuple[float, float],
    occupied: dict[str, Bounds3D],
    *,
    support_id: str | None = None,
) -> bool:
    """Return whether the item's plan rectangle meets a built footprint."""
    half_x_m, half_y_m = footprint_m[0] / 2.0, footprint_m[1] / 2.0
    for semantic_id, bounds in occupied.items():
        if semantic_id == support_id:
            continue
        if min(x_m + half_x_m, bounds.maximum.x_m + _O8_STRUCTURE_CLEARANCE_M) > max(
            x_m - half_x_m, bounds.minimum.x_m - _O8_STRUCTURE_CLEARANCE_M
        ) and min(y_m + half_y_m, bounds.maximum.y_m + _O8_STRUCTURE_CLEARANCE_M) > max(
            y_m - half_y_m, bounds.minimum.y_m - _O8_STRUCTURE_CLEARANCE_M
        ):
            return True
    return False


def _o8_on_open_ground_m(
    x_m: float,
    y_m: float,
    footprint_m: tuple[float, float],
    rear_ground: BoxGeometry,
    occupied: dict[str, Bounds3D],
) -> tuple[float, float] | None:
    """Slide the item out to the nearest clear ground at the x it was drawn at."""
    half_y_m = footprint_m[1] / 2.0
    ground_bounds = rear_ground.world_frame_bounds
    candidate_y_m = max(y_m, ground_bounds.minimum.y_m + half_y_m)
    limit_y_m = ground_bounds.maximum.y_m - half_y_m
    while candidate_y_m <= limit_y_m + 1.0e-9:
        if not _o8_blocked(x_m, candidate_y_m, footprint_m, occupied):
            return x_m, candidate_y_m
        candidate_y_m += _O8_PLACEMENT_STEP_M
    return None


def _o8_against_wall_m(
    x_m: float,
    footprint_m: tuple[float, float],
    rear_ground: BoxGeometry,
    occupied: dict[str, Bounds3D],
) -> tuple[float, float] | None:
    """Stand an item against the exposed stretch of the rear extension's wall.

    The hose reel, the patio chair, and the bicycle declare adjacency to the rear
    extension, so they have to stay within its 0.25 m standoff. They were placed
    on the wall's centre line, which put them inside the wall; a conservatory
    attached to that wall then covers the stretch they were drawn on, so the
    search walks along the wall to the stretch that is still open.
    """
    support = occupied.get(_O8_EXTENSION_SEMANTIC_ID)
    if support is None:
        return None
    half_x_m, half_y_m = footprint_m[0] / 2.0, footprint_m[1] / 2.0
    y_m = support.maximum.y_m + _O8_WALL_GAP_M + half_y_m
    if y_m + half_y_m > rear_ground.world_frame_bounds.maximum.y_m:
        return None
    lowest_x_m = support.minimum.x_m + half_x_m
    highest_x_m = support.maximum.x_m - half_x_m
    start_x_m = min(max(x_m, lowest_x_m), highest_x_m)
    for step in range(int((highest_x_m - lowest_x_m) / _O8_PLACEMENT_STEP_M) + 2):
        offset_m = step * _O8_PLACEMENT_STEP_M
        for candidate_x_m in (start_x_m - offset_m, start_x_m + offset_m):
            if not lowest_x_m - 1.0e-9 <= candidate_x_m <= highest_x_m + 1.0e-9:
                continue
            if not _o8_blocked(
                candidate_x_m,
                y_m,
                footprint_m,
                occupied,
                support_id=_O8_EXTENSION_SEMANTIC_ID,
            ):
                return candidate_x_m, y_m
    return None


def build_o8_ordinary_objects(
    clutter_level: int,
    objects: list[SceneObject],
) -> tuple[SceneObject, ...]:
    """Return the bounded ordinary scene object selections for one clutter level.

    The scene is read so each item can be stood on open ground: the catalogue's
    coordinates were authored against one reference garden, and the rear
    extension, a conservatory, the shed, and the greenhouse all postdate them.
    """
    rear_ground = _o8_rear_ground(objects)
    occupied = _o8_occupied_bounds(objects)
    result: list[SceneObject] = []
    for index, (family, type, role, size, (x_m, y_m)) in enumerate(
        _O8_CLUTTER[: _O8_CLUTTER_COUNTS[clutter_level]]
    ):
        footprint_m = _o8_footprint_m(family, size)
        if family in _O8_LEANING_FAMILIES:
            position = _o8_against_wall_m(x_m, footprint_m, rear_ground, occupied)
        else:
            position = _o8_on_open_ground_m(
                x_m, y_m, footprint_m, rear_ground, occupied
            )
        if position is None:
            continue
        # A placed item is an obstacle for the next one: the catalogue's own
        # positions put the bicycle on top of the hose reel.
        half_x_m, half_y_m = footprint_m[0] / 2.0, footprint_m[1] / 2.0
        occupied[f"clutter.{index + 1}"] = Bounds3D(
            minimum=Vec3(
                x_m=position[0] - half_x_m,
                y_m=position[1] - half_y_m,
                z_m=0.0,
            ),
            maximum=Vec3(
                x_m=position[0] + half_x_m,
                y_m=position[1] + half_y_m,
                z_m=size[2],
            ),
        )
        result.append(
            _scene_object(
                f"clutter.{index + 1}",
                type,
                role,
                position[0],
                position[1],
                size[2] / 2.0,
                *size,
                None,
                "property_owner",
                protected=index <= 1,
                yaw_deg=90.0 if family == "bicycle" else 0.0,
                tags=(
                    "hose" if index == 0 else "garden-item",
                    f"asset-family:{family}",
                    *(
                        ("adjacent-support:rear.extension",)
                        if family in {"hose-reel", "patio-chair", "bicycle"}
                        else ()
                    ),
                ),
            )
        )
    return tuple(result)


def build_o8_frontage_objects(
    lawn: BoxGeometry, clutter_level: int, seed: int
) -> tuple[SceneObject, ...]:
    """Place recognizable movable clutter within the front-lawn envelope."""
    bounds = lawn.world_frame_bounds
    x_jitter_m = (seed % 3 - 1) * 0.10
    specifications = (
        (
            "front.clutter.patio-chair",
            "patio-chair",
            SceneObjectType.CLUTTER,
            (0.64, 0.63, 0.88),
            (bounds.maximum.x_m - 0.58 + x_jitter_m, bounds.minimum.y_m + 0.40),
            0.0,
            "adjacent-support:job_site_edge.front-wall",
        ),
        (
            "front.clutter.bicycle",
            "bicycle",
            SceneObjectType.BICYCLE,
            (0.64, 1.82, 1.18),
            (bounds.maximum.x_m - 2.00 + x_jitter_m, bounds.minimum.y_m + 0.34),
            90.0,
            "adjacent-support:job_site_edge.front-wall",
        ),
        (
            "front.clutter.planter-pot",
            "planter-pot",
            SceneObjectType.CLUTTER,
            (0.27, 0.27, 0.22),
            (bounds.maximum.x_m - 0.46, bounds.maximum.y_m - 0.55),
            0.0,
            "placement-support:garden-bed",
        ),
        (
            "front.clutter.watering-can",
            "watering-can",
            SceneObjectType.CLUTTER,
            (0.19, 0.45, 0.20),
            (bounds.maximum.x_m - 0.82, bounds.maximum.y_m - 0.62),
            0.0,
            "placement-support:garden-bed",
        ),
        (
            "front.clutter.toy-ball",
            "toy-ball",
            SceneObjectType.CLUTTER,
            (0.22, 0.22, 0.22),
            (bounds.maximum.x_m - 1.35, bounds.minimum.y_m + 3.05),
            0.0,
            "placement-support:ground",
        ),
    )
    count = min(3 + clutter_level, len(specifications))
    return tuple(
        _scene_object(
            semantic_id,
            type,
            InteractionRole.DYNAMIC_RIGID,
            x_m,
            y_m,
            size[2] / 2.0,
            *size,
            None,
            "property_owner",
            yaw_deg=yaw_deg,
            tags=(
                "front-garden-item",
                f"asset-family:{family}",
                placement_support,
            ),
        )
        for (
            semantic_id,
            family,
            type,
            size,
            (x_m, y_m),
            yaw_deg,
            placement_support,
        ) in specifications[:count]
    )
