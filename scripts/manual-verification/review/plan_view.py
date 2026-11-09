"""The plan view a review opens over the generated scene.

The window is MuJoCo's own `Simulate` panel, because the plan is drawn in the
scene's review geom group and the panel is what shows and hides that group.
`review_scene.py --preset plan` uses this view; `view_window_plan.py` is a thin
preset over it.
"""

from __future__ import annotations

import queue
from importlib import import_module
from math import atan2, degrees
from pathlib import Path
from time import sleep
from typing import Any, Protocol

import numpy as np

from robot_cleaner.policy.features.cleaning.window.cleaning import WindowTargetSet
from robot_cleaner.simulation.mujoco.backend import MuJoCoBackend, MuJoCoCamera
from robot_cleaner.simulation.mujoco.scene import REVIEW_GEOM_GROUP

_FRAME_INTERVAL_S = 1.0 / 30.0


class _Camera(Protocol):
    """The free camera a launched window owns."""

    lookat: np.ndarray
    distance: float
    azimuth: float
    elevation: float


class _ReviewWindow(Protocol):
    """The calls the plan view makes on a launched window, and nothing else."""

    @property
    def cam(self) -> _Camera: ...

    def is_running(self) -> bool: ...

    def lock(self) -> Any: ...

    def sync(self) -> None: ...


def render_plan(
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


def view_plan(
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
        frame_camera(target, window)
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
                        reopen_invocation(window_id, seed, profile, standoff_m, window)
                    )
            window.sync()
            sleep(_FRAME_INTERVAL_S)


def review_key_callback(
    glfw: Any,
    window: Any,
    *,
    on_copy: Any = None,
) -> Any:
    """Answer a plan window's keys: `Esc` and `Q` quit, `C` reports."""

    def callback(key: int) -> None:
        target = window()
        if target is None:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            target.close()
        elif key == glfw.KEY_C and on_copy is not None:
            on_copy()

    return callback


def frame_camera(target: WindowTargetSet, window: _ReviewWindow) -> None:
    """Stand the view outside the pane, far enough to show the machine."""
    frame = target.frame
    centre = frame.to_world_frame(frame.width_m / 2.0, frame.height_m / 2.0, 0.0)
    normal = np.asarray(frame.normal, dtype=float)
    window.cam.lookat[:] = centre
    window.cam.distance = max(frame.width_m, frame.height_m) * 2.2 + 1.2
    window.cam.azimuth = degrees(atan2(-float(normal[1]), -float(normal[0])))
    window.cam.elevation = -8.0


def reopen_invocation(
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
