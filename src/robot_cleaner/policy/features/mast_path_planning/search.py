"""The search over the mast's three axes, against the keep-out volumes.

One mast pose grid, one clearance function, and two objectives: reach a mast
pose when the mast is clear, and leave when it is not. The grid is not
materialised; the search keeps the poses it has still to expand and asks a
`MastPathBodySource` where the mast's bodies are at a set of mast poses at a
time, which is where the array work is (general-architecture ADR 09).

The search knows nothing about the mast. A `MastPathBodySource` answers where
the boom, the telescope, the rigid head, and the bristle tips are at each mast
pose, so the same search serves the simulator's measured kinematics and, later,
the real machine's.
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

# Six neighbours: one step along one mast axis. A diagonal step is a sequence of
# two anyway, and the applied mast pose ramps per axis, so the grid mirrors the
# way the machine actually moves.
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
_TOLERANCE = 1.0e-9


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
    aabb_half_extents_m: np.ndarray

    @classmethod
    def from_keep_out(
        cls, keep_out: MastGuardrailKeepOutVolumeSet
    ) -> "MastPathVolumeArrays":
        arrays: MastGuardrailVolumeArrays = keep_out.as_arrays()
        rotations = quaternion_to_matrix(arrays.orientations_wxyz)
        inflated = arrays.half_extents_m + arrays.clearances_m[:, None]
        return cls(
            centers_m=arrays.centers_m,
            rotations=rotations,
            half_extents_m=arrays.half_extents_m,
            clearances_m=arrays.clearances_m,
            tips_exempt=arrays.tips_exempt,
            scene_object_ids=tuple(
                volume.scene_object_id for volume in keep_out.volumes
            ),
            aabb_half_extents_m=np.einsum("nij,nj->ni", np.abs(rotations), inflated),
        )

    @property
    def count(self) -> int:
        return int(self.centers_m.shape[0])


@dataclass(frozen=True, slots=True)
class MastPathBodies:
    """The mast's bodies at one set of mast poses: `(poses, boxes, 3)`."""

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
    """Answers where the mast's bodies are at a set of mast poses."""

    def bodies(self, poses: np.ndarray) -> MastPathBodies:  # pragma: no cover
        raise NotImplementedError


def _admitted_volumes(
    bodies: MastPathBodies, volumes: MastPathVolumeArrays, index: int
) -> np.ndarray:
    """Return the volumes one mast body is tested against.

    A tips-exempt volume is skipped for the bristle tips and tested against
    every rigid mast body, so the target pane can be touched by the bristles
    and not by the boom or the rigid head.
    """
    if bodies.tips[index]:
        return np.flatnonzero(~volumes.tips_exempt)
    return np.arange(volumes.count)


def _aabb_gap(
    body_center: np.ndarray,
    body_rotation: np.ndarray,
    body_half_extents: np.ndarray,
    centers: np.ndarray,
    aabb_half_extents: np.ndarray,
) -> np.ndarray:
    """Return the axis-aligned lower bound on one body's distance to volumes.

    The bound is never above the exact mast body to volume distance, so a
    volume the bound rejects cannot be the closest one. The broad phase spends
    this cheap test before the exact corner/edge work.
    """
    body_half = np.abs(np.asarray(body_rotation, dtype=float)) @ np.asarray(
        body_half_extents, dtype=float
    )
    delta = np.abs(np.asarray(body_center, dtype=float) - centers) - (
        body_half + aabb_half_extents
    )
    return np.linalg.norm(np.maximum(delta, 0.0), axis=1)


def clearance_of_poses(
    bodies: MastPathBodies,
    volumes: MastPathVolumeArrays,
) -> np.ndarray:
    """Return the smallest signed clearance at each mast pose, shaped `(P,)`.

    The smallest, not the mean: one body inside one volume is a contact even
    when every other body is far from everything. A volume that exempts the
    tips is tested against the rigid bodies only, so the target pane cannot
    refuse the brush face that has to touch it.

    The broad phase tests each mast body's axis-aligned bound first and runs
    the exact corner/edge distance only on the volumes that can still be the
    closest. On a real scene it removes most of the 600-odd volumes from every
    expanded mast pose.
    """
    pose_count, body_count = bodies.centers_m.shape[:2]
    result = np.full(pose_count, np.inf)
    for pose_index in range(pose_count):
        candidates: list[tuple[float, int, np.ndarray, np.ndarray]] = []
        for body_index in range(body_count):
            admitted = _admitted_volumes(bodies, volumes, body_index)
            if admitted.size == 0:
                continue
            gap = _aabb_gap(
                bodies.centers_m[pose_index, body_index],
                bodies.rotations[pose_index, body_index],
                bodies.half_extents_m[pose_index, body_index],
                volumes.centers_m[admitted],
                volumes.aabb_half_extents_m[admitted],
            )
            candidates.append((float(gap.min()), body_index, admitted, gap))
        candidates.sort(key=lambda item: item[0])
        for _, body_index, admitted, gap in candidates:
            selected = np.flatnonzero(gap < result[pose_index])
            if selected.size == 0:
                continue
            distances = body_volume_clearance(
                bodies.centers_m[pose_index, body_index],
                bodies.rotations[pose_index, body_index],
                bodies.half_extents_m[pose_index, body_index],
                volumes.centers_m[admitted[selected]],
                volumes.rotations[admitted[selected]],
                volumes.half_extents_m[admitted[selected]],
                volumes.clearances_m[admitted[selected]],
            )
            result[pose_index] = min(result[pose_index], float(distances.min()))
    return result


def clearance_and_nearest_of_poses(
    bodies: MastPathBodies,
    volumes: MastPathVolumeArrays,
) -> tuple[np.ndarray, tuple[str | None, ...]]:
    """Return each mast pose's smallest clearance and the volume that owns it.

    The mast path's nodes carry the volume a reader can name, so a run says
    what the boom, the rigid head, or the bristle tips came closest to instead
    of a bare number.
    """
    pose_count, body_count = bodies.centers_m.shape[:2]
    clearances = np.full(pose_count, np.inf)
    nearest: list[str | None] = [None] * pose_count
    if volumes.count == 0:
        return clearances, tuple(nearest)
    for pose_index in range(pose_count):
        candidates: list[tuple[float, int, np.ndarray, np.ndarray]] = []
        for body_index in range(body_count):
            admitted = _admitted_volumes(bodies, volumes, body_index)
            if admitted.size == 0:
                continue
            gap = _aabb_gap(
                bodies.centers_m[pose_index, body_index],
                bodies.rotations[pose_index, body_index],
                bodies.half_extents_m[pose_index, body_index],
                volumes.centers_m[admitted],
                volumes.aabb_half_extents_m[admitted],
            )
            candidates.append((float(gap.min()), body_index, admitted, gap))
        candidates.sort(key=lambda item: item[0])
        for _, body_index, admitted, gap in candidates:
            selected = np.flatnonzero(gap < clearances[pose_index])
            if selected.size == 0:
                continue
            distances = body_volume_clearance(
                bodies.centers_m[pose_index, body_index],
                bodies.rotations[pose_index, body_index],
                bodies.half_extents_m[pose_index, body_index],
                volumes.centers_m[admitted[selected]],
                volumes.rotations[admitted[selected]],
                volumes.half_extents_m[admitted[selected]],
                volumes.clearances_m[admitted[selected]],
            )
            index = int(np.argmin(distances))
            value = float(distances[index])
            if value < clearances[pose_index]:
                clearances[pose_index] = value
                nearest[pose_index] = volumes.scene_object_ids[
                    int(admitted[selected[index]])
                ]
    return clearances, tuple(nearest)


def highest_body_point(bodies: MastPathBodies) -> np.ndarray:
    """Return each mast pose's highest mast body point in world-frame z, shaped `(P,)`.

    An oriented mast body's highest corner is its centre plus the absolute
    world-frame z row of its rotation times its half extents. That is the height the
    mast guardrail height ceiling applies to, not the centre of the body.
    """
    world_frame_z = np.abs(bodies.rotations[:, :, 2, :])
    top = bodies.centers_m[:, :, 2] + (world_frame_z * bodies.half_extents_m).sum(
        axis=-1
    )
    return np.max(top, axis=1)


def nearest_scene_objects(
    bodies: MastPathBodies,
    volumes: MastPathVolumeArrays,
    *,
    pose_index: int = 0,
    limit: int = 3,
) -> tuple[str, ...]:
    """Return the ids of the volumes closest to any body, nearest first."""
    if volumes.count == 0:
        return ()
    best = np.full(volumes.count, np.inf)
    for body_index in range(bodies.centers_m.shape[1]):
        admitted = _admitted_volumes(bodies, volumes, body_index)
        if admitted.size == 0:
            continue
        distances = body_volume_clearance(
            bodies.centers_m[pose_index, body_index],
            bodies.rotations[pose_index, body_index],
            bodies.half_extents_m[pose_index, body_index],
            volumes.centers_m[admitted],
            volumes.rotations[admitted],
            volumes.half_extents_m[admitted],
            volumes.clearances_m[admitted],
        )
        best[admitted] = np.minimum(best[admitted], distances)
    order = np.argsort(best)[:limit]
    return tuple(volumes.scene_object_ids[int(index)] for index in order)


@dataclass(frozen=True, slots=True)
class MastPathLimits:
    """The resolution the mast pose grid is sampled at, and how far it may expand."""

    step: np.ndarray
    maximum_expansions: int = 20_000


@dataclass(frozen=True, slots=True)
class MastPathSearchResult:
    """The grid indices the search walked, and where it stopped."""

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
    *,
    height_at: Callable[[np.ndarray], np.ndarray] | None = None,
    ceiling_m: float | None = None,
    descend_from_m: float | None = None,
) -> MastPathSearchResult:
    """Walk the mast pose grid from the measured mast pose to the target mast pose.

    A clear mast searches for the cheapest route to the target. A mast already
    inside a clearance searches for the steepest way out and returns that
    escape; the target is the caller's next request, not this one.

    `ceiling_m` bounds every expanded mast pose's highest mast body point. When
    `descend_from_m` is set, the measured pose is above the ceiling: the first
    leg must lower the body and no later pose may rise above the one before it.
    """
    lower = axis_limits[:, 0]
    upper = axis_limits[:, 1]
    step = np.asarray(limits.step, dtype=float)
    start = _to_index(step, measured_pose, lower)
    goal = _to_index(step, target_pose, lower)
    start_pose = np.asarray(measured_pose, dtype=float)
    start_clearance = float(clearance_at(start_pose[None, :])[0])
    if start_clearance <= 0.0:
        return _escape(
            start,
            start_pose,
            start_clearance,
            lower,
            upper,
            step,
            limits,
            clearance_at,
            height_at=height_at,
            ceiling_m=ceiling_m,
            descend_from_m=descend_from_m,
        )
    return _reach(
        start,
        goal,
        start_pose,
        start_clearance,
        lower,
        upper,
        step,
        limits,
        clearance_at,
        height_at=height_at,
        ceiling_m=ceiling_m,
        descend_from_m=descend_from_m,
    )


def _reach(
    start: tuple[int, int, int],
    goal: tuple[int, int, int],
    start_pose: np.ndarray,
    start_clearance: float,
    lower: np.ndarray,
    upper: np.ndarray,
    step: np.ndarray,
    limits: MastPathLimits,
    clearance_at: Callable[[np.ndarray], np.ndarray],
    *,
    height_at: Callable[[np.ndarray], np.ndarray] | None,
    ceiling_m: float | None,
    descend_from_m: float | None,
) -> MastPathSearchResult:
    """A* on the mast pose grid, with the clearance and the ceiling as hard constraints."""
    ideal = np.asarray(goal, dtype=float)
    upper_index = np.round((upper - lower) / step).astype(int)
    descending = descend_from_m is not None

    def heuristic(index: tuple[int, int, int]) -> float:
        return float(np.linalg.norm(np.asarray(index, dtype=float) - ideal))

    def height(pose: np.ndarray) -> float:
        assert height_at is not None
        return float(height_at(pose[None, :])[0])

    clearances: dict[tuple[int, int, int], float] = {start: start_clearance}
    heights: dict[tuple[int, int, int], float] = {}
    if height_at is not None:
        heights[start] = height(start_pose)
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
        # The six one-axis neighbours, as `(6, 3)` grid indices. Keep only the
        # mast poses inside the declared mast axis travel before the measured
        # mast places its bodies: a mast pose outside the travel has no
        # geometry the machine can reach, and an over-travel extension must not
        # be placed (MP-004).
        neighbours = np.asarray(current, dtype=int) + _NEIGHBOURS
        inside = np.all(
            (neighbours >= 0) & (neighbours <= upper_index[None, :]), axis=1
        )
        neighbours = neighbours[inside]
        if neighbours.shape[0] == 0:
            continue
        poses = lower + neighbours * step
        clearances_here = clearance_at(poses)
        accepted = clearances_here > 0.0
        heights_here = None if height_at is None else height_at(poses)
        if heights_here is not None:
            if ceiling_m is not None and not descending:
                accepted &= heights_here <= ceiling_m + _TOLERANCE
            if descending:
                previous_height = heights[current]
                accepted &= heights_here <= previous_height + _TOLERANCE
                if current == start:
                    accepted &= heights_here < previous_height - _TOLERANCE
        for position in np.flatnonzero(accepted):
            index = (
                int(neighbours[position, 0]),
                int(neighbours[position, 1]),
                int(neighbours[position, 2]),
            )
            candidate = cost[current] + 1.0
            if candidate >= cost.get(index, np.inf):
                continue
            came_from[index] = current
            cost[index] = candidate
            clearances[index] = float(clearances_here[position])
            if heights_here is not None:
                heights[index] = float(heights_here[position])
            open_set[index] = candidate + heuristic(index)
    return _result(came_from, clearances, start, start, expanded, reached=False)


def _escape(
    start: tuple[int, int, int],
    start_pose: np.ndarray,
    start_clearance: float,
    lower: np.ndarray,
    upper: np.ndarray,
    step: np.ndarray,
    limits: MastPathLimits,
    clearance_at: Callable[[np.ndarray], np.ndarray],
    *,
    height_at: Callable[[np.ndarray], np.ndarray] | None,
    ceiling_m: float | None,
    descend_from_m: float | None,
) -> MastPathSearchResult:
    """Climb out of a violated clearance: always the steepest admissible step."""
    upper_index = np.round((upper - lower) / step).astype(int)
    descending = descend_from_m is not None
    current = start
    visited = [start]
    clearances = [start_clearance]
    start_height = (
        None if height_at is None else float(height_at(start_pose[None, :])[0])
    )
    current_height = start_height
    expanded = 0
    while clearances[-1] <= 0.0 and expanded < limits.maximum_expansions:
        expanded += 1
        neighbours = np.asarray(current, dtype=int) + _NEIGHBOURS
        inside = np.all(
            (neighbours >= 0) & (neighbours <= upper_index[None, :]), axis=1
        )
        neighbours = neighbours[inside]
        if neighbours.shape[0] == 0:
            break
        poses = lower + neighbours * step
        candidate_clearances = clearance_at(poses)
        accepted = candidate_clearances > clearances[-1]
        heights_here = None if height_at is None else height_at(poses)
        if heights_here is not None:
            if ceiling_m is not None and not descending:
                accepted &= heights_here <= ceiling_m + _TOLERANCE
            if descending and current_height is not None:
                accepted &= heights_here <= current_height + _TOLERANCE
                if len(visited) == 1:
                    accepted &= heights_here < current_height - _TOLERANCE
        if not np.any(accepted):
            break
        scores = np.where(accepted, candidate_clearances, -np.inf)
        best = int(np.argmax(scores))
        current = (
            int(neighbours[best, 0]),
            int(neighbours[best, 1]),
            int(neighbours[best, 2]),
        )
        visited.append(current)
        clearances.append(float(candidate_clearances[best]))
        if heights_here is not None:
            current_height = float(heights_here[best])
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
