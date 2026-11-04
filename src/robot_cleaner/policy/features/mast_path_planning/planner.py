"""Turn one mast path request into a path or a refusal.

The planner owns the objective and the reports; the search owns the walk; the
geometry owns the distance. The volumes and their clearances come from the mast
guardrail, converted to arrays once per request, and the bodies come from a
body source that measures the mast.
"""

from __future__ import annotations

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.models import (
    MastPath,
    MastPathDecision,
    MastPathNode,
    MastPathRefusal,
    MastPathRequest,
)
from robot_cleaner.policy.features.mast_path_planning.search import (
    MastPathBodySource,
    MastPathLimits,
    MastPathSearchResult,
    MastPathVolumeArrays,
    clearance_of_poses,
    nearest_scene_objects,
    search_lattice,
)

_AXIS_TOLERANCE = 1.0e-9


class MastPathPlanner:
    """Plans the move between two mast poses on the estimated map."""

    def __init__(
        self,
        bodies: MastPathBodySource,
        limits: MastPathLimits,
        *,
        height_ceiling_margin_m: float,
    ) -> None:
        self._bodies = bodies
        self._limits = limits
        self._height_ceiling_margin_m = height_ceiling_margin_m

    def plan(self, request: MastPathRequest) -> MastPathDecision:
        """Return a path, or the reason there is none."""
        volumes = MastPathVolumeArrays.from_keep_out(request.keep_out)
        lower = request.axis_limits[:, 0]
        upper = request.axis_limits[:, 1]
        measured = np.asarray(request.measured_pose, dtype=float)
        target = np.asarray(request.target_pose, dtype=float)

        def clearance_at(poses: np.ndarray) -> np.ndarray:
            return clearance_of_poses(self._bodies.bodies(poses), volumes)

        outside = (target < lower - _AXIS_TOLERANCE) | (
            target > upper + _AXIS_TOLERANCE
        )
        if bool(np.any(outside)):
            return self._refusal(MastPathRefusal.OUTSIDE_AXIS_LIMITS, request, volumes)
        if self._above_ceiling(target, request):
            return self._refusal(MastPathRefusal.GOAL_ABOVE_CEILING, request, volumes)

        result = search_lattice(
            measured, target, request.axis_limits, self._limits, clearance_at
        )
        poses = np.stack(
            [
                lower + np.asarray(index, dtype=float) * self._limits.step
                for index in result.indices
            ]
        )
        clearances = np.asarray(result.clearances, dtype=float)
        if result.escaped:
            return self._decision(
                self._path(request, poses, clearances, retreat=True), request, result
            )
        if not result.reached:
            return self._refusal(
                MastPathRefusal.NO_PATH, request, volumes, expanded=result.expanded
            )
        if float(clearance_at(target[None, :])[0]) <= 0.0:
            return self._refusal(
                MastPathRefusal.GOAL_INSIDE_VOLUME,
                request,
                volumes,
                expanded=result.expanded,
            )
        return self._decision(
            self._path(request, poses, clearances, retreat=False), request, result
        )

    def _above_ceiling(self, target: np.ndarray, request: MastPathRequest) -> bool:
        top = request.keep_out.highest_window_top_m
        if top is None:
            return False
        bodies = self._bodies.bodies(target[None, :])
        highest = float(
            np.max(
                bodies.centers_m[:, :, 2]
                + np.linalg.norm(bodies.half_extents_m, axis=-1)
            )
        )
        return highest > float(top) + self._height_ceiling_margin_m

    def _path(
        self,
        request: MastPathRequest,
        poses: np.ndarray,
        clearances: np.ndarray,
        *,
        retreat: bool,
    ) -> MastPath:
        nodes: list[MastPathNode] = [
            MastPathNode(
                pose=np.asarray(request.measured_pose, dtype=float),
                minimum_clearance_m=float(clearances[0]),
                nearest_scene_object_id=None,
            )
        ]
        for pose, clearance in zip(poses, clearances, strict=True):
            if np.allclose(pose, nodes[-1].pose):
                continue
            nodes.append(
                MastPathNode(
                    pose=pose,
                    minimum_clearance_m=float(clearance),
                    nearest_scene_object_id=None,
                )
            )
        moves = np.abs(np.diff(np.stack([node.pose for node in nodes]), axis=0))
        return MastPath(
            nodes=tuple(nodes),
            joint_cost=float(moves.sum()),
            minimum_clearance_m=float(min(node.minimum_clearance_m for node in nodes)),
            retreat=retreat,
            keep_out_source=request.keep_out.source,
        )

    def _refusal(
        self,
        refusal: MastPathRefusal,
        request: MastPathRequest,
        volumes: MastPathVolumeArrays,
        *,
        expanded: int = 0,
    ) -> MastPathDecision:
        target = np.asarray(request.target_pose, dtype=float)
        blocking = (
            nearest_scene_objects(
                self._bodies.bodies(target[None, :]),
                volumes,
            )
            if volumes.count
            else ()
        )
        return MastPathDecision(
            refusal=refusal,
            blocking_scene_object_ids=blocking,
            requested_at_s=request.now_s,
            expanded_nodes=expanded,
        )

    def _decision(
        self, path: MastPath, request: MastPathRequest, result: MastPathSearchResult
    ) -> MastPathDecision:
        return MastPathDecision(
            path=path,
            requested_at_s=request.now_s,
            expanded_nodes=result.expanded,
        )
