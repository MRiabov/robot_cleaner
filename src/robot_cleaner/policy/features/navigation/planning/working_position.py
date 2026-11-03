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
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    BOOM_CLEARANCE_M,
    BRUSH_REACH_M,
    Vec3Tuple,
    WindowApproachObstacle,
    WindowFrame,
)
from robot_cleaner.policy.features.cleaning.window.models import WindowGeometry
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
    MastStrokeEnvelope,
)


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
    best: tuple[float, float] | None = None
    for standoff_m in candidates:
        lower_y_m = reachable_lower_y_m(
            frame,
            geometry,
            _shifted_kinematics(kinematics, frame.normal, standoff_m),
            obstacles=obstacles,
            envelope=envelope,
            sample_step_m=sample_step_m,
        )
        # Lowest floor wins, and the smaller stand-off change breaks a tie: the
        # measured pose after settling differs from this estimate by a few
        # centimetres, so a window that only just clears a threshold here is not
        # a window that clears it in the run.
        if (
            best is None
            or lower_y_m < best[1] - 1.0e-9
            or (abs(lower_y_m - best[1]) <= 1.0e-9 and abs(standoff_m) < abs(best[0]))
        ):
            best = (standoff_m, lower_y_m)
    assert best is not None
    standoff_m, lower_y_m = best
    # The head is sampled once, for the position that was chosen: sampling every
    # candidate for it only repeats work the winner decides.
    upper_y_m = reachable_upper_y_m(
        frame,
        geometry,
        _shifted_kinematics(kinematics, frame.normal, standoff_m),
        obstacles=obstacles,
        envelope=envelope,
        sample_step_m=sample_step_m,
    )
    ratio = max(0.0, geometry.height_m - lower_y_m) / geometry.height_m
    return WorkingPosition(
        standoff_m=standoff_m,
        reachable_lower_y_m=lower_y_m,
        reachable_upper_y_m=upper_y_m,
        reachable_pane_coverage_ratio=min(1.0, ratio),
        meets_minimum_pane_coverage=ratio + 1.0e-9 >= minimum_pane_coverage_ratio,
    )


def _shifted_kinematics(
    kinematics: MastKinematics, normal: Vec3Tuple, standoff_m: float
) -> MastKinematics:
    """Translate the measured mast to a candidate position, without rebuilding."""
    offset = -standoff_m * np.asarray(normal, dtype=float)
    pivot = np.asarray(kinematics.pivot_world_frame, dtype=float) + offset
    anchor = np.asarray(kinematics.yaw_axis_point_world_frame, dtype=float) + offset
    return MastKinematics(
        pivot_world_frame=(float(pivot[0]), float(pivot[1]), float(pivot[2])),
        chassis_rotation=kinematics.chassis_rotation,
        along_offset_m=kinematics.along_offset_m,
        side_offset_m=kinematics.side_offset_m,
        reference_extension_m=kinematics.reference_extension_m,
        yaw_axis_point_world_frame=(
            float(anchor[0]),
            float(anchor[1]),
            float(anchor[2]),
        ),
        yaw_axis_direction_world_frame=kinematics.yaw_axis_direction_world_frame,
        reference_yaw_rad=kinematics.reference_yaw_rad,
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
    tolerance_m: float = 0.02,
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
    u_m = frame.width_m / 2.0
    steps = max(1, int(geometry.height_m / sample_step_m))
    for index in range(steps + 1):
        v_m = geometry.height_m * index / steps
        target = frame.to_world_frame(u_m, v_m, frame.glass_depth_m)
        yaw, elevation, extension = kinematics.solve(target)
        if not envelope.permits(yaw, elevation, extension):
            continue
        if (
            float(
                np.linalg.norm(
                    kinematics.brush_point(yaw, elevation, extension)
                    - np.asarray(target)
                )
            )
            > tolerance_m
        ):
            continue
        if not _boom_clears(frame, kinematics, target, obstacles, clearance_m):
            continue
        return v_m
    return geometry.height_m


def reachable_upper_y_m(
    frame: WindowFrame,
    geometry: WindowGeometry,
    kinematics: MastKinematics,
    *,
    obstacles: Sequence[WindowApproachObstacle] = (),
    envelope: MastStrokeEnvelope = P0_MAST_STROKE_ENVELOPE,
    clearance_m: float = BOOM_CLEARANCE_M,
    sample_step_m: float = 0.02,
    tolerance_m: float = 0.02,
    above_pane_m: float = 0.10,
) -> float:
    """Return the highest point the mast can actually seat against.

    The mirror of `reachable_lower_y_m`: an opening under an eave or a lintel is
    bounded from above, and so is a pane the stroke envelope cannot hold at the
    elevation it needs. It samples a little above the glass because the
    top-frame pass sits there, and it reports the pane height when the whole
    window is reachable. A caller compares the result with the top-frame contact
    height to decide whether that pass can run at all.
    """
    u_m = frame.width_m / 2.0
    ceiling_m = geometry.height_m + above_pane_m
    steps = max(1, int(ceiling_m / sample_step_m))
    for index in range(steps, -1, -1):
        v_m = ceiling_m * index / steps
        target = frame.to_world_frame(u_m, v_m, frame.glass_depth_m)
        yaw, elevation, extension = kinematics.solve(target)
        if not envelope.permits(yaw, elevation, extension):
            continue
        if (
            float(
                np.linalg.norm(
                    kinematics.brush_point(yaw, elevation, extension)
                    - np.asarray(target)
                )
            )
            > tolerance_m
        ):
            continue
        if not _boom_clears(frame, kinematics, target, obstacles, clearance_m):
            continue
        return v_m
    return 0.0


def _boom_clears(
    frame: WindowFrame,
    kinematics: MastKinematics,
    target: Vec3Tuple,
    obstacles: Sequence[WindowApproachObstacle],
    clearance_m: float,
) -> bool:
    """Return whether the straight boom from the pivot misses every member.

    Sampled up to the brush reach, because the last part of the line is the
    brush itself, which is meant to touch the pane surface it is aimed at.
    """
    if not obstacles:
        return True
    pivot = np.asarray(kinematics.pivot_world_frame, dtype=float)
    aim = np.asarray(target, dtype=float)
    span = aim - pivot
    length = float(np.linalg.norm(span))
    stop = max(0.0, length - BRUSH_REACH_M)
    samples = max(1, int(stop / 0.02))
    for index in range(samples + 1):
        point = pivot + span * (stop * index / samples / length)
        u_m, v_m, depth_m = frame.project(
            (float(point[0]), float(point[1]), float(point[2]))
        )
        for obstacle in obstacles:
            if (
                obstacle.lower_x_m - clearance_m
                <= u_m
                <= obstacle.upper_x_m + clearance_m
                and obstacle.lower_y_m - clearance_m
                <= v_m
                <= obstacle.upper_y_m + clearance_m
                and depth_m <= obstacle.exterior_depth_m + clearance_m
            ):
                return False
    return True
