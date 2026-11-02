"""The window pass a review draws, planned exactly as the run plans it.

The plan in the 3D scene is the plan the executor runs, not a second derivation
of it: `clean_window.py` and `view_window_plan.py` both call `plan_window_pass`
with the kinematics they measured, so the two entry points cannot drift apart
([manual verification](../../../../../../docs/policy/features/cleaning/manual-verification.md)).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowTargetSet
from robot_cleaner.policy.features.cleaning.window.models import WindowCleaningPathPlan
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.navigation.planning.working_position import (
    reachable_lower_y_m,
    reachable_upper_y_m,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics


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
