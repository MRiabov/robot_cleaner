"""Oracle-truth pane geometry and simulator-neutral mast-target sources."""

from dataclasses import dataclass
from typing import Protocol

from robot_cleaner.policy.features.cleaning.models import (
    MastTargetPose,
    PanePoint,
    PaneTarget,
)


class PaneTargetSource(Protocol):
    """Supplies exact scenario target data without exposing simulator APIs."""

    def target_for(self, pane_id: str) -> PaneTarget:
        """Return exact geometry plus start and retraction poses for one pane."""
        ...

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        """Map a pane-local path point to a bounded simulator-neutral mast pose."""
        ...


@dataclass(frozen=True)
class OracleTruthPaneTargetSource:
    """Static ground truth for tests until the simulator exposes an exact pane scenario."""

    target: PaneTarget
    yaw_span_rad: float = 0.18
    elevation_span_rad: float = 0.12
    extension_span_m: float = 0.3

    def target_for(self, pane_id: str) -> PaneTarget:
        if pane_id != self.target.geometry.pane_id:
            raise KeyError(f"unknown oracle truth pane: {pane_id}")
        return self.target

    def mast_target_for(self, target: PaneTarget, point: PanePoint) -> MastTargetPose:
        if target.geometry.pane_id != self.target.geometry.pane_id:
            raise ValueError("target was not produced by this reference source")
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
