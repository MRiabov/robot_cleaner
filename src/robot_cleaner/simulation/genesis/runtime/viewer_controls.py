"""Genesis viewer bindings for the local manual robot console."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from genesis.vis.keybindings import Key, KeyAction, Keybind


class ViewerKeybindRegistry(Protocol):
    """The narrow Genesis viewer surface used to reserve keyboard controls."""

    def register_keybinds(self, *keybinds: Keybind, overwrite: bool) -> None: ...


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


def register_manual_viewer_controls(
    viewer: ViewerKeybindRegistry, on_key: Callable[[str], None]
) -> None:
    """Override conflicting Genesis shortcuts with queued robot actions.

    Callbacks run on Genesis's viewer thread, so they only report a semantic
    key. Runtime commands remain on the simulation loop. Setting
    ``allow_overload=False`` plus ``overwrite=True`` removes Genesis bindings
    for these keys even when Genesis registered them for another key action.
    """
    viewer.register_keybinds(
        *(
            Keybind(
                name,
                key,
                key_action=KeyAction.PRESS,
                callback=on_key,
                args=(value,),
                allow_overload=False,
            )
            for key, value, name in MANUAL_VIEWER_CONTROLS
        ),
        overwrite=True,
    )
