#!/usr/bin/env python3
"""The live review instrument: drive a generated house and inspect the machine.

The generic entry point for interactive review. It draws a residential scene
(or reopens one with `--seed` and `--profile`), places the robot at a random
drivable position on the job site, and opens the interactive window. Drive with
the manual vocabulary; the window carries a measured readout and the review keys:

  REVIEW   R reset scene   T/F shove roll/pitch   N next window
           P plan   Y place   G clean   C copy diagnostics

Every review value is read from the running mechanism or from the runtime's own
decision. `T` and `F` shove the chassis physically, so the IMU measures a real
attitude change; the readout shows the measured tilt and the gate's verdict
while it moves. `P` plans the selected window and draws it in the scene; `Y`
places the machine at that window's working position, and `G` places it, deploys
the supports, and runs the whole pass. `H` collapses, hides, and expands the
window's panel, and `R` resets the scene: it rebuilds the machine at the
opening pose, at any time and after a failure ends the episode. `C` copies the diagnostics — the draw, the
worktree, the machine's position, and the camera — to the clipboard.

`--preset plan` and `--preset clean` are the special cases used by
`view_window_plan.py` and `clean_window.py`. `--headless` writes the summary
without opening a window.
"""

from __future__ import annotations

import json
import secrets
import sys
from argparse import ArgumentParser, Namespace
from dataclasses import replace
from enum import StrEnum
from math import hypot
from pathlib import Path
from random import Random

# Running this file by path puts its directory on `sys.path`; the explicit
# insert keeps the shared package importable when another entry point imports
# this module instead.
_MANUAL_VERIFICATION_ROOT = Path(__file__).resolve().parent
if str(_MANUAL_VERIFICATION_ROOT) not in sys.path:
    sys.path.insert(0, str(_MANUAL_VERIFICATION_ROOT))

import structlog  # noqa: E402
from review.measure import mobility_runtime  # noqa: E402
from review.plan_view import render_plan, view_plan  # noqa: E402
from review.session import (  # noqa: E402
    ReviewSession,
    default_log_path,
    random_spawn,
)
from review.window_pass import (  # noqa: E402
    WindowPassOptions,
    contact_depths,
    execute,
    keep_out_for,
    plan_for,
    plan_supported,
    spawn_for,
)

from robot_cleaner.policy.features.cleaning.window.cleaning import (  # noqa: E402
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (  # noqa: E402
    DEFAULT_WAYPOINT_SLOT_S,
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.presentation import (  # noqa: E402
    plan_review_boxes,
)
from robot_cleaner.policy.features.cleaning.window.records import (  # noqa: E402
    WindowStrokeResult,
)
from robot_cleaner.policy.features.cleaning.window.review import (  # noqa: E402
    plan_window_pass,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import (  # noqa: E402
    configure_logging,
)
from robot_cleaner.simulation.hardware_definition.brush import (  # noqa: E402
    BrushParameters,
)
from robot_cleaner.simulation.models import (  # noqa: E402
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.mujoco.backend import (  # noqa: E402
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import (  # noqa: E402
    measure_mast_kinematics,
)
from robot_cleaner.simulation.mujoco.models import BASE_CLEARANCE_M  # noqa: E402
from robot_cleaner.simulation.mujoco.recording import (  # noqa: E402
    MuJoCoRecorder,
    follow_camera,
)
from robot_cleaner.simulation.mujoco.viewer import (  # noqa: E402
    MuJoCoViewer,
    prefer_decorated_windows,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (  # noqa: E402
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (  # noqa: E402
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec  # noqa: E402

logger = structlog.get_logger(__name__)

DEFAULT_PROFILE = "dublin-operable-windows"
DEFAULT_SEED = 801
_SEED_LIMIT = 2**31


class Preset(StrEnum):
    """The generic session and the two feature special cases."""

    FREEFORM = "freeform"
    PLAN = "plan"
    CLEAN = "clean"


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    configure_logging(arguments.logs_path)
    if arguments.preset is not Preset.CLEAN and not arguments.headless:
        # Before anything imports GLFW, so the desktop decorates the window.
        prefer_decorated_windows()
    seed = arguments.seed if arguments.seed is not None else _draw_seed()
    profile = arguments.profile or secrets.choice(
        tuple(item.profile_id for item in FIXED_PROFILES)
    )
    scene = ResidentialSceneGenerator().generate(seed, profile)
    print(f"Scene: seed {seed}, profile {profile}.")
    options = _options(arguments)
    match arguments.preset:
        case Preset.PLAN:
            return _run_plan(scene, arguments, seed, options)
        case Preset.CLEAN:
            return _run_clean(scene, arguments, seed, options)
        case Preset.FREEFORM:
            return _run_freeform(scene, arguments, seed, options)
    raise AssertionError(f"unknown preset {arguments.preset}")


def _draw_seed() -> int:
    """Draw a seed and say how to reopen it."""
    seed = secrets.randbelow(_SEED_LIMIT)
    print(f"Drew seed {seed}; reopen it with --seed {seed} --profile <profile>.")
    return seed


def _options(arguments: Namespace) -> WindowPassOptions:
    """Return the window options the parser describes."""
    return WindowPassOptions(
        window_id=arguments.window,
        standoff_m=arguments.standoff,
        brush_width_m=arguments.brush_width,
        brush_height_m=arguments.brush_height,
        overlap_ratio=arguments.overlap,
        minimum_pane_coverage_ratio=arguments.minimum_pane_coverage,
        pane_coverage_width_fraction=arguments.pane_coverage_width_fraction,
        compression_m=arguments.compression,
        first_stroke=arguments.first_stroke,
        maximum_strokes=arguments.max_strokes,
        waypoint_slot_s=arguments.waypoint_slot_s,
        waypoint_spacing_m=arguments.waypoint_spacing,
    )


# -- freeform --------------------------------------------------------------


def _run_freeform(
    scene: ResidentialSceneSpec,
    arguments: Namespace,
    seed: int,
    options: WindowPassOptions,
) -> int:
    """Build the session at a random position and drive it."""
    spawn, spawn_mode, machine = _build_freeform_machine(scene, arguments, seed)
    print(
        f"Spawn {spawn_mode}: x={spawn.x_m:+.2f} y={spawn.y_m:+.2f} "
        f"yaw={spawn.yaw_rad:+.2f}."
    )
    session: ReviewSession | None = None
    try:
        session = ReviewSession(
            scene=scene,
            machine=machine,
            runtime=mobility_runtime(machine),
            options=options,
            seed=seed,
            spawn_mode=spawn_mode,
            log_path=default_log_path(arguments.artifacts_dir, seed),
            application_log_path=arguments.logs_path,
        )
        if arguments.video:
            session.recorder = _recorder(machine, Path(arguments.video))
        if arguments.headless:
            print("\n".join(session.measurement().format_lines()))
            ticks = 0
        else:
            _attach_viewer(session)
            print(
                "Left-drag orbits, the wheel zooms. R resets, T/F shove, "
                "N next window, P plan, Y place, G clean, C copy. H cycles "
                "the panel."
            )
            ticks = session.run(arguments.max_ticks)
        _write_summary(arguments.artifacts_dir / "review-session.json", session, ticks)
    finally:
        if session is not None and session.recorder is not None:
            session.recorder.close()
        machine.close()
    return 0


def _build_freeform_machine(
    scene: ResidentialSceneSpec, arguments: Namespace, seed: int
) -> tuple[MuJoCoSpawn, str, MuJoCoBackend]:
    """Build the machine, redrawing a random spawn that settles on its side.

    The stay region and the terrain under the wheelbase do not know about a
    raised-basement edge or a wall just outside the footprint, so a candidate is
    accepted only after the mechanism has settled on it. A draw that ends on its
    side, has slid away, or raised a fault is closed and redrawn; the qualified
    spawn is the last resort.
    """
    if arguments.spawn != "random":
        spawn, mode = _resolve_spawn(scene, arguments, seed)
        return spawn, mode, build_mujoco_backend(scene=scene, spawn=spawn, seed=seed)
    for attempt in range(6):
        spawn = random_spawn(
            scene, Random(seed + attempt * 7919), radius_m=arguments.spawn_radius
        )
        machine = build_mujoco_backend(scene=scene, spawn=spawn, seed=seed)
        settled, reason = _settled_well(machine, spawn)
        if settled:
            return spawn, "random", machine
        print(
            f"Random draw {attempt + 1} at x={spawn.x_m:+.2f} y={spawn.y_m:+.2f} "
            f"was refused: {reason}; drawing again."
        )
        machine.close()
    spawn = MuJoCoSpawn.for_scene(scene)
    return spawn, "default", build_mujoco_backend(scene=scene, spawn=spawn, seed=seed)


def _settled_well(machine: MuJoCoBackend, spawn: MuJoCoSpawn) -> tuple[bool, str]:
    """Return whether the built machine settled upright and near its spawn."""
    snapshot = machine.observe()
    tilt = snapshot.chassis_tilt
    if tilt is None:
        return False, "no measured tilt"
    if abs(tilt.roll_rad) > 0.4 or abs(tilt.pitch_rad) > 0.4:
        return (
            False,
            f"roll {tilt.roll_rad:+.2f} rad, pitch {tilt.pitch_rad:+.2f} rad",
        )
    moved_m = hypot(
        snapshot.chassis_position_m[0] - spawn.x_m,
        snapshot.chassis_position_m[1] - spawn.y_m,
    )
    if moved_m > 0.6:
        return False, f"moved {moved_m:.2f} m"
    if machine.faults:
        return False, f"{len(machine.faults)} mechanism fault(s)"
    return True, ""


def _attach_viewer(session: ReviewSession) -> None:
    """Open the review window over an already built session."""
    session.attach_viewer()


def _resolve_spawn(
    scene: ResidentialSceneSpec, arguments: Namespace, seed: int
) -> tuple[MuJoCoSpawn, str]:
    """Return the requested spawn and the name of the mode that chose it."""
    match arguments.spawn:
        case "default":
            return MuJoCoSpawn.for_scene(scene), "default"
        case "approach":
            target = build_window_target(
                scene, arguments.window or _first_window(scene)
            )
            return spawn_for(target, scene, arguments.standoff or 0.0), "approach"
        case "at":
            x_m, y_m, yaw_rad = _parse_position(arguments.at, scene)
            return (
                MuJoCoSpawn(
                    x_m=x_m,
                    y_m=y_m,
                    z_m=scene.terrain.height_at_m(x_m, y_m) + BASE_CLEARANCE_M,
                    yaw_rad=yaw_rad,
                    mast_elevation_rad=0.26,
                ),
                "at",
            )
        case _:
            return random_spawn(scene, Random(seed), radius_m=arguments.spawn_radius), (
                "random"
            )


def _parse_position(
    text: str, scene: ResidentialSceneSpec
) -> tuple[float, float, float]:
    """Parse `x,y[,yaw]` for a chosen spawn."""
    parts = [item.strip() for item in text.split(",")]
    if len(parts) not in {2, 3}:
        raise ValueError("--at takes x,y or x,y,yaw")
    x_m = float(parts[0])
    y_m = float(parts[1])
    yaw_rad = (
        float(parts[2]) if len(parts) == 3 else MuJoCoSpawn.for_scene(scene).yaw_rad
    )
    return x_m, y_m, yaw_rad


def _first_window(scene: ResidentialSceneSpec) -> str:
    return scene.approach_poses[0].window_id


# -- plan preset -----------------------------------------------------------


def _run_plan(
    scene: ResidentialSceneSpec,
    arguments: Namespace,
    seed: int,
    options: WindowPassOptions,
) -> int:
    """Plan one window and draw it in the scene."""
    planned = (
        plan_supported(scene, options, seed=seed)
        if not arguments.without_support
        else plan_for(scene, options, seed=seed, support=False)
    )
    boxes = plan_review_boxes(
        planned.plan.plan,
        planned.target.frame,
        contact_depths(planned.target, options),
    )
    machine = build_mujoco_backend(
        scene=scene, spawn=planned.spawn, seed=seed, review_boxes=boxes
    )
    try:
        if not arguments.without_support:
            prepare_window_cleaning(machine, mobility_runtime(machine))
        summary = {
            "backend": machine.backend_revision,
            "seed": seed,
            "profile": scene.profile_id,
            "window_id": planned.target.geometry.window_id,
            "standoff_m": planned.standoff_m,
            "support_prepared": not arguments.without_support,
            "working_position": None
            if planned.position is None
            else planned.position.model_dump(mode="json"),
            "reachable_lower_y_m": planned.plan.reachable_lower_y_m,
            "reachable_upper_y_m": planned.plan.reachable_upper_y_m,
            "plan": planned.plan.plan.model_dump(mode="json"),
            "review_boxes": [box.model_dump(mode="json") for box in boxes],
        }
        print(
            f"Planned {len(planned.plan.plan.strokes)} strokes for "
            f"{planned.target.geometry.window_id} at stand-off "
            f"{planned.standoff_m:+.2f} m: reachable floor "
            f"{planned.plan.reachable_lower_y_m:.3f} m, reachable head "
            f"{planned.plan.reachable_upper_y_m:.3f} m, planned pane coverage "
            f"{planned.plan.plan.planned_pane_coverage_ratio:.3f}; "
            f"{len(boxes)} strokes drawn."
        )
        arguments.artifacts_dir.mkdir(parents=True, exist_ok=True)
        output = arguments.artifacts_dir / "window-plan.json"
        output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Plan written to {output}.")
        if arguments.render:
            render_plan(
                machine,
                planned.target,
                arguments.artifacts_dir / "window-plan.png",
                arguments.render_width,
                arguments.render_height,
                arguments.render_azimuth_offset,
            )
        if not arguments.headless:
            view_plan(
                planned.target,
                machine,
                (
                    planned.target.geometry.window_id,
                    seed,
                    scene.profile_id,
                    planned.standoff_m,
                ),
            )
    finally:
        machine.close()
    return 0


# -- clean preset ----------------------------------------------------------


def _run_clean(
    scene: ResidentialSceneSpec,
    arguments: Namespace,
    seed: int,
    options: WindowPassOptions,
) -> int:
    """Run one window's whole pass and write its result."""
    planned = plan_supported(scene, options, seed=seed)
    machine = build_mujoco_backend(scene=scene, spawn=planned.spawn, seed=seed)
    try:
        runtime = mobility_runtime(machine)
        prepare_window_cleaning(machine, runtime)
        replanned = replace(
            planned,
            plan=plan_window_pass(
                planned.target,
                measure_mast_kinematics(machine),
                planned.planner,
                first_stroke=options.first_stroke,
                maximum_strokes=options.maximum_strokes,
            ),
        )
        print(
            f"Planned {len(replanned.plan.plan.strokes)} strokes for "
            f"{planned.target.geometry.window_id}: reachable floor "
            f"{replanned.plan.reachable_lower_y_m:.3f} m, head "
            f"{replanned.plan.reachable_upper_y_m:.3f} m, planned pane coverage "
            f"{replanned.plan.plan.planned_pane_coverage_ratio:.3f}."
        )
        recorded: set[int] = set()
        viewer = None
        if arguments.viewer:
            viewer = MuJoCoViewer(
                machine,
                review_boxes=lambda: plan_review_boxes(
                    replanned.plan.plan,
                    planned.target.frame,
                    contact_depths(planned.target, options),
                    credited=recorded,
                ),
            ).open()
        recorder = (
            _recorder(machine, Path(arguments.video)) if arguments.video else None
        )

        def on_step(snapshot: SimulationRuntimeStateSnapshot) -> None:
            if recorder is not None:
                recorder.capture(snapshot)
            if viewer is not None:
                viewer.present(0, snapshot)

        def on_stroke(result: WindowStrokeResult) -> None:
            if result.credited:
                recorded.add(result.stroke_index)

        result = execute(
            machine,
            runtime,
            replanned,
            options,
            keep_out=keep_out_for(scene, planned.target, machine),
            on_step=on_step if recorder is not None or viewer is not None else None,
            on_stroke=on_stroke,
        )
        summary = {
            "backend": machine.backend_revision,
            "seed": seed,
            "profile": scene.profile_id,
            "window_id": planned.target.geometry.window_id,
            "standoff_m": planned.standoff_m,
            "working_position": None
            if planned.position is None
            else planned.position.model_dump(mode="json"),
            "reachable_lower_y_m": replanned.plan.reachable_lower_y_m,
            "reachable_upper_y_m": replanned.plan.reachable_upper_y_m,
            "scene": machine.scene_stats.model_dump(mode="json"),
            "plan": replanned.plan.plan.model_dump(mode="json"),
            "result": result.model_dump(mode="json"),
            "faults": [fault.model_dump(mode="json") for fault in machine.faults],
        }
        if recorder is not None:
            summary["recording"] = recorder.close()
            summary["video"] = str(Path(arguments.video).resolve())
        if viewer is not None:
            _hold_viewer(viewer, machine)
        arguments.artifacts_dir.mkdir(parents=True, exist_ok=True)
        (arguments.artifacts_dir / "window-cleaning.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(summary, indent=2))
        return 0 if result.pane_coverage_ratio >= arguments.minimum_pane_coverage else 1
    finally:
        machine.close()


def _hold_viewer(viewer: MuJoCoViewer, machine: MuJoCoBackend) -> None:
    """Hold the finishing frame until the reviewer closes the window."""
    from time import sleep

    print("Viewer open: the drawn plan is the run's plan. Close the window to finish.")
    last = machine.observe()
    while not viewer.closed:
        viewer.present(0, last)
        sleep(1.0 / 30.0)
    viewer.close()


# -- recording and summary -------------------------------------------------


def _recorder(machine: MuJoCoBackend, output: Path) -> MuJoCoRecorder:
    """Return the two-view recorder the driving entry point uses."""
    return MuJoCoRecorder(
        machine,
        output,
        "MuJoCo REVIEW",
        (
            lambda snapshot: follow_camera(
                machine,
                snapshot,
                distance_m=8.0,
                azimuth_offset_deg=180.0,
                elevation_deg=-32.0,
                height_offset_m=1.0,
            ),
            lambda snapshot: follow_camera(
                machine,
                snapshot,
                distance_m=3.5,
                azimuth_offset_deg=-60.0,
                elevation_deg=-12.0,
                height_offset_m=1.4,
            ),
        ),
    )


def _write_summary(path: Path, session: ReviewSession, ticks: int) -> None:
    """Write the session's summary beside its event log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    session.finish()
    summary = session.summary().model_dump(mode="json")
    summary["ticks"] = ticks
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Summary written to {path}.")


# -- parser ----------------------------------------------------------------


def _parser() -> ArgumentParser:
    brush = BrushParameters()
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument(
        "--preset",
        choices=[preset.value for preset in Preset],
        default=Preset.FREEFORM.value,
    )
    parser.add_argument("--window", default="")
    parser.add_argument(
        "--standoff",
        type=float,
        default=None,
        help="override the working position with a signed stand-off toward the elevation",
    )
    parser.add_argument(
        "--spawn",
        choices=("random", "default", "approach", "at"),
        default="random",
        help="where the freeform session places the machine",
    )
    parser.add_argument(
        "--spawn-radius",
        type=float,
        default=2.0,
        help="radius around the qualified spawn the random draw stays inside",
    )
    parser.add_argument(
        "--at",
        default="",
        help="x,y[,yaw] for --spawn at",
    )
    parser.add_argument("--brush-width", type=float, default=brush.design_swath_width_m)
    parser.add_argument(
        "--brush-height", type=float, default=brush.design_swath_height_m
    )
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--minimum-pane-coverage", type=float, default=0.80)
    parser.add_argument("--pane-coverage-width-fraction", type=float, default=0.90)
    parser.add_argument("--compression", type=float, default=0.005)
    parser.add_argument(
        "--waypoint-slot-s", type=float, default=DEFAULT_WAYPOINT_SLOT_S
    )
    parser.add_argument("--waypoint-spacing", type=float, default=0.16)
    parser.add_argument("--max-strokes", type=int, default=0)
    parser.add_argument("--first-stroke", type=int, default=0)
    parser.add_argument("--max-ticks", type=int, default=None)
    parser.add_argument("--video", default="")
    parser.add_argument(
        "--viewer",
        action="store_true",
        help="open the cleaning viewer for --preset clean",
    )
    parser.add_argument(
        "--without-support",
        action="store_true",
        help="plan without deploying the outriggers; a plan review, not the run's plan",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="build and write the summary without opening a window",
    )
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--render-width", type=int, default=1280)
    parser.add_argument("--render-height", type=int, default=720)
    parser.add_argument("--render-azimuth-offset", type=float, default=0.0)
    parser.add_argument(
        "--artifacts-dir", type=Path, default=_MANUAL_VERIFICATION_ROOT / "artifacts"
    )
    parser.add_argument(
        "--logs-path", type=Path, default=Path("logs/review-scene.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
