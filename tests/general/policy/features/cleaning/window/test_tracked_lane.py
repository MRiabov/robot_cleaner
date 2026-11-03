"""The reference the fast path follows is a schedule, not a list of poses."""

from __future__ import annotations

import numpy as np

from robot_cleaner.policy.features.cleaning.window.tracking import TrackedLane

_START = (1.0, 8.2, 4.0)
_END = (1.0, 8.2, 3.0)


def test_a_segment_takes_its_length_over_the_lane_speed() -> None:
    lane = TrackedLane.between((_START, _END), speed_m_s=0.10, minimum_segment_s=0.05)
    assert lane.segment_durations_s == (10.0,)
    assert lane.duration_s == 10.0


def test_a_short_segment_is_floored_rather_than_asked_for_a_joint_step() -> None:
    near = (1.0, 8.2, 3.999)
    lane = TrackedLane.between((_START, near), speed_m_s=1.0, minimum_segment_s=0.25)
    assert lane.segment_durations_s == (0.25,)


def test_the_reference_starts_and_ends_exactly_on_the_waypoints() -> None:
    lane = TrackedLane.between((_START, _END), speed_m_s=0.5, minimum_segment_s=0.05)
    assert np.allclose(lane.position_at(0.0), _START)
    assert np.allclose(lane.position_at(lane.duration_s), _END)
    assert np.allclose(lane.position_at(-1.0), _START)
    assert np.allclose(lane.position_at(lane.duration_s + 1.0), _END)


def test_the_reference_is_eased_so_it_is_at_rest_at_a_waypoint() -> None:
    """A velocity step at a waypoint is what the loaded boom answers with lag."""
    lane = TrackedLane.between((_START, _END), speed_m_s=0.5, minimum_segment_s=0.05)
    duration = lane.duration_s
    first_half = lane.position_at(duration / 2.0)
    assert np.allclose(first_half, (_START[0], _START[1], 3.5))
    assert np.allclose(lane.position_at(duration * 0.1), (_START[0], _START[1], 3.972))
    assert np.allclose(lane.position_at(duration * 0.9), (_START[0], _START[1], 3.028))


def test_each_arrival_time_is_the_sum_of_the_durations_before_it() -> None:
    lane = TrackedLane.between(
        (_START, (1.0, 8.2, 3.5), _END), speed_m_s=0.5, minimum_segment_s=0.05
    )
    assert lane.arrival_times_s() == (0.0, 1.0, 2.0)


def test_a_lane_with_one_point_is_refused() -> None:
    try:
        TrackedLane.between((_START,), speed_m_s=0.5, minimum_segment_s=0.05)
    except ValueError as error:
        assert "at least two points" in str(error)
    else:  # pragma: no cover - the constructor must refuse it
        raise AssertionError("a one-point lane was accepted")
