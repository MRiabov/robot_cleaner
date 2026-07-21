"""Fast contracts for simulation-time viewer update selection."""

import pytest

from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    ManualViewerUpdateScheduler,
)


def test_manual_viewer_selects_thirty_of_one_hundred_physics_ticks() -> None:
    scheduler = ManualViewerUpdateScheduler(0.01, 30, enabled=True)

    selected = tuple(index for index in range(100) if scheduler.take_update())

    assert len(selected) == 30
    assert selected[:4] == (0, 4, 7, 10)


def test_noninteractive_scene_keeps_every_visualizer_update() -> None:
    scheduler = ManualViewerUpdateScheduler(0.01, 30, enabled=False)

    assert all(scheduler.take_update() for _ in range(100))


def test_manual_viewer_schedule_resets_and_rejects_invalid_rates() -> None:
    scheduler = ManualViewerUpdateScheduler(0.01, 30, enabled=True)
    first = tuple(scheduler.take_update() for _ in range(8))

    scheduler.reset()

    assert tuple(scheduler.take_update() for _ in range(8)) == first
    with pytest.raises(ValueError, match="cannot exceed physics rate"):
        ManualViewerUpdateScheduler(0.01, 101, enabled=True)
