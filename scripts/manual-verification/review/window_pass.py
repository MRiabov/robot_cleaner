"""One window's pass: the working position, its plan, and its run.

This is the cleaning feature's special case, shared by the interactive session
(`P`, `G`, and `Y`) and by `--preset plan` / `--preset clean`. The plan is
measured on a probe built exactly as the display machine is built, so a drawn
plan and a run plan cannot describe different machines.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import cos, hypot, sin
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from review.keep_out import scene_keep_out
from review.measure import mobility_runtime
from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (
    DEFAULT_WAYPOINT_SLOT_S,
    WindowCleaningExecutor,
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.models import (
    RegionContactDepths,
)
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.records import (
    WindowCleaningResult,
    WindowStrokeResult,
)
from robot_cleaner.policy.features.cleaning.window.review import (
    WindowPassPlan,
    plan_window_pass,
)
from robot_cleaner.policy.features.navigation.planning.working_position import (
    WorkingPosition,
    plan_working_position,
)
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.mast_guardrail.models import (
    P0_MAST_GUARDRAIL_PARAMETERS,
    MastGuardrailKeepOutVolumeSet,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


class WindowPassOptions(BaseModel):
    """Everything a review may vary about one window's pass."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: str = ""
    standoff_m: float | None = None
    brush_width_m: Annotated[float, Field(gt=0.0)]
    brush_height_m: Annotated[float, Field(gt=0.0)]
    overlap_ratio: Annotated[float, Field(ge=0.0, lt=1.0)] = 0.20
    minimum_pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)] = 0.80
    pane_coverage_width_fraction: Annotated[float, Field(gt=0.0, le=1.0)] = 0.90
    compression_m: Annotated[float, Field(gt=0.0)] = 0.005
    first_stroke: Annotated[int, Field(ge=0)] = 0
    maximum_strokes: Annotated[int, Field(ge=0)] = 0
    waypoint_slot_s: Annotated[float, Field(gt=0.0)] = DEFAULT_WAYPOINT_SLOT_S
    waypoint_spacing_m: Annotated[float, Field(gt=0.0)] = 0.16


@dataclass(frozen=True)
class PlannedWindowPass:
    """The chosen window, where it is worked from, and the plan drawn there."""

    target: WindowTargetSet
    planner: TopFirstWindowPlanner
    standoff_m: float
    spawn: MuJoCoSpawn
    plan: WindowPassPlan
    position: WorkingPosition | None


def planner_for(options: WindowPassOptions) -> TopFirstWindowPlanner:
    """Return the planner the option set describes."""
    return TopFirstWindowPlanner(
        brush_width_m=options.brush_width_m,
        brush_height_m=options.brush_height_m,
        overlap_ratio=options.overlap_ratio,
        minimum_pane_coverage_ratio=options.minimum_pane_coverage_ratio,
        pane_coverage_width_fraction=options.pane_coverage_width_fraction,
    )


def resolve_window_id(
    scene: ResidentialSceneSpec, requested: str, x_m: float, y_m: float
) -> str:
    """Return the requested window, or the nearest one to the machine."""
    if requested:
        return requested
    return nearest_window_id(scene, x_m, y_m)


def window_ids_by_distance(
    scene: ResidentialSceneSpec, x_m: float, y_m: float
) -> tuple[str, ...]:
    """Return every approach window, nearest first."""
    seen: dict[str, float] = {}
    for pose in scene.approach_poses:
        distance = hypot(pose.position.x_m - x_m, pose.position.y_m - y_m)
        seen[pose.window_id] = min(distance, seen.get(pose.window_id, distance))
    return tuple(sorted(seen, key=lambda window_id: (seen[window_id], window_id)))


def nearest_window_id(scene: ResidentialSceneSpec, x_m: float, y_m: float) -> str:
    """Return the approach window closest to a point."""
    ordered = window_ids_by_distance(scene, x_m, y_m)
    if not ordered:
        raise ValueError("the scene has no approach window")
    return ordered[0]


def spawn_for(
    target: WindowTargetSet, scene: ResidentialSceneSpec, standoff_m: float
) -> MuJoCoSpawn:
    """Return the spawn at a signed stand-off from the window approach."""
    base_x_m = target.approach_x_m + cos(target.heading_rad) * standoff_m
    base_y_m = target.approach_y_m + sin(target.heading_rad) * standoff_m
    spawn = MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene.terrain.height_at_m(base_x_m, base_y_m),
        heading_rad=target.heading_rad,
        standoff_m=standoff_m,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    )
    return spawn.model_copy(update={"stabilizer_m": 0.0})


def standoff_and_spawn(
    scene: ResidentialSceneSpec,
    options: WindowPassOptions,
    *,
    seed: int,
) -> tuple[WindowTargetSet, WorkingPosition | None, float, MuJoCoSpawn]:
    """Resolve the selected window, its working position, and the spawn.

    A placement needs the pose without planning the pass, so a window whose
    plan cannot be drawn from the current support condition is still reachable.
    """
    window_id = options.window_id or scene.approach_poses[0].window_id
    target = build_window_target(scene, window_id)
    position: WorkingPosition | None = None
    if options.standoff_m is None:
        position = _choose_position(scene, target, seed, options)
        standoff_m = position.standoff_m
    else:
        standoff_m = options.standoff_m
    return target, position, standoff_m, spawn_for(target, scene, standoff_m)


def plan_for(
    scene: ResidentialSceneSpec,
    options: WindowPassOptions,
    *,
    seed: int,
    support: bool = True,
) -> PlannedWindowPass:
    """Choose the working position and plan the pass on a probe machine."""
    target, position, standoff_m, spawn = standoff_and_spawn(scene, options, seed=seed)
    planner = planner_for(options)
    planned = _plan_on_probe(
        scene,
        target,
        planner,
        spawn,
        seed=seed,
        support=support,
        options=options,
    )
    return PlannedWindowPass(
        target=target,
        planner=planner,
        standoff_m=standoff_m,
        spawn=spawn,
        plan=planned,
        position=position,
    )


def plan_supported(
    scene: ResidentialSceneSpec,
    options: WindowPassOptions,
    *,
    seed: int,
) -> PlannedWindowPass:
    """Plan at a stand-off whose outriggers can actually be prepared.

    The reachable working position can put the pads on ground higher than the
    wheel plane; the deployment then stalls below the `0.24 m` interlock and the
    gate refuses mast operation. The refusal is printed, and the pass is retried
    closer to the approach until the support is real. A stand-off the reviewer
    named is never overridden.
    """
    attempts: list[tuple[str, WindowPassOptions]] = [("planned", options)]
    if options.standoff_m is None:
        attempts.extend(
            (f"{standoff:+.2f}", options.model_copy(update={"standoff_m": standoff}))
            for standoff in (0.30, 0.20, 0.0)
        )
    last_error: ValueError | None = None
    for label, attempt in attempts:
        try:
            return plan_for(scene, attempt, seed=seed, support=True)
        except ValueError as error:
            last_error = error
            print(f"\nStand-off {label} could not prepare the support: {error}")
    raise RuntimeError("no stand-off could prepare the support") from last_error


def _choose_position(
    scene: ResidentialSceneSpec,
    target: WindowTargetSet,
    seed: int,
    options: WindowPassOptions,
) -> WorkingPosition:
    """Measure the mast at the approach pose, then choose a working position."""
    probe = _build(scene, spawn_for(target, scene, 0.0), seed)
    try:
        kinematics = measure_mast_kinematics(probe)
    finally:
        probe.close()
    return plan_working_position(
        target.frame,
        target.geometry,
        kinematics,
        obstacles=target.approach_obstacles,
        minimum_pane_coverage_ratio=options.minimum_pane_coverage_ratio,
    )


def _plan_on_probe(
    scene: ResidentialSceneSpec,
    target: WindowTargetSet,
    planner: TopFirstWindowPlanner,
    spawn: MuJoCoSpawn,
    *,
    seed: int,
    support: bool,
    options: WindowPassOptions,
) -> WindowPassPlan:
    """Plan on a probe built exactly as the display machine is built."""
    probe = _build(scene, spawn, seed)
    try:
        if support:
            prepare_window_cleaning(probe, mobility_runtime(probe))
        return plan_window_pass(
            target,
            measure_mast_kinematics(probe),
            planner,
            first_stroke=options.first_stroke,
            maximum_strokes=options.maximum_strokes,
        )
    finally:
        probe.close()


def _build(scene: ResidentialSceneSpec, spawn: MuJoCoSpawn, seed: int) -> MuJoCoBackend:
    return build_mujoco_backend(scene=scene, spawn=spawn, seed=seed)


def contact_depths(
    target: WindowTargetSet, options: WindowPassOptions
) -> RegionContactDepths:
    """Return the region depths the drawn plan and the run both use."""
    return RegionContactDepths(
        glass_compression_m=options.compression_m,
        frame_compression_m=options.compression_m,
        proud_of_glass_m=target.region_proud_of_glass_m,
    )


def execute(
    machine: MuJoCoBackend,
    runtime: RuntimeController,
    planned: PlannedWindowPass,
    options: WindowPassOptions,
    *,
    keep_out: MastGuardrailKeepOutVolumeSet | None = None,
    on_step: Callable[[SimulationRuntimeStateSnapshot], None] | None = None,
    on_stroke: Callable[[WindowStrokeResult], None] | None = None,
) -> WindowCleaningResult:
    """Run the planned pass on an already prepared machine."""
    executor = WindowCleaningExecutor(
        runtime=runtime,
        machine=machine,
        frame=planned.target.frame,
        geometry=planned.target.geometry,
        kinematics=measure_mast_kinematics(machine),
        planner=planned.plan.planner,
        region_depths=contact_depths(planned.target, options),
        waypoint_slot_s=options.waypoint_slot_s,
        waypoint_spacing_m=options.waypoint_spacing_m,
        keep_out=keep_out,
        on_step=on_step,
        on_stroke=on_stroke,
    )
    return executor.execute(planned.plan.plan)


def keep_out_for(
    scene: ResidentialSceneSpec,
    target: WindowTargetSet,
    machine: MuJoCoBackend,
) -> MastGuardrailKeepOutVolumeSet:
    """Build the mast guardrail keep-out volume set the plan and run share."""
    return scene_keep_out(
        scene,
        target,
        parameters=P0_MAST_GUARDRAIL_PARAMETERS,
        brush=BrushParameters(),
        observed_at_s=machine.observe().simulation_time_s,
    )
