"""Project residential scene geometry into simulator-neutral route obstacles."""

from __future__ import annotations

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    Point2D,
    Polygon2D,
    Vec3,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_ENTRY_EXTENSION_PREFIX = "house.entry.extension."
_ENTRY_EXTENSION_ROUTE_ID = "house.entry.extension"
_TRAVERSABLE_ROUTE_KINDS = frozenset(
    {
        SceneObjectType.TERRAIN,
        SceneObjectType.DRIVEWAY,
        SceneObjectType.PATH,
        SceneObjectType.LAWN,
        SceneObjectType.SOIL_BED,
        SceneObjectType.PATIO,
        SceneObjectType.GRAVEL,
        SceneObjectType.ROAD,
        SceneObjectType.FOOTPATH,
        SceneObjectType.DRAIN,
    }
)
_CHASSIS_ROUTE_OBSTACLE_KINDS = frozenset(
    {
        SceneObjectType.HOUSE,
        SceneObjectType.BAY,
        SceneObjectType.PORCH,
        SceneObjectType.EXTENSION,
        SceneObjectType.WALL,
        SceneObjectType.FENCE,
        SceneObjectType.GATE,
        SceneObjectType.STEP,
        SceneObjectType.TREE_TRUNK,
        SceneObjectType.TREE_ROOT,
        SceneObjectType.VEHICLE,
        SceneObjectType.SHED,
        SceneObjectType.GREENHOUSE,
        SceneObjectType.UTILITY,
        SceneObjectType.RAILING,
        SceneObjectType.HEDGE,
        SceneObjectType.SHRUB,
        SceneObjectType.PLANTER,
        SceneObjectType.BICYCLE,
        SceneObjectType.BIN,
        SceneObjectType.CLUTTER,
        SceneObjectType.WATER_EXCLUSION,
        SceneObjectType.RAISED_BED,
        SceneObjectType.STORAGE,
        SceneObjectType.COMPOST,
    }
)


def project_route_obstacles(
    scene_object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    maximum_y_m: float,
) -> tuple[tuple[str, Polygon2D], ...]:
    """Project collidable non-support geometry into conservative route obstacles."""
    root_hosts = {
        item.parent_id
        for item, _ in scene_object_bounds
        if item.scene_object_type is SceneObjectType.TREE_ROOT
        and item.parent_id is not None
    }
    obstacles = tuple(
        (item, bounds)
        for item, bounds in scene_object_bounds
        if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        and item.scene_object_type in _CHASSIS_ROUTE_OBSTACLE_KINDS
        and item.scene_object_type not in _TRAVERSABLE_ROUTE_KINDS
        and "traversable" not in item.tags
        # Handles, straps and opening panel framing are contained by their gate opening panel's
        # footprint. Re-projecting every visual/physical detail as an
        # independent obstacle adds no collision truth and makes route search
        # scale with decorative complexity.
        and "operable-hardware" not in item.tags
        and bounds.minimum.y_m <= maximum_y_m
        # A root envelope contains its trunk in plan and therefore owns the
        # tree's single route obstacle.
        and not (
            item.scene_object_type is SceneObjectType.TREE_TRUNK
            and item.semantic_id in root_hosts
        )
    )
    entry_bounds = tuple(
        bounds
        for item, bounds in obstacles
        if item.semantic_id.startswith(_ENTRY_EXTENSION_PREFIX)
    )
    projected = tuple(
        (item.semantic_id, bounds_polygon(bounds))
        for item, bounds in obstacles
        if not item.semantic_id.startswith(_ENTRY_EXTENSION_PREFIX)
    )
    if not entry_bounds:
        return projected
    # The stair, landing, lower room, rails, and walls form one contiguous
    # non-traversable assembly. One conservative footprint preserves that
    # collision truth without adding redundant nodes for every overlapping part.
    return (
        *projected,
        (_ENTRY_EXTENSION_ROUTE_ID, bounds_polygon(_union_bounds(entry_bounds))),
    )


def bounds_polygon(source: SceneObject | Bounds3D) -> Polygon2D:
    """Return the axis-aligned plan footprint of a scene object or explicit bounds."""
    bounds = (
        source.geometry.world_frame_bounds
        if isinstance(source, SceneObject)
        else source
    )
    return Polygon2D(
        vertices=(
            Point2D(x_m=bounds.minimum.x_m, y_m=bounds.minimum.y_m),
            Point2D(x_m=bounds.maximum.x_m, y_m=bounds.minimum.y_m),
            Point2D(x_m=bounds.maximum.x_m, y_m=bounds.maximum.y_m),
            Point2D(x_m=bounds.minimum.x_m, y_m=bounds.maximum.y_m),
        )
    )


def _union_bounds(bounds: tuple[Bounds3D, ...]) -> Bounds3D:
    return Bounds3D(
        minimum=Vec3(
            x_m=min(item.minimum.x_m for item in bounds),
            y_m=min(item.minimum.y_m for item in bounds),
            z_m=min(item.minimum.z_m for item in bounds),
        ),
        maximum=Vec3(
            x_m=max(item.maximum.x_m for item in bounds),
            y_m=max(item.maximum.y_m for item in bounds),
            z_m=max(item.maximum.z_m for item in bounds),
        ),
    )
