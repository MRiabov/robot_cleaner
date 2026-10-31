"""Compile realistic open window sections and their operating hardware."""

from __future__ import annotations

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.features.glazing.motion_geometry import (
    CasementMotionGeometry,
    TopHungMotionGeometry,
    derive_casement_motion_geometry,
    derive_top_hung_motion_geometry,
    derive_vertical_sash_motion_geometry,
)
from robot_cleaner.simulation.scene.features.glazing.operable_window_models import (
    OperableWindowState,
    WindowHingeEdge,
    WindowOperatingStyle,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectKind

OPERABLE_WINDOW_PROFILE_IDS = frozenset({"dublin-operable-windows"})
_FRONT_SASH_PROJECTION_M = 0.17
_VERTICAL_SASH_TRACK_OFFSET_M = -0.045


def compile_operable_window_examples(
    objects: list[SceneObject], profile_id: str
) -> tuple[list[SceneObject], tuple[OperableWindowState, ...]]:
    """Substitute three open mechanisms into two complete window assemblies.

    The stable pane identifier is retained and its geometry is replaced.  No
    closed pane is left underneath an open leaf.  Every pane in an assembly
    containing an open section is removed from the cleaning denominator.
    """
    if profile_id not in OPERABLE_WINDOW_PROFILE_IDS:
        return objects, ()
    compiled = list(objects)
    for window_id in (
        "house.window.front.left",
        "house.window.front.upper.centre",
    ):
        _mark_operable_assembly_non_target(compiled, window_id)

    side_source = _pane(compiled, "house.window.front.left.pane.column.1")
    side_closed_leaf = _project_front_sash(_box(side_source))
    side_motion = derive_casement_motion_geometry(
        side_closed_leaf,
        hinge_local_x_m=side_closed_leaf.size_x_m / 2.0,
        opening_yaw_deg=55.0,
        maximum_opening_yaw_deg=90.0,
    )
    side_hardware = _replace_with_open_leaf(
        compiled,
        side_source,
        side_closed_leaf,
        side_motion.open_leaf,
        style_tag="side-hung",
        hardware=(
            ("restrictor-stay.bottom", side_motion.restrictor_stays[0]),
            ("restrictor-stay.top", side_motion.restrictor_stays[1]),
        ),
        hardware_role_tag="opening-restrictor",
    )

    top_source = _pane(compiled, "house.window.front.left.pane")
    top_closed_leaf = _project_front_sash(_box(top_source))
    top_motion = derive_top_hung_motion_geometry(
        top_closed_leaf, opening_angle_deg=35.0, maximum_opening_angle_deg=45.0
    )
    top_hardware = _replace_with_open_leaf(
        compiled,
        top_source,
        top_closed_leaf,
        top_motion.open_leaf,
        style_tag="top-hung-awning",
        hardware=(
            ("restrictor-stay.west", top_motion.restrictor_stays[0]),
            ("restrictor-stay.east", top_motion.restrictor_stays[1]),
        ),
        hardware_role_tag="opening-restrictor",
    )

    sash_source = _pane(compiled, "house.window.front.upper.centre.pane")
    sash_motion = derive_vertical_sash_motion_geometry(
        _box(sash_source),
        travel_m=0.28,
        maximum_travel_m=0.36,
        track_offset_m=_VERTICAL_SASH_TRACK_OFFSET_M,
    )
    sash_hardware = _replace_with_open_leaf(
        compiled,
        sash_source,
        _box(sash_source),
        sash_motion.open_leaf,
        style_tag="vertical-sliding-sash",
        hardware=(
            ("balance-channel.west", sash_motion.balance_channels[0]),
            ("balance-channel.east", sash_motion.balance_channels[1]),
        ),
        hardware_role_tag="sash-balance-channel",
    )
    return compiled, (
        _hinged_state(
            side_source,
            WindowOperatingStyle.SIDE_HUNG_CASEMENT,
            WindowHingeEdge.RIGHT,
            55.0,
            90.0,
            side_motion,
            side_hardware,
        ),
        _hinged_state(
            top_source,
            WindowOperatingStyle.TOP_HUNG_AWNING,
            WindowHingeEdge.TOP,
            35.0,
            45.0,
            top_motion,
            top_hardware,
        ),
        OperableWindowState(
            window_id=_window_id(sash_source.semantic_id),
            pane_id=sash_source.semantic_id,
            style=WindowOperatingStyle.VERTICAL_SLIDING_SASH,
            travel_m=0.28,
            maximum_travel_m=0.36,
            motion_envelope=sash_motion.motion_envelope.shared_geometry,
            hardware_ids=sash_hardware,
        ),
    )


def operable_motion_frame_geometries(
    objects: tuple[SceneObject, ...],
    states: tuple[OperableWindowState, ...],
    progress: float,
) -> dict[str, BoxGeometry]:
    """Return exact moving geometry for one closed-to-open visual-review frame."""
    if not 0.0 <= progress <= 1.0:
        raise ValueError("O4_OPERABLE_MOTION_PROGRESS_OUT_OF_RANGE")
    by_id = {item.semantic_id: item for item in objects}
    frame: dict[str, BoxGeometry] = {}
    for state in states:
        final_leaf = _box(by_id[state.pane_id])
        if state.style is WindowOperatingStyle.VERTICAL_SLIDING_SASH:
            if state.travel_m is None or state.maximum_travel_m is None:
                raise ValueError("O4_SLIDING_SASH_TRAVEL_REQUIRED")
            closed_leaf = final_leaf.model_copy(
                update={
                    "center_y_m": final_leaf.center_y_m - _VERTICAL_SASH_TRACK_OFFSET_M,
                    "center_z_m": final_leaf.center_z_m - state.travel_m,
                }
            )
            motion = derive_vertical_sash_motion_geometry(
                closed_leaf,
                travel_m=state.travel_m * progress,
                maximum_travel_m=state.maximum_travel_m,
                track_offset_m=_VERTICAL_SASH_TRACK_OFFSET_M * progress,
            )
            leaf = motion.open_leaf
        else:
            closed_leaf = _closed_leaf_from_rebate(by_id, state.pane_id, final_leaf)
            if (
                state.opening_angle_deg is None
                or state.maximum_opening_angle_deg is None
            ):
                raise ValueError("O4_HINGED_WINDOW_ANGLE_REQUIRED")
            if state.style is WindowOperatingStyle.SIDE_HUNG_CASEMENT:
                signed_final_angle_deg = final_leaf.yaw_deg - closed_leaf.yaw_deg
                motion = derive_casement_motion_geometry(
                    closed_leaf,
                    hinge_local_x_m=(
                        -closed_leaf.size_x_m / 2.0
                        if state.hinge_edge is WindowHingeEdge.LEFT
                        else closed_leaf.size_x_m / 2.0
                    ),
                    opening_yaw_deg=signed_final_angle_deg * progress,
                    maximum_opening_yaw_deg=state.maximum_opening_angle_deg,
                )
            else:
                motion = derive_top_hung_motion_geometry(
                    closed_leaf,
                    opening_angle_deg=state.opening_angle_deg * progress,
                    maximum_opening_angle_deg=state.maximum_opening_angle_deg,
                )
            leaf = motion.open_leaf
            for hardware_id, geometry in zip(
                state.hardware_ids, motion.restrictor_stays, strict=True
            ):
                frame[hardware_id] = geometry
        frame[state.pane_id] = leaf
        for member in _sash_frame(
            state.pane_id,
            leaf,
            {
                WindowOperatingStyle.SIDE_HUNG_CASEMENT: "side-hung",
                WindowOperatingStyle.TOP_HUNG_AWNING: "top-hung-awning",
                WindowOperatingStyle.VERTICAL_SLIDING_SASH: "vertical-sliding-sash",
            }[state.style],
        ):
            frame[member.semantic_id] = _box(member)
    if progress == 1.0:
        return {semantic_id: _box(by_id[semantic_id]) for semantic_id in frame}
    return frame


def _closed_leaf_from_rebate(
    by_id: dict[str, SceneObject], pane_id: str, final_leaf: BoxGeometry
) -> BoxGeometry:
    west = _box(by_id[f"{pane_id}.closed-rebate.west"])
    east = _box(by_id[f"{pane_id}.closed-rebate.east"])
    bottom = _box(by_id[f"{pane_id}.closed-rebate.bottom"])
    top = _box(by_id[f"{pane_id}.closed-rebate.top"])
    return final_leaf.model_copy(
        update={
            "center_x_m": (west.center_x_m + east.center_x_m) / 2.0,
            "center_y_m": west.center_y_m - 0.025,
            "center_z_m": (bottom.center_z_m + top.center_z_m) / 2.0,
            "roll_deg": 0.0,
            "pitch_deg": 0.0,
            "yaw_deg": 0.0,
        }
    )


def _mark_operable_assembly_non_target(
    objects: list[SceneObject], window_id: str
) -> None:
    for index, item in enumerate(objects):
        if (
            item.scene_object_kind is not SceneObjectKind.PANE
            or not item.semantic_id.startswith(f"{window_id}.pane")
        ):
            continue
        tags = tuple(tag for tag in item.tags if tag != "cleanable")
        objects[index] = item.model_copy(
            update={
                "reachable": False,
                "tags": (*tags, "complex-glazing", "operable-window", "do-not-clean"),
            }
        )


def _replace_with_open_leaf(
    objects: list[SceneObject],
    source: SceneObject,
    closed_leaf: BoxGeometry,
    open_leaf: BoxGeometry,
    *,
    style_tag: str,
    hardware: tuple[tuple[str, BoxGeometry], tuple[str, BoxGeometry]],
    hardware_role_tag: str,
) -> tuple[str, ...]:
    source_index = next(
        index
        for index, item in enumerate(objects)
        if item.semantic_id == source.semantic_id
    )
    current = objects[source_index]
    objects[source_index] = current.model_copy(
        update={
            "geometry": open_leaf,
            "protected": True,
            "tags": (*current.tags, "open-state", "operable-leaf", style_tag),
        }
    )
    if style_tag != "vertical-sliding-sash":
        objects.extend(_closed_sash_rebate(source.semantic_id, closed_leaf, style_tag))
    objects.extend(_sash_frame(source.semantic_id, open_leaf, style_tag))
    hardware_ids: list[str] = []
    for suffix, geometry in hardware:
        semantic_id = f"{source.semantic_id}.{suffix}"
        hardware_ids.append(semantic_id)
        objects.append(
            _scene_object(
                semantic_id,
                SceneObjectKind.WINDOW_FRAME,
                geometry.center_x_m,
                geometry.center_y_m,
                geometry.center_z_m,
                geometry.size_x_m,
                geometry.size_y_m,
                geometry.size_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                pitch_deg=geometry.pitch_deg,
                yaw_deg=geometry.yaw_deg,
                tags=(
                    "operable-window-hardware",
                    hardware_role_tag,
                    style_tag,
                ),
            )
        )
    return tuple(hardware_ids)


def _project_front_sash(source: BoxGeometry) -> BoxGeometry:
    """Move a front-facade sash into the outward track before opening it."""
    return source.model_copy(
        update={"center_y_m": source.center_y_m - _FRONT_SASH_PROJECTION_M}
    )


def _closed_sash_rebate(
    pane_id: str, closed_leaf: BoxGeometry, style_tag: str
) -> tuple[SceneObject, ...]:
    """Compile the fixed perimeter channel that receives the closed sash."""
    rail_width_m = 0.025
    rail_depth_m = 0.025
    # The channel sits just behind the projected sash but remains wholly in
    # front of the fixed outer frame. It is visible only while the leaf is open.
    center_y_m = closed_leaf.center_y_m + 0.025
    members: list[SceneObject] = []
    for edge, center_x_m in (
        ("west", closed_leaf.center_x_m - closed_leaf.size_x_m / 2.0),
        ("east", closed_leaf.center_x_m + closed_leaf.size_x_m / 2.0),
    ):
        members.append(
            _scene_object(
                f"{pane_id}.closed-rebate.{edge}",
                SceneObjectKind.WINDOW_FRAME,
                center_x_m,
                center_y_m,
                closed_leaf.center_z_m,
                rail_width_m,
                rail_depth_m,
                closed_leaf.size_z_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("closed-sash-rebate", "operable-window-hardware", style_tag),
            )
        )
    for edge, center_z_m in (
        ("bottom", closed_leaf.center_z_m - closed_leaf.size_z_m / 2.0),
        ("top", closed_leaf.center_z_m + closed_leaf.size_z_m / 2.0),
    ):
        members.append(
            _scene_object(
                f"{pane_id}.closed-rebate.{edge}",
                SceneObjectKind.WINDOW_FRAME,
                closed_leaf.center_x_m,
                center_y_m,
                center_z_m,
                closed_leaf.size_x_m,
                rail_depth_m,
                rail_width_m,
                SurfaceMaterial.METAL,
                parent_id="house.main",
                protected=True,
                tags=("closed-sash-rebate", "operable-window-hardware", style_tag),
            )
        )
    return tuple(members)


def _sash_frame(
    pane_id: str, leaf: BoxGeometry, style_tag: str
) -> tuple[SceneObject, ...]:
    thickness_m = 0.045
    depth_m = max(0.065, leaf.size_y_m + 0.025)
    transform = leaf.shared_geometry.transform
    members: list[SceneObject] = []
    for edge, local_x_m in (
        ("west", -leaf.size_x_m / 2.0 - thickness_m / 2.0),
        ("east", leaf.size_x_m / 2.0 + thickness_m / 2.0),
    ):
        center = transform.apply(Vec3(x_m=local_x_m, y_m=0.0, z_m=0.0))
        members.append(
            _sash_member(
                f"{pane_id}.sash-frame.{edge}",
                center,
                thickness_m,
                depth_m,
                leaf.size_z_m + 2.0 * thickness_m,
                leaf,
                style_tag,
            )
        )
    for edge, local_z_m in (
        ("bottom", -leaf.size_z_m / 2.0 - thickness_m / 2.0),
        ("top", leaf.size_z_m / 2.0 + thickness_m / 2.0),
    ):
        center = transform.apply(Vec3(x_m=0.0, y_m=0.0, z_m=local_z_m))
        members.append(
            _sash_member(
                f"{pane_id}.sash-frame.{edge}",
                center,
                leaf.size_x_m + 2.0 * thickness_m,
                depth_m,
                thickness_m,
                leaf,
                style_tag,
            )
        )
    return tuple(members)


def _sash_member(
    semantic_id: str,
    center: Vec3,
    size_x_m: float,
    size_y_m: float,
    size_z_m: float,
    leaf: BoxGeometry,
    style_tag: str,
) -> SceneObject:
    return _scene_object(
        semantic_id,
        SceneObjectKind.WINDOW_FRAME,
        center.x_m,
        center.y_m,
        center.z_m,
        size_x_m,
        size_y_m,
        size_z_m,
        SurfaceMaterial.UPVC,
        parent_id="house.main",
        protected=True,
        roll_deg=leaf.roll_deg,
        pitch_deg=leaf.pitch_deg,
        yaw_deg=leaf.yaw_deg,
        tags=("operable-sash-frame", "open-state", style_tag),
    )


def _hinged_state(
    source: SceneObject,
    style: WindowOperatingStyle,
    hinge_edge: WindowHingeEdge,
    opening_angle_deg: float,
    maximum_opening_angle_deg: float,
    motion: CasementMotionGeometry | TopHungMotionGeometry,
    hardware_ids: tuple[str, ...],
) -> OperableWindowState:
    return OperableWindowState(
        window_id=_window_id(source.semantic_id),
        pane_id=source.semantic_id,
        style=style,
        hinge_edge=hinge_edge,
        opening_angle_deg=opening_angle_deg,
        maximum_opening_angle_deg=maximum_opening_angle_deg,
        motion_envelope=motion.motion_envelope.shared_geometry,
        hardware_ids=hardware_ids,
    )


def _pane(objects: list[SceneObject], semantic_id: str) -> SceneObject:
    return next(item for item in objects if item.semantic_id == semantic_id)


def _box(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O4_OPERABLE_WINDOW_REQUIRES_BOX_PANE:{item.semantic_id}")
    return item.geometry


def _window_id(pane_id: str) -> str:
    return pane_id.split(".pane", maxsplit=1)[0]
