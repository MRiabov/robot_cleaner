#!/usr/bin/env python3
"""Plan and execute one whole-window cleaning pass on the MuJoCo robot.

The cleaning order is window-wide and top-first: a dedicated top-frame pass,
then horizontal pane coverage bands that cross the whole window and visit the
panels inside each pane coverage band, then repeated corner scrubs. It is not a
pane-by-pane sweep.

The run is repeatable given the seed, the window, and the standoff. It writes
the plan, the measured pane coverage, and a recording under the review directory.
"""

from __future__ import annotations

import json
from argparse import ArgumentParser, Namespace
from dataclasses import replace
from math import cos, sin
from pathlib import Path

import structlog

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (
    WindowCleaningExecutor,
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.models import RegionContactDepths
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.navigation.planning.working_position import (
    WorkingPosition,
    plan_working_position,
    reachable_lower_y_m,
    reachable_upper_y_m,
)
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoCamera,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.recording import MuJoCoRecorder, follow_camera
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

logger = structlog.get_logger(__name__)

DEFAULT_PROFILE = "dublin-operable-windows"
DEFAULT_SEED = 801


def main() -> int:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    scene = ResidentialSceneGenerator().generate(arguments.seed, arguments.profile)
    window_id = arguments.window or scene.approach_poses[0].window_id
    target = build_window_target(scene, window_id)
    planner = TopFirstWindowPlanner(
        brush_width_m=arguments.brush_width,
        brush_height_m=arguments.brush_height,
        overlap_ratio=arguments.overlap,
        top_sweep_count=5,
        minimum_pane_coverage_ratio=arguments.minimum_pane_coverage,
        pane_coverage_width_fraction=arguments.pane_coverage_width_fraction,
    )
    if arguments.standoff is None:
        position = _choose_position(target, scene, arguments)
        standoff_m = position.standoff_m
        print(
            f"Working position for {window_id}: stand-off {position.standoff_m:+.2f} m from the "
            f"approach pose, reachable floor {position.reachable_lower_y_m:.3f} m, "
            f"reachable glass {position.reachable_pane_coverage_ratio:.3f}."
        )
    else:
        position = None
        standoff_m = arguments.standoff
        print(
            f"Working position for {window_id}: manual stand-off {standoff_m:+.2f} m."
        )
    spawn = _spawn_for(target, scene, standoff_m)
    backend = build_mujoco_backend(scene=scene, spawn=spawn, seed=arguments.seed)
    runtime = _runtime(backend)
    prepare_window_cleaning(backend, runtime)
    kinematics = measure_mast_kinematics(backend)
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
    planner = replace(
        planner,
        sweep_top_frame=(
            top_frame_y_m is not None and upper_y_m + 1.0e-9 >= top_frame_y_m
        ),
    )
    plan = planner.plan(
        target.geometry,
        reachable_lower_y_m=lower_y_m,
        reachable_upper_y_m=min(upper_y_m, target.geometry.height_m),
    )
    if arguments.first_stroke or arguments.max_strokes:
        last = arguments.first_stroke + arguments.max_strokes
        plan = plan.model_copy(
            update={
                "strokes": plan.strokes[
                    arguments.first_stroke : last if arguments.max_strokes else None
                ]
            }
        )
    print(
        f"Planned {len(plan.strokes)} strokes for {window_id}: "
        f"top pass {plan.top_sweep_count}, reachable floor {lower_y_m:.3f} m, "
        f"reachable head {upper_y_m:.3f} m, "
        f"planned pane coverage {plan.planned_pane_coverage_ratio:.3f}."
    )
    recorder = None
    if arguments.video:
        frame = target.frame
        centre = frame.to_world_frame(frame.width_m / 2.0, frame.height_m / 2.0, 1.6)
        recorder = MuJoCoRecorder(
            backend,
            Path(arguments.video),
            "MuJoCo CLEAN",
            (
                lambda snapshot: follow_camera(
                    backend,
                    snapshot,
                    distance_m=7.0,
                    azimuth_offset_deg=160.0,
                    elevation_deg=-18.0,
                    height_offset_m=1.4,
                ),
                lambda snapshot: _head_camera(snapshot, centre),
            ),
            fps=25,
        )
    executor = WindowCleaningExecutor(
        runtime=runtime,
        machine=backend,
        frame=target.frame,
        geometry=target.geometry,
        kinematics=kinematics,
        planner=planner,
        region_depths=RegionContactDepths(
            glass_compression_m=arguments.compression,
            frame_compression_m=arguments.compression,
            proud_of_glass_m=target.region_proud_of_glass_m,
        ),
        ticks_per_waypoint=arguments.ticks_per_waypoint,
        waypoint_spacing_m=arguments.waypoint_spacing,
        on_step=recorder.capture if recorder is not None else None,
    )
    result = executor.execute(plan)
    summary = {
        "backend": backend.backend_revision,
        "seed": arguments.seed,
        "profile": arguments.profile,
        "window_id": window_id,
        "standoff_m": standoff_m,
        "working_position": None
        if position is None
        else position.model_dump(mode="json"),
        "reachable_lower_y_m": lower_y_m,
        "reachable_upper_y_m": upper_y_m,
        "scene": backend.scene_stats.model_dump(mode="json"),
        "plan": plan.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
        "faults": [fault.model_dump(mode="json") for fault in backend.faults],
    }
    if recorder is not None:
        summary["recording"] = recorder.close()
        summary["video"] = str(Path(arguments.video).resolve())
    directory = arguments.artifacts_dir
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "window-cleaning.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    if recorder is not None:
        Path(arguments.video).replace(directory / Path(arguments.video).name)
    backend.close()
    print(json.dumps(summary, indent=2))
    return 0 if result.pane_coverage_ratio >= arguments.minimum_pane_coverage else 1


def _choose_position(
    target: WindowTargetSet, scene: ResidentialSceneSpec, arguments: Namespace
) -> WorkingPosition:
    """Measure the mast at the approach pose, then choose a working position.

    The measuring build is thrown away: the working position moves the base, so
    run builds and settles its own backend at the chosen stand-off.
    """
    probe = build_mujoco_backend(
        scene=scene,
        spawn=_spawn_for(target, scene, 0.0),
        seed=arguments.seed,
    )
    try:
        kinematics = measure_mast_kinematics(probe)
    finally:
        probe.close()
    return plan_working_position(
        target.frame,
        target.geometry,
        kinematics,
        obstacles=target.approach_obstacles,
        minimum_pane_coverage_ratio=arguments.minimum_pane_coverage,
    )


def _runtime(backend: MuJoCoBackend) -> RuntimeController:
    runtime = RuntimeController(
        simulator_backend=backend,
        clock=backend.clock,
        safety_inputs=SafetyInputs(
            observed_at_s=backend.clock.now_s,
            mast_head_mobility_safe=True,
            stabilizers_retracted=True,
            chassis_stationary=False,
        ),
    )
    runtime.persist_run_seed(backend.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _spawn_for(
    target: WindowTargetSet, scene: ResidentialSceneSpec, standoff_m: float
) -> MuJoCoSpawn:
    base_x = target.approach_x_m + cos(target.heading_rad) * standoff_m
    base_y = target.approach_y_m + sin(target.heading_rad) * standoff_m
    spawn = MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene.terrain.height_at_m(base_x, base_y),
        heading_rad=target.heading_rad,
        standoff_m=standoff_m,
        mast_extension_m=0.0,
        mast_elevation_rad=0.1,
    )
    return spawn.model_copy(update={"stabilizer_m": 0.0})


def _head_camera(
    snapshot: SimulationRuntimeStateSnapshot, centre: tuple[float, float, float]
) -> MuJoCoCamera:
    del snapshot
    return MuJoCoCamera(
        lookat=centre, distance_m=4.5, azimuth_deg=90.0, elevation_deg=-5.0
    )


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--window", default="")
    parser.add_argument(
        "--standoff",
        type=float,
        default=None,
        help="override the working position with a signed stand-off toward the elevation",
    )
    parser.add_argument("--brush-width", type=float, default=0.38)
    parser.add_argument("--brush-height", type=float, default=0.12)
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--minimum-pane-coverage", type=float, default=0.80)
    parser.add_argument("--pane-coverage-width-fraction", type=float, default=0.90)
    parser.add_argument("--compression", type=float, default=0.005)
    parser.add_argument("--ticks-per-waypoint", type=int, default=300)
    parser.add_argument("--waypoint-spacing", type=float, default=0.16)
    parser.add_argument("--max-strokes", type=int, default=0)
    parser.add_argument(
        "--first-stroke",
        type=int,
        default=0,
        help="start the cut at this planned stroke; a diagnostic, not a rung",
    )
    parser.add_argument("--video", default="")
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "clean-window",
        help="write the run summary under this directory",
    )
    parser.add_argument(
        "--logs-path", type=Path, default=Path("logs/mujoco-clean.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
