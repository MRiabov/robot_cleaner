"""Genesis viewer bindings for the local manual robot console."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

import structlog

from robot_cleaner.runtime.features.control_loop.models.manual import ManualInputEvent
from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    MANUAL_VIEWER_REFRESH_RATE_HZ,
)

if TYPE_CHECKING:
    from genesis.vis.keybindings import Keybind

logger = structlog.get_logger(__name__)

MANUAL_VIEWER_RESOLUTION = (960, 540)


class ViewerKeybindRegistry(Protocol):
    """The narrow Genesis viewer interface used to reserve keyboard controls."""

    def register_keybinds(self, *keybinds: Keybind, overwrite: bool) -> None: ...


class _ViewerWindow(Protocol):
    """Pinned Genesis pyrender window handle used for startup presentation."""

    def set_visible(self, visible: bool) -> None: ...


# Key member names stay as strings so this module imports without the ``sim``
# extra. The Genesis key enum is resolved inside registration instead.
MANUAL_VIEWER_CONTROLS: tuple[tuple[str, str, str], ...] = (
    ("W", "w", "robot_throttle_forward"),
    ("S", "s", "robot_throttle_reverse"),
    ("A", "a", "robot_steer_left"),
    ("D", "d", "robot_steer_right"),
    ("C", "c", "robot_straighten"),
    ("M", "m", "robot_enter_mast_mode"),
    ("LEFT", "j", "robot_mast_yaw_left"),
    ("RIGHT", "l", "robot_mast_yaw_right"),
    ("UP", "i", "robot_mast_raise"),
    ("DOWN", "k", "robot_mast_lower"),
    ("PAGEUP", "u", "robot_mast_extend"),
    ("PAGEDOWN", "o", "robot_mast_retract"),
    ("_0", "0", "robot_mast_operating_home"),
    ("V", "v", "robot_park_mast"),
    ("SPACE", " ", "robot_stop_or_hold"),
    ("X", "x", "robot_stop_or_hold_alternate"),
    ("Q", "q", "robot_stop_and_quit"),
    ("ESCAPE", "\x1b", "robot_stop_and_quit_escape"),
)


def manual_viewer_options(*, realtime_profile: bool = False) -> dict[str, object]:
    """Keep native control help visible without conflicting Genesis shortcuts."""
    options: dict[str, object] = {
        "enable_help_text": True,
        "enable_default_keybinds": False,
    }
    if realtime_profile:
        options.update(
            res=MANUAL_VIEWER_RESOLUTION,
            refresh_rate=MANUAL_VIEWER_REFRESH_RATE_HZ,
            realtime_factor=None,
        )
    return options


def set_manual_viewer_visible(viewer: object, *, visible: bool) -> None:
    """Set OS-window visibility through Genesis 1.2.2's pinned viewer backend.

    Genesis does not yet expose delayed presentation on its public Viewer API.
    Keep this compatibility bridge at the simulator edge so callers never
    depend on the private backend shape. Refuse with a reason if the pinned contract
    changes instead of presenting an incompletely reset manual scene.
    """
    window = getattr(viewer, "_pyrender_viewer", None)
    if window is None or not hasattr(window, "set_visible"):
        raise RuntimeError("GENESIS_MANUAL_VIEWER_WINDOW_UNAVAILABLE")
    cast_window: _ViewerWindow = window
    cast_window.set_visible(visible)


def register_scene_manual_viewer_controls(
    viewer: ViewerKeybindRegistry,
    on_event: Callable[[ManualInputEvent], None],
    *,
    enabled: bool,
    show_viewer: bool,
) -> None:
    """Validate scene configuration before registering viewer controls."""
    logger.debug(
        "simulation.manual_viewer_controls_registration_requested",
        manual_viewer_controls=enabled,
        show_viewer=show_viewer,
    )
    if not enabled:
        logger.debug(
            "simulation.manual_viewer_controls_registration_unavailable",
            reason="MANUAL_VIEWER_CONTROLS_DISABLED",
            show_viewer=show_viewer,
        )
        raise RuntimeError("scene was not built for manual viewer controls")
    register_manual_viewer_controls(viewer, on_event)


def register_manual_viewer_controls(
    viewer: ViewerKeybindRegistry, on_event: Callable[[ManualInputEvent], None]
) -> None:
    """Register queued press/release robot actions with the built viewer.

    Genesis owns focused-window event dispatch. Callbacks only report semantic
    events from its viewer thread; runtime actuator commands remain on the simulation
    loop. Press and release edges update the held-key snapshot directly from the viewer
    thread, so input latency does not depend on visual scene synchronization.
    The viewer is created without Genesis's default keybind plugin, while
    ``overwrite=True`` protects this edge if another binding is present.
    """
    from genesis.vis.keybindings import Key, KeyAction, Keybind

    keybinds = tuple(
        Keybind(
            f"{name}_{action}",
            getattr(Key, key_name),
            key_action=action,
            callback=on_event,
            args=(ManualInputEvent(value, pressed),),
            allow_overload=True,
        )
        for key_name, value, name in MANUAL_VIEWER_CONTROLS
        for action, pressed in (
            (KeyAction.PRESS, True),
            (KeyAction.RELEASE, False),
        )
    )
    logger.debug(
        "simulation.manual_viewer_keybinds_registering",
        control_count=len(MANUAL_VIEWER_CONTROLS),
        keybind_count=len(keybinds),
        implementation="native_keybinds",
    )
    try:
        viewer.register_keybinds(*keybinds, overwrite=True)
    except Exception as error:
        logger.debug(
            "simulation.manual_viewer_keybinds_registration_failed",
            control_count=len(MANUAL_VIEWER_CONTROLS),
            keybind_count=len(keybinds),
            implementation="native_keybinds",
            error_type=type(error).__name__,
            error=str(error),
        )
        raise
    logger.debug(
        "simulation.manual_viewer_keybinds_registered",
        control_count=len(MANUAL_VIEWER_CONTROLS),
        keybind_count=len(keybinds),
        implementation="native_keybinds",
        overwrite=True,
    )
