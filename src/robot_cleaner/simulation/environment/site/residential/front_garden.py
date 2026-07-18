"""O5 front-garden and access object assemblies."""

from __future__ import annotations

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.residential_topology import ResidentialSiteTopology
from robot_cleaner.simulation.environment.site.residential.objects import _object


def build_front_garden_objects(
    objects: list[SceneObject],
    topology: ResidentialSiteTopology,
    *,
    profile_id: str,
    seed: int,
) -> tuple[SceneObject, ...]:
    """Build recognizable O5 assemblies around the already compiled O1 surfaces."""
    by_id = {item.semantic_id: item for item in objects}
    bed = _box(by_id, "garden.bed")
    path = _box(by_id, "terrain.entrance-path")
    front_gate = _box(by_id, "access.front-gate")
    side_gate = _box(by_id, "access.side-gate")
    driveway_gate_leaves = tuple(
        _box(by_id, f"access.driveway-gate.leaf.{side}")
        for side in ("west", "east")
        if f"access.driveway-gate.leaf.{side}" in by_id
    )
    foundation = _box(
        by_id,
        "house.foundation.plinth"
        if "house.foundation.plinth" in by_id
        else "house.main",
    )
    result: list[SceneObject] = []
    lawn_left_m = max(6.35, topology.lot_origin.x_m - topology.house_translation.x_m)
    lawn_right_m = min(
        11.25,
        topology.lot_origin.x_m
        + topology.lot_width_m
        - topology.house_translation.x_m
        - 0.35,
    )
    lawn_front_m = topology.lot_origin.y_m - topology.house_translation.y_m + 0.35
    lawn_rear_m = max(lawn_front_m + 0.8, foundation.world_bounds.minimum.y_m - 0.35)
    if lawn_right_m - lawn_left_m > 0.5:
        result.append(
            _object(
                "garden.lawn.front",
                SceneObjectKind.LAWN,
                InteractionRole.STATIC_COLLIDABLE,
                (lawn_left_m + lawn_right_m) / 2.0,
                (lawn_front_m + lawn_rear_m) / 2.0,
                0.025,
                lawn_right_m - lawn_left_m,
                lawn_rear_m - lawn_front_m,
                0.05,
                SurfaceMaterial.GRASS,
                "customer",
                tags=("garden-region", "front-lawn", f"seed-variant:{seed % 3}"),
            )
        )
    result.extend(_bed_edging(bed))
    result.extend(
        _gate_assembly("access.front-gate", front_gate, topology.gate_variant)
    )
    if driveway_gate_leaves:
        result.extend(_driveway_gate_assembly(driveway_gate_leaves))
    result.extend(_gate_assembly("access.side-gate", side_gate, topology.gate_variant))
    result.extend(_path_and_entrance_assembly(path, foundation, seed))
    result.extend(_front_boundary_details(by_id))
    result.extend(_planters(path, seed))
    if "basement" in profile_id or seed % 5 == 0:
        result.extend(_lightwell_assembly(foundation, seed))
    return tuple(result)


def _bed_edging(bed: BoxGeometry) -> tuple[SceneObject, ...]:
    thickness_m = 0.08
    top_z_m = bed.world_bounds.maximum.z_m + 0.06
    members = (
        (
            "west",
            bed.world_bounds.minimum.x_m,
            bed.center_y_m,
            thickness_m,
            bed.size_y_m,
        ),
        (
            "east",
            bed.world_bounds.maximum.x_m,
            bed.center_y_m,
            thickness_m,
            bed.size_y_m,
        ),
        (
            "front",
            bed.center_x_m,
            bed.world_bounds.minimum.y_m,
            bed.size_x_m,
            thickness_m,
        ),
        (
            "rear",
            bed.center_x_m,
            bed.world_bounds.maximum.y_m,
            bed.size_x_m,
            thickness_m,
        ),
    )
    return tuple(
        _object(
            f"garden.bed.edging.{side}",
            SceneObjectKind.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            x_m,
            y_m,
            top_z_m / 2.0,
            size_x_m,
            size_y_m,
            top_z_m,
            SurfaceMaterial.STONE,
            "customer",
            parent_id="garden.bed",
            tags=("bed-edging", "support-boundary"),
        )
        for side, x_m, y_m, size_x_m, size_y_m in members
    )


def _gate_assembly(
    semantic_id: str, gate: BoxGeometry, gate_variant: str
) -> tuple[SceneObject, ...]:
    along_x = gate.size_x_m > gate.size_y_m
    half_span_m = (gate.size_x_m if along_x else gate.size_y_m) / 2.0
    post_offsets = ((-half_span_m - 0.09), (half_span_m + 0.09))
    result: list[SceneObject] = []
    for index, offset_m in enumerate(post_offsets, start=1):
        result.append(
            _object(
                f"{semantic_id}.post.{index}",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m + (offset_m if along_x else 0.0),
                gate.center_y_m + (0.0 if along_x else offset_m),
                1.05,
                0.18,
                0.18,
                2.1,
                SurfaceMaterial.STONE,
                "customer",
                parent_id=semantic_id,
                tags=("gate-post", f"gate-form:{gate_variant}"),
            )
        )
    result.append(
        _object(
            f"{semantic_id}.handle",
            SceneObjectKind.GATE,
            InteractionRole.STATIC_COLLIDABLE,
            gate.center_x_m + (half_span_m * 0.30 if along_x else 0.0),
            gate.center_y_m + (-0.08 if along_x else half_span_m * 0.30),
            gate.center_z_m + gate.size_z_m * 0.18,
            0.10 if along_x else 0.06,
            0.06 if along_x else 0.10,
            0.10,
            SurfaceMaterial.METAL,
            "customer",
            parent_id=semantic_id,
            tags=("gate-handle", "operable-hardware"),
        )
    )
    for index, height_fraction in enumerate((-0.25, 0.25), start=1):
        result.append(
            _object(
                f"{semantic_id}.hinge-strap.{index}",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m - (half_span_m - 0.16 if along_x else 0.0),
                gate.center_y_m - (0.07 if along_x else half_span_m - 0.16),
                gate.center_z_m + gate.size_z_m * height_fraction,
                0.32 if along_x else 0.05,
                0.05 if along_x else 0.32,
                0.06,
                SurfaceMaterial.METAL,
                "customer",
                parent_id=semantic_id,
                tags=("gate-hinge-strap", "operable-hardware"),
            )
        )
    result.extend(_gate_leaf_details(semantic_id, gate))
    return tuple(result)


def _driveway_gate_assembly(
    leaves: tuple[BoxGeometry, ...],
) -> tuple[SceneObject, ...]:
    if len(leaves) != 2:
        raise ValueError("O5_DRIVEWAY_GATE_REQUIRES_TWO_LEAVES")
    west, east = leaves
    result: list[SceneObject] = [
        _object(
            "access.driveway-gate.post.west",
            SceneObjectKind.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            west.world_bounds.minimum.x_m - 0.09,
            west.center_y_m,
            0.82,
            0.18,
            0.18,
            1.64,
            SurfaceMaterial.STONE,
            "customer",
            parent_id="access.driveway-gate.leaf.west",
            tags=("gate-post", "driveway-vehicle-gate"),
        )
    ]
    for side, leaf in (("west", west), ("east", east)):
        semantic_id = f"access.driveway-gate.leaf.{side}"
        result.extend(_gate_leaf_details(semantic_id, leaf))
        latch_direction = 1.0 if side == "west" else -1.0
        result.append(
            _object(
                f"access.driveway-gate.latch.{side}",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                leaf.center_x_m + latch_direction * (leaf.size_x_m / 2.0 - 0.12),
                leaf.center_y_m - 0.07,
                leaf.center_z_m,
                0.12,
                0.05,
                0.10,
                SurfaceMaterial.METAL,
                "customer",
                parent_id=semantic_id,
                tags=("gate-latch", "operable-hardware"),
            )
        )
    return tuple(result)


def _gate_leaf_details(semantic_id: str, gate: BoxGeometry) -> tuple[SceneObject, ...]:
    """Give a neutral gate leaf a readable framed-door construction."""
    face_y_m = gate.center_y_m - gate.size_y_m / 2.0 - 0.025
    stile_offset_m = max(gate.size_x_m / 2.0 - 0.075, 0.0)
    rail_offset_m = gate.size_z_m * 0.34
    members: list[SceneObject] = []
    for side, direction in (("west", -1.0), ("east", 1.0)):
        members.append(
            _object(
                f"{semantic_id}.frame.stile.{side}",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m + direction * stile_offset_m,
                face_y_m,
                gate.center_z_m,
                0.075,
                0.05,
                max(gate.size_z_m - 0.12, 0.12),
                SurfaceMaterial.METAL,
                "customer",
                parent_id=semantic_id,
                tags=("gate-leaf-frame", "operable-hardware"),
            )
        )
    for position, direction in (("bottom", -1.0), ("middle", 0.0), ("top", 1.0)):
        members.append(
            _object(
                f"{semantic_id}.frame.rail.{position}",
                SceneObjectKind.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m,
                face_y_m,
                gate.center_z_m + direction * rail_offset_m,
                max(gate.size_x_m - 0.12, 0.12),
                0.05,
                0.075,
                SurfaceMaterial.METAL,
                "customer",
                parent_id=semantic_id,
                tags=("gate-leaf-frame", "operable-hardware"),
            )
        )
    return tuple(members)


def _path_and_entrance_assembly(
    path: BoxGeometry, foundation: BoxGeometry, seed: int
) -> tuple[SceneObject, ...]:
    landing_depth_m = min(0.75, max(path.size_y_m * 0.18, 0.35))
    landing_y_m = foundation.world_bounds.minimum.y_m - landing_depth_m / 2.0
    result: list[SceneObject] = [
        _object(
            "access.entrance.landing",
            SceneObjectKind.PATIO,
            InteractionRole.STATIC_COLLIDABLE,
            path.center_x_m,
            landing_y_m,
            0.08,
            1.55,
            landing_depth_m,
            0.16,
            SurfaceMaterial.STONE,
            "customer",
            tags=("entrance-landing", "threshold-connection"),
        )
    ]
    for side, direction in (("west", -1.0), ("east", 1.0)):
        x_m = path.center_x_m + direction * 0.72
        result.extend(
            (
                _object(
                    f"access.entrance.railing.{side}.post.front",
                    SceneObjectKind.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m - landing_depth_m / 2.0,
                    0.48,
                    0.06,
                    0.06,
                    0.96,
                    SurfaceMaterial.METAL,
                    "customer",
                    tags=("entrance-railing", side),
                ),
                _object(
                    f"access.entrance.railing.{side}.post.rear",
                    SceneObjectKind.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m + landing_depth_m / 2.0,
                    0.48,
                    0.06,
                    0.06,
                    0.96,
                    SurfaceMaterial.METAL,
                    "customer",
                    tags=("entrance-railing", side),
                ),
                _object(
                    f"access.entrance.railing.{side}.top",
                    SceneObjectKind.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m,
                    0.92,
                    0.06,
                    landing_depth_m + 0.08,
                    0.06,
                    SurfaceMaterial.METAL,
                    "customer",
                    tags=("entrance-railing", "handrail", side),
                ),
            )
        )
    paver_count = min(8, max(3, round(path.size_y_m / 0.75)))
    paver_length_m = path.size_y_m / paver_count
    for index in range(paver_count):
        result.append(
            _object(
                f"access.entrance-path.paver.{index + 1}",
                SceneObjectKind.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                path.center_x_m,
                path.world_bounds.minimum.y_m + (index + 0.5) * paver_length_m,
                path.world_bounds.maximum.z_m + 0.012,
                path.size_x_m - 0.08,
                max(paver_length_m - 0.025, 0.08),
                0.024,
                SurfaceMaterial.PAVING if seed % 2 == 0 else SurfaceMaterial.STONE,
                "customer",
                parent_id="terrain.entrance-path",
                tags=("path-finish", "physical-joint"),
            )
        )
    return tuple(result)


def _front_boundary_details(by_id: dict[str, SceneObject]) -> tuple[SceneObject, ...]:
    result: list[SceneObject] = []
    for semantic_id in ("boundary.front-wall", "boundary.west.front-wall"):
        boundary = by_id.get(semantic_id)
        if (
            boundary is None
            or boundary.kind is not SceneObjectKind.WALL
            or not isinstance(boundary.geometry, BoxGeometry)
        ):
            continue
        geometry = boundary.geometry
        result.append(
            _object(
                f"{semantic_id}.coping",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                geometry.center_x_m,
                geometry.center_y_m,
                geometry.world_bounds.maximum.z_m + 0.045,
                geometry.size_x_m + 0.06,
                geometry.size_y_m + 0.06,
                0.09,
                SurfaceMaterial.STONE,
                "customer",
                parent_id=semantic_id,
                tags=("boundary", "coping"),
            )
        )
    return tuple(result)


def _planters(path: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    return tuple(
        _object(
            f"garden.planter.front.{side}",
            SceneObjectKind.PLANTER,
            InteractionRole.STATIC_COLLIDABLE,
            path.center_x_m + direction * 1.05,
            path.world_bounds.maximum.y_m - 0.45,
            0.28,
            0.48 + (seed % 2) * 0.08,
            0.48,
            0.56,
            SurfaceMaterial.STONE,
            "customer",
            protected=True,
            tags=("front-planter", "fixed-fixture"),
        )
        for side, direction in (("west", -1.0), ("east", 1.0))
    )


def _lightwell_assembly(foundation: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    centre_x_m = foundation.center_x_m - foundation.size_x_m * 0.28
    centre_y_m = foundation.world_bounds.minimum.y_m - 0.38
    width_m = 1.25 + (seed % 2) * 0.25
    depth_m = 0.65
    result: list[SceneObject] = [
        _object(
            "garden.lightwell.floor",
            SceneObjectKind.PATIO,
            InteractionRole.STATIC_COLLIDABLE,
            centre_x_m,
            centre_y_m,
            0.025,
            width_m,
            depth_m,
            0.05,
            SurfaceMaterial.CONCRETE,
            "customer",
            protected=True,
            tags=("lightwell", "lower-ground", "no-drive"),
        )
    ]
    for side, x_m, y_m, size_x_m, size_y_m in (
        ("west", centre_x_m - width_m / 2.0, centre_y_m, 0.12, depth_m),
        ("east", centre_x_m + width_m / 2.0, centre_y_m, 0.12, depth_m),
        ("front", centre_x_m, centre_y_m - depth_m / 2.0, width_m, 0.12),
    ):
        result.append(
            _object(
                f"garden.lightwell.wall.{side}",
                SceneObjectKind.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                0.34,
                size_x_m,
                size_y_m,
                0.68,
                SurfaceMaterial.STONE,
                "customer",
                parent_id="garden.lightwell.floor",
                protected=True,
                tags=("lightwell", "retaining", side),
            )
        )
    for index in range(6):
        result.append(
            _object(
                f"garden.lightwell.grate.{index + 1}",
                SceneObjectKind.RAILING,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m - width_m / 2.0 + (index + 0.5) * width_m / 6.0,
                centre_y_m,
                0.72,
                0.035,
                depth_m,
                0.035,
                SurfaceMaterial.METAL,
                "customer",
                parent_id="garden.lightwell.floor",
                protected=True,
                tags=("lightwell", "fall-protection", "grate"),
            )
        )
    return tuple(result)


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    geometry = by_id[semantic_id].geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"O5_FRONT_GARDEN_REQUIRES_BOX:{semantic_id}")
    return geometry
