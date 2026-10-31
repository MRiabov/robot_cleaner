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
    SceneObjectKind,
)

_ENTRY_EXTENSION_PREFIX = "house.entry.extension."
_ENTRY_EXTENSION_ROUTE_ID = "house.entry.extension"
_TRAVERSABLE_ROUTE_KINDS = frozenset(
    {
        SceneObjectKind.TERRAIN,
        SceneObjectKind.DRIVEWAY,
        SceneObjectKind.PATH,
        SceneObjectKind.LAWN,
        SceneObjectKind.SOIL_BED,
        SceneObjectKind.PATIO,
        SceneObjectKind.GRAVEL,
        SceneObjectKind.ROAD,
        SceneObjectKind.FOOTPATH,
        SceneObjectKind.DRAIN,
    }
)
_CHASSIS_ROUTE_OBSTACLE_KINDS = frozenset(
    {
        SceneObjectKind.HOUSE,
        SceneObjectKind.BAY,
        SceneObjectKind.PORCH,
        SceneObjectKind.EXTENSION,
        SceneObjectKind.WALL,
        SceneObjectKind.FENCE,
        SceneObjectKind.GATE,
        SceneObjectKind.STEP,
        SceneObjectKind.TREE_TRUNK,
        SceneObjectKind.TREE_ROOT,
        SceneObjectKind.VEHICLE,
        SceneObjectKind.SHED,
        SceneObjectKind.GREENHOUSE,
        SceneObjectKind.UTILITY,
        SceneObjectKind.RAILING,
        SceneObjectKind.HEDGE,
        SceneObjectKind.SHRUB,
        SceneObjectKind.PLANTER,
        SceneObjectKind.BICYCLE,
        SceneObjectKind.BIN,
        SceneObjectKind.CLUTTER,
        SceneObjectKind.WATER_EXCLUSION,
        SceneObjectKind.RAISED_BED,
        SceneObjectKind.STORAGE,
        SceneObjectKind.COMPOST,
    }
)


def project_route_obstacles(
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    maximum_y_m: float,
) -> tuple[tuple[str, Polygon2D], ...]:
    """Project collidable non-support geometry into conservative route obstacles."""
    root_hosts = {
        item.parent_id
        for item, _ in object_bounds
        if item.scene_object_kind is SceneObjectKind.TREE_ROOT
        and item.parent_id is not None
    }
    obstacles = tuple(
        (item, bounds)
        for item, bounds in object_bounds
        if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        and item.scene_object_kind in _CHASSIS_ROUTE_OBSTACLE_KINDS
        and item.scene_object_kind not in _TRAVERSABLE_ROUTE_KINDS
        and "traversable" not in item.tags
        # Handles, straps and leaf framing are contained by their gate leaf's
        # footprint. Re-projecting every visual/physical detail as an
        # independent obstacle adds no collision truth and makes route search
        # scale with decorative complexity.
        and "operable-hardware" not in item.tags
        and bounds.minimum.y_m <= maximum_y_m
        # A root envelope contains its trunk in plan and therefore owns the
        # tree's single route obstacle.
        and not (
            item.scene_object_kind is SceneObjectKind.TREE_TRUNK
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
    """Return the axis-aligned plan footprint of an object or explicit bounds."""
    bounds = source.geometry.world_bounds if isinstance(source, SceneObject) else source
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
