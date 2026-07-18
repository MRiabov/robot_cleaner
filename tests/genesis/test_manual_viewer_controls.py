"""Genesis-specific checks for manual viewer key ownership."""

import genesis as gs
import pytest
from genesis.vis.keybindings import Key, KeyAction, Keybind, Keybindings

from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_CONTROLS,
    register_manual_viewer_controls,
)


class _ViewerRegistry:
    def __init__(self) -> None:
        self.keybindings = Keybindings(
            (
                Keybind("genesis_world_frame", Key.W),
                Keybind("genesis_save_image", Key.S),
                Keybind("genesis_camera_rotation", Key.A),
            )
        )
        self.overwrite: bool | None = None

    def register_keybinds(self, *keybinds: Keybind, overwrite: bool) -> None:
        self.overwrite = overwrite
        for keybind in keybinds:
            self.keybindings.register(keybind, overwrite)


class _TestLogger:
    def warning(self, message: str) -> None:
        del message


def test_robot_controls_replace_conflicting_genesis_viewer_shortcuts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gs, "logger", _TestLogger())
    viewer = _ViewerRegistry()
    received: list[str] = []

    register_manual_viewer_controls(viewer, received.append)

    assert viewer.overwrite is True
    assert len(MANUAL_VIEWER_CONTROLS) == 18
    for key, value, name in MANUAL_VIEWER_CONTROLS:
        registered = viewer.keybindings.get(key, 0, KeyAction.PRESS)
        assert registered is not None
        assert registered.name == name
        assert not registered.allow_overload
        assert registered.callback is not None
        registered.callback(*registered.args)
        assert received[-1] == value

    assert viewer.keybindings.get(Key.W, 0, KeyAction.RELEASE) is None
    assert viewer.keybindings.get(Key.S, 0, KeyAction.RELEASE) is None
    assert viewer.keybindings.get(Key.A, 0, KeyAction.RELEASE) is None
