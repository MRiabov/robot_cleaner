"""Genesis-specific checks for manual viewer key ownership."""

import pytest
from genesis.vis.keybindings import Key
from genesis.vis.viewer_plugins import ViewerPlugin
from structlog.testing import capture_logs

from robot_cleaner.contracts.control.manual import ManualInputEvent
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_CONTROLS,
    ManualViewerControlsPlugin,
    register_manual_viewer_controls,
)


class _ViewerRegistry:
    def __init__(self) -> None:
        self.plugin: ViewerPlugin | None = None

    def add_plugin(self, plugin: ViewerPlugin) -> ViewerPlugin:
        self.plugin = plugin
        return plugin


def test_robot_controls_attach_live_genesis_viewer_event_plugin() -> None:
    viewer = _ViewerRegistry()
    received: list[ManualInputEvent] = []

    with capture_logs() as logs:
        register_manual_viewer_controls(viewer, received.append)

    assert isinstance(viewer.plugin, ManualViewerControlsPlugin)
    assert len(MANUAL_VIEWER_CONTROLS) == 18
    for key, value, _name in MANUAL_VIEWER_CONTROLS:
        assert viewer.plugin.on_key_press(int(key), 0) is True
        assert received[-1] == ManualInputEvent(value, True)
        assert viewer.plugin.on_key_release(int(key), 0) is True
        assert received[-1] == ManualInputEvent(value, False)
    assert viewer.plugin.on_key_press(int(Key.F12), 0) is None
    assert logs[-1] == {
        "control_count": 18,
        "keybind_count": 36,
        "implementation": "viewer_plugin",
        "event": "simulation.manual_viewer_keybinds_registered",
        "log_level": "debug",
    }


def test_manual_viewer_registration_logs_failure() -> None:
    class _RejectingViewer:
        def add_plugin(self, plugin: ViewerPlugin) -> ViewerPlugin:
            del plugin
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
