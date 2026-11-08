"""Build the mast guardrail keep-out volume set from the estimated map.

P0 has no separate estimated map: the generated scene is the map, and this is the
one place a scene object becomes a keep-out volume. The mast path planner and the
mast guardrail read the same set, so they cannot disagree about a clearance
([mast path planning ADR 02](../../../../../../docs/policy/features/mast-path-planning/ADR.md#02-the-planner-consumes-the-mast-guardrail-keep-out-volume-set)).

The target pane and its frame regions are the tips-only exemption. The boom and
the rigid head are tested against them. A window-owned return, a general wall,
and every other property scene object stay closed to every body.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.spatial.transform import Rotation

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowTargetSet
from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutSource,
    MastGuardrailKeepOutVolume,
    MastGuardrailKeepOutVolumeSet,
    MastGuardrailParameters,
    MastGuardrailVolumeClass,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
from robot_cleaner.simulation.scene.features.glazing.models import (
    PolygonPaneGeometry,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    TriangleMeshGeometry,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

# The classes whose faces the mast keeps a general-property clearance from. A
# window-owned return is classified before this set; a pane of another window
# is a house pane and is not the target's exemption.
_STRUCTURE_TYPES = frozenset(
    {
        SceneObjectType.HOUSE,
        SceneObjectType.ELEVATION_WALL,
        SceneObjectType.ROOF,
        SceneObjectType.ROOF_RIDGE,
        SceneObjectType.ROOF_FASCIA,
        SceneObjectType.ROOF_SOFFIT,
        SceneObjectType.GABLE,
        SceneObjectType.WALL,
        SceneObjectType.FENCE,
        SceneObjectType.GATE,
        SceneObjectType.VEHICLE,
        SceneObjectType.SHED,
        SceneObjectType.GREENHOUSE,
        SceneObjectType.EXTENSION,
        SceneObjectType.NEIGHBOUR_HOUSE,
        SceneObjectType.CHIMNEY,
        SceneObjectType.GUTTER,
        SceneObjectType.DOWNPIPE,
        SceneObjectType.PANE,
    }
)


@dataclass(frozen=True, slots=True)
class _Box:
    """One scene object's conservative oriented box in the world frame."""

    center_m: np.ndarray
    orientation_wxyz: np.ndarray
    half_extents_m: np.ndarray


def scene_keep_out(
    scene: ResidentialSceneSpec,
    target: WindowTargetSet,
    *,
    parameters: MastGuardrailParameters,
    brush: BrushParameters,
    observed_at_s: float,
) -> MastGuardrailKeepOutVolumeSet:
    """Return the keep-out set one window's plan and guardrail read.

    Every collidable scene object becomes one oriented box. The terrain is the
    height field rather than a scene object, and the terrain regions are its aliases,
    so neither is a volume. A kinematic-visual scene object has no collision geometry
    and is skipped.
    """
    if observed_at_s < 0.0 or not np.isfinite(observed_at_s):
        raise ValueError("MAST_KEEP_OUT_NEEDS_A_SIMULATION_TIME")
    window_id = target.geometry.window_id
    pane_ids = _target_pane_ids(scene, window_id)
    frame_ids = {region.region_id for region in target.geometry.frame_regions}
    volumes: list[MastGuardrailKeepOutVolume] = []
    for item in scene.objects:
        if item.terrain_region:
            continue
        if item.interaction_role is InteractionRole.KINEMATIC_VISUAL:
            continue
        box = _scene_object_box(item)
        if box is None:
            continue
        volume_class, tips_exempt = _classify(
            item, window_id=window_id, pane_ids=pane_ids, frame_ids=frame_ids
        )
        volumes.append(
            MastGuardrailKeepOutVolume(
                scene_object_id=item.semantic_id,
                volume_class=volume_class,
                center_m=box.center_m,
                orientation_wxyz=box.orientation_wxyz,
                half_extents_m=box.half_extents_m,
                clearance_m=_clearance(volume_class, parameters, brush),
                tips_exempt=tips_exempt,
            )
        )
    return MastGuardrailKeepOutVolumeSet(
        volumes=tuple(volumes),
        target_pane_id=_target_pane_id(scene, window_id, pane_ids),
        target_frame_ids=tuple(sorted(frame_ids)),
        source=MastGuardrailKeepOutSource.SCENE,
        observed_at_s=float(observed_at_s),
        highest_window_top_m=_highest_window_top(scene),
    )


def _target_pane_ids(scene: ResidentialSceneSpec, window_id: str) -> tuple[str, ...]:
    """Return the panes of the target window, including a split pane's columns."""
    prefix = f"{window_id}.pane"
    return tuple(
        item.semantic_id
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
        and (item.semantic_id == prefix or item.semantic_id.startswith(f"{prefix}."))
    )


def _target_pane_id(
    scene: ResidentialSceneSpec, window_id: str, pane_ids: tuple[str, ...]
) -> str | None:
    """Name the pane the set declares, preferring the window's main pane."""
    main = f"{window_id}.pane"
    if main in pane_ids:
        return main
    return pane_ids[0] if pane_ids else None


def _classify(
    item: SceneObject,
    *,
    window_id: str,
    pane_ids: tuple[str, ...],
    frame_ids: set[str],
) -> tuple[MastGuardrailVolumeClass, bool]:
    """Return one scene object's class and whether the tips are exempt."""
    if item.semantic_id in pane_ids:
        return MastGuardrailVolumeClass.TARGET, True
    if item.semantic_id in frame_ids:
        return MastGuardrailVolumeClass.TARGET, True
    if item.semantic_id.startswith(f"{window_id}."):
        if item.scene_object_type is SceneObjectType.WINDOW_SILL:
            return MastGuardrailVolumeClass.SILL, False
        if item.scene_object_type is SceneObjectType.ELEVATION_WALL:
            if item.semantic_id.endswith(".lintel"):
                return MastGuardrailVolumeClass.LINTEL, False
            if ".reveal." in item.semantic_id:
                return MastGuardrailVolumeClass.WINDOW_RETURN, False
    if item.scene_object_type in _STRUCTURE_TYPES:
        return MastGuardrailVolumeClass.GENERAL_WALL, False
    return MastGuardrailVolumeClass.SCENE_OBJECT, False


def _clearance(
    volume_class: MastGuardrailVolumeClass,
    parameters: MastGuardrailParameters,
    brush: BrushParameters,
) -> float:
    """Return the clearance the class keeps from its face."""
    match volume_class:
        case MastGuardrailVolumeClass.TARGET:
            return brush.minimum_carrier_clearance_m
        case (
            MastGuardrailVolumeClass.WINDOW_RETURN
            | MastGuardrailVolumeClass.SILL
            | MastGuardrailVolumeClass.LINTEL
        ):
            return parameters.window_return_clearance_m
        case (
            MastGuardrailVolumeClass.GENERAL_WALL
            | MastGuardrailVolumeClass.SCENE_OBJECT
        ):
            return parameters.general_wall_clearance_m


def _highest_window_top(scene: ResidentialSceneSpec) -> float | None:
    """Return the highest top of the job's target window glass."""
    targets = set(scene.job_specification.target_pane_ids)
    if not targets:
        return None
    tops = [
        item.geometry.world_frame_bounds.maximum.z_m
        for item in scene.objects
        if item.semantic_id in targets
        and isinstance(item.geometry, BoxGeometry | PolygonPaneGeometry)
    ]
    return max(tops) if tops else None


def _scene_object_box(item: SceneObject) -> _Box | None:
    """Return the conservative oriented box of one scene object."""
    match item.geometry:
        case HipRoofGeometry():
            return _mesh_box(item.geometry.shared_geometry)
        case BoxGeometry():
            return _box(
                center=np.array(
                    [
                        item.geometry.center_x_m,
                        item.geometry.center_y_m,
                        item.geometry.center_z_m,
                    ],
                    dtype=float,
                ),
                euler_deg=item.geometry.euler_deg,
                half_extents=np.array(
                    [
                        item.geometry.size_x_m / 2.0,
                        item.geometry.size_y_m / 2.0,
                        item.geometry.size_z_m / 2.0,
                    ],
                    dtype=float,
                ),
            )
        case PolygonPaneGeometry() | GablePrismGeometry():
            return _mesh_box(item.geometry.shared_geometry)
    return None


def _mesh_box(
    geometry: ExtrudedPolygon | TriangleMeshGeometry,
) -> _Box | None:
    """Box a mesh or an extruded polygon in its own frame."""
    if isinstance(geometry, ExtrudedPolygon):
        xs = [point[0] for point in geometry.vertices_xy_m]
        ys = [point[1] for point in geometry.vertices_xy_m]
        local_low = np.array([min(xs), min(ys), -geometry.height_m / 2.0])
        local_high = np.array([max(xs), max(ys), geometry.height_m / 2.0])
    else:
        vertices = np.array(
            [[vertex.x_m, vertex.y_m, vertex.z_m] for vertex in geometry.vertices],
            dtype=float,
        )
        local_low = vertices.min(axis=0)
        local_high = vertices.max(axis=0)
    local_center = 0.5 * (local_low + local_high)
    transform = geometry.transform
    rotation = _rotation((transform.roll_deg, transform.pitch_deg, transform.yaw_deg))
    return _box(
        center=np.array(
            [
                transform.translation.x_m,
                transform.translation.y_m,
                transform.translation.z_m,
            ],
            dtype=float,
        )
        + rotation @ local_center,
        euler_deg=(
            transform.roll_deg,
            transform.pitch_deg,
            transform.yaw_deg,
        ),
        half_extents=0.5 * (local_high - local_low),
    )


def _box(
    *,
    center: np.ndarray,
    euler_deg: tuple[float, float, float],
    half_extents: np.ndarray,
) -> _Box | None:
    """Return a box when it has extent, or `None` for a degenerate scene object."""
    if bool(np.any(half_extents <= 0.0)):
        return None
    rotation = _rotation(euler_deg)
    quaternion = Rotation.from_matrix(rotation).as_quat()
    return _Box(
        center_m=center,
        orientation_wxyz=np.array(
            [quaternion[3], quaternion[0], quaternion[1], quaternion[2]],
            dtype=float,
        ),
        half_extents_m=half_extents,
    )


def _rotation(euler_deg: tuple[float, float, float]) -> np.ndarray:
    """Return the extrinsic XYZ rotation the scene's boxes use."""
    return Rotation.from_euler("xyz", euler_deg, degrees=True).as_matrix()
