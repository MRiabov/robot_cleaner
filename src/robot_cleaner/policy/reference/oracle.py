"""Oracle pane geometry and simulator-neutral mast-target providers."""

from dataclasses import dataclass
from math import atan2, cos, isfinite, sin, sqrt
from typing import Protocol

from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokeSurface,
    MastTargetPose,
    PaneGeometry,
    PanePoint,
    PaneTarget,
    SurfaceContactDepths,
    WindowGeometry,
    WindowTarget,
)

# A contact reset unloads excess brush compression without breaking contact, so
# it may only give back part of the commanded contact depth.
_CONTACT_RESET_FRACTION = 0.5
# Hard ceiling on a measurement-sized retreat. Beyond this the brush unloads
# entirely and measured compression collapses to zero, which is the failure the
# fraction above was introduced to prevent.
_MAXIMUM_CONTACT_RESET_FRACTION = 0.75


class PaneTargetProvider(Protocol):
    """Supplies exact scenario target data without exposing Genesis APIs."""

    def target_for(self, pane_id: str) -> PaneTarget:
        """Return exact geometry plus start and retraction poses for one pane."""
        ...

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        """Map a pane-local path point to a bounded simulator-neutral mast pose."""
        ...


class WindowTargetProvider(Protocol):
    """Supplies one exact multi-panel window without simulator dependencies."""

    def target_for(self, window_id: str) -> WindowTarget: ...

    def contact_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> MastTargetPose: ...

    def backoff_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> MastTargetPose: ...

    def contact_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> tuple[float, float, float]: ...

    def backoff_head_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> tuple[float, float, float]: ...

    def contact_reset_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        measured_compression_m: float | None = None,
    ) -> tuple[float, float, float]: ...

    def head_target_for_pose(
        self, pose: MastTargetPose
    ) -> tuple[float, float, float]: ...

    def pose_for_head_target(
        self, head_position_m: tuple[float, float, float]
    ) -> MastTargetPose: ...

    def compensated_pose_for_head_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose: ...

    def compensated_pose_for_contact_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose: ...


@dataclass(frozen=True)
class DeterministicOraclePaneProvider:
    """Static ground truth for tests until Genesis exposes an exact pane scenario."""

    target: PaneTarget
    yaw_span_rad: float = 0.18
    elevation_span_rad: float = 0.12
    extension_span_m: float = 0.3

    def target_for(self, pane_id: str) -> PaneTarget:
        if pane_id != self.target.geometry.pane_id:
            raise KeyError(f"unknown oracle pane: {pane_id}")
        return self.target

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        if target.geometry.pane_id != self.target.geometry.pane_id:
            raise ValueError("target was not produced by this oracle")
        if not (
            0.0 <= point.x_m <= target.geometry.width_m
            and 0.0 <= point.y_m <= target.geometry.height_m
        ):
            raise ValueError("pane-local point lies outside target geometry")
        x_ratio = point.x_m / target.geometry.width_m
        y_ratio = point.y_m / target.geometry.height_m
        start = target.cleaning_start_pose
        return MastTargetPose(
            yaw_rad=start.yaw_rad + (x_ratio - 0.5) * self.yaw_span_rad,
            elevation_rad=start.elevation_rad
            + (y_ratio - 0.5) * self.elevation_span_rad,
            extension_m=start.extension_m + (y_ratio - 0.5) * self.extension_span_m,
        )


@dataclass(frozen=True)
class CartesianPaneMapping:
    """Map pane-local points into the articulated mast's task-local frame."""

    pane_front_x_m: float
    pane_center_y_m: float
    pane_center_z_m: float
    mast_pivot_m: tuple[float, float, float]
    minimum_axis_length_m: float
    minimum_head_axis_length_m: float
    brush_normal_offset_m: float
    contact_depth_m: float
    pane_x_to_world_y_sign: float = -1.0

    def __post_init__(self) -> None:
        values = (
            self.pane_front_x_m,
            self.pane_center_y_m,
            self.pane_center_z_m,
            *self.mast_pivot_m,
            self.minimum_axis_length_m,
            self.minimum_head_axis_length_m,
            self.brush_normal_offset_m,
            self.contact_depth_m,
            self.pane_x_to_world_y_sign,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("cartesian pane mapping must be finite")
        if (
            self.minimum_axis_length_m <= 0.0
            or self.minimum_head_axis_length_m <= 0.0
            or self.minimum_head_axis_length_m > self.minimum_axis_length_m
            or self.brush_normal_offset_m < 0.0
            or self.contact_depth_m < 0.0
            or abs(self.pane_x_to_world_y_sign) != 1.0
        ):
            raise ValueError("invalid cartesian pane mapping")

    @staticmethod
    def _solvable_bounds(
        geometry: PaneGeometry | WindowGeometry,
    ) -> tuple[float, float, float, float]:
        """Return the pane-local area the mapping accepts targets within.

        For a plain pane this is the glass rectangle. For a window it also spans
        the declared frame regions and, when known, the top-frame contact line,
        which sits above the glass so the rail can be reached at all.
        """
        if not isinstance(geometry, WindowGeometry):
            return (0.0, geometry.width_m, 0.0, geometry.height_m)
        maximum_y_m = (
            geometry.top_frame_contact_y_m
            if geometry.top_frame_contact_y_m is not None
            else geometry.height_m
        )
        # Seeded with the glass extent so declared regions only ever widen the
        # solvable area, never shrink it.
        regions = geometry.frame_regions
        return (
            min((0.0, *(region.lower_x_m for region in regions))),
            max((geometry.width_m, *(region.upper_x_m for region in regions))),
            min((0.0, *(region.lower_y_m for region in regions))),
            max((maximum_y_m, *(region.upper_y_m for region in regions))),
        )

    def mast_target_for(
        self,
        geometry: PaneGeometry | WindowGeometry,
        point: PanePoint,
        *,
        contact_depth_m: float | None = None,
    ) -> MastTargetPose:
        """Solve the yaw/elevation/extension pose for one brush-front point."""
        # Frame regions -- reveals and the lintel -- are cleanable surfaces of
        # the opening that legitimately lie outside the glass box, so the
        # solvable area is the union of the glass and every declared region
        # rather than the glass alone.
        minimum_x_m, maximum_x_m, minimum_y_m, maximum_y_m = self._solvable_bounds(
            geometry
        )
        if not (
            minimum_x_m <= point.x_m <= maximum_x_m
            and minimum_y_m <= point.y_m <= maximum_y_m
        ):
            raise ValueError("pane-local point lies outside target geometry")
        selected_contact_depth_m = (
            self.contact_depth_m if contact_depth_m is None else contact_depth_m
        )
        target_x = self.pane_front_x_m + selected_contact_depth_m
        target_y = self.pane_center_y_m + self.pane_x_to_world_y_sign * (
            point.x_m - geometry.width_m / 2.0
        )
        target_z = self.pane_center_z_m + point.y_m - geometry.height_m / 2.0
        pivot_x, pivot_y, pivot_z = self.mast_pivot_m
        delta_x = target_x - pivot_x
        delta_y = target_y - pivot_y
        delta_z = target_z - pivot_z
        horizontal_radius = sqrt(delta_x**2 + delta_y**2)
        axis_length_squared = (
            horizontal_radius**2 + delta_z**2 - self.brush_normal_offset_m**2
        )
        if axis_length_squared <= 0.0:
            raise ValueError("pane point is inside the mast's minimum geometry")
        axis_length = sqrt(axis_length_squared)
        extension_m = axis_length - self.minimum_axis_length_m
        yaw_rad = atan2(delta_y, delta_x)
        elevation_rad = atan2(horizontal_radius, delta_z) - atan2(
            self.brush_normal_offset_m, axis_length
        )
        if not (
            -3.14 <= yaw_rad <= 3.14
            and 0.0 <= elevation_rad <= 1.57
            and 0.0 <= extension_m <= 6.0
        ):
            raise ValueError("pane point lies outside the mast workspace")
        return MastTargetPose(
            yaw_rad=yaw_rad,
            elevation_rad=elevation_rad,
            extension_m=extension_m,
        )

    def cleaning_head_target_for_pose(
        self, pose: MastTargetPose
    ) -> tuple[float, float, float]:
        """Return the nominal rigid cleaning-head link origin for one mast target."""
        axis_length = self.minimum_head_axis_length_m + pose.extension_m
        horizontal = sin(pose.elevation_rad)
        pivot_x, pivot_y, pivot_z = self.mast_pivot_m
        return (
            pivot_x + axis_length * horizontal * cos(pose.yaw_rad),
            pivot_y + axis_length * horizontal * sin(pose.yaw_rad),
            pivot_z + axis_length * cos(pose.elevation_rad),
        )

    def compensated_pose_for_head_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        """Apply measured Cartesian error to the nominal rigid head target."""
        nominal = self.cleaning_head_target_for_pose(pose)
        compensated = tuple(
            predicted + desired - measured
            for predicted, desired, measured in zip(
                nominal,
                desired_head_position_m,
                measured_head_position_m,
                strict=True,
            )
        )
        return self.mast_pose_for_head_target(compensated)

    def compensated_pose_for_contact_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        """Correct only facade-tangent error while compliance owns normal depth."""
        nominal = self.cleaning_head_target_for_pose(pose)
        compensated = (
            nominal[0],
            nominal[1] + desired_head_position_m[1] - measured_head_position_m[1],
            nominal[2] + desired_head_position_m[2] - measured_head_position_m[2],
        )
        return self.mast_pose_for_head_target(compensated)

    def mast_pose_for_head_target(
        self, head_position_m: tuple[float, float, float]
    ) -> MastTargetPose:
        """Solve joint targets for a cleaning-head link origin in world space."""
        if not all(isfinite(value) for value in head_position_m):
            raise ValueError("cleaning-head target must be finite")
        pivot_x, pivot_y, pivot_z = self.mast_pivot_m
        delta_x = head_position_m[0] - pivot_x
        delta_y = head_position_m[1] - pivot_y
        delta_z = head_position_m[2] - pivot_z
        horizontal_radius = sqrt(delta_x**2 + delta_y**2)
        axis_length = sqrt(horizontal_radius**2 + delta_z**2)
        extension_m = axis_length - self.minimum_head_axis_length_m
        yaw_rad = atan2(delta_y, delta_x)
        elevation_rad = atan2(horizontal_radius, delta_z)
        if not (
            -3.14 <= yaw_rad <= 3.14
            and 0.0 <= elevation_rad <= 1.57
            and 0.0 <= extension_m <= 6.0
        ):
            raise ValueError("Cartesian correction lies outside the mast workspace")
        return MastTargetPose(
            yaw_rad=yaw_rad,
            elevation_rad=elevation_rad,
            extension_m=extension_m,
        )


@dataclass(frozen=True)
class DeterministicCartesianPaneProvider:
    """Exact geometric target provider for mounted deterministic cleaning."""

    target: PaneTarget
    mapping: CartesianPaneMapping

    def target_for(self, pane_id: str) -> PaneTarget:
        if pane_id != self.target.geometry.pane_id:
            raise KeyError(f"unknown cartesian pane: {pane_id}")
        return self.target

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        if target.geometry.pane_id != self.target.geometry.pane_id:
            raise ValueError("target was not produced by this cartesian provider")
        return self.mapping.mast_target_for(target.geometry, point)


@dataclass(frozen=True)
class DeterministicCartesianWindowProvider:
    """Exact contact and backed-off targets for one multi-panel window."""

    target: WindowTarget
    mapping: CartesianPaneMapping
    backoff_distance_m: float = 0.08
    contact_reset_distance_m: float = 0.08
    surface_depths: SurfaceContactDepths = SurfaceContactDepths()

    def __post_init__(self) -> None:
        if self.backoff_distance_m <= 0.0 or self.contact_reset_distance_m <= 0.0:
            raise ValueError("window backoff distances must be positive")
        if self.contact_reset_distance_m > self.backoff_distance_m:
            raise ValueError("contact reset cannot exceed the window backoff distance")

    def target_for(self, window_id: str) -> WindowTarget:
        if window_id != self.target.geometry.window_id:
            raise KeyError(f"unknown cartesian window: {window_id}")
        return self.target

    def contact_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> MastTargetPose:
        self._validate_target(target)
        return self.mapping.mast_target_for(
            target.geometry,
            point,
            contact_depth_m=self.surface_depths.for_surface(surface),
        )

    def backoff_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> MastTargetPose:
        self._validate_target(target)
        return self.mapping.mast_target_for(
            target.geometry,
            point,
            contact_depth_m=self.mapping.contact_depth_m - self.backoff_distance_m,
        )

    def contact_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> tuple[float, float, float]:
        return self.mapping.cleaning_head_target_for_pose(
            self.contact_target_for(target, point, surface)
        )

    def backoff_head_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> tuple[float, float, float]:
        return self.mapping.cleaning_head_target_for_pose(
            self.backoff_target_for(target, point)
        )

    def contact_reset_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        measured_compression_m: float | None = None,
    ) -> tuple[float, float, float]:
        self._validate_target(target)
        pose = self.mapping.mast_target_for(
            target.geometry,
            point,
            contact_depth_m=self._contact_reset_depth_m(measured_compression_m),
        )
        return self.mapping.cleaning_head_target_for_pose(pose)

    def _contact_reset_depth_m(
        self, measured_compression_m: float | None = None
    ) -> float:
        """Unload over-compression while keeping the brush loaded on the glass.

        A reset that retreats further than the contact depth leaves the pane
        entirely, so compression collapses to zero and the bounded release loop
        can never re-enter the regulation band. Clamp the retreat to a fraction
        of the depth so the reset stays a partial release, not a full backoff.

        A fixed fraction is not enough on its own. The flexible mast can load
        the brush harder than the commanded depth -- 17.9 mm measured against a
        23.2 mm command -- and half of 23.2 mm only gives back 11.6 mm, leaving
        the brush over-compressed and the release loop waiting for a band it can
        never reach. When a measured compression is supplied, size the retreat
        to that instead, still never retreating so far that the brush unloads.
        """
        depth_m = self.mapping.contact_depth_m
        nominal_retreat_m = depth_m * _CONTACT_RESET_FRACTION
        retreat_m = min(self.contact_reset_distance_m, nominal_retreat_m)
        if measured_compression_m is not None:
            retreat_m = min(
                self.contact_reset_distance_m,
                max(nominal_retreat_m, measured_compression_m),
                # Keep the brush loaded whatever the measurement says.
                depth_m * _MAXIMUM_CONTACT_RESET_FRACTION,
            )
        return depth_m - retreat_m

    def head_target_for_pose(self, pose: MastTargetPose) -> tuple[float, float, float]:
        return self.mapping.cleaning_head_target_for_pose(pose)

    def pose_for_head_target(
        self, head_position_m: tuple[float, float, float]
    ) -> MastTargetPose:
        return self.mapping.mast_pose_for_head_target(head_position_m)

    def compensated_pose_for_head_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        return self.mapping.compensated_pose_for_head_error(
            pose, desired_head_position_m, measured_head_position_m
        )

    def compensated_pose_for_contact_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        return self.mapping.compensated_pose_for_contact_error(
            pose, desired_head_position_m, measured_head_position_m
        )

    def _validate_target(self, target: WindowTarget) -> None:
        if target.geometry.window_id != self.target.geometry.window_id:
            raise ValueError("target was not produced by this cartesian provider")
