"""O6 rear garden ground and outbuildings."""

from __future__ import annotations

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    REAR_GARDEN_FRONT_LOCAL_Y_M,
    REAR_LOT_INSET_M,
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

REAR_GROUND_EDGE_M = 0.10
# Keep the retaining edge a hair inside the lot so its own region can contain
# it even when the house wall is the lot edge.
_RETAINING_EDGE_LOT_INSET_M = 0.01


def build_rear_garden_ground(
    topology: ResidentialJobSiteTopology,
    *,
    rear_material: MountingSurfaceMaterial,
    house_bounds: Bounds3D,
) -> tuple[SceneObject, ...]:
    """Build the rear ground, retaining edge, shed, greenhouse, and utility.

    Nominal rear widths are authored in the house build frame, while the lot is
    in job site frame.  A house that shares its west wall owns no west verge, so
    every item is clamped inside the lot instead of crossing the party wall.

    The retaining edge butts the house's rear wall and spans it and no further:
    both ends then finish on a structure the reviewer can read, the side wall or
    the house corner, instead of dead-ending in the open at the side-passage
    mouth.
    """
    lot_left_local_x_m = topology.lot_origin.x_m - topology.house_translation.x_m
    lot_right_local_x_m = lot_left_local_x_m + topology.lot_width_m
    lot_width_local_m = lot_right_local_x_m - lot_left_local_x_m

    def rear_x_m(centre_x_m: float, half_width_m: float) -> float:
        """Keep a nominal rear item inside the lot on both sides."""
        return min(
            max(centre_x_m, lot_left_local_x_m + REAR_GROUND_EDGE_M + half_width_m),
            lot_right_local_x_m - REAR_GROUND_EDGE_M - half_width_m,
        )

    rear_ground_rear_y_m = (
        topology.lot_depth_m - topology.house_translation.y_m - REAR_LOT_INSET_M
    )
    if rear_ground_rear_y_m - REAR_GARDEN_FRONT_LOCAL_Y_M <= 1.0:
        raise ValueError("O6_REAR_GARDEN_TOO_SHALLOW")
    rear_ground_width_m = min(10.4, lot_width_local_m - 2.0 * REAR_GROUND_EDGE_M)
    retaining_west_x_m = max(
        house_bounds.minimum.x_m, lot_left_local_x_m + _RETAINING_EDGE_LOT_INSET_M
    )
    retaining_east_x_m = min(
        house_bounds.maximum.x_m, lot_right_local_x_m - _RETAINING_EDGE_LOT_INSET_M
    )
    retaining_width_m = retaining_east_x_m - retaining_west_x_m
    return (
        _scene_object(
            "garden.rear-ground",
            SceneObjectType.GRAVEL,
            InteractionRole.STATIC_COLLIDABLE,
            rear_x_m(5.8, rear_ground_width_m / 2.0),
            (REAR_GARDEN_FRONT_LOCAL_Y_M + rear_ground_rear_y_m) / 2.0,
            0.03,
            rear_ground_width_m,
            rear_ground_rear_y_m - REAR_GARDEN_FRONT_LOCAL_Y_M,
            0.06,
            rear_material,
            "property_owner",
            tags=("garden-region", "rear-ground"),
        ),
        _scene_object(
            "garden.retaining-edge",
            SceneObjectType.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            (retaining_west_x_m + retaining_east_x_m) / 2.0,
            house_bounds.maximum.y_m + 0.09,
            0.25,
            retaining_width_m,
            0.18,
            0.5,
            MountingSurfaceMaterial.STONE,
            "property_owner",
            tags=("garden-region", "retaining"),
        ),
        _scene_object(
            "rear.shed",
            SceneObjectType.SHED,
            InteractionRole.STATIC_COLLIDABLE,
            rear_x_m(2.0, 1.05),
            16.2,
            0.06,
            2.0,
            2.0,
            0.12,
            MountingSurfaceMaterial.CONCRETE,
            "property_owner",
            tags=("outbuilding",),
        ),
        _scene_object(
            "rear.greenhouse",
            SceneObjectType.GREENHOUSE,
            InteractionRole.STATIC_COLLIDABLE,
            rear_x_m(10.0, 1.15),
            16.0,
            0.05,
            2.2,
            2.0,
            0.1,
            MountingSurfaceMaterial.CONCRETE,
            "property_owner",
            protected=True,
            tags=("glass", "non-target"),
        ),
        _scene_object(
            "rear.utility",
            SceneObjectType.UTILITY,
            InteractionRole.STATIC_COLLIDABLE,
            rear_x_m(1.5, 0.45),
            14.6,
            0.7,
            0.8,
            0.5,
            1.4,
            None,
            "property_owner",
            protected=True,
            tags=("utility",),
        ),
    )
