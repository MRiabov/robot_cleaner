"""Compile and build simulator-neutral hinged residential gates."""

from __future__ import annotations

from math import cos, radians, sin

from robot_cleaner.simulation.scene.features.front_garden.operable_gate_models import (
    GateHingeEdge,
    OperableGateMotion,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.models import SceneObject

_SIDE_GATE_MAXIMUM_OPENING_DEG = 90.0
_SIDE_GATE_OPENING_DEG = 78.0


def compile_operable_side_gate(
    objects: list[SceneObject], seed: int
) -> tuple[list[SceneObject], tuple[OperableGateMotion, ...]]:
    """Give every usable side opening panel a seeded pose and hinge contract."""
    gate_ids = tuple(
        gate_id
        for gate_id in ("access.side-gate", "access.side-gate.secondary")
        if any(item.semantic_id == gate_id for item in objects)
    )
    transformed = objects
    states: list[OperableGateMotion] = []
    for index, gate_id in enumerate(gate_ids):
        transformed, run_state = _compile_one_side_gate(
            transformed, seed + index, gate_id
        )
        if run_state is not None:
            states.append(run_state)
    return transformed, tuple(states)


def _compile_one_side_gate(
    objects: list[SceneObject], seed: int, gate_id: str
) -> tuple[list[SceneObject], OperableGateMotion | None]:
    by_id = {item.semantic_id: item for item in objects}
    gate = by_id.get(gate_id)
    if gate is None:
        return objects, None
    closed_gate = _box(gate)
    hinge_edge = GateHingeEdge.EAST if "hinge:east" in gate.tags else GateHingeEdge.WEST
    hinge_x_m = closed_gate.center_x_m + (
        closed_gate.size_x_m / 2.0
        if hinge_edge is GateHingeEdge.EAST
        else -closed_gate.size_x_m / 2.0
    )
    hinge_y_m = closed_gate.center_y_m
    moving_ids = tuple(
        item.semantic_id
        for item in objects
        if item.semantic_id == gate.semantic_id
        or (
            item.parent_id == gate.semantic_id
            and "gate-post" not in item.tags
            and "fixed-infill" not in item.tags
        )
    )
    opening_angle_deg = _SIDE_GATE_OPENING_DEG if seed % 2 else 0.0
    transformed = _move_members(
        objects,
        moving_ids,
        hinge_edge,
        hinge_x_m,
        hinge_y_m,
        opening_angle_deg,
    )
    transformed_by_id = {item.semantic_id: item for item in transformed}
    root = transformed_by_id[gate.semantic_id]
    transformed_by_id[gate.semantic_id] = root.model_copy(
        update={
            "tags": tuple(
                tag
                for tag in root.tags
                if not tag.startswith(("gate-position:", "opening-angle-deg:"))
            )
            + (
                "gate-position:open" if opening_angle_deg else "gate-position:closed",
                f"opening-angle-deg:{opening_angle_deg:.1f}",
            )
        }
    )
    transformed = [transformed_by_id[item.semantic_id] for item in transformed]
    envelope_members = (
        *(_box(by_id[semantic_id]) for semantic_id in moving_ids),
        *(
            _box(item)
            for item in _move_members(
                objects,
                moving_ids,
                hinge_edge,
                hinge_x_m,
                hinge_y_m,
                _SIDE_GATE_MAXIMUM_OPENING_DEG,
            )
            if item.semantic_id in moving_ids
        ),
    )
    envelope_bounds = tuple(item.world_frame_bounds for item in envelope_members)
    minimum_x_m = min(item.minimum.x_m for item in envelope_bounds)
    maximum_x_m = max(item.maximum.x_m for item in envelope_bounds)
    minimum_y_m = min(item.minimum.y_m for item in envelope_bounds)
    maximum_y_m = max(item.maximum.y_m for item in envelope_bounds)
    minimum_z_m = min(item.minimum.z_m for item in envelope_bounds)
    maximum_z_m = max(item.maximum.z_m for item in envelope_bounds)
    envelope = BoxGeometry(
        center_x_m=(minimum_x_m + maximum_x_m) / 2.0,
        center_y_m=(minimum_y_m + maximum_y_m) / 2.0,
        center_z_m=(minimum_z_m + maximum_z_m) / 2.0,
        size_x_m=maximum_x_m - minimum_x_m,
        size_y_m=maximum_y_m - minimum_y_m,
        size_z_m=maximum_z_m - minimum_z_m,
    )
    return transformed, OperableGateMotion(
        gate_id=gate.semantic_id,
        hinge_edge=hinge_edge,
        hinge_x_m=hinge_x_m,
        hinge_y_m=hinge_y_m,
        opening_angle_deg=opening_angle_deg,
        maximum_opening_angle_deg=_SIDE_GATE_MAXIMUM_OPENING_DEG,
        motion_envelope=envelope.shared_geometry,
        moving_member_ids=moving_ids,
    )


def operable_gate_motion_frame_geometries(
    objects: tuple[SceneObject, ...],
    run_state: OperableGateMotion,
    progress: float,
) -> dict[str, BoxGeometry]:
    """Return the complete opening panel assembly at a closed-to-maximum-open step."""
    if not 0.0 <= progress <= 1.0:
        raise ValueError("O5_GATE_MOTION_PROGRESS_OUT_OF_RANGE")
    current = {item.semantic_id: item for item in objects}
    closed = _move_members(
        list(objects),
        run_state.moving_member_ids,
        run_state.hinge_edge,
        run_state.hinge_x_m,
        run_state.hinge_y_m,
        -run_state.opening_angle_deg,
    )
    closed_by_id = {item.semantic_id: item for item in closed}
    restored = [closed_by_id.get(item.semantic_id, item) for item in objects]
    frame = _move_members(
        restored,
        run_state.moving_member_ids,
        run_state.hinge_edge,
        run_state.hinge_x_m,
        run_state.hinge_y_m,
        run_state.maximum_opening_angle_deg * progress,
    )
    frame_by_id = {item.semantic_id: item for item in frame}
    return {
        semantic_id: _box(frame_by_id.get(semantic_id, current[semantic_id]))
        for semantic_id in run_state.moving_member_ids
    }


def _move_members(
    objects: list[SceneObject] | tuple[SceneObject, ...],
    moving_ids: tuple[str, ...],
    hinge_edge: GateHingeEdge,
    hinge_x_m: float,
    hinge_y_m: float,
    opening_angle_deg: float,
) -> list[SceneObject]:
    signed_angle_deg = (
        -opening_angle_deg if hinge_edge is GateHingeEdge.EAST else opening_angle_deg
    )
    angle_rad = radians(signed_angle_deg)
    cosine = cos(angle_rad)
    sine = sin(angle_rad)
    moving = set(moving_ids)
    result: list[SceneObject] = []
    for item in objects:
        if item.semantic_id not in moving:
            result.append(item)
            continue
        geometry = _box(item)
        offset_x_m = geometry.center_x_m - hinge_x_m
        offset_y_m = geometry.center_y_m - hinge_y_m
        result.append(
            item.model_copy(
                update={
                    "geometry": geometry.model_copy(
                        update={
                            "center_x_m": hinge_x_m
                            + offset_x_m * cosine
                            - offset_y_m * sine,
                            "center_y_m": hinge_y_m
                            + offset_x_m * sine
                            + offset_y_m * cosine,
                            "yaw_deg": geometry.yaw_deg + signed_angle_deg,
                        }
                    )
                }
            )
        )
    return result


def _box(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O5_OPERABLE_GATE_REQUIRES_BOX:{item.semantic_id}")
    return item.geometry
