"""The window pass a review draws, planned exactly as the run plans it.

The plan in the 3D scene is the plan the executor runs, not a second derivation
of it: `clean_window.py` and `view_window_plan.py` both call `plan_window_pass`
with the kinematics they measured, so the two entry points cannot drift apart
([manual verification](../../../../../../docs/policy/features/cleaning/manual-verification.md)).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowTargetSet
from robot_cleaner.policy.features.cleaning.window.models import WindowCleaningPathPlan
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.navigation.planning.working_position import (
    reachable_lower_y_m,
    reachable_upper_y_m,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
)


@dataclass(frozen=True)
class WindowPassPlan:
    """One window's plan, the planner that produced it, and the reach it used."""

    planner: TopFirstWindowPlanner
    plan: WindowCleaningPathPlan
    reachable_lower_y_m: float
    reachable_upper_y_m: float


def plan_window_pass(
    target: WindowTargetSet,
    kinematics: MastKinematics,
    planner: TopFirstWindowPlanner,
    *,
    first_stroke: int = 0,
    maximum_strokes: int = 0,
) -> WindowPassPlan:
    """Plan the pass against the measured mast at the working position.

    The top-frame pass runs only when the head reaches the frame's contact line
    above the glass. `maximum_strokes` cuts the plan for a diagnostic run; a
    cut plan is not the plan the view draws.
    """
    lower_y_m = reachable_lower_y_m(
        target.frame,
        target.geometry,
        kinematics,
        obstacles=target.approach_obstacles,
    )
    upper_y_m = reachable_upper_y_m(
        target.frame,
        target.geometry,
        kinematics,
        obstacles=target.approach_obstacles,
    )
    _refuse_unreachable_frame_regions(
        target, kinematics, planner, reachable_lower_y_m=lower_y_m
    )
    top_frame_y_m = target.geometry.top_frame_contact_y_m
    planned_with = replace(
        planner,
        sweep_top_frame=(
            top_frame_y_m is not None and upper_y_m + 1.0e-9 >= top_frame_y_m
        ),
    )
    plan = planned_with.plan(
        target.geometry,
        reachable_lower_y_m=lower_y_m,
        reachable_upper_y_m=min(upper_y_m, target.geometry.height_m),
    )
    if maximum_strokes or first_stroke:
        last = first_stroke + maximum_strokes
        plan = plan.model_copy(
            update={
                "strokes": plan.strokes[
                    first_stroke : last if maximum_strokes else None
                ]
            }
        )
    return WindowPassPlan(
        planner=planned_with,
        plan=plan,
        reachable_lower_y_m=lower_y_m,
        reachable_upper_y_m=upper_y_m,
    )


def _refuse_unreachable_frame_regions(
    target: WindowTargetSet,
    kinematics: MastKinematics,
    planner: TopFirstWindowPlanner,
    *,
    reachable_lower_y_m: float,
) -> None:
    """Refuse the face when a required plastic member cannot be seated.

    The check runs on the same lanes the planner emits, so a region that is
    reachable only at its centre cannot pass on a corner it will not sweep. A
    lane below the reachable floor is already clipped there, so the lowest
    `0.25 m` is best-effort for the frame as it is for the glass.
    """
    frame = target.frame
    for region in target.geometry.frame_regions:
        depth_m = frame.glass_depth_m + region.proud_of_glass_m
        lanes = planner.region_lanes(
            region,
            reachable_lower_y_m=reachable_lower_y_m,
            wall_returns=target.geometry.wall_returns,
        )
        if not lanes and region.lower_y_m >= reachable_lower_y_m:
            # No lane at all: the member is either below the reachable floor, in
            # which case it is best-effort and recorded, or the bed cannot reach
            # it without the head entering a wall return, which is a planning
            # failure rather than a region to drop (cleaning requirement 13).
            raise ValueError(
                f"FRAME_REGION_UNREACHABLE:{region.region_id}:WALL_RETURN_BLOCKS_LANE"
            )
        for lane_start, lane_end in lanes:
            # The lowest strip is best-effort: a vertical lane's lower endpoint
            # may be refused and recorded by the executor. The upper endpoint
            # must be reachable, or the member is not plannable at all.
            lane_points = (
                (max((lane_start, lane_end), key=lambda point: point.y_m),)
                if region.runs_vertically
                else (lane_start, lane_end)
            )
            for lane_point in lane_points:
                point = frame.to_world_frame(lane_point.x_m, lane_point.y_m, depth_m)
                yaw, elevation, extension = kinematics.solve(point)
                if not P0_MAST_STROKE_ENVELOPE.permits(yaw, elevation, extension):
                    raise ValueError(
                        f"FRAME_REGION_UNREACHABLE:{region.region_id}:"
                        "OUTSIDE_STROKE_ENVELOPE"
                    )
                reached = kinematics.brush_point(yaw, elevation, extension)
                if float(np.linalg.norm(reached - np.asarray(point))) > 0.02:
                    raise ValueError(
                        f"FRAME_REGION_UNREACHABLE:{region.region_id}:"
                        "OUTSIDE_JOINT_TRAVEL"
                    )
