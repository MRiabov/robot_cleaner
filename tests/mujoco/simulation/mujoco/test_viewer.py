"""The interactive viewer's presentation cadence and held-key edges.

The tier does not render: only the window-free parts of the viewer are tested
here, and the window itself stays an owner-run review step.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import glfw
import mujoco
import numpy as np
import pytest

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_ANGULAR_RADPS,
    MAXIMUM_LINEAR_MPS,
    DriveTarget,
    ManualInputEvent,
)
from robot_cleaner.simulation.mujoco import viewer as viewer_module
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.recording import follow_camera
from robot_cleaner.simulation.mujoco.viewer import (
    FOLLOW_AZIMUTH_OFFSET_DEG,
    FOLLOW_DISTANCE_M,
    FOLLOW_ELEVATION_DEG,
    FOLLOW_HEIGHT_M,
    LEGEND_EXPANDED,
    MuJoCoViewer,
    Panel,
    PresentationCadence,
    ViewerKeyEdges,
    draw_legend,
    draw_readout,
    legend_lines,
    review_key_callback,
    viewer_key_name,
)


def test_presentation_refreshes_thirty_ticks_in_a_hundred() -> None:
    cadence = PresentationCadence()
    refreshed = [tick for tick in range(1, 101) if cadence.due()]
    assert len(refreshed) == 30
    assert cadence.presented == 30
    assert [tick for tick in range(101, 201) if cadence.due()] == [
        tick + 100 for tick in refreshed
    ]


def test_presentation_rate_cannot_exceed_the_control_rate() -> None:
    with pytest.raises(ValueError):
        PresentationCadence(control_hz=30, presentation_hz=100)


def test_key_codes_map_onto_the_manual_vocabulary() -> None:
    assert viewer_key_name(glfw.KEY_W) == "w"
    assert viewer_key_name(glfw.KEY_V) == "v"
    assert viewer_key_name(glfw.KEY_0) == "0"
    assert viewer_key_name(glfw.KEY_SPACE) == " "
    assert viewer_key_name(glfw.KEY_LEFT_CONTROL) == "control"
    assert viewer_key_name(glfw.KEY_RIGHT_CONTROL) == "control"
    assert viewer_key_name(glfw.KEY_ESCAPE) == "\x1b"
    assert viewer_key_name(glfw.KEY_LEFT_SHIFT) is None


def test_autorepeat_is_not_a_second_press_edge() -> None:
    edges = ViewerKeyEdges()
    edges.handle("w", True)
    edges.handle("w", True)
    assert edges.drain() == (ManualInputEvent("w", True),)
    assert edges.held == frozenset({"w"})


def test_release_without_a_press_is_not_an_edge() -> None:
    edges = ViewerKeyEdges()
    edges.handle("w", False)
    assert edges.drain() == ()
    edges.handle("w", True)
    edges.handle("w", False)
    edges.handle("w", False)
    assert edges.drain() == (
        ManualInputEvent("w", True),
        ManualInputEvent("w", False),
    )


def test_an_unmapped_key_is_ignored() -> None:
    edges = ViewerKeyEdges()
    edges.handle(viewer_key_name(glfw.KEY_LEFT_SHIFT), True)
    assert edges.drain() == ()
    assert edges.held == frozenset()


def test_held_viewer_keys_produce_the_dead_man_target() -> None:
    edges = ViewerKeyEdges()
    edges.handle("w", True)
    edges.handle("a", True)
    assert DriveTarget.from_pressed(set(edges.held)) == DriveTarget(
        linear_mps=MAXIMUM_LINEAR_MPS,
        angular_radps=MAXIMUM_ANGULAR_RADPS,
    )


def test_legend_lists_every_key_group() -> None:
    text = "\n".join(legend_lines(expanded=True))
    for group in ("MOBILITY", "MAST", "VIEW", "GLOBAL"):
        assert group in text
    for key in ("W/S", "A/D", "Space", "Ctrl", "V", "Q", "H"):
        assert key in text


def test_the_mast_shares_the_drive_keys() -> None:
    """Mobility and mast operation are exclusive, so WASD means the mast too."""
    text = "\n".join(legend_lines(expanded=True))
    mast_line = next(line for line in text.splitlines() if line.startswith("MAST"))
    assert "W/S" in mast_line
    assert "A/D" in mast_line


def test_collapsed_legend_is_shorter_and_says_how_to_expand() -> None:
    expanded = legend_lines(expanded=True)
    collapsed = legend_lines(expanded=False)
    assert len(collapsed) < len(expanded)
    assert "H" in collapsed[0]


def test_shadows_are_off_unless_asked_for() -> None:
    assert MuJoCoViewer(machine=None).shadows is False
    assert MuJoCoViewer(machine=None, shadows=True).shadows is True


def test_the_panel_starts_expanded_and_cycles_through_collapsed_and_hidden() -> None:
    viewer = MuJoCoViewer(machine=None)
    assert viewer.panel is Panel.EXPANDED
    collapsed = viewer.cycle_panel()
    assert collapsed is Panel.COLLAPSED
    hidden = viewer.cycle_panel()
    assert hidden is Panel.HIDDEN
    expanded = viewer.cycle_panel()
    assert expanded is Panel.EXPANDED


class _FakeWindow:
    def __init__(self) -> None:
        self.closed = 0

    def close(self) -> None:
        self.closed += 1


class _FakeGlfw:
    KEY_ESCAPE = 256
    KEY_Q = 81
    KEY_C = 67


def test_a_review_window_quits_on_escape_and_q() -> None:
    fake = _FakeWindow()
    callback = review_key_callback(_FakeGlfw, lambda: fake)
    callback(_FakeGlfw.KEY_ESCAPE)
    callback(_FakeGlfw.KEY_Q)
    assert fake.closed == 2


def test_a_review_window_keeps_its_handle_lazy() -> None:
    fake = _FakeWindow()
    handle: list[_FakeWindow] = []
    callback = review_key_callback(_FakeGlfw, lambda: handle[0] if handle else None)
    callback(_FakeGlfw.KEY_ESCAPE)
    assert fake.closed == 0
    handle.append(fake)
    callback(_FakeGlfw.KEY_ESCAPE)
    assert fake.closed == 1


def test_a_review_window_hands_the_copy_key_to_its_report() -> None:
    fake = _FakeWindow()
    reports: list[None] = []
    callback = review_key_callback(
        _FakeGlfw, lambda: fake, on_copy=lambda: reports.append(None)
    )
    callback(_FakeGlfw.KEY_C)
    assert reports == [None]
    assert fake.closed == 0


def test_a_review_window_without_a_report_ignores_the_copy_key() -> None:
    fake = _FakeWindow()
    callback = review_key_callback(_FakeGlfw, lambda: fake)
    callback(_FakeGlfw.KEY_C)
    assert fake.closed == 0


def test_every_mujoco_name_the_viewer_calls_exists() -> None:
    """A renamed local word must not rename a MuJoCo entry point.

    Rendering is not in the gate, so a mistyped `mjr_` call is only ever caught
    in front of a person at the window. Every name the module reaches through
    `mujoco.` is checked against the module itself instead.
    """
    source = Path(viewer_module.__file__).read_text(encoding="utf-8")
    names = set(re.findall(r"(?<![\w.])mujoco\.([A-Za-z_]\w*)", source))
    assert names
    missing = sorted(name for name in names if not hasattr(mujoco, name))
    assert missing == []


def test_the_panels_reach_the_frame_without_a_drawing_error() -> None:
    """The one part of the window that a person sees is drawn, not assumed."""
    # The rendering entry points are reached through `Any` for the same reason
    # the viewer does it: the type information for the drawing API is thin.
    rendering: Any = mujoco
    machine = build_mujoco_backend(seed=801)
    renderer = None
    try:
        mechanism = machine.mechanism
        width, height = 320, 180
        renderer = rendering.Renderer(mechanism, height, width)
        context = rendering.MjrContext(
            mechanism, rendering.mjtFontScale.mjFONTSCALE_150.value
        )
        viewport = rendering.MjrRect(0, 0, width, height)
        scene = rendering.MjvScene(mechanism, maxgeom=2000)
        camera = rendering.MjvCamera()
        rendering.mjv_defaultFreeCamera(mechanism, camera)
        rendering.mjv_updateScene(
            mechanism,
            machine.data,
            rendering.MjvOption(),
            rendering.MjvPerturb(),
            camera,
            rendering.mjtCatBit.mjCAT_ALL.value,
            scene,
        )
        rendering.mjr_render(viewport, scene, context)
        before = np.zeros((height, width, 3), dtype=np.uint8)
        rendering.mjr_readPixels(before, None, viewport, context)

        draw_legend(
            rendering,
            context,
            viewport,
            expanded=True,
            advance_px=10,
            lines=LEGEND_EXPANDED,
        )
        draw_readout(
            rendering,
            context,
            viewport,
            ("REVIEW  measured tilt", "B restart   Q quit"),
            advance_px=10,
        )
        after = np.zeros((height, width, 3), dtype=np.uint8)
        rendering.mjr_readPixels(after, None, viewport, context)

        assert int((after != before).any(axis=2).sum()) > 2000
    finally:
        if renderer is not None:
            renderer.close()
        machine.close()


def test_the_window_frames_the_machine_from_behind() -> None:
    """A half-turned camera looks at the machine's face, and through its house.

    `follow_camera` reads the azimuth offset as the direction from the camera to
    its lookat, so the offset that puts the camera behind the heading is zero.
    This asks MuJoCo where the camera actually ended up instead of trusting the
    sign of an angle.
    """
    rendering: Any = mujoco
    machine = build_mujoco_backend(
        seed=801, spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, yaw_rad=np.pi / 2.0)
    )
    try:
        snapshot = machine.observe()
        camera = follow_camera(
            machine,
            snapshot,
            distance_m=FOLLOW_DISTANCE_M,
            azimuth_offset_deg=FOLLOW_AZIMUTH_OFFSET_DEG,
            elevation_deg=FOLLOW_ELEVATION_DEG,
            height_offset_m=FOLLOW_HEIGHT_M,
        )
        free = rendering.MjvCamera()
        free.lookat[:] = camera.lookat
        free.distance = camera.distance_m
        free.azimuth = camera.azimuth_deg
        free.elevation = camera.elevation_deg
        scene = rendering.MjvScene(machine.mechanism, maxgeom=2000)
        rendering.mjv_updateScene(
            machine.mechanism,
            machine.data,
            rendering.MjvOption(),
            rendering.MjvPerturb(),
            free,
            rendering.mjtCatBit.mjCAT_ALL.value,
            scene,
        )

        position = np.array(scene.camera[0].pos, dtype=float)
        chassis = np.array(snapshot.chassis_position_m, dtype=float)
        w, x, y, z = snapshot.chassis_quaternion_wxyz
        yaw = np.arctan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
        heading = np.array([np.cos(yaw), np.sin(yaw)])

        assert float((position[:2] - chassis[:2]) @ heading) < -1.0
        assert position[2] > chassis[2]
    finally:
        machine.close()


def test_the_right_button_pans_the_view_and_z_recentres() -> None:
    """A pan moves the scene with the cursor; Z puts the view back behind."""
    viewer = MuJoCoViewer(machine=None)
    assert viewer.pan_offset_m == (0.0, 0.0, 0.0)

    viewer.pan_camera(10.0, 0.0)

    x, y, _ = viewer.pan_offset_m
    assert x < 0.0, "a right drag moves the lookat left, so the scene moves right"
    assert abs(y) < 1.0e-9

    viewer.recentre_camera()
    assert viewer.pan_offset_m == (0.0, 0.0, 0.0)

    viewer.pan_camera(0.0, -10.0)

    _, _, z = viewer.pan_offset_m
    assert z < 0.0, "an upward drag moves the lookat down, so the scene moves up"

    viewer.recentre_camera()
    assert viewer.pan_offset_m == (0.0, 0.0, 0.0)
