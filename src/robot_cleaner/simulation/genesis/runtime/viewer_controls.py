"""Genesis viewer bindings for the local manual robot console."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

import structlog
from genesis.vis.keybindings import Key
from genesis.vis.viewer_plugins import EVENT_HANDLE_STATE, EVENT_HANDLED, ViewerPlugin

from robot_cleaner.contracts.control.manual import ManualInputEvent

logger = structlog.get_logger(__name__)


class ViewerPluginRegistry(Protocol):
    """The narrow Genesis viewer surface used to attach live input handlers."""

    def add_plugin(self, plugin: ViewerPlugin) -> ViewerPlugin: ...


MANUAL_VIEWER_CONTROLS: tuple[tuple[Key, str, str], ...] = (
    (Key.W, "w", "robot_throttle_forward"),
    (Key.S, "s", "robot_throttle_reverse"),
    (Key.A, "a", "robot_steer_left"),
    (Key.D, "d", "robot_steer_right"),
    (Key.C, "c", "robot_straighten"),
    (Key.M, "m", "robot_enter_mast_mode"),
    (Key.LEFT, "j", "robot_mast_yaw_left"),
    (Key.RIGHT, "l", "robot_mast_yaw_right"),
    (Key.UP, "i", "robot_mast_raise"),
    (Key.DOWN, "k", "robot_mast_lower"),
    (Key.PAGEUP, "u", "robot_mast_extend"),
    (Key.PAGEDOWN, "o", "robot_mast_retract"),
    (Key._0, "0", "robot_mast_operating_home"),
    (Key.V, "v", "robot_park_mast"),
    (Key.SPACE, " ", "robot_stop_or_hold"),
    (Key.X, "x", "robot_stop_or_hold_alternate"),
    (Key.Q, "q", "robot_stop_and_quit"),
    (Key.ESCAPE, "\x1b", "robot_stop_and_quit_escape"),
)

_CONTROL_VALUES = {int(key): value for key, value, _ in MANUAL_VIEWER_CONTROLS}


class ManualViewerControlsPlugin(ViewerPlugin):
    """Deliver focused-window keyboard events ahead of Genesis handlers."""

    def __init__(self, on_event: Callable[[ManualInputEvent], None]) -> None:
        super().__init__()
        self._on_event = on_event

    def on_key_press(self, symbol: int, modifiers: int) -> EVENT_HANDLE_STATE:
        del modifiers
        return self._emit(symbol, pressed=True)

    def on_key_release(self, symbol: int, modifiers: int) -> EVENT_HANDLE_STATE:
        del modifiers
        return self._emit(symbol, pressed=False)

    def _emit(self, symbol: int, *, pressed: bool) -> EVENT_HANDLE_STATE:
        value = _CONTROL_VALUES.get(symbol)
        if value is None:
            return None
        self._on_event(ManualInputEvent(value, pressed))
        return EVENT_HANDLED


def register_manual_viewer_controls(
    viewer: ViewerPluginRegistry, on_event: Callable[[ManualInputEvent], None]
) -> None:
    """Attach queued press/release robot actions to the focused live viewer.

    The plugin is pushed onto Pyglet's live handler stack after scene build, so
    it receives events before Genesis's window-level keybinding dispatcher.
    Callbacks only report semantic events; runtime commands remain on the
    simulation loop.
    """
    plugin = ManualViewerControlsPlugin(on_event)
    logger.debug(
        "simulation.manual_viewer_keybinds_registering",
        control_count=len(MANUAL_VIEWER_CONTROLS),
        keybind_count=2 * len(MANUAL_VIEWER_CONTROLS),
        implementation="viewer_plugin",
    )
    try:
        viewer.add_plugin(plugin)
    except Exception as error:
        logger.debug(
            "simulation.manual_viewer_keybinds_registration_failed",
            control_count=len(MANUAL_VIEWER_CONTROLS),
            keybind_count=2 * len(MANUAL_VIEWER_CONTROLS),
            implementation="viewer_plugin",
            error_type=type(error).__name__,
            error=str(error),
        )
        raise
    logger.debug(
        "simulation.manual_viewer_keybinds_registered",
        control_count=len(MANUAL_VIEWER_CONTROLS),
        keybind_count=2 * len(MANUAL_VIEWER_CONTROLS),
        implementation="viewer_plugin",
    )
