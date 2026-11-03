"""The interactive viewer's presentation cadence and held-key edges.

The tier does not render: only the window-free parts of the viewer are tested
here, and the window itself stays an owner-run review step.
"""

from __future__ import annotations

import glfw
import pytest

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_ANGULAR_RADPS,
    MAXIMUM_LINEAR_MPS,
    DriveTarget,
    ManualInputEvent,
)
from robot_cleaner.simulation.mujoco.viewer import (
    MuJoCoViewer,
    Panel,
    PresentationCadence,
    ViewerKeyEdges,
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
