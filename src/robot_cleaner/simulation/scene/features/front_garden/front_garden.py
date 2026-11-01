"""O5 front-garden and access scene object assemblies."""

from __future__ import annotations

from math import atan2, degrees, hypot

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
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


def build_front_garden_objects(
    objects: list[SceneObject],
    topology: ResidentialJobSiteTopology,
    *,
    profile_id: str,
    seed: int,
) -> tuple[SceneObject, ...]:
    """Build recognizable O5 assemblies around the already compiled O1 surfaces."""
    by_id = {item.semantic_id: item for item in objects}
    bed = _box(by_id, "garden.bed")
    path = _box(by_id, "terrain.entrance-path")
    front_gate = by_id["access.front-gate"]
    side_gates = tuple(
        by_id[identifier]
        for identifier in ("access.side-gate", "access.side-gate.secondary")
        if identifier in by_id
    )
    driveway_gate_leaves = tuple(
        by_id[f"access.driveway-gate.opening-panel.{side}"]
        for side in ("west", "east")
        if f"access.driveway-gate.opening-panel.{side}" in by_id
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
    lawn_rear_m = max(
        lawn_front_m + 0.8, foundation.world_frame_bounds.minimum.y_m - 0.35
    )
    if lawn_right_m - lawn_left_m > 0.5:
        result.append(
            _scene_object(
                "garden.lawn.front",
                SceneObjectType.LAWN,
                InteractionRole.STATIC_COLLIDABLE,
                (lawn_left_m + lawn_right_m) / 2.0,
                (lawn_front_m + lawn_rear_m) / 2.0,
                0.025,
                lawn_right_m - lawn_left_m,
                lawn_rear_m - lawn_front_m,
                0.05,
                MountingSurfaceMaterial.GRASS,
                "property_owner",
                tags=("garden-region", "front-lawn", f"seed-variant:{seed % 3}"),
            )
        )
    result.extend(_bed_edging(bed))
    result.extend(_gate_assembly(front_gate, topology.gate_variant))
    if driveway_gate_leaves:
        result.extend(_driveway_gate_assembly(driveway_gate_leaves))
    for side_gate in side_gates:
        result.extend(_gate_assembly(side_gate, topology.gate_variant))
    fixed_side_infills = tuple(
        by_id[identifier]
        for identifier in (
            "access.side-gate.fixed-panel",
            "access.side-gate.secondary.fixed-panel",
        )
        if identifier in by_id
    )
    for fixed_side_infill in fixed_side_infills:
        fixed_geometry = _box_geometry(fixed_side_infill)
        result.extend(
            _gate_opening_panel_details(
                fixed_side_infill.semantic_id,
                fixed_geometry,
                opening_panel_height_m=fixed_geometry.size_z_m,
                open_bar_opening_panel=False,
                pattern="timber-boarded",
            )
        )
    result.extend(_path_and_entrance_assembly(path, foundation, seed))
    result.extend(_front_job_site_edge_details(by_id, seed))
    result.extend(_planters(path, seed))
    if "basement" in profile_id or seed % 5 == 0:
        result.extend(_lightwell_assembly(foundation, seed))
    return tuple(result)


def _bed_edging(bed: BoxGeometry) -> tuple[SceneObject, ...]:
    thickness_m = 0.08
    top_z_m = bed.world_frame_bounds.maximum.z_m + 0.06
    members = (
        (
            "west",
            bed.world_frame_bounds.minimum.x_m,
            bed.center_y_m,
            thickness_m,
            bed.size_y_m,
        ),
        (
            "east",
            bed.world_frame_bounds.maximum.x_m,
            bed.center_y_m,
            thickness_m,
            bed.size_y_m,
        ),
        (
            "front",
            bed.center_x_m,
            bed.world_frame_bounds.minimum.y_m,
            bed.size_x_m,
            thickness_m,
        ),
        (
            "rear",
            bed.center_x_m,
            bed.world_frame_bounds.maximum.y_m,
            bed.size_x_m,
            thickness_m,
        ),
    )
    return tuple(
        _scene_object(
            f"garden.bed.edging.{side}",
            SceneObjectType.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            x_m,
            y_m,
            top_z_m / 2.0,
            size_x_m,
            size_y_m,
            top_z_m,
            MountingSurfaceMaterial.STONE,
            "property_owner",
            parent_id="garden.bed",
            tags=("bed-edging", "support-edge"),
        )
        for side, x_m, y_m, size_x_m, size_y_m in members
    )


def _gate_assembly(
    gate_scene_object: SceneObject, gate_variant: str
) -> tuple[SceneObject, ...]:
    semantic_id = gate_scene_object.semantic_id
    gate = _box_geometry(gate_scene_object)
    opening_panel_height_m = _gate_opening_panel_height_m(gate_scene_object)
    style = _tag_value(gate_scene_object.tags, "frontage-style:")
    recessed_timber = "recessed-timber-side-door" in gate_scene_object.tags
    along_x = gate.size_x_m > gate.size_y_m
    half_span_m = (gate.size_x_m if along_x else gate.size_y_m) / 2.0
    post_is_metal = style == "dublin-iron-terrace"
    post_height_m = opening_panel_height_m + (
        0.10 if post_is_metal or recessed_timber else 0.22
    )
    post_width_m = 0.10 if post_is_metal else 0.12 if recessed_timber else 0.22
    post_material = (
        MountingSurfaceMaterial.METAL
        if post_is_metal
        else MountingSurfaceMaterial.TIMBER
        if recessed_timber
        else MountingSurfaceMaterial.STONE
    )
    post_offsets = (
        -half_span_m - post_width_m / 2.0,
        half_span_m + post_width_m / 2.0,
    )
    result: list[SceneObject] = []
    for index, offset_m in enumerate(post_offsets, start=1):
        result.append(
            _scene_object(
                f"{semantic_id}.post.{index}",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m + (offset_m if along_x else 0.0),
                gate.center_y_m + (0.0 if along_x else offset_m),
                post_height_m / 2.0,
                post_width_m,
                post_width_m,
                post_height_m,
                post_material,
                "property_owner",
                parent_id=semantic_id,
                tags=("gate-post", f"gate-form:{gate_variant}"),
            )
        )
    result.append(
        _scene_object(
            f"{semantic_id}.handle",
            SceneObjectType.GATE,
            InteractionRole.STATIC_COLLIDABLE,
            gate.center_x_m + (half_span_m * 0.30 if along_x else 0.0),
            gate.center_y_m + (-0.08 if along_x else half_span_m * 0.30),
            opening_panel_height_m * 0.58,
            0.10 if along_x else 0.06,
            0.06 if along_x else 0.10,
            0.10,
            MountingSurfaceMaterial.METAL,
            "property_owner",
            parent_id=semantic_id,
            tags=("gate-handle", "operable-hardware"),
        )
    )
    for index, height_fraction in enumerate((0.25, 0.75), start=1):
        result.append(
            _scene_object(
                f"{semantic_id}.hinge-strap.{index}",
                SceneObjectType.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m - (half_span_m - 0.16 if along_x else 0.0),
                gate.center_y_m - (0.07 if along_x else half_span_m - 0.16),
                opening_panel_height_m * height_fraction,
                0.32 if along_x else 0.05,
                0.05 if along_x else 0.32,
                0.06,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id=semantic_id,
                tags=("gate-hinge-strap", "operable-hardware"),
            )
        )
    result.extend(
        _gate_opening_panel_details(
            semantic_id,
            gate,
            opening_panel_height_m=opening_panel_height_m,
            open_bar_opening_panel="open-bar-opening-panel" in gate_scene_object.tags,
            pattern=_tag_value(gate_scene_object.tags, "gate-opening-panel-pattern:"),
        )
    )
    return tuple(result)


def _driveway_gate_assembly(leaves: tuple[SceneObject, ...]) -> tuple[SceneObject, ...]:
    if len(leaves) != 2:
        raise ValueError("O5_DRIVEWAY_GATE_REQUIRES_TWO_LEAVES")
    west_scene_object, east_scene_object = leaves
    west = _box_geometry(west_scene_object)
    opening_panel_height_m = _gate_opening_panel_height_m(west_scene_object)
    result: list[SceneObject] = [
        _scene_object(
            "access.driveway-gate.post.west",
            SceneObjectType.WALL,
            InteractionRole.STATIC_COLLIDABLE,
            west.world_frame_bounds.minimum.x_m - 0.12,
            west.center_y_m,
            (opening_panel_height_m + 0.24) / 2.0,
            0.24,
            0.24,
            opening_panel_height_m + 0.24,
            MountingSurfaceMaterial.RENDER,
            "property_owner",
            parent_id="access.driveway-gate.opening-panel.west",
            tags=("gate-post", "driveway-vehicle-gate"),
        )
    ]
    for side, gate_panel_scene_object in (
        ("west", west_scene_object),
        ("east", east_scene_object),
    ):
        opening_panel = _box_geometry(gate_panel_scene_object)
        semantic_id = f"access.driveway-gate.opening-panel.{side}"
        result.extend(
            _gate_opening_panel_details(
                semantic_id,
                opening_panel,
                opening_panel_height_m=_gate_opening_panel_height_m(
                    gate_panel_scene_object
                ),
                open_bar_opening_panel=True,
                pattern=_tag_value(
                    gate_panel_scene_object.tags, "gate-opening-panel-pattern:"
                ),
            )
        )
        latch_direction = 1.0 if side == "west" else -1.0
        result.append(
            _scene_object(
                f"access.driveway-gate.latch.{side}",
                SceneObjectType.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                opening_panel.center_x_m
                + latch_direction * (opening_panel.size_x_m / 2.0 - 0.12),
                opening_panel.center_y_m - 0.07,
                opening_panel_height_m * 0.55,
                0.12,
                0.05,
                0.10,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id=semantic_id,
                tags=("gate-latch", "operable-hardware"),
            )
        )
    return tuple(result)


def _gate_opening_panel_details(
    semantic_id: str,
    gate: BoxGeometry,
    *,
    opening_panel_height_m: float,
    open_bar_opening_panel: bool,
    pattern: str | None,
) -> tuple[SceneObject, ...]:
    """Build either an open Irish iron opening panel or a framed solid side door."""
    face_y_m = gate.center_y_m - gate.size_y_m / 2.0 - 0.025
    stile_offset_m = max(gate.size_x_m / 2.0 - 0.075, 0.0)
    rail_offset_m = opening_panel_height_m / 2.0 - 0.09
    members: list[SceneObject] = []
    frame_material = (
        MountingSurfaceMaterial.METAL
        if open_bar_opening_panel
        else MountingSurfaceMaterial.TIMBER
    )
    for side, direction in (("west", -1.0), ("east", 1.0)):
        members.append(
            _scene_object(
                f"{semantic_id}.frame.stile.{side}",
                SceneObjectType.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m + direction * stile_offset_m,
                face_y_m,
                opening_panel_height_m / 2.0,
                0.075,
                0.05,
                max(opening_panel_height_m - 0.12, 0.12),
                frame_material,
                "property_owner",
                parent_id=semantic_id,
                tags=("gate-opening-panel-frame", "operable-hardware"),
            )
        )
    for position, direction in (("bottom", -1.0), ("middle", 0.0), ("top", 1.0)):
        members.append(
            _scene_object(
                f"{semantic_id}.frame.rail.{position}",
                SceneObjectType.GATE,
                InteractionRole.STATIC_COLLIDABLE,
                gate.center_x_m,
                face_y_m,
                opening_panel_height_m / 2.0 + direction * rail_offset_m,
                max(gate.size_x_m - 0.12, 0.12),
                0.05,
                0.075,
                frame_material,
                "property_owner",
                parent_id=semantic_id,
                tags=("gate-opening-panel-frame", "operable-hardware"),
            )
        )
    if open_bar_opening_panel:
        clear_width_m = max(gate.size_x_m - 0.20, 0.10)
        bar_count = max(3, round(clear_width_m / 0.14))
        for index in range(bar_count):
            fraction = (index + 0.5) / bar_count
            bar_height_m = max(opening_panel_height_m - 0.18, 0.12)
            if pattern == "graduated-vertical":
                bar_height_m -= 0.14 * abs(2.0 * fraction - 1.0)
            members.append(
                _scene_object(
                    f"{semantic_id}.bar.{index + 1:02d}",
                    SceneObjectType.GATE,
                    InteractionRole.STATIC_COLLIDABLE,
                    gate.world_frame_bounds.minimum.x_m
                    + 0.10
                    + fraction * clear_width_m,
                    face_y_m,
                    bar_height_m / 2.0,
                    0.035,
                    0.045,
                    bar_height_m,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    parent_id=semantic_id,
                    tags=("gate-opening-panel-bar", "operable-hardware"),
                )
            )
        if pattern == "diamond-braced":
            brace_rise_m = opening_panel_height_m * 0.58
            brace_run_m = clear_width_m / 2.0
            brace_length_m = hypot(brace_run_m, brace_rise_m)
            brace_pitch_deg = degrees(atan2(brace_rise_m, brace_run_m))
            for side, direction in (("west", -1.0), ("east", 1.0)):
                members.append(
                    _scene_object(
                        f"{semantic_id}.brace.{side}",
                        SceneObjectType.GATE,
                        InteractionRole.STATIC_COLLIDABLE,
                        gate.center_x_m + direction * clear_width_m / 4.0,
                        face_y_m - 0.01,
                        opening_panel_height_m * 0.36,
                        brace_length_m,
                        0.04,
                        0.045,
                        MountingSurfaceMaterial.METAL,
                        "property_owner",
                        parent_id=semantic_id,
                        pitch_deg=direction * brace_pitch_deg,
                        tags=("gate-opening-panel-brace", "operable-hardware"),
                    )
                )
    elif pattern == "timber-boarded":
        board_count = max(3, round(gate.size_x_m / 0.16))
        for index in range(1, board_count):
            members.append(
                _scene_object(
                    f"{semantic_id}.board-joint.{index:02d}",
                    SceneObjectType.GATE,
                    InteractionRole.STATIC_COLLIDABLE,
                    gate.world_frame_bounds.minimum.x_m
                    + index * gate.size_x_m / board_count,
                    face_y_m - 0.015,
                    opening_panel_height_m / 2.0,
                    0.018,
                    0.025,
                    max(opening_panel_height_m - 0.18, 0.12),
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    parent_id=semantic_id,
                    tags=("timber-board-joint", "operable-hardware"),
                )
            )
    return tuple(members)


def _path_and_entrance_assembly(
    path: BoxGeometry, foundation: BoxGeometry, seed: int
) -> tuple[SceneObject, ...]:
    landing_depth_m = min(0.75, max(path.size_y_m * 0.18, 0.35))
    landing_y_m = foundation.world_frame_bounds.minimum.y_m - landing_depth_m / 2.0
    result: list[SceneObject] = [
        _scene_object(
            "access.entrance.landing",
            SceneObjectType.PATIO,
            InteractionRole.STATIC_COLLIDABLE,
            path.center_x_m,
            landing_y_m,
            0.08,
            1.55,
            landing_depth_m,
            0.16,
            MountingSurfaceMaterial.STONE,
            "property_owner",
            tags=("entrance-landing", "threshold-connection"),
        )
    ]
    for side, direction in (("west", -1.0), ("east", 1.0)):
        x_m = path.center_x_m + direction * 0.72
        result.extend(
            (
                _scene_object(
                    f"access.entrance.railing.{side}.post.front",
                    SceneObjectType.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m - landing_depth_m / 2.0,
                    0.48,
                    0.06,
                    0.06,
                    0.96,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    tags=("entrance-railing", side),
                ),
                _scene_object(
                    f"access.entrance.railing.{side}.post.rear",
                    SceneObjectType.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m + landing_depth_m / 2.0,
                    0.48,
                    0.06,
                    0.06,
                    0.96,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    tags=("entrance-railing", side),
                ),
                _scene_object(
                    f"access.entrance.railing.{side}.top",
                    SceneObjectType.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    x_m,
                    landing_y_m,
                    0.92,
                    0.06,
                    landing_depth_m + 0.08,
                    0.06,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    tags=("entrance-railing", "handrail", side),
                ),
            )
        )
    paver_count = min(8, max(3, round(path.size_y_m / 0.75)))
    paver_length_m = path.size_y_m / paver_count
    # The paver course is a structure on the path, not a decal: it runs down to
    # the path region's base so a level frontage does not leave the slabs
    # hanging above the ground where the height field is still flat.
    paver_bottom_z_m = path.world_frame_bounds.minimum.z_m
    paver_top_z_m = path.world_frame_bounds.maximum.z_m + 0.024
    for index in range(paver_count):
        result.append(
            _scene_object(
                f"access.entrance-path.paver.{index + 1}",
                SceneObjectType.PATH,
                InteractionRole.STATIC_COLLIDABLE,
                path.center_x_m,
                path.world_frame_bounds.minimum.y_m + (index + 0.5) * paver_length_m,
                (paver_top_z_m + paver_bottom_z_m) / 2.0,
                path.size_x_m - 0.08,
                max(paver_length_m - 0.025, 0.08),
                paver_top_z_m - paver_bottom_z_m,
                MountingSurfaceMaterial.PAVING
                if seed % 2 == 0
                else MountingSurfaceMaterial.STONE,
                "property_owner",
                parent_id="terrain.entrance-path",
                tags=("path-finish", "physical-joint"),
            )
        )
    return tuple(result)


def _front_job_site_edge_details(
    by_id: dict[str, SceneObject], seed: int
) -> tuple[SceneObject, ...]:
    front_gate = by_id["access.front-gate"]
    front_gate_geometry = _box_geometry(front_gate)
    gate_opening_panel_top_z_m = (
        front_gate_geometry.world_frame_bounds.minimum.z_m
        + _gate_opening_panel_height_m(front_gate)
    )
    security_railing_top_z_m = gate_opening_panel_top_z_m + 0.20
    result: list[SceneObject] = []
    for semantic_id in (
        "job_site_edge.front-wall.west",
        "job_site_edge.front-wall",
        "job_site_edge.west.front-wall",
    ):
        job_site_edge = by_id.get(semantic_id)
        if (
            job_site_edge is None
            or job_site_edge.scene_object_type is not SceneObjectType.WALL
            or not isinstance(job_site_edge.geometry, BoxGeometry)
        ):
            continue
        geometry = job_site_edge.geometry
        result.append(
            _scene_object(
                f"{semantic_id}.coping",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                geometry.center_x_m,
                geometry.center_y_m,
                geometry.world_frame_bounds.maximum.z_m + 0.045,
                geometry.size_x_m + 0.06,
                geometry.size_y_m + 0.06,
                0.09,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                parent_id=semantic_id,
                tags=("job_site_edge", "coping"),
            )
        )
        if "iron-railing-plinth" not in job_site_edge.tags:
            continue
        railing_height_m = (
            security_railing_top_z_m - geometry.world_frame_bounds.maximum.z_m
        )
        if railing_height_m <= 0.20:
            raise ValueError("O5_FRONT_RAILING_GATE_HEIGHT_INVALID")
        result.append(
            _scene_object(
                f"{semantic_id}.railing.top",
                SceneObjectType.RAILING,
                InteractionRole.STATIC_COLLIDABLE,
                geometry.center_x_m,
                geometry.center_y_m,
                security_railing_top_z_m,
                max(geometry.size_x_m - 0.08, 0.08),
                0.05,
                0.055,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id=semantic_id,
                tags=("iron-job_site_edge", "railing-top"),
            )
        )
        bar_spacing_m = (0.15, 0.18, 0.21)[seed % 3]
        bar_count = max(2, round(max(geometry.size_x_m - 0.10, 0.10) / bar_spacing_m))
        for index in range(bar_count):
            fraction = (index + 0.5) / bar_count
            result.append(
                _scene_object(
                    f"{semantic_id}.railing.bar.{index + 1:02d}",
                    SceneObjectType.RAILING,
                    InteractionRole.STATIC_COLLIDABLE,
                    geometry.world_frame_bounds.minimum.x_m
                    + fraction * geometry.size_x_m,
                    geometry.center_y_m,
                    geometry.world_frame_bounds.maximum.z_m + railing_height_m / 2.0,
                    0.035,
                    0.045,
                    railing_height_m,
                    MountingSurfaceMaterial.METAL,
                    "property_owner",
                    parent_id=semantic_id,
                    tags=("iron-job_site_edge", "railing-bar"),
                )
            )
    return tuple(result)


def _planters(path: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    return tuple(
        _scene_object(
            f"garden.planter.front.{side}",
            SceneObjectType.PLANTER,
            InteractionRole.STATIC_COLLIDABLE,
            path.center_x_m + direction * 1.05,
            path.world_frame_bounds.maximum.y_m - 0.45,
            0.28,
            0.48 + (seed % 2) * 0.08,
            0.48,
            0.56,
            MountingSurfaceMaterial.STONE,
            "property_owner",
            protected=True,
            tags=("front-planter", "fixed-fixture"),
        )
        for side, direction in (("west", -1.0), ("east", 1.0))
    )


def _lightwell_assembly(foundation: BoxGeometry, seed: int) -> tuple[SceneObject, ...]:
    centre_x_m = foundation.center_x_m - foundation.size_x_m * 0.28
    centre_y_m = foundation.world_frame_bounds.minimum.y_m - 0.38
    width_m = 1.25 + (seed % 2) * 0.25
    depth_m = 0.65
    result: list[SceneObject] = [
        _scene_object(
            "garden.lightwell.floor",
            SceneObjectType.PATIO,
            InteractionRole.STATIC_COLLIDABLE,
            centre_x_m,
            centre_y_m,
            0.025,
            width_m,
            depth_m,
            0.05,
            MountingSurfaceMaterial.CONCRETE,
            "property_owner",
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
            _scene_object(
                f"garden.lightwell.wall.{side}",
                SceneObjectType.WALL,
                InteractionRole.STATIC_COLLIDABLE,
                x_m,
                y_m,
                0.34,
                size_x_m,
                size_y_m,
                0.68,
                MountingSurfaceMaterial.STONE,
                "property_owner",
                parent_id="garden.lightwell.floor",
                protected=True,
                tags=("lightwell", "retaining", side),
            )
        )
    for index in range(6):
        result.append(
            _scene_object(
                f"garden.lightwell.grate.{index + 1}",
                SceneObjectType.RAILING,
                InteractionRole.STATIC_COLLIDABLE,
                centre_x_m - width_m / 2.0 + (index + 0.5) * width_m / 6.0,
                centre_y_m,
                0.72,
                0.035,
                depth_m,
                0.035,
                MountingSurfaceMaterial.METAL,
                "property_owner",
                parent_id="garden.lightwell.floor",
                protected=True,
                tags=("lightwell", "fall-protection", "grate"),
            )
        )
    return tuple(result)


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    return _box_geometry(by_id[semantic_id])


def _box_geometry(item: SceneObject) -> BoxGeometry:
    geometry = item.geometry
    if not isinstance(geometry, BoxGeometry):
        raise ValueError(f"O5_FRONT_GARDEN_REQUIRES_BOX:{item.semantic_id}")
    return geometry


def _tag_value(tags: tuple[str, ...], prefix: str) -> str | None:
    return next(
        (tag.removeprefix(prefix) for tag in tags if tag.startswith(prefix)), None
    )


def _gate_opening_panel_height_m(item: SceneObject) -> float:
    tagged = _tag_value(item.tags, "gate-opening-panel-height-m:")
    return float(tagged) if tagged is not None else _box_geometry(item).size_z_m
