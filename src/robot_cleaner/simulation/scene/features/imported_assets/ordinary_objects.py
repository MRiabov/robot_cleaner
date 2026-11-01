"""Ordinary scene object clutter drawn from the imported asset catalog."""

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


def build_o8_ordinary_objects(clutter_level: int) -> tuple[SceneObject, ...]:
    """Return the bounded ordinary scene object selections for one clutter level."""
    return tuple(
        _scene_object(
            f"clutter.{index + 1}",
            type,
            role,
            x_m,
            y_m,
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
        for index, (family, type, role, size, (x_m, y_m)) in enumerate(
            _O8_CLUTTER[: _O8_CLUTTER_COUNTS[clutter_level]]
        )
    )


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
