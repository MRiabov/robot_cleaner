"""Semantic scene-object construction shared by procedural policy modules."""

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)


def _object(
    semantic_id: str,
    kind: SceneObjectKind,
    role: InteractionRole,
    x_m: float,
    y_m: float,
    z_m: float,
    sx_m: float,
    sy_m: float,
    sz_m: float,
    material: SurfaceMaterial | None,
    owner: str,
    *,
    parent_id: str | None = None,
    protected: bool = False,
    reachable: bool | None = None,
    roll_deg: float = 0.0,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    return SceneObject(
        semantic_id=semantic_id,
        kind=kind,
        interaction_role=role,
        geometry=BoxGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=sx_m,
            size_y_m=sy_m,
            size_z_m=sz_m,
            roll_deg=roll_deg,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
        ),
        material=material,
        owner=owner,
        parent_id=parent_id,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )


_O8_CLUTTER = (
    (
        "hose-reel",
        SceneObjectKind.CLUTTER,
        InteractionRole.STATIC_COLLIDABLE,
        (0.52, 0.38, 0.56),
        (4.7, 14.98),
    ),
    (
        "patio-chair",
        SceneObjectKind.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.64, 0.63, 0.88),
        (8.0, 15.25),
    ),
    (
        "bicycle",
        SceneObjectKind.BICYCLE,
        InteractionRole.DYNAMIC_RIGID,
        (0.64, 1.82, 1.18),
        (4.2, 15.20),
    ),
    (
        "bench",
        SceneObjectKind.CLUTTER,
        InteractionRole.STATIC_COLLIDABLE,
        (1.16, 0.50, 0.89),
        (8.1, 16.2),
    ),
    (
        "toy-ball",
        SceneObjectKind.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.22, 0.22, 0.22),
        (9.4, 15.0),
    ),
    (
        "watering-can",
        SceneObjectKind.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.19, 0.45, 0.20),
        (4.3, 16.2),
    ),
    (
        "planter-pot",
        SceneObjectKind.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.27, 0.27, 0.22),
        (9.5, 16.4),
    ),
    (
        "garden-gloves",
        SceneObjectKind.CLUTTER,
        InteractionRole.DYNAMIC_RIGID,
        (0.23, 0.30, 0.08),
        (7.3, 15.8),
    ),
)

_O8_CLUTTER_COUNTS = (1, 2, 4, 8)


def build_o8_ordinary_objects(clutter_level: int) -> tuple[SceneObject, ...]:
    """Return the bounded ordinary-object selections for one clutter level."""
    return tuple(
        _object(
            f"clutter.{index + 1}",
            kind,
            role,
            x_m,
            y_m,
            size[2] / 2.0,
            *size,
            None,
            "customer",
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
        for index, (family, kind, role, size, (x_m, y_m)) in enumerate(
            _O8_CLUTTER[: _O8_CLUTTER_COUNTS[clutter_level]]
        )
    )


def build_o8_frontage_objects(
    lawn: BoxGeometry, clutter_level: int, seed: int
) -> tuple[SceneObject, ...]:
    """Place recognizable movable clutter within the front-lawn envelope."""
    bounds = lawn.world_bounds
    x_jitter_m = (seed % 3 - 1) * 0.10
    specifications = (
        (
            "front.clutter.patio-chair",
            "patio-chair",
            SceneObjectKind.CLUTTER,
            (0.64, 0.63, 0.88),
            (bounds.maximum.x_m - 0.58 + x_jitter_m, bounds.minimum.y_m + 0.40),
            0.0,
            "adjacent-support:boundary.front-wall",
        ),
        (
            "front.clutter.bicycle",
            "bicycle",
            SceneObjectKind.BICYCLE,
            (0.64, 1.82, 1.18),
            (bounds.maximum.x_m - 2.00 + x_jitter_m, bounds.minimum.y_m + 0.34),
            90.0,
            "adjacent-support:boundary.front-wall",
        ),
        (
            "front.clutter.planter-pot",
            "planter-pot",
            SceneObjectKind.CLUTTER,
            (0.27, 0.27, 0.22),
            (bounds.maximum.x_m - 0.46, bounds.maximum.y_m - 0.55),
            0.0,
            "placement-support:garden-bed",
        ),
        (
            "front.clutter.watering-can",
            "watering-can",
            SceneObjectKind.CLUTTER,
            (0.19, 0.45, 0.20),
            (bounds.maximum.x_m - 0.82, bounds.maximum.y_m - 0.62),
            0.0,
            "placement-support:garden-bed",
        ),
        (
            "front.clutter.toy-ball",
            "toy-ball",
            SceneObjectKind.CLUTTER,
            (0.22, 0.22, 0.22),
            (bounds.maximum.x_m - 1.35, bounds.minimum.y_m + 3.05),
            0.0,
            "placement-support:ground",
        ),
    )
    count = min(3 + clutter_level, len(specifications))
    return tuple(
        _object(
            semantic_id,
            kind,
            InteractionRole.DYNAMIC_RIGID,
            x_m,
            y_m,
            size[2] / 2.0,
            *size,
            None,
            "customer",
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
            kind,
            size,
            (x_m, y_m),
            yaw_deg,
            placement_support,
        ) in specifications[:count]
    )
