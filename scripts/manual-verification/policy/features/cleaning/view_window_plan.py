#!/usr/bin/env python3
"""Draw one whole-window cleaning plan in the 3D scene.

The plan-only entry point for the cleaning manual-verification case. It plans the
pass the way `clean_window.py` does — the same seed, profile, window, stand-off,
and measured mast — and draws every stroke as a line on its region's face. The
next five uncredited strokes, the reward window, are drawn brighter than the
rest; a fresh plan has nothing credited, so the window is the first five strokes
([manual verification](../../../../../../docs/policy/features/cleaning/manual-verification.md)).

The window is the viewer's, so the left button orbits, the right button pans, and
the wheel zooms. The plan is compiled into the machine's visual geom group, so
the viewer's Rendering panel shows and hides it. `C` copies the diagnostics,
`Esc` or `Q` quits. The run writes `window-plan.json` beside the entry point,
and `--headless` writes it without opening a window.

`--without-support` draws the plan with the chassis as spawned, for a machine
that cannot yet enter mast operation. It says so loudly and records
`support_prepared: false`: the view is then a plan review, not the run's plan.
"""

from __future__ import annotations

import json
import queue
from argparse import ArgumentParser, Namespace
from contextlib import AbstractContextManager
from importlib import import_module
from math import atan2, cos, degrees, sin
from pathlib import Path
from time import sleep
from typing import Any, Protocol

import numpy as np
import structlog

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.models import RegionContactDepths
from robot_cleaner.policy.features.cleaning.window.planning import TopFirstWindowPlanner
from robot_cleaner.policy.features.cleaning.window.presentation import (
    plan_review_boxes,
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
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushParameters,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoCamera,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.scene import REVIEW_GEOM_GROUP
from robot_cleaner.simulation.mujoco.viewer import (
    prefer_decorated_windows,
    review_key_callback,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

logger = structlog.get_logger(__name__)

DEFAULT_PROFILE = "dublin-operable-windows"
DEFAULT_SEED = 801
_FRAME_INTERVAL_S = 1.0 / 30.0


class _Camera(Protocol):
    """The free camera a launched window owns."""

    lookat: np.ndarray
    distance: float
    azimuth: float
    elevation: float


class _ReviewScene(Protocol):
    """The extra scene a launched window lets a review draw into."""

    ngeom: int


class _ReviewWindow(Protocol):
    """The calls the plan view makes on a launched window, and nothing else."""

    @property
    def cam(self) -> _Camera: ...

    @property
    def user_scn(self) -> _ReviewScene: ...

    def is_running(self) -> bool: ...

    def lock(self) -> AbstractContextManager[None]: ...

    def sync(self) -> None: ...


def main() -> int:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    if not arguments.headless:
        # Before anything imports GLFW, so the desktop decorates the window.
        prefer_decorated_windows()
    scene = ResidentialSceneGenerator().generate(arguments.seed, arguments.profile)
    window_id = arguments.window or scene.approach_poses[0].window_id
    target = build_window_target(scene, window_id)
    planner = TopFirstWindowPlanner(
        brush_width_m=arguments.brush_width,
        brush_height_m=arguments.brush_height,
        overlap_ratio=arguments.overlap,
        minimum_pane_coverage_ratio=arguments.minimum_pane_coverage,
        pane_coverage_width_fraction=arguments.pane_coverage_width_fraction,
    )
    position: WorkingPosition | None = None
    if arguments.standoff is None:
        position = _choose_position(target, scene, arguments)
        standoff_m = position.standoff_m
    else:
        standoff_m = arguments.standoff
    spawn = _spawn_for(target, scene, standoff_m)
    support_prepared = not arguments.without_support
    if not support_prepared:
        print(
            "WARNING: --without-support draws the plan from the chassis as spawned. "
            "The outriggers are not deployed, so the reachable floor and head may "
            "differ from a prepared run. This is a plan review, not a run result."
        )
    planned = _measure_and_plan(scene, target, spawn, planner, arguments)
    boxes = plan_review_boxes(
        planned.plan,
        target.frame,
        RegionContactDepths(proud_of_glass_m=target.region_proud_of_glass_m),
    )
    # The boxes are compiled into the display machine's own scene, so the
    # viewer's Rendering panel owns their visibility instead of the script.
    backend = build_mujoco_backend(
        scene=scene, spawn=spawn, seed=arguments.seed, review_boxes=boxes
    )
    try:
        if support_prepared:
            _prepare(backend, _runtime(backend))
        summary = {
            "backend": backend.backend_revision,
            "seed": arguments.seed,
            "profile": arguments.profile,
            "window_id": window_id,
            "standoff_m": standoff_m,
            "support_prepared": support_prepared,
            "working_position": None
            if position is None
            else position.model_dump(mode="json"),
            "reachable_lower_y_m": planned.reachable_lower_y_m,
            "reachable_upper_y_m": planned.reachable_upper_y_m,
            "plan": planned.plan.model_dump(mode="json"),
            "review_boxes": [box.model_dump(mode="json") for box in boxes],
        }
        print(
            f"Planned {len(planned.plan.strokes)} strokes for {window_id} at "
            f"stand-off {standoff_m:+.2f} m: reachable floor "
            f"{planned.reachable_lower_y_m:.3f} m, reachable head "
            f"{planned.reachable_upper_y_m:.3f} m, planned pane coverage "
            f"{planned.plan.planned_pane_coverage_ratio:.3f}; "
            f"{len(boxes)} strokes drawn."
        )
        # Written before the window opens, so a reviewer who leaves it open
        # still has the plan on disk.
        directory = arguments.artifacts_dir
        directory.mkdir(parents=True, exist_ok=True)
        output = directory / "window-plan.json"
        output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Plan written to {output}.")
        if arguments.render:
            _render_plan(
                backend,
                target,
                directory / "window-plan.png",
                arguments.render_width,
                arguments.render_height,
                arguments.render_azimuth_offset,
            )
        if not arguments.headless:
            _view(
                target,
                backend,
                (window_id, arguments.seed, arguments.profile, standoff_m),
            )
    finally:
        backend.close()
    return 0


def _measure_and_plan(
    scene: ResidentialSceneSpec,
    target: WindowTargetSet,
    spawn: MuJoCoSpawn,
    planner: TopFirstWindowPlanner,
    arguments: Namespace,
) -> WindowPassPlan:
    """Plan on a probe built exactly as the display machine is built."""
    probe = build_mujoco_backend(scene=scene, spawn=spawn, seed=arguments.seed)
    try:
        if not arguments.without_support:
            _prepare(probe, _runtime(probe))
        return plan_window_pass(target, measure_mast_kinematics(probe), planner)
    finally:
        probe.close()


def _choose_position(
    target: WindowTargetSet, scene: ResidentialSceneSpec, arguments: Namespace
) -> WorkingPosition:
    """Measure the mast at the approach pose, then choose a working position."""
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


def _prepare(backend: MuJoCoBackend, runtime: RuntimeController) -> None:
    """Deploy and preload the outriggers, as the run does before it plans."""
    prepare_window_cleaning(backend, runtime)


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
        mast_elevation_rad=0.18,
    )
    return spawn.model_copy(update={"stabilizer_m": 0.0})


def _render_plan(
    backend: MuJoCoBackend,
    target: WindowTargetSet,
    output: Path,
    width: int,
    height: int,
    azimuth_offset_deg: float,
) -> None:
    """Write one frame of the plan over the compiled scene."""
    import matplotlib.image as mpimg

    frame = target.frame
    normal = np.asarray(frame.normal, dtype=float)
    camera = MuJoCoCamera(
        lookat=frame.to_world_frame(frame.width_m / 2.0, frame.height_m / 2.0, 0.0),
        distance_m=max(frame.width_m, frame.height_m) * 1.6 + 0.6,
        azimuth_deg=degrees(atan2(-float(normal[1]), -float(normal[0])))
        + azimuth_offset_deg,
        elevation_deg=-8.0,
    )
    image = backend.render_rgb(
        camera,
        width=width,
        height=height,
        geom_groups=(REVIEW_GEOM_GROUP,),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    mpimg.imsave(output, image)
    print(f"Render written to {output}.")


def _view(
    target: WindowTargetSet,
    backend: MuJoCoBackend,
    reopening: tuple[str, int, str, float],
) -> None:
    """Show the plan over the compiled scene and hold it until closed."""
    viewer: Any = import_module("mujoco.viewer")
    glfw: Any = import_module("glfw")
    if not glfw.init():
        raise RuntimeError(
            "the review window could not start GLFW; run with --headless in a "
            "session with no display"
        )
    window_id, seed, profile, standoff_m = reopening
    copies: queue.SimpleQueue[None] = queue.SimpleQueue()
    launched: list[Any] = []
    with viewer.launch_passive(
        backend.mechanism,
        backend.data,
        key_callback=review_key_callback(
            glfw,
            lambda: launched[0] if launched else None,
            on_copy=lambda: copies.put(None),
        ),
    ) as window:
        launched.append(window)
        _frame_camera(target, window)
        window.opt.geomgroup[REVIEW_GEOM_GROUP] = 1
        print(
            "Left-drag orbits, right-drag pans, the wheel zooms. The plan is "
            f"geom group {REVIEW_GEOM_GROUP}: toggle it under Rendering in the "
            "panel. C copies the diagnostics, and Esc or Q quits."
        )
        while window.is_running():
            if not copies.empty():
                copies.get_nowait()
                with window.lock():
                    print(
                        _reopen_invocation(window_id, seed, profile, standoff_m, window)
                    )
            window.sync()
            sleep(_FRAME_INTERVAL_S)


def _frame_camera(target: WindowTargetSet, window: _ReviewWindow) -> None:
    """Stand the view outside the pane, far enough to show the machine.

    MuJoCo's azimuth is the direction the camera looks, so it points *into* the
    pane: the camera stands on the normal's far side and looks back along it.
    """
    frame = target.frame
    centre = frame.to_world_frame(frame.width_m / 2.0, frame.height_m / 2.0, 0.0)
    normal = np.asarray(frame.normal, dtype=float)
    window.cam.lookat[:] = centre
    window.cam.distance = max(frame.width_m, frame.height_m) * 2.2 + 1.2
    window.cam.azimuth = degrees(atan2(-float(normal[1]), -float(normal[0])))
    window.cam.elevation = -8.0


def _reopen_invocation(
    window_id: str,
    seed: int,
    profile: str,
    standoff_m: float,
    window: _ReviewWindow,
) -> str:
    camera = window.cam
    return (
        f"Reopen with --seed {seed} --profile {profile} --window {window_id} "
        f"--standoff {standoff_m:+.2f}; camera lookat="
        f"({camera.lookat[0]:.2f}, {camera.lookat[1]:.2f}, {camera.lookat[2]:.2f}) "
        f"distance={camera.distance:.2f} azimuth={camera.azimuth:.1f} "
        f"elevation={camera.elevation:.1f}"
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
    parser.add_argument(
        "--brush-width", type=float, default=BrushParameters().design_swath_width_m
    )
    parser.add_argument(
        "--brush-height", type=float, default=BrushParameters().design_swath_height_m
    )
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--minimum-pane-coverage", type=float, default=0.80)
    parser.add_argument("--pane-coverage-width-fraction", type=float, default=0.90)
    parser.add_argument(
        "--without-support",
        action="store_true",
        help=(
            "draw the plan without deploying the outriggers; the chassis stays as "
            "spawned, so the reach is indicative, not the run's"
        ),
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="plan and write the summary without opening a window",
    )
    parser.add_argument(
        "--render",
        action="store_true",
        help="write a front-on PNG of the plan over the compiled scene",
    )
    parser.add_argument("--render-width", type=int, default=1280)
    parser.add_argument("--render-height", type=int, default=720)
    parser.add_argument(
        "--render-azimuth-offset",
        type=float,
        default=0.0,
        help="turn the render camera this many degrees off the window normal",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "window-plan",
        help="write the plan summary under this directory",
    )
    parser.add_argument(
        "--logs-path", type=Path, default=Path("logs/window-plan.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
