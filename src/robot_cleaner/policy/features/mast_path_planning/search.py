"""The search over the mast's three axes, against the keep-out volumes.

One lattice, one clearance function, and two objectives: reach a pose when the
mast is clear, and leave when it is not. The lattice is not materialised; the
search keeps its open set and asks the body source for a layer of poses at a
time, which is where the array work is (general-architecture ADR 09).

The search knows nothing about the mast. A `MastPathBodySource` answers "where are the bodies at these poses", so the same search serves the simulator's
measured kinematics and, later, the real machine's.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.geometry import (
    body_volume_clearance,
    quaternion_to_matrix,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    MastGuardrailKeepOutVolumeSet,
    MastGuardrailVolumeArrays,
)

# Six neighbours: one step along one axis. A diagonal step is a sequence of two
# anyway, and the applied pose ramps per axis, so the lattice mirrors the way
# the machine actually moves.
_NEIGHBOURS = np.array(
    [
        (-1, 0, 0),
        (1, 0, 0),
        (0, -1, 0),
        (0, 1, 0),
        (0, 0, -1),
        (0, 0, 1),
    ],
    dtype=int,
)


@dataclass(frozen=True, slots=True)
class MastPathVolumeArrays:
    """The volumes in the form the distance work takes: rotations, not quaternions.

    Built once per request, because turning a quaternion into a rotation is a
    per-volume cost the search must not pay per expanded pose.
    """

    centers_m: np.ndarray
    rotations: np.ndarray
    half_extents_m: np.ndarray
    clearances_m: np.ndarray
    tips_exempt: np.ndarray
    scene_object_ids: tuple[str, ...]

    @classmethod
    def from_keep_out(
        cls, keep_out: MastGuardrailKeepOutVolumeSet
    ) -> "MastPathVolumeArrays":
        arrays: MastGuardrailVolumeArrays = keep_out.as_arrays()
        return cls(
            centers_m=arrays.centers_m,
            rotations=quaternion_to_matrix(arrays.orientations_wxyz),
            half_extents_m=arrays.half_extents_m,
            clearances_m=arrays.clearances_m,
            tips_exempt=arrays.tips_exempt,
            scene_object_ids=tuple(
                volume.scene_object_id for volume in keep_out.volumes
            ),
        )

    @property
    def count(self) -> int:
        return int(self.centers_m.shape[0])


@dataclass(frozen=True, slots=True)
class MastPathBodies:
    """The bodies one layer of poses puts in the world frame: `(poses, boxes, 3)`."""

    centers_m: np.ndarray
    rotations: np.ndarray
    half_extents_m: np.ndarray
    tips: np.ndarray

    def __post_init__(self) -> None:
        if self.centers_m.ndim != 3 or self.centers_m.shape[-1] != 3:
            raise ValueError("MAST_PATH_BODIES_CENTERS_MUST_BE_POSES_BY_BODIES_BY_3")
        if self.rotations.shape[:-2] != self.centers_m.shape[:-1]:
            raise ValueError("MAST_PATH_BODIES_ROTATIONS_MUST_MATCH_THE_CENTERS")
        if self.half_extents_m.shape != self.centers_m.shape:
            raise ValueError("MAST_PATH_BODIES_EXTENTS_MUST_MATCH_THE_CENTERS")
        if self.tips.shape != (self.centers_m.shape[1],):
            raise ValueError("MAST_PATH_BODIES_NEED_ONE_TIP_FLAG_PER_BODY")


class MastPathBodySource:
    """Answers where the mast's bodies are at a layer of poses."""

    def bodies(self, poses: np.ndarray) -> MastPathBodies:  # pragma: no cover
        raise NotImplementedError


def clearance_of_poses(
    bodies: MastPathBodies,
    volumes: MastPathVolumeArrays,
) -> np.ndarray:
    """Return the smallest signed clearance at each pose, shaped `(P,)`.

    The smallest, not the mean: one body inside one volume is a contact even
    when every other body is far from everything. A volume that exempts the
    tips is tested against the rigid bodies only, so the target pane cannot
    refuse the brush face that has to touch it.
    """
    pose_count, body_count = bodies.centers_m.shape[:2]
    rigid_volumes = np.arange(volumes.count)
    tip_volumes = np.flatnonzero(~volumes.tips_exempt)
    result = np.full(pose_count, np.inf)
    for body_index in range(body_count):
        admitted = tip_volumes if bodies.tips[body_index] else rigid_volumes
        if admitted.size == 0:
            continue
        for pose_index in range(pose_count):
            result[pose_index] = min(
                result[pose_index],
                float(
                    body_volume_clearance(
                        bodies.centers_m[pose_index, body_index],
                        bodies.rotations[pose_index, body_index],
                        bodies.half_extents_m[pose_index, body_index],
                        volumes.centers_m[admitted],
                        volumes.rotations[admitted],
                        volumes.half_extents_m[admitted],
                        volumes.clearances_m[admitted],
                    ).min()
                ),
            )
    return result


def nearest_scene_objects(
    bodies: MastPathBodies,
    volumes: MastPathVolumeArrays,
    *,
    pose_index: int = 0,
    body_index: int = 0,
) -> tuple[str, ...]:
    """Return the ids of the volumes closest to one body, nearest first."""
    clearance = body_volume_clearance(
        bodies.centers_m[pose_index, body_index],
        bodies.rotations[pose_index, body_index],
        bodies.half_extents_m[pose_index, body_index],
        volumes.centers_m,
        volumes.rotations,
        volumes.half_extents_m,
        volumes.clearances_m,
    )
    order = np.argsort(clearance)[:3]
    return tuple(volumes.scene_object_ids[int(index)] for index in order)


@dataclass(frozen=True, slots=True)
class MastPathLimits:
    """The resolution the lattice is sampled at, and how far it may expand."""

    step: np.ndarray
    maximum_expansions: int = 20_000


@dataclass(frozen=True, slots=True)
class MastPathSearchResult:
    """The lattice indices the search walked, and where it stopped."""

    indices: tuple[tuple[int, int, int], ...]
    clearances: tuple[float, ...]
    expanded: int
    reached: bool
    escaped: bool


def _to_index(
    step: np.ndarray, pose: np.ndarray, lower: np.ndarray
) -> tuple[int, int, int]:
    values = np.round((pose - lower) / step).astype(int)
    return (int(values[0]), int(values[1]), int(values[2]))


def _to_pose(
    index: tuple[int, int, int], step: np.ndarray, lower: np.ndarray
) -> np.ndarray:
    return lower + np.asarray(index, dtype=float) * step


def search_lattice(
    measured_pose: np.ndarray,
    target_pose: np.ndarray,
    axis_limits: np.ndarray,
    limits: MastPathLimits,
    clearance_at: Callable[[np.ndarray], np.ndarray],
) -> MastPathSearchResult:
    """Walk the lattice from the measured pose to the target pose.

    A clear mast searches for the cheapest route to the target. A mast already
    inside a clearance searches for the steepest way out and returns that
    escape; the target is the caller's next request, not this one.
    """
    lower = axis_limits[:, 0]
    step = np.asarray(limits.step, dtype=float)
    start = _to_index(step, measured_pose, lower)
    goal = _to_index(step, target_pose, lower)
    start_clearance = float(clearance_at(np.asarray(measured_pose)[None, :])[0])
    if start_clearance <= 0.0:
        return _escape(start, lower, step, limits, clearance_at)
    return _reach(start, goal, lower, step, limits, clearance_at)


def _reach(
    start: tuple[int, int, int],
    goal: tuple[int, int, int],
    lower: np.ndarray,
    step: np.ndarray,
    limits: MastPathLimits,
    clearance_at: Callable[[np.ndarray], np.ndarray],
) -> MastPathSearchResult:
    """A* on the lattice, with the clearance as the only hard constraint."""
    ideal = np.asarray(goal, dtype=float)

    def heuristic(index: tuple[int, int, int]) -> float:
        return float(np.linalg.norm(np.asarray(index, dtype=float) - ideal))

    clearances: dict[tuple[int, int, int], float] = {start: 1.0}
    came_from: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    cost: dict[tuple[int, int, int], float] = {start: 0.0}
    open_set: dict[tuple[int, int, int], float] = {start: heuristic(start)}
    expanded = 0
    while open_set and expanded < limits.maximum_expansions:
        current = min(
            open_set,
            key=lambda index: (open_set[index], cost[index], index),
        )
        del open_set[current]
        if current == goal:
            return _result(
                came_from, clearances, start, current, expanded, reached=True
            )
        expanded += 1
        neighbours = [
            (current[0] + offset[0], current[1] + offset[1], current[2] + offset[2])
            for offset in _NEIGHBOURS
        ]
        poses = np.stack([_to_pose(index, step, lower) for index in neighbours])
        clearances_here = clearance_at(poses)
        for index, clearance in zip(neighbours, clearances_here, strict=True):
            if clearance <= 0.0:
                continue
            candidate = cost[current] + 1.0
            if candidate >= cost.get(index, np.inf):
                continue
            came_from[index] = current
            cost[index] = candidate
            clearances[index] = float(clearance)
            open_set[index] = candidate + heuristic(index)
    return _result(came_from, clearances, start, start, expanded, reached=False)


def _escape(
    start: tuple[int, int, int],
    lower: np.ndarray,
    step: np.ndarray,
    limits: MastPathLimits,
    clearance_at: Callable[[np.ndarray], np.ndarray],
) -> MastPathSearchResult:
    """Climb out of a violated clearance: always the steepest admissible step."""
    current = start
    visited = [start]
    clearances = [float(clearance_at(_to_pose(start, step, lower)[None, :])[0])]
    expanded = 0
    while clearances[-1] <= 0.0 and expanded < limits.maximum_expansions:
        expanded += 1
        neighbours = [
            (current[0] + offset[0], current[1] + offset[1], current[2] + offset[2])
            for offset in _NEIGHBOURS
        ]
        poses = np.stack([_to_pose(index, step, lower) for index in neighbours])
        candidate_clearances = clearance_at(poses)
        best = int(np.argmax(candidate_clearances))
        if candidate_clearances[best] <= clearances[-1]:
            break
        current = neighbours[best]
        visited.append(current)
        clearances.append(float(candidate_clearances[best]))
    return MastPathSearchResult(
        indices=tuple(visited),
        clearances=tuple(clearances),
        expanded=expanded,
        reached=False,
        escaped=len(visited) > 1,
    )


def _result(
    came_from: dict[tuple[int, int, int], tuple[int, int, int]],
    clearances: dict[tuple[int, int, int], float],
    start: tuple[int, int, int],
    end: tuple[int, int, int],
    expanded: int,
    *,
    reached: bool,
) -> MastPathSearchResult:
    indices = [end]
    while indices[-1] != start and indices[-1] in came_from:
        indices.append(came_from[indices[-1]])
    indices.reverse()
    return MastPathSearchResult(
        indices=tuple(indices),
        clearances=tuple(clearances.get(index, 0.0) for index in indices),
        expanded=expanded,
        reached=reached,
        escaped=False,
    )
