"""Genesis-specific checks for manual viewer key ownership."""

import genesis as gs
import pytest
from genesis.vis.keybindings import Key, KeyAction, Keybind, Keybindings
from structlog.testing import capture_logs

from robot_cleaner.contracts.control.manual import ManualInputEvent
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
    received: list[ManualInputEvent] = []

    with capture_logs() as logs:
        register_manual_viewer_controls(viewer, received.append)

    assert viewer.overwrite is True
    assert len(MANUAL_VIEWER_CONTROLS) == 18
    for key, value, name in MANUAL_VIEWER_CONTROLS:
        for action, pressed in (
            (KeyAction.PRESS, True),
            (KeyAction.RELEASE, False),
        ):
            registered = viewer.keybindings.get(key, 0, action)
            assert registered is not None
            suffix = "press" if pressed else "release"
            assert registered.name == f"{name}_{suffix}"
            assert registered.allow_overload
            assert registered.callback is not None
            registered.callback(*registered.args)
            assert received[-1] == ManualInputEvent(value, pressed)

    for key in (Key.W, Key.S, Key.A):
        released = viewer.keybindings.get(key, 0, KeyAction.RELEASE)
        assert released is not None
        assert released.name.startswith("robot_")
    assert logs[-1] == {
        "control_count": 18,
        "keybind_count": 36,
        "overwrite": True,
        "event": "simulation.manual_viewer_keybinds_registered",
        "log_level": "debug",
    }


def test_manual_viewer_registration_logs_failure() -> None:
    class _RejectingViewer:
        def register_keybinds(self, *keybinds: Keybind, overwrite: bool) -> None:
            del keybinds, overwrite
            raise RuntimeError("viewer unavailable")

    with (
        capture_logs() as logs,
        pytest.raises(RuntimeError, match="viewer unavailable"),
    ):
        register_manual_viewer_controls(_RejectingViewer(), lambda event: None)

    assert logs[-1]["event"] == (
        "simulation.manual_viewer_keybinds_registration_failed"
    )
    assert logs[-1]["error_type"] == "RuntimeError"


def test_mast_uses_navigation_keys_in_the_visible_viewer() -> None:
    keys_by_name = {name: key for key, _, name in MANUAL_VIEWER_CONTROLS}

    assert keys_by_name["robot_mast_yaw_left"] is Key.LEFT
    assert keys_by_name["robot_mast_yaw_right"] is Key.RIGHT
    assert keys_by_name["robot_mast_raise"] is Key.UP
    assert keys_by_name["robot_mast_lower"] is Key.DOWN
    assert keys_by_name["robot_mast_extend"] is Key.PAGEUP
    assert keys_by_name["robot_mast_retract"] is Key.PAGEDOWN
    assert not {Key.J, Key.L, Key.I, Key.K, Key.U, Key.O} & set(keys_by_name.values())
