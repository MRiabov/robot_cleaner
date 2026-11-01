#!/usr/bin/env python3
"""Generate one random residential scene and open it in the MuJoCo viewer.

The entry point for the scene epic's manual verification case, named by
`docs/simulation/scene/manual-verification.md`. Each run draws a fresh seed and
generation profile, generates the scene they describe, builds the MuJoCo
physics description the backend would build for it, and opens a window over the
created geometry. `--seed` and `--profile` reopen a scene someone has already
looked at, and `--headless` builds the scene and writes the summary without a
display.

The left button orbits, the right button pans, and the wheel zooms. `U` opens
the viewer's option panels and `Esc` or `Q` quits, because the review machine
shows the window without decorations and therefore without a close button.
"""

from __future__ import annotations

import json
import secrets
import time
from argparse import ArgumentParser
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

import structlog

from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.mujoco.backend import add_lighting
from robot_cleaner.simulation.mujoco.models import MuJoCoSceneStats
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.scene import add_scene, measure_compiled_scene
from robot_cleaner.simulation.mujoco.viewer import review_key_callback
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

logger = structlog.get_logger(__name__)

PROFILE_IDS = tuple(item.profile_id for item in FIXED_PROFILES)
_SEED_LIMIT = 2**31
_FRAME_INTERVAL_S = 1.0 / 30.0
# A three-quarter view above the lot: one pass shows two elevations of the
# house with its garden and the neighbours it stands against.
_VIEW_AZIMUTH_DEG = 135.0
_VIEW_ELEVATION_DEG = -35.0
# The lot span times this holds the lot and the street it faces in frame.
_FRAMING_FACTOR = 1.6
_SKY_TOP_RGB = (0.28, 0.45, 0.66)
_SKY_HORIZON_RGB = (0.86, 0.91, 0.96)


def main() -> int:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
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
    summary: dict[str, Any] = {
        "seed": scene.seed,
        "profile": scene.profile_id,
        "generator_revision": scene.generator_revision,
        "asset_catalog_revision": scene.asset_catalog_revision,
        "windowed": not arguments.headless,
        "compiled_scene": _counts(stats),
    }
    logger.info("scene.review.built", **summary)
    print(
        f"Built {stats.body_count} bodies, {stats.geom_count} geoms, "
        f"{stats.degree_of_freedom_count} dof in {stats.compile_seconds:.3f}s."
    )
    if not arguments.headless:
        try:
            _view(scene, compiled)
        except KeyboardInterrupt:
            logger.info("scene.review.interrupted", seed=scene.seed)
    directory = arguments.artifacts_dir
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "scene-summary.json"
    target.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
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


def _counts(stats: MuJoCoSceneStats) -> dict[str, Any]:
    """Report the compiled shape a reader compares between two runs."""
    return {
        "semantic_id": stats.scene_id,
        "static_geom_count": stats.static_geom_count,
        "dynamic_body_count": stats.dynamic_body_count,
        "visual_geom_count": stats.visual_geom_count,
        "terrain_region_count": stats.terrain_region_count,
        "mesh_count": stats.mesh_count,
        "body_count": stats.body_count,
        "geom_count": stats.geom_count,
        "degree_of_freedom_count": stats.degree_of_freedom_count,
        "compile_seconds": stats.compile_seconds,
    }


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


def _view(scene: ResidentialSceneSpec, compiled: ModuleType) -> None:
    """Show the compiled scene and hold the window until it is closed."""
    mujoco = native_mujoco()
    viewer: Any = import_module("mujoco.viewer")
    glfw = import_module("glfw")
    mj_data = mujoco.MjData(compiled)
    mujoco.mj_forward(compiled, mj_data)
    center, distance = _framing(scene)
    launched: list[Any] = []
    with viewer.launch_passive(
        compiled,
        mj_data,
        key_callback=review_key_callback(
            glfw, lambda: launched[0] if launched else None
        ),
        show_left_ui=False,
        show_right_ui=False,
    ) as window:
        launched.append(window)
        window.cam.lookat[:] = center
        window.cam.distance = distance
        window.cam.elevation = _VIEW_ELEVATION_DEG
        window.cam.azimuth = _VIEW_AZIMUTH_DEG
        window.set_texts(
            [
                (
                    None,
                    mujoco.mjtGridPos.mjGRID_TOPLEFT,
                    f"seed {scene.seed}",
                    scene.profile_id,
                ),
                (
                    None,
                    mujoco.mjtGridPos.mjGRID_BOTTOMLEFT,
                    "left-drag orbit   right-drag pan   wheel zoom",
                    "U panels   Esc or Q quit",
                ),
            ]
        )
        print(
            "Left-drag orbits, right-drag pans, the wheel zooms; "
            "U shows the Simulate panels; Esc or Q quits."
        )
        while window.is_running():
            window.sync()
            time.sleep(_FRAME_INTERVAL_S)


def _framing(
    scene: ResidentialSceneSpec,
) -> tuple[tuple[float, float, float], float]:
    """Frame the property owner's lot: its center and a distance that holds it."""
    xs = [vertex.x_m for vertex in scene.active_lot.vertices]
    ys = [vertex.y_m for vertex in scene.active_lot.vertices]
    center_x = (min(xs) + max(xs)) / 2.0
    center_y = (min(ys) + max(ys)) / 2.0
    ground_z = scene.terrain.height_at_m(center_x, center_y)
    span = max(max(xs) - min(xs), max(ys) - min(ys))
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
        "--logs-path", type=Path, default=Path("logs/scene-review.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
