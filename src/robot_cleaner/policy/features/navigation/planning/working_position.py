"""Where a window is worked from, and what that position can reach.

The stand-off is not free at every height: standing close reaches more pane but
leans the mast toward the wall, and standing back is more upright but the pane
leaves the reachable set. The position is therefore searched from the window's
qualified approach pose against the mast's permitted stroke, the boom's
clearance, and the tipping margin
([navigation ADR 03](../../../../../../docs/policy/features/navigation/ADR.md#03-the-working-position-is-derived-not-a-constant)).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    BOOM_CLEARANCE_M,
    BRUSH_REACH_M,
    WindowApproachObstacle,
    WindowFrame,
)
from robot_cleaner.policy.features.cleaning.window.models import WindowGeometry
from robot_cleaner.simulation.hardware_definition.kinematics import (
    FloatArray,
    MastKinematics,
)
from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
    MastStrokeEnvelope,
)

# A solved pose seats when its brush lands this close to the asked point.
SEAT_TOLERANCE_M = 0.02
# The head is sampled this far above the glass, where the top-frame pass sits.
ABOVE_PANE_M = 0.10


class WorkingPosition(BaseModel):
    """Where a window is worked from, and what that position can reach."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    standoff_m: float
    reachable_lower_y_m: Annotated[float, Field(ge=0.0)]
    reachable_upper_y_m: Annotated[float, Field(ge=0.0)]
    reachable_pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    meets_minimum_pane_coverage: bool = False


def plan_working_position(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    minimum_pane_coverage_ratio: float = 0.80,
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    step_m: float = 0.10,
    maximum_toward_m: float = 0.80,
    maximum_away_m: float = 4.00,
    sample_step_m: float = 0.02,
) -> WorkingPosition:
    """Choose the working position that reaches the most window.

    The stand-off a mast needs depends on the window, not on a constant: a mast
    that leans at most into its working elevation band has to stand further back
    for a low window whose sill projects, and closer for a high one. The
    qualified approach pose is the search origin, so the smallest change that
    reaches the required glass wins, and a window that cannot reach it reports
    the best position rather than a fictional one.

    The ground is assumed level over the search, which the spawned approach
    pose's own support field already is.
    """
    candidates: list[float] = [0.0]
    distance = step_m
    while distance <= max(maximum_toward_m, maximum_away_m) + 1.0e-9:
        if distance <= maximum_away_m:
            candidates.append(-distance)
        if distance <= maximum_toward_m:
            candidates.append(distance)
        distance += step_m
    standoffs_m = np.asarray(candidates, dtype=float)
    # Every candidate and every sampled height is one batch: the questions are
    # independent, so one vectorised solve answers all of them.
    floors_m = _lowest_reachable_y_m(
        frame,
        geometry,
        kinematics,
        standoffs_m,
        obstacles=obstacles,
        envelope=envelope,
        clearance_m=BOOM_CLEARANCE_M,
        sample_step_m=sample_step_m,
        tolerance_m=SEAT_TOLERANCE_M,
    )
    # Lowest floor wins, and the smaller stand-off change breaks a tie: the
    # measured pose after settling differs from this estimate by a few
    # centimetres, so a window that only just clears a threshold here is not
    # a window that clears it in the run. Candidates are ordered by the size of
    # the change, so the first tied candidate is the smallest one.
    chosen = int(np.flatnonzero(floors_m <= floors_m.min() + 1.0e-9)[0])
    standoff_m = candidates[chosen]
    lower_y_m = float(floors_m[chosen])
    # The head is sampled once, for the position that was chosen: sampling every
    # candidate for it only repeats work the winner decides.
    upper_y_m = float(
        _highest_reachable_y_m(
            frame,
            geometry,
            kinematics,
            standoffs_m[chosen : chosen + 1],
            obstacles=obstacles,
            envelope=envelope,
            clearance_m=BOOM_CLEARANCE_M,
            sample_step_m=sample_step_m,
            tolerance_m=SEAT_TOLERANCE_M,
            above_pane_m=ABOVE_PANE_M,
        )[0]
    )
    ratio = max(0.0, geometry.height_m - lower_y_m) / geometry.height_m
    return WorkingPosition(
        standoff_m=standoff_m,
        reachable_lower_y_m=lower_y_m,
        reachable_upper_y_m=upper_y_m,
        reachable_pane_coverage_ratio=min(1.0, ratio),
        meets_minimum_pane_coverage=ratio + 1.0e-9 >= minimum_pane_coverage_ratio,
    )


def reachable_lower_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    clearance_m: float = BOOM_CLEARANCE_M,
    sample_step_m: float = 0.02,
    tolerance_m: float = SEAT_TOLERANCE_M,
) -> float:
    """Return the lowest glass the mast can actually seat against.

    A tall window under a low elevation limit has an unreachable strip at the
    sill, and a projecting sill blocks a straight boom for a further strip even
    when the brush point itself is reachable: the boom has to pass through the
    sill's volume to arrive. The lowest reachable point is also bounded by the
    stroke the pose may use at its elevation, so a parked pose that would tip
    the machine is a floor higher up, not a stroke to sweep. The planner clips
    pane coverage bands to this floor and reports the shortfall as a pane
    coverage number, instead of sweeping a stroke that never contacts glass.
    """
    return float(
        _lowest_reachable_y_m(
            frame,
            geometry,
            kinematics,
            np.zeros(1),
            obstacles=obstacles,
            envelope=envelope,
            clearance_m=clearance_m,
            sample_step_m=sample_step_m,
            tolerance_m=tolerance_m,
        )[0]
    )


def reachable_upper_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    clearance_m: float = BOOM_CLEARANCE_M,
    sample_step_m: float = 0.02,
    tolerance_m: float = SEAT_TOLERANCE_M,
    above_pane_m: float = ABOVE_PANE_M,
) -> float:
    """Return the highest point the mast can actually seat against.

    The mirror of `reachable_lower_y_m`: an opening under an eave or a lintel is
    bounded from above, and so is a pane the stroke envelope cannot hold at the
    elevation it needs. It samples a little above the glass because the
    top-frame pass sits there, and it reports the pane height when the whole
    window is reachable. A caller compares the result with the top-frame contact
    height to decide whether that pass can run at all.
    """
    return float(
        _highest_reachable_y_m(
            frame,
            geometry,
            kinematics,
            np.zeros(1),
            obstacles=obstacles,
            envelope=envelope,
            clearance_m=clearance_m,
            sample_step_m=sample_step_m,
            tolerance_m=tolerance_m,
            above_pane_m=above_pane_m,
        )[0]
    )


def _lowest_reachable_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    standoffs_m: FloatArray,
    *,
    obstacles: Sequence[WindowApproachObstacle],
    envelope: MastStrokeEnvelope,
    clearance_m: float,
    sample_step_m: float,
    tolerance_m: float,
) -> FloatArray:
    """Return each stand-off's lowest seatable height, or the pane height."""
    steps = max(1, int(geometry.height_m / sample_step_m))
    heights_m = geometry.height_m * np.arange(steps + 1) / steps
    reached = _seatable(
        frame,
        kinematics,
        standoffs_m,
        heights_m,
        obstacles=obstacles,
        envelope=envelope,
        clearance_m=clearance_m,
        tolerance_m=tolerance_m,
    )
    return np.where(
        reached.any(axis=1), heights_m[np.argmax(reached, axis=1)], geometry.height_m
    )


def _highest_reachable_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    standoffs_m: FloatArray,
    *,
    obstacles: Sequence[WindowApproachObstacle],
    envelope: MastStrokeEnvelope,
    clearance_m: float,
    sample_step_m: float,
    tolerance_m: float,
    above_pane_m: float,
) -> FloatArray:
    """Return each stand-off's highest seatable height, or zero."""
    ceiling_m = geometry.height_m + above_pane_m
    steps = max(1, int(ceiling_m / sample_step_m))
    heights_m = ceiling_m * np.arange(steps, -1, -1) / steps
    reached = _seatable(
        frame,
        kinematics,
        standoffs_m,
        heights_m,
        obstacles=obstacles,
        envelope=envelope,
        clearance_m=clearance_m,
        tolerance_m=tolerance_m,
    )
    return np.where(reached.any(axis=1), heights_m[np.argmax(reached, axis=1)], 0.0)


def _seatable(
    frame: WindowFrame,
    kinematics: MastKinematics,
    standoffs_m: FloatArray,
    heights_m: FloatArray,
    *,
    obstacles: Sequence[WindowApproachObstacle],
    envelope: MastStrokeEnvelope,
    clearance_m: float,
    tolerance_m: float,
) -> NDArray[np.bool_]:
    """Return `(stand-offs, heights)`: can the brush seat at the pane centre there.

    A seat needs a pose the stroke envelope permits, a brush that actually
    lands within `tolerance_m` (the solve clamps rather than failing), and a
    boom clear of every member. Moving the machine `standoff` back along the
    normal is the same as moving the target forward by it, so one measured mast
    answers every candidate without rebuilding it.
    """
    normal = np.asarray(frame.normal, dtype=float)
    on_glass = np.stack(
        [
            np.full_like(heights_m, frame.width_m / 2.0),
            heights_m,
            np.full_like(heights_m, frame.glass_depth_m),
        ],
        axis=-1,
    )
    targets = frame.points_to_world_frame(on_glass)
    relative = (targets[None, :, :] + standoffs_m[:, None, None] * normal).reshape(
        -1, 3
    )
    poses = kinematics.solve_many(relative)
    landed = np.linalg.norm(
        kinematics.brush_point(poses[:, 0], poses[:, 1], poses[:, 2]) - relative,
        axis=1,
    )
    seatable = envelope.permitted(poses) & (landed <= tolerance_m)
    rows = np.flatnonzero(seatable)
    if obstacles and rows.size:
        pivots = kinematics.pivot_world_frame - standoffs_m[:, None] * normal
        seatable[rows] = _boom_clears(
            frame,
            np.repeat(pivots, heights_m.size, axis=0)[rows],
            np.tile(targets, (standoffs_m.size, 1))[rows],
            obstacles,
            clearance_m,
        )
    return seatable.reshape(standoffs_m.size, heights_m.size)


def _boom_clears(
    frame: WindowFrame,
    pivots: FloatArray,
    targets: FloatArray,
    obstacles: Sequence[WindowApproachObstacle],
    clearance_m: float,
) -> NDArray[np.bool_]:
    """Return, per row, whether the straight boom from the pivot misses every member.

    Sampled every `0.02 m` up to the brush reach, because the last part of the
    line is the brush itself, which is meant to touch the pane surface it is
    aimed at. Rows are padded to the longest boom and the padding masked out.
    """
    span = targets - pivots
    length = np.linalg.norm(span, axis=1)
    stop = np.maximum(0.0, length - BRUSH_REACH_M)
    samples = np.maximum(1, (stop / 0.02).astype(int))
    index = np.arange(int(samples.max()) + 1)
    fraction = stop[:, None] * index[None, :] / samples[:, None] / length[:, None]
    points = pivots[:, None, :] + span[:, None, :] * fraction[..., None]
    u_m, v_m, depth_m = np.moveaxis(frame.project_points(points), -1, 0)
    blocked = np.zeros(u_m.shape, dtype=bool)
    for obstacle in obstacles:
        blocked |= (
            (obstacle.lower_x_m - clearance_m <= u_m)
            & (u_m <= obstacle.upper_x_m + clearance_m)
            & (obstacle.lower_y_m - clearance_m <= v_m)
            & (v_m <= obstacle.upper_y_m + clearance_m)
            & (depth_m <= obstacle.exterior_depth_m + clearance_m)
        )
    blocked &= index[None, :] <= samples[:, None]
    return ~blocked.any(axis=1)
