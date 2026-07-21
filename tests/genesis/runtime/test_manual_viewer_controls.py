"""Genesis-specific checks for manual viewer key ownership."""

import genesis as gs
import pytest
from genesis.vis.keybindings import Key, KeyAction, Keybind, Keybindings
from structlog.testing import capture_logs

from robot_cleaner.contracts.control.manual import ManualInputEvent
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_CONTROLS,
    MANUAL_VIEWER_REFRESH_RATE_HZ,
    MANUAL_VIEWER_RESOLUTION,
    manual_viewer_options,
    register_manual_viewer_controls,
    set_manual_viewer_visible,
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


def test_manual_viewer_visibility_uses_pinned_backend_window() -> None:
    visibility: list[bool] = []

    class _Window:
        def set_visible(self, visible: bool) -> None:
            visibility.append(visible)

    viewer = type("Viewer", (), {"_pyrender_viewer": _Window()})()

    set_manual_viewer_visible(viewer, visible=False)
    set_manual_viewer_visible(viewer, visible=True)

    assert visibility == [False, True]


def test_manual_viewer_visibility_fails_closed_without_backend_window() -> None:
    with pytest.raises(RuntimeError, match="GENESIS_MANUAL_VIEWER_WINDOW_UNAVAILABLE"):
        set_manual_viewer_visible(object(), visible=False)


def test_manual_viewer_keeps_native_help_without_default_shortcuts() -> None:
    assert manual_viewer_options() == {
        "enable_help_text": True,
        "enable_default_keybinds": False,
    }


def test_realtime_manual_viewer_has_one_bounded_presentation_profile() -> None:
    assert manual_viewer_options(realtime_profile=True) == {
        "enable_help_text": True,
        "enable_default_keybinds": False,
        "res": MANUAL_VIEWER_RESOLUTION,
        "refresh_rate": MANUAL_VIEWER_REFRESH_RATE_HZ,
        "realtime_factor": None,
    }


class _TestLogger:
    def warning(self, message: str) -> None:
        del message


def test_robot_controls_register_native_genesis_press_and_release_actions(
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
        active_action = KeyAction.PRESS
        for action, pressed in (
            (active_action, True),
            (KeyAction.RELEASE, False),
        ):
            registered = viewer.keybindings.get(int(key), 0, action)
            assert registered is not None
            assert registered.name == f"{name}_{action}"
            assert registered.allow_overload
            assert registered.callback is not None
            registered.callback(*registered.args)
            assert received[-1] == ManualInputEvent(value, pressed)
        assert viewer.keybindings.get(int(key), 0, KeyAction.HOLD) is None
    assert logs[-1] == {
        "control_count": 18,
        "keybind_count": 36,
        "implementation": "native_keybinds",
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
