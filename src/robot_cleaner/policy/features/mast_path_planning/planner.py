"""Turn one mast path request into a path or a refusal.

The mast path planner owns the objective and the reports; the search owns the
walk; the geometry owns the distance. The mast guardrail keep-out volumes and
their clearances come from the mast guardrail, converted to arrays once per
request, and the mast's bodies come from a `MastPathBodySource` that measures
the mast.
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
    clearance_and_nearest_of_poses,
    clearance_of_poses,
    highest_body_point,
    nearest_scene_objects,
    search_lattice,
)

_AXIS_TOLERANCE = 1.0e-9
# A measured joint can sit a few millimetres outside its declared travel: the
# servo holds short of a stop and the extension reference has a measured offset.
# The measured pose is the first node unchanged, so it is accepted inside the
# joint arrival tolerance; a target is held to the declared travel.
_MEASURED_AXIS_TOLERANCE = 1.0e-2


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

        def height_at(poses: np.ndarray) -> np.ndarray:
            return highest_body_point(self._bodies.bodies(poses))

        if self._outside_limits(
            measured, lower, upper, tolerance=_MEASURED_AXIS_TOLERANCE
        ):
            return self._refusal(MastPathRefusal.OUTSIDE_AXIS_LIMITS, request, volumes)
        if self._outside_limits(target, lower, upper):
            return self._refusal(MastPathRefusal.OUTSIDE_AXIS_LIMITS, request, volumes)
        # A target inside a clearance is refused before the search: when the
        # measured pose is clear, no route can arrive there. The escape case
        # below keeps its own objective and is not preempted.
        if (
            float(clearance_at(measured[None, :])[0]) > 0.0
            and float(clearance_at(target[None, :])[0]) <= 0.0
        ):
            return self._refusal(MastPathRefusal.GOAL_INSIDE_VOLUME, request, volumes)

        ceiling = self._ceiling(request)
        measured_height = float(height_at(measured[None, :])[0])
        target_height = float(height_at(target[None, :])[0])
        if ceiling is not None and target_height > ceiling + _AXIS_TOLERANCE:
            return self._refusal(MastPathRefusal.GOAL_ABOVE_CEILING, request, volumes)
        descend_from = (
            measured_height
            if ceiling is not None and measured_height > ceiling
            else None
        )

        result = search_lattice(
            measured,
            target,
            request.axis_limits,
            self._limits,
            clearance_at,
            height_at=height_at,
            ceiling_m=ceiling,
            descend_from_m=descend_from,
        )
        grid_poses = np.stack(
            [
                lower + np.asarray(index, dtype=float) * self._limits.step
                for index in result.indices
            ]
        )
        if result.escaped:
            return self._decision(
                self._path(request, grid_poses, retreat=True), request, result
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
            self._path(request, grid_poses, retreat=False), request, result
        )

    def _ceiling(self, request: MastPathRequest) -> float | None:
        top = request.keep_out.highest_window_top_m
        if top is None:
            return None
        return float(top) + self._height_ceiling_margin_m

    @staticmethod
    def _outside_limits(
        pose: np.ndarray,
        lower: np.ndarray,
        upper: np.ndarray,
        *,
        tolerance: float = _AXIS_TOLERANCE,
    ) -> bool:
        return bool(
            np.any(pose < lower - tolerance) or np.any(pose > upper + tolerance)
        )

    def _path(
        self,
        request: MastPathRequest,
        grid_poses: np.ndarray,
        *,
        retreat: bool,
    ) -> MastPath:
        """Build the path with the exact measured and target poses at its ends.

        The search walks the mast pose grid, but the machine's first mast pose
        is the one the joints report and the last is the mast pose the caller
        asked for. Neither is rounded to a grid index.
        """
        target = np.asarray(request.target_pose, dtype=float)
        poses = [np.asarray(request.measured_pose, dtype=float)]
        poses.extend(np.asarray(pose, dtype=float) for pose in grid_poses[1:])
        if not np.allclose(poses[-1], target):
            poses.append(target)
        path_poses = np.stack(poses)
        volumes = MastPathVolumeArrays.from_keep_out(request.keep_out)
        clearances, nearest = clearance_and_nearest_of_poses(
            self._bodies.bodies(path_poses), volumes
        )
        nodes = tuple(
            MastPathNode(
                pose=pose,
                minimum_clearance_m=float(clearance),
                nearest_scene_object_id=nearest_id,
            )
            for pose, clearance, nearest_id in zip(
                path_poses, clearances, nearest, strict=True
            )
        )
        moves = np.abs(np.diff(path_poses, axis=0))
        return MastPath(
            nodes=nodes,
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
        blocking = nearest_scene_objects(
            self._bodies.bodies(target[None, :]),
            volumes,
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
