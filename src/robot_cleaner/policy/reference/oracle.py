"""Oracle pane geometry and simulator-neutral mast-target providers."""

from dataclasses import dataclass
from math import atan2, isfinite, sqrt
from typing import Protocol

from robot_cleaner.contracts.jobs.cleaning import (
    MastTargetPose,
    PaneGeometry,
    PanePoint,
    PaneTarget,
)


class PaneTargetProvider(Protocol):
    """Supplies exact scenario target data without exposing Genesis APIs."""

    def target_for(self, pane_id: str) -> PaneTarget:
        """Return exact geometry plus start and retraction poses for one pane."""
        ...

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        """Map a pane-local path point to a bounded simulator-neutral mast pose."""
        ...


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
            self.brush_normal_offset_m,
            self.contact_depth_m,
            self.pane_x_to_world_y_sign,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("cartesian pane mapping must be finite")
        if (
            self.minimum_axis_length_m <= 0.0
            or self.brush_normal_offset_m < 0.0
            or self.contact_depth_m < 0.0
            or abs(self.pane_x_to_world_y_sign) != 1.0
        ):
            raise ValueError("invalid cartesian pane mapping")

    def mast_target_for(
        self, geometry: PaneGeometry, point: PanePoint
    ) -> MastTargetPose:
        """Solve the yaw/elevation/extension pose for one brush-front point."""
        if not (
            0.0 <= point.x_m <= geometry.width_m
            and 0.0 <= point.y_m <= geometry.height_m
        ):
            raise ValueError("pane-local point lies outside target geometry")
        target_x = self.pane_front_x_m + self.contact_depth_m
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
