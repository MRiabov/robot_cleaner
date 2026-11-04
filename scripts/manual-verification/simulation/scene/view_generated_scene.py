#!/usr/bin/env python3
"""Generate one random residential scene and open it in the MuJoCo viewer.

The entry point for the scene epic's manual verification case, named by
`docs/simulation/scene/manual-verification.md`. Each run draws a fresh seed and
generation profile, generates the scene they describe, builds the MuJoCo
physics description the backend would build for it, and opens a window over the
created geometry. `--seed` and `--profile` reopen a scene someone has already
looked at, and `--headless` builds the scene and writes the summary without a
display.

The window opens with the viewer's panel, which carries the rendering toggles a
review inspects the scene with and the file buttons its verdict is kept with.
The left button orbits, the right button pans and the wheel zooms; `C` copies
the review's diagnostics — the seed, the profile, the camera, and the worktree
the code was read from — `Tab` shows and hides the panel, and `Esc` or `Q` quits.
"""

from __future__ import annotations

import queue
import secrets
import shlex
import time
from argparse import ArgumentParser
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

import structlog

from robot_cleaner.runtime.infrastructure.telemetry.events import (
    configure_logging,
    default_log_path,
)
from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.mujoco.backend import add_lighting
from robot_cleaner.simulation.mujoco.models import MuJoCoSceneStats
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.scene import add_scene, measure_compiled_scene
from robot_cleaner.simulation.mujoco.viewer import (
    prefer_decorated_windows,
    review_key_callback,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.infrastructure.review.review_report import (
    CompiledSceneCounts,
    ReviewCamera,
    ReviewReadout,
    ReviewReport,
    SceneReviewSummary,
    WindowHandle,
    WorktreeIdentity,
    read_worktree_identity,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

logger = structlog.get_logger(__name__)

PROFILE_IDS = tuple(item.profile_id for item in FIXED_PROFILES)
_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
_SEED_LIMIT = 2**31
_FRAME_INTERVAL_S = 1.0 / 30.0
# A three-quarter view above the lot: one pass shows two elevations of the
# house with its garden and the neighbours it stands against.
_VIEW_AZIMUTH_DEG = 135.0
_VIEW_ELEVATION_DEG = -35.0
# The lot span times this holds the lot and the street it faces in frame. The
# depth cap keeps a long rear garden from pushing the house out of legibility.
_FRAMING_FACTOR = 1.6
_FRAMING_DEPTH_CAP_M = 24.0
_SKY_TOP_RGB = (0.28, 0.45, 0.66)
_SKY_HORIZON_RGB = (0.86, 0.91, 0.96)


def main() -> int:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    if not arguments.headless:
        # Before anything imports GLFW, so the desktop decorates the review
        # window instead of leaving it without a close button.
        prefer_decorated_windows()
    seed = (
        arguments.seed if arguments.seed is not None else secrets.randbelow(_SEED_LIMIT)
    )
    profile = arguments.profile or secrets.choice(PROFILE_IDS)
    logger.info("scene.review.drawn", seed=seed, profile=profile)
    print(
        f"Drew seed {seed} with profile {profile}; reopen it with "
        f"--seed {seed} --profile {profile}."
        if arguments.seed is None or arguments.profile is None
        else f"Reopening seed {seed} with profile {profile}."
    )
    try:
        scene = ResidentialSceneGenerator().generate(seed, profile)
    except ValueError as error:
        logger.error(
            "scene.review.refused", seed=seed, profile=profile, reason=str(error)
        )
        print(
            f"Generation refused this draw. Rerun for another seed and profile, or "
            f"pass --seed {seed} --profile {profile} to inspect this one."
        )
        return 1
    compiled, stats = _build(scene)
    summary = SceneReviewSummary(
        seed=scene.seed,
        profile=scene.profile_id,
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        windowed=not arguments.headless,
        compiled_scene=_counts(stats),
    )
    logger.info(
        "scene.review.built",
        seed=summary.seed,
        profile=summary.profile,
        generator_revision=summary.generator_revision,
        asset_catalog_revision=summary.asset_catalog_revision,
        windowed=summary.windowed,
        semantic_id=stats.scene_id,
        body_count=stats.body_count,
        geom_count=stats.geom_count,
        degree_of_freedom_count=stats.degree_of_freedom_count,
        compile_seconds=stats.compile_seconds,
    )
    print(
        f"Built {stats.body_count} bodies, {stats.geom_count} geoms, "
        f"{stats.degree_of_freedom_count} dof in {stats.compile_seconds:.3f}s."
    )
    if not arguments.headless:
        try:
            _view(scene, compiled, summary)
        except KeyboardInterrupt:
            logger.info("scene.review.interrupted", seed=scene.seed)
    directory = arguments.artifacts_dir
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "scene-summary.json"
    target.write_text(summary.as_json(), encoding="utf-8")
    print(summary.as_json(), end="")
    print(f"Summary written to {target}.")
    return 0


def _build(scene: ResidentialSceneSpec) -> tuple[ModuleType, MuJoCoSceneStats]:
    """Compile the scene alone, without the robot, and measure its shape."""
    mujoco = native_mujoco()
    spec = mujoco.MjSpec()
    add_lighting(spec)
    _add_sky(spec)
    build = add_scene(spec, scene)
    started = time.perf_counter()
    compiled = spec.compile()
    stats = measure_compiled_scene(build, compiled, time.perf_counter() - started)
    return compiled, stats


def _counts(stats: MuJoCoSceneStats) -> CompiledSceneCounts:
    """Report the compiled shape a reader compares between two runs."""
    return CompiledSceneCounts(
        semantic_id=stats.scene_id,
        static_geom_count=stats.static_geom_count,
        dynamic_body_count=stats.dynamic_body_count,
        visual_geom_count=stats.visual_geom_count,
        terrain_region_count=stats.terrain_region_count,
        mesh_count=stats.mesh_count,
        body_count=stats.body_count,
        geom_count=stats.geom_count,
        degree_of_freedom_count=stats.degree_of_freedom_count,
        compile_seconds=stats.compile_seconds,
    )


def _add_sky(spec: ModuleType) -> None:
    """Give the review a horizon instead of the viewer's black void."""
    mujoco = native_mujoco()
    spec.add_texture(
        name="sky",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        width=512,
        height=3072,
        rgb1=_SKY_TOP_RGB,
        rgb2=_SKY_HORIZON_RGB,
    )


def _view(
    scene: ResidentialSceneSpec,
    compiled: ModuleType,
    summary: SceneReviewSummary,
) -> None:
    """Show the compiled scene and hold the window until it is closed."""
    mujoco = native_mujoco()
    viewer: Any = import_module("mujoco.viewer")
    glfw: Any = import_module("glfw")
    if not glfw.init():
        raise RuntimeError(
            "the review window could not start GLFW; run with --headless, or set "
            "PYGLFW_LIBRARY_VARIANT=wayland for a Wayland-only session"
        )
    worktree = read_worktree_identity(_REPOSITORY_ROOT)
    report = ReviewReport(summary, worktree, _reopen_invocation(summary, worktree))
    # The key callback runs on the window's thread, which polls events while
    # holding the viewer's lock, so it only posts a request: the copy, the print
    # and the redraw happen on this thread.
    copies: queue.SimpleQueue[None] = queue.SimpleQueue()
    mj_data = mujoco.MjData(compiled)
    mujoco.mj_forward(compiled, mj_data)
    center, distance = _framing(scene)
    launched: list[Any] = []
    with viewer.launch_passive(
        compiled,
        mj_data,
        key_callback=review_key_callback(
            glfw,
            lambda: launched[0] if launched else None,
            on_copy=lambda: copies.put(None),
        ),
        # Simulate sizes its panels once, when the window opens, and only its
        # own Tab key recomputes them. Asking for the panel here is what keeps
        # the 3D viewport the width the panel leaves for it.
        show_left_ui=True,
        show_right_ui=False,
    ) as window:
        launched.append(window)
        window.cam.lookat[:] = center
        window.cam.distance = distance
        window.cam.elevation = _VIEW_ELEVATION_DEG
        window.cam.azimuth = _VIEW_AZIMUTH_DEG
        readout = report.readout()
        window.set_texts(_readout_texts(readout))
        print(
            "Left-drag orbits, right-drag pans, the wheel zooms; Tab shows the "
            "panel, C copies the diagnostics, and Esc or Q quits."
        )
        while window.is_running():
            if not copies.empty():
                copies.get_nowait()
                report.copy(_camera(window))
                readout = report.readout()
                window.set_texts(_readout_texts(readout))
            window.sync()
            time.sleep(_FRAME_INTERVAL_S)


def _readout_texts(
    readout: ReviewReadout,
) -> list[tuple[int | None, int, str, str]]:
    """Lay the readout on the two corners of the viewer's grid a review uses."""
    grid = native_mujoco().mjtGridPos
    return [
        (None, grid.mjGRID_TOPLEFT, readout.header, ""),
        (None, grid.mjGRID_BOTTOMLEFT, readout.controls, readout.status),
    ]


def _camera(window: WindowHandle) -> ReviewCamera:
    """Snapshot the free camera the mouse moved, under the window's own lock."""
    with window.lock():
        camera = window.cam
        return ReviewCamera(
            lookat=Vec3(
                x_m=float(camera.lookat[0]),
                y_m=float(camera.lookat[1]),
                z_m=float(camera.lookat[2]),
            ),
            distance_m=float(camera.distance),
            azimuth_deg=float(camera.azimuth),
            elevation_deg=float(camera.elevation),
        )


def _reopen_invocation(summary: SceneReviewSummary, worktree: WorktreeIdentity) -> str:
    """The one invocation that reopens this draw from the worktree it ran in."""
    script = Path(__file__).resolve()
    arguments = f"--seed {summary.seed} --profile {summary.profile}"
    try:
        inside = script.relative_to(worktree.path)
    except ValueError:
        return (
            f"uv run --locked --extra sim python {shlex.quote(str(script))} {arguments}"
        )
    return (
        f"cd {shlex.quote(str(worktree.path))} && "
        f"uv run --locked --extra sim python {shlex.quote(str(inside))} "
        f"{arguments}"
    )


def _framing(
    scene: ResidentialSceneSpec,
) -> tuple[tuple[float, float, float], float]:
    """Frame the house and its lot without letting a long garden dwarf them.

    A deep rear garden can be five times the house depth; framing the whole lot
    would shrink the house and street this review is about. The camera stops at
    the house and the near part of the garden, and the reader pans for the rest.
    """
    xs = [vertex.x_m for vertex in scene.active_lot.vertices]
    ys = [vertex.y_m for vertex in scene.active_lot.vertices]
    center_x = (min(xs) + max(xs)) / 2.0
    house_anchor_y_m = (
        scene.topology.front_setback_m
        if scene.topology is not None
        else (min(ys) + max(ys)) / 2.0
    )
    center_y = min((min(ys) + max(ys)) / 2.0, house_anchor_y_m + 8.0)
    ground_z = scene.terrain.height_at_m(center_x, center_y)
    span = max(max(xs) - min(xs), min(max(ys) - min(ys), _FRAMING_DEPTH_CAP_M))
    return (center_x, center_y, ground_z + 2.0), _FRAMING_FACTOR * span


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile",
        default=None,
        help="the scene profile to view; omit it and the run draws one",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="the seed to view; omit it and the run draws a fresh one",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="build the scene and write the summary without opening a window",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "generated-scene",
        help="write the run summary under this directory",
    )
    parser.add_argument(
        "--logs-path",
        type=Path,
        default=default_log_path("scene-review.jsonl"),
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
