"""Front boundary, gate, access-path and parked-vehicle layout."""

from dataclasses import dataclass
from random import Random

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_topology import ResidentialSiteTopology
from robot_cleaner.simulation.environment.site.residential.objects import _object


@dataclass(frozen=True)
class FrontBoundaryLayout:
    """Objects plus the pedestrian-gate datum needed by composition evidence."""

    objects: tuple[SceneObject, ...]
    front_gate_x_m: float
    lot_front_local_y_m: float


def build_front_boundary_layout(
    *,
    seed: int,
    profile_id: str,
    topology: ResidentialSiteTopology,
    foundation: SceneObject,
    front_door: SceneObject | None,
    driveway_center_x_m: float,
    driveway_width_m: float,
    has_driveway: bool,
    drive_end_y_m: float,
    vehicle_family: str,
    vehicle_size: tuple[float, float, float],
) -> FrontBoundaryLayout:
    """Build one continuous, terrain-mountable frontage assembly."""
    result: list[SceneObject] = []
    add = result.append
    random = Random(f"m8-o5-boundary-height:{seed}:{profile_id}")
    boundary_kind, boundary_material, boundary_height_range_m = {
        "LOW_WALL": (SceneObjectKind.WALL, SurfaceMaterial.STONE, (0.85, 1.20)),
        "HEDGE": (SceneObjectKind.HEDGE, SurfaceMaterial.GRASS, (1.25, 1.80)),
        "MIXED": (SceneObjectKind.FENCE, SurfaceMaterial.TIMBER, (1.10, 1.65)),
    }[topology.boundary_variant]
    boundary_height_m = round(random.uniform(*boundary_height_range_m), 2)
    side_boundary_height_m = round(random.uniform(1.45, 1.90), 2)
    lot_right_local_x_m = (
        topology.lot_origin.x_m + topology.lot_width_m - topology.house_translation.x_m
    )
    lot_front_local_y_m = topology.lot_origin.y_m - topology.house_translation.y_m
    front_gate_width_m = {"SIDE": 0.95, "FRONT": 1.05, "WIDE": 1.10}[
        topology.gate_variant
    ]
    entrance_center_x_m = (
        front_door.geometry.center_x_m
        if front_door is not None
        else foundation.geometry.center_x_m
    )
    driveway_right_x_m = (
        driveway_center_x_m + driveway_width_m / 2.0 if has_driveway else float("-inf")
    )
    front_gate_x_m = max(
        entrance_center_x_m,
        driveway_right_x_m + 0.10 + front_gate_width_m / 2.0,
    )
    front_gate_left_x_m = front_gate_x_m - front_gate_width_m / 2.0
    front_gate_right_x_m = front_gate_left_x_m + front_gate_width_m
    front_boundary_right_x_m = lot_right_local_x_m - 0.12
    front_boundary_left_x_m = front_gate_right_x_m + 0.18
    add(
        _object(
            "boundary.front-wall",
            boundary_kind,
            InteractionRole.STATIC_COLLIDABLE,
            (front_boundary_left_x_m + front_boundary_right_x_m) / 2.0,
            lot_front_local_y_m + 0.12,
            boundary_height_m / 2.0,
            front_boundary_right_x_m - front_boundary_left_x_m,
            0.25,
            boundary_height_m,
            boundary_material,
            "customer",
            tags=("boundary", f"boundary-form:{topology.boundary_variant}"),
        )
    )
    west_start_y_m = lot_front_local_y_m + 0.12
    west_split_y_m = min(
        lot_front_local_y_m + 9.20,
        lot_front_local_y_m + topology.lot_depth_m,
    )
    west_end_y_m = lot_front_local_y_m + topology.lot_depth_m
    for semantic_id, start_y_m, end_y_m in (
        ("boundary.west.front-wall", west_start_y_m, west_split_y_m),
        ("boundary.west.rear-wall", west_split_y_m, west_end_y_m),
    ):
        add(
            _object(
                semantic_id,
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                0.45,
                (start_y_m + end_y_m) / 2.0,
                side_boundary_height_m / 2.0,
                0.18,
                end_y_m - start_y_m,
                side_boundary_height_m,
                SurfaceMaterial.STONE,
                "customer",
                tags=("boundary", "west", "side-wall"),
            )
        )
    east_length_m = topology.lot_depth_m * (0.65 if topology.corner_condition else 1.0)
    add(
        _object(
            "boundary.east.wall",
            SceneObjectKind.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            topology.lot_origin.x_m
            + topology.lot_width_m
            - topology.house_translation.x_m,
            topology.lot_origin.y_m
            + topology.lot_depth_m
            - east_length_m / 2.0
            - topology.house_translation.y_m,
            side_boundary_height_m / 2.0,
            0.18,
            east_length_m,
            side_boundary_height_m,
            SurfaceMaterial.STONE,
            "customer",
            tags=(
                "boundary",
                "east",
                "side-wall",
                "corner-return" if topology.corner_condition else "interior-lot",
            ),
        )
    )
    add(
        _object(
            "access.front-gate",
            SceneObjectKind.GATE,
            InteractionRole.STATIC_COLLIDABLE,
            front_gate_x_m,
            lot_front_local_y_m + 0.12,
            0.85,
            front_gate_width_m,
            0.12,
            1.70,
            SurfaceMaterial.TIMBER,
            "customer",
            tags=(
                "customer-access",
                "front-pedestrian-gate",
                "operable-hinged",
                "gate-state:closed",
                "hinge:west",
                f"gate-form:{topology.gate_variant}",
            ),
        )
    )
    if has_driveway:
        _append_driveway_gate(
            result,
            driveway_center_x_m=driveway_center_x_m,
            driveway_width_m=driveway_width_m,
            front_gate_left_x_m=front_gate_left_x_m,
            frontage_y_m=lot_front_local_y_m + 0.12,
        )
    front_gate_path_start_y_m = lot_front_local_y_m + 0.18
    add(
        _object(
            "terrain.front-gate-path",
            SceneObjectKind.PATH,
            InteractionRole.STATIC_COLLIDABLE,
            front_gate_x_m,
            (front_gate_path_start_y_m + drive_end_y_m) / 2.0,
            0.05,
            front_gate_width_m,
            drive_end_y_m - front_gate_path_start_y_m,
            0.10,
            SurfaceMaterial.PAVING,
            "customer",
            tags=("traversable", "front-pedestrian-access"),
        )
    )
    add(
        _object(
            "vehicle.customer",
            SceneObjectKind.VEHICLE,
            InteractionRole.STATIC_COLLIDABLE,
            1.65,
            3.5,
            vehicle_size[2] / 2.0,
            *vehicle_size,
            None,
            "customer",
            protected=True,
            tags=("vehicle", f"asset-family:{vehicle_family}"),
        )
    )
    return FrontBoundaryLayout(
        objects=tuple(result),
        front_gate_x_m=front_gate_x_m,
        lot_front_local_y_m=lot_front_local_y_m,
    )


def _append_driveway_gate(
    objects: list[SceneObject],
    *,
    driveway_center_x_m: float,
    driveway_width_m: float,
    front_gate_left_x_m: float,
    frontage_y_m: float,
) -> None:
    leaf_min_x_m = driveway_center_x_m - driveway_width_m / 2.0
    leaf_max_x_m = front_gate_left_x_m - 0.18
    leaf_gap_m = 0.04
    leaf_width_m = (leaf_max_x_m - leaf_min_x_m - leaf_gap_m) / 2.0
    if leaf_width_m <= 0.0:
        raise ValueError("O5_DRIVEWAY_GATE_NO_CLEAR_OPENING")
    for side, center_x_m, hinge_tag in (
        ("west", leaf_min_x_m + leaf_width_m / 2.0, "hinge:west"),
        ("east", leaf_max_x_m - leaf_width_m / 2.0, "hinge:east"),
    ):
        objects.append(
            _object(
                f"access.driveway-gate.leaf.{side}",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                center_x_m,
                frontage_y_m,
                0.72,
                leaf_width_m,
                0.10,
                1.44,
                SurfaceMaterial.METAL,
                "customer",
                tags=(
                    "customer-access",
                    "driveway-vehicle-gate",
                    "operable-hinged",
                    "gate-state:closed",
                    hinge_tag,
                    "paired-leaf",
                ),
            )
        )
