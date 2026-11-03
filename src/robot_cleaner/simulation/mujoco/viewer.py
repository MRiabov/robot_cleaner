"""The interactive MuJoCo window: presentation and held-key edges.

Presentation is a display adapter, never a control input: the window refreshes
on exactly `30` of every `100` mechanism ticks while physics keeps the `100 Hz`
tick, and key press and release edges reach the drive loop on every tick
independently of that cadence
([timing](../../../../docs/simulation/simulation-loop/timing.md#two-rates)).

The window owns its key edges so the same window can drive the robot or just
watch a scripted key schedule. A frame can never change which step the runtime
accepts; dropping the presentation drops nothing else.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from enum import StrEnum
from types import TracebackType
from typing import Any

import numpy as np

from robot_cleaner.runtime.features.control_loop.models.manual import ManualInputEvent
from robot_cleaner.simulation.models import (
    ActuatorId,
    ReviewBox,
    ReviewMarker,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.models import MuJoCoCamera
from robot_cleaner.simulation.mujoco.recording import follow_camera

CONTROL_HZ = 100
PRESENTATION_HZ = 30

TickCallback = Callable[[int, SimulationRuntimeStateSnapshot], None]
ReviewBoxSource = Callable[[], tuple[ReviewBox, ...]]
MarkerSource = Callable[[], tuple[ReviewMarker, ...]]

EXPECTED_MARKER_ID = "brush.expected"
MEASURED_MARKER_ID = "brush.measured"
EXPECTED_RADIUS_M = 0.02
MEASURED_RADIUS_M = 0.012
EXPECTED_RGBA = (1.0, 0.85, 0.10, 0.85)
MEASURED_RGBA = (0.95, 0.15, 0.15, 0.85)

# GLFW key codes are ASCII for the printable range and 256 upwards for the
# named keys, so the vocabulary is mapped without importing GLFW for it.
_GLFW_KEY_SPACE = 32
_GLFW_KEY_0 = 48
_GLFW_KEY_9 = 57
_GLFW_KEY_A = 65
_GLFW_KEY_H = 72
_GLFW_KEY_Z = 90
_MAXIMUM_PAN_M = 30.0
_GLFW_KEY_ESCAPE = 256
_GLFW_KEY_LEFT_CONTROL = 341
_GLFW_KEY_RIGHT_CONTROL = 345

_ESCAPE = "\x1b"
# Both control keys are one name: they do the same thing, and a keyboard does
# not say which side the technician meant.
_CONTROL = "control"

# How the window frames the machine. `follow_camera` reads the azimuth offset as
# the direction from the camera to its lookat, so a zero offset puts the camera
# behind the heading; a half turn puts it in front, and at an approach pose that
# is inside the house, looking at the interior instead of at the machine. The
# distance keeps the whole machine legible while the window it faces stays in
# frame, and the wheel zooms from there.
FOLLOW_DISTANCE_M = 6.0
FOLLOW_ELEVATION_DEG = -25.0
FOLLOW_HEIGHT_M = 0.6
FOLLOW_AZIMUTH_OFFSET_DEG = 0.0
_MINIMUM_DISTANCE_M = 1.0
_MAXIMUM_DISTANCE_M = 40.0
_LEGEND_MARGIN_PX = 12

# The controls legend, expanded and collapsed. `H` cycles it and then hides the
# whole panel, so the window says how to work the machine before anyone has
# read the script and can then get out of the way of the scene.
LEGEND_EXPANDED: tuple[str, ...] = (
    "CONTROLS   H cycles this, then hides the panel",
    "",
    "MOBILITY   W/S drive   A/D steer   C straighten",
    "           Space/X stop   M mast mode (toggle)",
    "MAST       W/S forward/back   A/D left/right",
    "           Space up   Ctrl down",
    "           0 home   M back to mobility   X stop",
    "VIEW       left-drag orbit   right-drag pan",
    "           wheel zoom   Z recentre",
    "GLOBAL     Q / Esc / close window   stop and quit",
)
LEGEND_COLLAPSED: tuple[str, ...] = ("H  controls",)


class Panel(StrEnum):
    """How much of the drawn interface a frame carries."""

    EXPANDED = "EXPANDED"
    COLLAPSED = "COLLAPSED"
    HIDDEN = "HIDDEN"


# One press of `H` walks this order: the readout stays while the controls
# shrink, then the whole panel goes, then it comes back expanded.
PANEL_CYCLE: tuple[Panel, ...] = (
    Panel.COLLAPSED,
    Panel.HIDDEN,
    Panel.EXPANDED,
)


def legend_lines(expanded: bool) -> tuple[str, ...]:
    """Return the controls legend in its expanded or collapsed form."""
    return LEGEND_EXPANDED if expanded else LEGEND_COLLAPSED


def _font_choice(mujoco: Any, height_px: int) -> tuple[Any, int]:
    """Pick a font scale and glyph advance for a frame height.

    The advance is the measured `mjFONT_SHADOW` character pitch at scale 150 plus
    a little slack, scaled with the font so the legend keeps its proportions on a
    large display.
    """
    if height_px <= 900:
        return mujoco.mjtFontScale.mjFONTSCALE_150, 10
    if height_px <= 1400:
        return mujoco.mjtFontScale.mjFONTSCALE_200, 13
    return mujoco.mjtFontScale.mjFONTSCALE_250, 16


def draw_legend(
    mujoco: Any,
    context: Any,
    viewport: Any,
    *,
    expanded: bool,
    advance_px: int,
    lines: tuple[str, ...] | None = None,
) -> None:
    """Draw the controls legend in the bottom-left of one frame.

    Each line is one MuJoCo 2D text call, because a bare `mjr_text` draws under
    the 3D projection and lands nowhere; only the former initialises the 2D
    projection. The per-line rect also positions the row.
    """
    expanded_lines = legend_lines(True) if lines is None else lines
    shown = expanded_lines if expanded else LEGEND_COLLAPSED
    line_height = (advance_px * 5) // 2
    padding = advance_px
    width = max(len(line) for line in shown) * advance_px + 4 * padding
    height = len(shown) * line_height + 2 * padding
    x = y = _LEGEND_MARGIN_PX
    mujoco.mjr_rectangle(mujoco.MjrRect(x, y, width, height), 0.02, 0.02, 0.03, 0.72)
    font = mujoco.mjtFont.mjFONT_SHADOW.value
    for row, line in enumerate(shown):
        if not line:
            continue
        top_margin = padding + row * line_height
        mujoco.mjr_overlay(
            font,
            mujoco.mjtGridPos.mjGRID_BOTTOMLEFT.value,
            mujoco.MjrRect(
                x, y + height - top_margin - line_height, width, line_height
            ),
            line,
            "",
            context,
        )


def draw_readout(
    mujoco: Any,
    context: Any,
    viewport: Any,
    lines: tuple[str, ...],
    *,
    advance_px: int,
) -> None:
    """Draw the measured readout in the top-left of one frame."""
    if not lines:
        return
    line_height = (advance_px * 5) // 2
    padding = advance_px
    width = max(len(line) for line in lines) * advance_px + 4 * padding
    height = len(lines) * line_height + 2 * padding
    x = _LEGEND_MARGIN_PX
    y = int(viewport.height) - height - _LEGEND_MARGIN_PX
    mujoco.mjr_rectangle(mujoco.MjrRect(x, y, width, height), 0.02, 0.02, 0.03, 0.72)
    font = mujoco.mjtFont.mjFONT_SHADOW.value
    for row, line in enumerate(lines):
        top_margin = padding + row * line_height
        mujoco.mjr_overlay(
            font,
            mujoco.mjtGridPos.mjGRID_TOPLEFT.value,
            mujoco.MjrRect(
                x, y + height - top_margin - line_height, width, line_height
            ),
            line,
            "",
            context,
        )


def viewer_key_name(key: int) -> str | None:
    """Map one GLFW key code onto the manual key vocabulary, or ignore it."""
    if key == _GLFW_KEY_ESCAPE:
        return _ESCAPE
    if key == _GLFW_KEY_SPACE:
        return " "
    if key in {_GLFW_KEY_LEFT_CONTROL, _GLFW_KEY_RIGHT_CONTROL}:
        return _CONTROL
    if _GLFW_KEY_A <= key <= _GLFW_KEY_Z:
        return chr(key).lower()
    if _GLFW_KEY_0 <= key <= _GLFW_KEY_9:
        return chr(key)
    return None


class PresentationCadence:
    """Exactly `presentation_hz` refreshes in every `control_hz` ticks.

    The integer phase keeps the count exact over a whole second instead of
    rounding `control_hz / presentation_hz` into `33` or `34` refreshes, and it
    never accumulates drift: tick 100 is the same decision on every run.
    """

    def __init__(
        self,
        control_hz: int = CONTROL_HZ,
        presentation_hz: int = PRESENTATION_HZ,
    ) -> None:
        if control_hz <= 0 or presentation_hz <= 0:
            raise ValueError("both rates must be positive")
        if presentation_hz > control_hz:
            raise ValueError("the presentation rate cannot exceed the control rate")
        self.control_hz = control_hz
        self.presentation_hz = presentation_hz
        self._tick = 0
        self.presented = 0

    def due(self) -> bool:
        """Advance one mechanism tick and say whether to refresh the window."""
        self._tick += 1
        before = ((self._tick - 1) * self.presentation_hz) // self.control_hz
        after = (self._tick * self.presentation_hz) // self.control_hz
        if after == before:
            return False
        self.presented += 1
        return True


class ViewerKeyEdges:
    """Press and release edges from the window, without the window.

    A key that autorepeats is still held, and releasing a key that was never
    pressed is not an edge, so the drive loop sees one edge per real transition.
    """

    def __init__(self) -> None:
        self._pending: list[ManualInputEvent] = []
        self._held: set[str] = set()

    @property
    def held(self) -> frozenset[str]:
        return frozenset(self._held)

    def handle(self, name: str | None, pressed: bool) -> None:
        if name is None:
            return
        if pressed:
            if name in self._held:
                return
            self._held.add(name)
        else:
            if name not in self._held:
                return
            self._held.discard(name)
        self._pending.append(ManualInputEvent(name, pressed))

    def drain(self) -> tuple[ManualInputEvent, ...]:
        events = tuple(self._pending)
        self._pending.clear()
        return events


class MuJoCoViewer:
    """An interactive window over one built machine.

    It is both the presentation adapter and the input adapter: the drive loop
    drains :meth:`read_available` every tick and calls :meth:`present`, which
    refreshes the image only on the presentation cadence. The camera tracks the
    chassis from behind its heading; the left button orbits and the wheel zooms.
    """

    continuous = True

    def __init__(
        self,
        machine: Any,
        *,
        title: str = "MuJoCo robot",
        width: int = 1280,
        height: int = 720,
        control_hz: int = CONTROL_HZ,
        presentation_hz: int = PRESENTATION_HZ,
        shadows: bool = False,
        review_boxes: ReviewBoxSource | None = None,
        legend: tuple[str, ...] | None = None,
        readout: Callable[[], tuple[str, ...]] | None = None,
        panel: Panel = Panel.EXPANDED,
        markers: MarkerSource | None = None,
    ) -> None:
        self._machine = machine
        self._shadows = shadows
        self._review_boxes = review_boxes
        self._legend = legend
        self._readout = readout
        self._panel = panel
        self._markers = markers
        self._title = title
        self._width = width
        self._height = height
        self._cadence = PresentationCadence(control_hz, presentation_hz)
        self._keys = ViewerKeyEdges()
        self._orbit_deg = 0.0
        self._elevation_deg = FOLLOW_ELEVATION_DEG
        self._distance_m = FOLLOW_DISTANCE_M
        self._pan_offset_m = np.zeros(3, dtype=float)
        self._camera_lookat_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._camera_azimuth_deg = 90.0
        self._camera_elevation_deg = FOLLOW_ELEVATION_DEG
        self._dragging = False
        self._panning = False
        self._cursor: tuple[float, float] | None = None
        self._advance_px = 10
        self._mj: Any | None = None
        self._mujoco: Any | None = None
        self._glfw: Any | None = None
        self._window: Any | None = None
        self._scene: Any | None = None
        self._context: Any | None = None
        self._camera: Any | None = None
        self._options: Any | None = None
        self._perturbation: Any | None = None

    @property
    def pan_offset_m(self) -> tuple[float, float, float]:
        """How far the view has been panned away from the machine."""
        return (
            float(self._pan_offset_m[0]),
            float(self._pan_offset_m[1]),
            float(self._pan_offset_m[2]),
        )

    @property
    def camera(self) -> MuJoCoCamera:
        """The free camera as the last drawn frame stood."""
        return MuJoCoCamera(
            lookat=self._camera_lookat_m,
            distance_m=self._distance_m,
            azimuth_deg=self._camera_azimuth_deg,
            elevation_deg=self._camera_elevation_deg,
        )

    def orbit_camera(self, delta_x_px: float, delta_y_px: float) -> None:
        """Turn the view around the machine."""
        self._orbit_deg = (self._orbit_deg - delta_x_px * 0.4) % 360.0
        self._elevation_deg = max(
            -89.0, min(-1.0, self._elevation_deg - delta_y_px * 0.3)
        )

    def pan_camera(self, delta_x_px: float, delta_y_px: float) -> None:
        """Move the lookat with the cursor, the way a modelling window does.

        The scene follows the cursor: dragging right moves what is being looked
        at to the left, so the picture moves with the hand. The step scales with
        the zoom, so a pan at 30 m does not throw the machine off the frame.
        """
        azimuth = np.radians(self._camera_azimuth_deg)
        elevation = np.radians(self._camera_elevation_deg)
        right = np.array([np.sin(azimuth), -np.cos(azimuth), 0.0])
        up = np.array(
            [
                -np.cos(azimuth) * np.sin(elevation),
                -np.sin(azimuth) * np.sin(elevation),
                np.cos(elevation),
            ]
        )
        step = self._distance_m * 0.0012
        self._pan_offset_m = (
            self._pan_offset_m + (-right * delta_x_px + up * delta_y_px) * step
        )
        limit = _MAXIMUM_PAN_M
        self._pan_offset_m = np.clip(self._pan_offset_m, -limit, limit)

    def recentre_camera(self) -> None:
        """Put the view back behind the machine, as it started."""
        self._orbit_deg = 0.0
        self._elevation_deg = FOLLOW_ELEVATION_DEG
        self._distance_m = FOLLOW_DISTANCE_M
        self._pan_offset_m = np.zeros(3, dtype=float)

    @property
    def presented(self) -> int:
        """How many frames reached the screen."""
        return self._cadence.presented

    @property
    def closed(self) -> bool:
        """The window is gone, whether it was closed or never opened."""
        return self._window is None

    @property
    def held(self) -> frozenset[str]:
        return self._keys.held

    @property
    def shadows(self) -> bool:
        """Whether the window draws cast shadows."""
        return self._shadows

    @property
    def legend_expanded(self) -> bool:
        """Whether the controls legend shows every key group."""
        return self._panel is Panel.EXPANDED

    @property
    def panel(self) -> Panel:
        """How much of the drawn interface the next frame carries."""
        return self._panel

    def cycle_panel(self) -> Panel:
        """Walk the panel a press further; return what it now shows."""
        index = PANEL_CYCLE.index(self._panel)
        self._panel = PANEL_CYCLE[(index + 1) % len(PANEL_CYCLE)]
        return self._panel

    def toggle_legend(self) -> bool:
        """Walk to the next panel and return whether the legend is expanded."""
        return self.cycle_panel() is Panel.EXPANDED

    def open(self) -> "MuJoCoViewer":
        """Create the window on first use and do nothing when already open."""
        if self._window is not None:
            return self
        import glfw
        import mujoco

        if not glfw.init():
            raise RuntimeError(
                "the viewer could not initialise GLFW; use a session with a "
                "display or run without --viewer"
            )
        window = glfw.create_window(self._width, self._height, self._title, None, None)
        if not window:
            glfw.terminate()
            raise RuntimeError(
                "the viewer could not create a window; use a session with a "
                "display or run without --viewer"
            )
        glfw.make_context_current(window)
        glfw.set_key_callback(window, self._on_key)
        glfw.set_mouse_button_callback(window, self._on_mouse_button)
        glfw.set_cursor_pos_callback(window, self._on_cursor)
        glfw.set_scroll_callback(window, self._on_scroll)
        mj = self._machine.mechanism
        camera = mujoco.MjvCamera()
        mujoco.mjv_defaultFreeCamera(mj, camera)
        self._mj = mj
        self._glfw = glfw
        self._mujoco = mujoco
        self._window = window
        self._camera = camera
        follow = self._follow(self._machine.observe())
        self._camera_lookat_m = (
            float(follow.lookat[0]),
            float(follow.lookat[1]),
            float(follow.lookat[2]),
        )
        self._camera_azimuth_deg = follow.azimuth_deg
        self._camera_elevation_deg = follow.elevation_deg
        self._options = mujoco.MjvOption()
        self._perturbation = mujoco.MjvPerturb()
        self._scene = mujoco.MjvScene(mj, maxgeom=20000)
        font_scale, self._advance_px = _font_choice(
            mujoco, glfw.get_framebuffer_size(window)[1]
        )
        self._context = mujoco.MjrContext(mj, font_scale.value)
        return self

    def close(self) -> None:
        if self._window is None:
            return
        glfw = self._glfw
        assert glfw is not None
        glfw.destroy_window(self._window)
        glfw.terminate()
        self._window = None
        self._glfw = None
        self._scene = None
        self._context = None
        self._camera = None

    def __enter__(self) -> "MuJoCoViewer":
        return self.open()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc_value, traceback
        self.close()

    def read_available(self) -> tuple[ManualInputEvent, ...]:
        """Return every key edge since the previous tick."""
        if self._window is not None:
            self._pump()
        return self._keys.drain()

    def present(self, tick: int, measured: SimulationRuntimeStateSnapshot) -> None:
        """Pump the window and refresh the image on the presentation cadence."""
        del tick
        if self._window is None:
            return
        self._pump()
        if self._window is not None and self._cadence.due():
            self._draw(measured)

    def _pump(self) -> None:
        glfw = self._glfw
        window = self._window
        assert glfw is not None and window is not None
        glfw.poll_events()
        if glfw.window_should_close(window):
            # A closed window is the same edge as Esc, fresh even if Esc was
            # already held when the frame was closed.
            self._keys.handle(_ESCAPE, False)
            self._keys.handle(_ESCAPE, True)
            self.close()

    def _follow(self, measured: SimulationRuntimeStateSnapshot) -> MuJoCoCamera:
        return follow_camera(
            self._machine,
            measured,
            distance_m=self._distance_m,
            azimuth_offset_deg=FOLLOW_AZIMUTH_OFFSET_DEG + self._orbit_deg,
            elevation_deg=self._elevation_deg,
            height_offset_m=FOLLOW_HEIGHT_M,
        )

    def _draw(self, measured: SimulationRuntimeStateSnapshot) -> None:
        mujoco = self._mujoco
        mj = self._mj
        glfw = self._glfw
        window = self._window
        scene = self._scene
        context = self._context
        camera = self._camera
        options = self._options
        perturbation = self._perturbation
        assert (
            mujoco is not None
            and mj is not None
            and glfw is not None
            and window is not None
            and scene is not None
            and context is not None
            and camera is not None
            and options is not None
            and perturbation is not None
        )
        follow = self._follow(measured)
        lookat = np.asarray(follow.lookat, dtype=float) + self._pan_offset_m
        camera.lookat[:] = lookat
        self._camera_lookat_m = (
            float(lookat[0]),
            float(lookat[1]),
            float(lookat[2]),
        )
        self._camera_azimuth_deg = follow.azimuth_deg
        self._camera_elevation_deg = follow.elevation_deg
        camera.distance = follow.distance_m
        camera.azimuth = follow.azimuth_deg
        camera.elevation = follow.elevation_deg
        mujoco.mjv_updateScene(
            mj,
            self._machine.data,
            options,
            perturbation,
            camera,
            mujoco.mjtCatBit.mjCAT_ALL.value,
            scene,
        )
        if self._review_boxes is not None:
            append_review_boxes(mujoco, scene, self._review_boxes())
        if self._markers is not None:
            append_markers(mujoco, scene, self._markers())
        width, height = glfw.get_framebuffer_size(window)
        scene.flags[int(mujoco.mjtRndFlag.mjRND_SHADOW)] = 1 if self._shadows else 0
        mujoco.mjr_render(mujoco.MjrRect(0, 0, width, height), scene, context)
        if self._panel is Panel.HIDDEN:
            glfw.swap_buffers(window)
            return
        draw_legend(
            mujoco,
            context,
            mujoco.MjrRect(0, 0, width, height),
            expanded=self._panel is Panel.EXPANDED,
            advance_px=self._advance_px,
            lines=self._legend,
        )
        if self._readout is not None:
            draw_readout(
                mujoco,
                context,
                mujoco.MjrRect(0, 0, width, height),
                self._readout(),
                advance_px=self._advance_px,
            )
        glfw.swap_buffers(window)

    def _on_key(
        self,
        _window: Any,
        key: int,
        _scancode: int,
        action: int,
        _mods: int,
    ) -> None:
        glfw = self._glfw
        assert glfw is not None
        if action == glfw.REPEAT:
            return
        if key == _GLFW_KEY_H:
            if action == glfw.PRESS:
                self.cycle_panel()
            return
        if key == _GLFW_KEY_Z:
            if action == glfw.PRESS:
                self.recentre_camera()
            return
        self._keys.handle(viewer_key_name(key), action == glfw.PRESS)

    def _on_mouse_button(
        self, _window: Any, button: int, action: int, _mods: int
    ) -> None:
        glfw = self._glfw
        assert glfw is not None
        if button == glfw.MOUSE_BUTTON_LEFT:
            self._dragging = action == glfw.PRESS
        elif button == glfw.MOUSE_BUTTON_RIGHT:
            self._panning = action == glfw.PRESS
        else:
            return
        self._cursor = None

    def _on_cursor(self, _window: Any, x: float, y: float) -> None:
        if not self._dragging and not self._panning:
            self._cursor = None
            return
        if self._cursor is None:
            self._cursor = (x, y)
            return
        delta_x = x - self._cursor[0]
        delta_y = y - self._cursor[1]
        self._cursor = (x, y)
        if self._panning:
            self.pan_camera(delta_x, delta_y)
        else:
            self.orbit_camera(delta_x, delta_y)

    def _on_scroll(self, _window: Any, _x_offset: float, y_offset: float) -> None:
        self._distance_m = max(
            _MINIMUM_DISTANCE_M,
            min(_MAXIMUM_DISTANCE_M, self._distance_m * 0.9**y_offset),
        )


def prefer_decorated_windows() -> None:
    """Ask the GLFW wheel for its X11 build, which the desktop draws a frame for.

    The wheel ships an X11 and a Wayland build, and it picks one when `glfw` is
    first imported. Its Wayland build leaves a window without decorations
    wherever the compositor offers no server-side decorations and the machine
    has no libdecor plugin to draw them, which is a review window with no close
    button at all. A machine that runs XWayland — `DISPLAY` is set — has the
    desktop draw the frame instead, so that build is requested first. Call this
    before anything imports `glfw`.
    """
    if sys.platform != "linux" or not os.environ.get("DISPLAY"):
        return
    os.environ.setdefault("PYGLFW_LIBRARY_VARIANT", "x11")


def review_key_callback(
    glfw: Any,
    window: Callable[[], Any],
    *,
    on_copy: Callable[[], None] | None = None,
) -> Callable[[int], None]:
    """Answer a review window's keys: `Esc` and `Q` quit, `C` reports.

    The callback is what `launch_passive` takes as `key_callback`, so it reads
    one translated key code per key-down event; the viewer never hands it a
    release, a repeat, a scancode, or the GLFW window. The GLFW adapter leaves
    the code as GLFW's, so it compares against GLFW's constants.

    The window is a `Simulate` GUI that owns its panels. `Simulate` sizes them
    once, when the window opens, and only its own `Tab` key recomputes them, so
    a review asks for the panels it wants at launch and never sets `ui0_enable`
    here: the flag alone leaves the 3D viewport the width the panels already
    took, and the panel draws over the scene.

    `on_copy` runs on the window's thread — the one that polls events while
    holding the viewer's lock — so it must not draw and must not take that lock.
    A review that has something to show posts it to the thread that owns the
    loop.

    The window is read lazily, because `launch_passive` installs the callback
    before it returns that handle.
    """

    def callback(key: int) -> None:
        target = window()
        if target is None:
            return
        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            target.close()
        elif key == glfw.KEY_C and on_copy is not None:
            on_copy()

    return callback


def presenting(
    viewer: MuJoCoViewer,
    then: TickCallback | None = None,
) -> TickCallback:
    """Compose one tick: run any other tick callback, then present the frame."""

    def tick_callback(tick: int, measured: SimulationRuntimeStateSnapshot) -> None:
        if then is not None:
            then(tick, measured)
        viewer.present(tick, measured)

    return tick_callback


def append_review_boxes(mujoco: Any, scene: Any, boxes: Sequence[ReviewBox]) -> int:
    """Append review boxes to one view scene; return how many did not fit.

    A box is appended after `mjv_updateScene` has filled the scene, so it is
    rebuilt on the frame that shows it and follows a plan that changes while a
    run progresses. It has no collision, no mass, and no effect on a step; the
    compiled mechanism never carries one.
    """
    skipped = 0
    for box in boxes:
        if scene.ngeom >= scene.maxgeom:
            skipped += 1
            continue
        geom = scene.geoms[scene.ngeom]
        mujoco.mjv_initGeom(
            geom,
            mujoco.mjtGeom.mjGEOM_BOX,
            np.asarray(box.half_size_m, dtype=np.float64),
            np.asarray(box.centre_m, dtype=np.float64),
            _rotation_matrix(mujoco, box.quaternion_wxyz),
            np.asarray(box.rgba, dtype=np.float32),
        )
        scene.ngeom += 1
    return skipped


def brush_markers(machine: Any) -> tuple[ReviewMarker, ...]:
    """Return the expected and the measured brush point as two spheres.

    `machine` is a built MuJoCo backend. The expected sphere is the rigid
    kinematics' brush point at the measured joint pose; the measured sphere is
    the mean of the tuft tips the backend already reports.
    """
    joints = machine.observe_joint_positions()
    kinematics = measure_mast_kinematics(machine)
    expected = kinematics.brush_point(
        joints.get(ActuatorId.MAST_YAW, 0.0),
        joints.get(ActuatorId.MAST_ELEVATION, 0.0),
        joints.get(ActuatorId.MAST_EXTENSION, 0.0),
    )
    return (
        ReviewMarker(
            marker_id=EXPECTED_MARKER_ID,
            centre_m=(float(expected[0]), float(expected[1]), float(expected[2])),
            radius_m=EXPECTED_RADIUS_M,
            rgba=EXPECTED_RGBA,
        ),
        ReviewMarker(
            marker_id=MEASURED_MARKER_ID,
            centre_m=machine.brush_center_world_frame(),
            radius_m=MEASURED_RADIUS_M,
            rgba=MEASURED_RGBA,
        ),
    )


def marker_gap_m(markers: tuple[ReviewMarker, ...]) -> float:
    """Return the distance between the expected and the measured sphere."""
    if len(markers) != 2:
        return 0.0
    gap = np.asarray(markers[0].centre_m, dtype=float) - np.asarray(
        markers[1].centre_m, dtype=float
    )
    return float(np.linalg.norm(gap))


def _rotation_matrix(
    mujoco: Any, quaternion_wxyz: tuple[float, float, float, float]
) -> np.ndarray:
    """Return the row-major rotation matrix `mjv_initGeom` takes for a box."""
    matrix = np.zeros(9, dtype=np.float64)
    mujoco.mju_quat2Mat(matrix, np.asarray(quaternion_wxyz, dtype=np.float64))
    return matrix


def append_markers(mujoco: Any, scene: Any, markers: Sequence[ReviewMarker]) -> int:
    """Append review spheres to one view scene; return how many did not fit.

    A sphere is appended after `mjv_updateScene` has filled the scene, so it
    follows a point that moves every frame. It has no collision, no mass, and no
    effect on a step; the compiled mechanism never carries one.
    """
    skipped = 0
    identity = np.eye(3, dtype=np.float64).reshape(9)
    for marker in markers:
        if scene.ngeom >= scene.maxgeom:
            skipped += 1
            continue
        geom = scene.geoms[scene.ngeom]
        radius = float(marker.radius_m)
        mujoco.mjv_initGeom(
            geom,
            mujoco.mjtGeom.mjGEOM_SPHERE,
            np.asarray((radius, radius, radius), dtype=np.float64),
            np.asarray(marker.centre_m, dtype=np.float64),
            identity,
            np.asarray(marker.rgba, dtype=np.float32),
        )
        scene.ngeom += 1
    return skipped
