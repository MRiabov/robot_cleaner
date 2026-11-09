"""Build a whole-window target from a generated scene.

The window-local frame is derived from the pane surfaces, not from a
hand-written constant. The executor that runs a plan against it lives in
`executor.py`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStrokeRegion,
    ExteriorMemberInterval,
    FrameRegion,
    WindowGeometry,
    WindowPanelGeometry,
    WindowWallReturn,
)
from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.hardware_definition.kinematics import FloatArray
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.models import (
    ResidentialPaneSurface,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

Vec3Tuple = tuple[float, float, float]

# The outer boom is a 0.105 m tube; 0.06 m keeps the tube itself off a member.
BOOM_CLEARANCE_M = 0.06
# The brush and head reach this far past the boom tip, and they are meant to
# touch the pane surface the boom is aimed at.
BRUSH_REACH_M = 0.20


class WindowFrame(BaseModel):
    """The physical frame the whole-window plan is expressed in."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    origin: Vec3Tuple
    u_axis: Vec3Tuple
    v_axis: Vec3Tuple
    normal: Vec3Tuple
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]
    glass_depth_m: Annotated[float, Field(ge=0.0)] = 0.0

    def to_world_frame(self, u_m: float, v_m: float, depth_m: float) -> Vec3Tuple:
        point = self.points_to_world_frame(np.asarray([[u_m, v_m, depth_m]]))[0]
        return (float(point[0]), float(point[1]), float(point[2]))

    def project(self, point: Vec3Tuple) -> tuple[float, float, float]:
        projected = self.project_points(np.asarray(point, dtype=float))
        return (float(projected[0]), float(projected[1]), float(projected[2]))

    def points_to_world_frame(self, window_points: FloatArray) -> FloatArray:
        """Map `(..., 3)` u, v, depth rows to world-frame points."""
        return np.asarray(self.origin) + window_points @ self._axes()

    def project_points(self, points_world_frame: FloatArray) -> FloatArray:
        """Map `(..., 3)` world-frame points to u, v, depth rows."""
        return (points_world_frame - np.asarray(self.origin)) @ self._axes().T

    def _axes(self) -> FloatArray:
        return np.asarray((self.u_axis, self.v_axis, self.normal), dtype=float)


class WindowApproachObstacle(BaseModel):
    """One member the boom must stay outside, in window-frame coordinates.

    The extent is the projection of the member's box onto the window plane and
    its most outward depth. A boom point inside the extent and no deeper than
    the exterior depth is inside the member's volume, so the straight mast
    cannot reach past it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    obstacle_id: Annotated[str, Field(min_length=1)]
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    exterior_depth_m: Annotated[float, Field(ge=0.0)]


class WindowTargetSet(BaseModel):
    """A window's planner geometry, frame, and qualified approach pose."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry: WindowGeometry
    frame: WindowFrame
    approach_x_m: float
    approach_y_m: float
    heading_rad: float
    # How far each cleanable region stands proud of the glass. A frame face,
    # a lintel and a sill do not lie on the pane surface, so one glass depth for
    # every stroke drives the brush through the member it is meant to touch.
    region_proud_of_glass_m: Mapping[CleaningStrokeRegion, float] = Field(
        default_factory=dict
    )
    # Members that stand in front of the glass and can block a straight boom.
    approach_obstacles: tuple[WindowApproachObstacle, ...] = ()


def build_window_target(scene: ResidentialSceneSpec, window_id: str) -> WindowTargetSet:
    """Derive the planner geometry and the physical frame for one window."""
    surfaces = [item for item in scene.pane_surfaces if item.window_id == window_id]
    if not surfaces:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_PANES:{window_id}")
    objects = {item.semantic_id: item for item in scene.objects}
    world_frame_points: list[Vec3] = []
    pane_bounds: dict[str, tuple[float, float, float, float]] = {}
    for pane_surface in surfaces:
        points = [
            pane_surface.pane_surface_outline.transform.apply(
                Vec3(x_m=vertex.x_m, y_m=vertex.y_m, z_m=0.0)
            )
            for vertex in pane_surface.pane_surface_outline.vertices
        ]
        world_frame_points.extend(points)
        pane_bounds[pane_surface.pane_id] = (
            min(point.x_m for point in points),
            max(point.x_m for point in points),
            min(point.z_m for point in points),
            max(point.z_m for point in points),
        )
    u_min = min(bounds[0] for bounds in pane_bounds.values())
    u_max = max(bounds[1] for bounds in pane_bounds.values())
    v_min = min(bounds[2] for bounds in pane_bounds.values())
    v_max = max(bounds[3] for bounds in pane_bounds.values())
    plane_y = float(np.mean([point.y_m for point in world_frame_points]))
    normal = surfaces[0].approach_vector
    width_m = u_max - u_min
    height_m = v_max - v_min
    panels = tuple(
        WindowPanelGeometry(
            panel_id=pane_id,
            lower_x_m=bounds[0] - u_min,
            upper_x_m=bounds[1] - u_min,
            lower_y_m=bounds[2] - v_min,
            upper_y_m=bounds[3] - v_min,
        )
        for pane_id, bounds in sorted(pane_bounds.items())
    )
    members: list[ExteriorMemberInterval] = []
    for item in scene.objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if item.scene_object_type is not SceneObjectType.WINDOW_FRAME:
            continue
        if not isinstance(item.geometry, BoxGeometry):
            continue
        if item.geometry.size_z_m <= item.geometry.size_x_m:
            continue
        lower_m = max(
            0.0, item.geometry.center_x_m - item.geometry.size_x_m / 2.0 - u_min
        )
        upper_m = min(
            width_m, item.geometry.center_x_m + item.geometry.size_x_m / 2.0 - u_min
        )
        if upper_m > lower_m:
            members.append(
                ExteriorMemberInterval(
                    member_id=item.semantic_id,
                    lower_x_m=lower_m,
                    upper_x_m=upper_m,
                )
            )
    top = objects.get(f"{window_id}.frame.top")
    top_contact = (
        top.geometry.center_z_m - v_min
        if top is not None and isinstance(top.geometry, BoxGeometry)
        else None
    )
    if top_contact is not None and top_contact <= height_m:
        top_contact = None
    thickness = _window_thickness(surfaces, objects)
    glass_face_depth_m = thickness / 2.0
    frame = WindowFrame(
        window_id=window_id,
        origin=(u_min, plane_y, v_min),
        u_axis=(1.0, 0.0, 0.0),
        v_axis=(0.0, 0.0, 1.0),
        normal=(normal.x_m, normal.y_m, normal.z_m),
        width_m=width_m,
        height_m=height_m,
        glass_depth_m=thickness / 2.0,
    )
    extents = _window_member_extents(scene.objects, window_id, frame)
    geometry = WindowGeometry(
        window_id=window_id,
        frame_id=surfaces[0].elevation_id,
        width_m=width_m,
        height_m=height_m,
        panels=panels,
        exterior_members=tuple(members),
        frame_regions=_frame_regions(
            scene.objects, window_id, extents, glass_face_depth_m
        ),
        wall_returns=_wall_returns(scene.objects, window_id, extents),
        top_frame_contact_y_m=top_contact,
    )
    approach = next(
        (pose for pose in scene.approach_poses if pose.window_id == window_id),
        None,
    )
    if approach is None:
        raise ValueError(f"WINDOW_TARGET_HAS_NO_APPROACH_POSE:{window_id}")
    return WindowTargetSet(
        geometry=geometry,
        frame=frame,
        approach_x_m=approach.position.x_m,
        approach_y_m=approach.position.y_m,
        heading_rad=approach.heading_rad,
        region_proud_of_glass_m=_region_proud_of_glass(
            extents, window_id, glass_face_depth_m
        ),
        approach_obstacles=tuple(
            WindowApproachObstacle(
                obstacle_id=extent.member_id,
                lower_x_m=extent.lower_x_m,
                upper_x_m=extent.upper_x_m,
                lower_y_m=extent.lower_y_m,
                upper_y_m=extent.upper_y_m,
                exterior_depth_m=extent.exterior_depth_m,
            )
            for extent in extents
            if extent.exterior_depth_m > glass_face_depth_m + 0.002
        ),
    )


class _MemberExtent(BaseModel):
    """One window member's footprint in window-frame coordinates."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    member_id: str
    lower_x_m: float
    upper_x_m: float
    lower_y_m: float
    upper_y_m: float
    exterior_depth_m: float


def _window_member_extents(
    objects: Sequence[SceneObject], window_id: str, frame: WindowFrame
) -> list[_MemberExtent]:
    """Project every box owned by the window onto the window frame."""
    extents: list[_MemberExtent] = []
    for item in objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if not isinstance(item.geometry, BoxGeometry):
            continue
        corners = [
            frame.project((float(point[0]), float(point[1]), float(point[2])))
            for point in _box_corners(item.geometry)
        ]
        extents.append(
            _MemberExtent(
                member_id=item.semantic_id,
                lower_x_m=min(point[0] for point in corners),
                upper_x_m=max(point[0] for point in corners),
                lower_y_m=min(point[1] for point in corners),
                upper_y_m=max(point[1] for point in corners),
                exterior_depth_m=max(point[2] for point in corners),
            )
        )
    return extents


def _frame_regions(
    objects: Sequence[SceneObject],
    window_id: str,
    extents: Sequence[_MemberExtent],
    glass_face_depth_m: float,
) -> tuple[FrameRegion, ...]:
    """Derive one required region per plastic member on the glass."""
    by_id = {extent.member_id: extent for extent in extents}
    regions: list[FrameRegion] = []
    for item in objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if item.scene_object_type is not SceneObjectType.WINDOW_FRAME:
            continue
        if item.interaction_role is InteractionRole.KINEMATIC_VISUAL:
            # Between-glass Georgian bars are visual only: nothing to sweep.
            continue
        extent = by_id.get(item.semantic_id)
        if extent is None:
            continue
        regions.append(
            FrameRegion(
                region_id=item.semantic_id,
                contact_region=_frame_region_class(item.semantic_id),
                lower_x_m=extent.lower_x_m,
                upper_x_m=extent.upper_x_m,
                lower_y_m=extent.lower_y_m,
                upper_y_m=extent.upper_y_m,
                proud_of_glass_m=max(0.0, extent.exterior_depth_m - glass_face_depth_m),
            )
        )
    return tuple(sorted(regions, key=lambda region: region.region_id))


def _wall_returns(
    objects: Sequence[SceneObject],
    window_id: str,
    extents: Sequence[_MemberExtent],
) -> tuple[WindowWallReturn, ...]:
    """Return every wall return the window owns, in window-frame coordinates.

    The lintel and the reveals are `ELEVATION_WALL` boxes: they are not plastic
    members and no head may enter them, so they are carried apart from the frame
    regions and the approach obstacles
    ([ADR 09](../../../../../../docs/policy/features/cleaning/ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).
    """
    by_id = {extent.member_id: extent for extent in extents}
    returns: list[WindowWallReturn] = []
    for item in objects:
        if not item.semantic_id.startswith(f"{window_id}."):
            continue
        if item.scene_object_type is not SceneObjectType.ELEVATION_WALL:
            continue
        extent = by_id.get(item.semantic_id)
        if extent is None:
            continue
        returns.append(
            WindowWallReturn(
                return_id=extent.member_id,
                lower_x_m=extent.lower_x_m,
                upper_x_m=extent.upper_x_m,
                lower_y_m=extent.lower_y_m,
                upper_y_m=extent.upper_y_m,
                exterior_depth_m=extent.exterior_depth_m,
            )
        )
    return tuple(sorted(returns, key=lambda item: item.return_id))


def _frame_region_class(semantic_id: str) -> CleaningStrokeRegion:
    """Name the plastic member a window-frame scene object is."""
    if semantic_id.endswith(".frame.top"):
        return CleaningStrokeRegion.FRAME_TOP
    if semantic_id.endswith(".frame.bottom"):
        return CleaningStrokeRegion.FRAME_BOTTOM
    if semantic_id.endswith((".frame.west", ".frame.east")):
        return CleaningStrokeRegion.FRAME_STILE
    if ".mullion." in semantic_id:
        return CleaningStrokeRegion.FRAME_MULLION
    if ".transom." in semantic_id:
        return CleaningStrokeRegion.FRAME_TRANSOM
    raise ValueError(f"WINDOW_FRAME_UNCLASSIFIED:{semantic_id}")


def _box_corners(geometry: BoxGeometry) -> tuple[tuple[float, float, float], ...]:
    rotation = _euler_rotation(geometry.roll_deg, geometry.pitch_deg, geometry.yaw_deg)
    center = np.array(
        [geometry.center_x_m, geometry.center_y_m, geometry.center_z_m], dtype=float
    )
    half = np.array(
        [geometry.size_x_m / 2.0, geometry.size_y_m / 2.0, geometry.size_z_m / 2.0],
        dtype=float,
    )
    corners = []
    for sign_x, sign_y, sign_z in (
        (1.0, 1.0, 1.0),
        (1.0, 1.0, -1.0),
        (1.0, -1.0, 1.0),
        (1.0, -1.0, -1.0),
        (-1.0, 1.0, 1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, -1.0, 1.0),
        (-1.0, -1.0, -1.0),
    ):
        corner = center + rotation @ np.array(
            [sign_x * half[0], sign_y * half[1], sign_z * half[2]]
        )
        corners.append((float(corner[0]), float(corner[1]), float(corner[2])))
    return tuple(corners)


def _euler_rotation(roll_deg: float, pitch_deg: float, yaw_deg: float) -> np.ndarray:
    """Return an extrinsic XYZ rotation matrix, in radians, without SciPy."""
    roll, pitch, yaw = np.radians([roll_deg, pitch_deg, yaw_deg])
    cos_r, sin_r = float(np.cos(roll)), float(np.sin(roll))
    cos_p, sin_p = float(np.cos(pitch)), float(np.sin(pitch))
    cos_y, sin_y = float(np.cos(yaw)), float(np.sin(yaw))
    rotate_x = np.array([[1.0, 0.0, 0.0], [0.0, cos_r, -sin_r], [0.0, sin_r, cos_r]])
    rotate_y = np.array([[cos_p, 0.0, sin_p], [0.0, 1.0, 0.0], [-sin_p, 0.0, cos_p]])
    rotate_z = np.array([[cos_y, -sin_y, 0.0], [sin_y, cos_y, 0.0], [0.0, 0.0, 1.0]])
    return rotate_z @ rotate_y @ rotate_x


def _region_proud_of_glass(
    extents: Sequence[_MemberExtent], window_id: str, glass_face_depth_m: float
) -> dict[CleaningStrokeRegion, float]:
    """Measure how far each plastic member stands in front of the glass."""
    members = {
        CleaningStrokeRegion.FRAME_TOP: (f"{window_id}.frame.top",),
        CleaningStrokeRegion.FRAME_BOTTOM: (f"{window_id}.frame.bottom",),
        CleaningStrokeRegion.FRAME_STILE: (
            f"{window_id}.frame.west",
            f"{window_id}.frame.east",
        ),
    }
    proud: dict[CleaningStrokeRegion, float] = {CleaningStrokeRegion.GLASS: 0.0}
    for region, member_ids in members.items():
        depths = [
            extent.exterior_depth_m - glass_face_depth_m
            for extent in extents
            if extent.member_id in member_ids
        ]
        if depths:
            proud[region] = max(0.0, max(depths))
    for region, marker in (
        (CleaningStrokeRegion.FRAME_MULLION, f"{window_id}.mullion."),
        (CleaningStrokeRegion.FRAME_TRANSOM, f"{window_id}.transom."),
    ):
        depths = [
            extent.exterior_depth_m - glass_face_depth_m
            for extent in extents
            if extent.member_id.startswith(marker)
        ]
        if depths:
            proud[region] = max(0.0, max(depths))
    return proud


def lateral_correction(
    error: np.ndarray, normal: Vec3Tuple, maximum_m: float
) -> np.ndarray:
    """Return the in-plane part of a brush-position error, bounded in length.

    The depth of a target is the planned pane surface, not a tracking quantity.
    A correction that keeps the normal component turns a mast lag into an aim
    aimed behind the glass; each waypoint adds to it and the boom walks through
    the window.
    """
    axis = np.asarray(normal, dtype=float)
    lateral = error - float(error @ axis) * axis
    length = float(np.linalg.norm(lateral))
    if length <= maximum_m:
        return lateral
    return lateral * (maximum_m / length)


def _window_thickness(
    surfaces: Sequence[ResidentialPaneSurface], objects: Mapping[str, SceneObject]
) -> float:
    for pane_surface in surfaces:
        item = objects.get(pane_surface.pane_id)
        geometry = getattr(item, "geometry", None)
        if isinstance(geometry, BoxGeometry):
            return float(geometry.size_y_m)
        if isinstance(geometry, PolygonPaneGeometry):
            return float(geometry.thickness_m)
    return 0.02
