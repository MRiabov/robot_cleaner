"""The time-parameterized reference a window stroke is tracked against.

The fast path follows a reference every mechanism tick instead of commanding a
pose and waiting for it. The stroke itself is only a schedule of points; this
module turns that schedule into a position for the current tick, so the
controller never has to step a pose, settle, and correct blind
([runtime architecture](../../../../../../docs/runtime/architecture.md#what-the-runtime-does)).

A segment takes the longer of its own length over the lane's speed and the
caller's floor, and its progress is eased in and out. Easing is what makes the
reference usable as a servo target: a linear segment starts and stops at a
velocity step, and the position servo behind a four-metre loaded boom answers a
step with a lag that never fully closes. It also puts the reference at rest at
every waypoint, which is where the head is settled and measured.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class TrackedLane:
    """A polyline followed at a bounded speed, parameterized by elapsed time."""

    points: tuple[Vec3, ...]
    segment_durations_s: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.points) < 2:
            raise ValueError("a tracked lane needs at least two points")
        if len(self.segment_durations_s) != len(self.points) - 1:
            raise ValueError("a tracked lane needs one duration per segment")
        if any(duration <= 0.0 for duration in self.segment_durations_s):
            raise ValueError("a tracked lane segment has no duration")

    @classmethod
    def between(
        cls,
        points: tuple[Vec3, ...] | list[Vec3],
        *,
        speed_m_s: float,
        minimum_segment_s: float,
    ) -> TrackedLane:
        """Return the lane through `points` at a bounded, eased speed.

        `speed_m_s` is the average speed of a segment; the eased profile peaks
        at `1.5` times it, and the floor keeps a short segment from asking for a
        joint rate the mechanism cannot deliver in one tick.
        """
        if speed_m_s <= 0.0:
            raise ValueError("a tracked lane needs a positive speed")
        if minimum_segment_s <= 0.0:
            raise ValueError("a tracked lane needs a positive segment floor")
        durations = []
        for start, end in zip(points, points[1:], strict=False):
            length = float(
                np.linalg.norm(
                    np.asarray(end, dtype=float) - np.asarray(start, dtype=float)
                )
            )
            durations.append(max(length / speed_m_s, minimum_segment_s))
        return cls(
            points=tuple(
                (float(point[0]), float(point[1]), float(point[2])) for point in points
            ),
            segment_durations_s=tuple(durations),
        )

    @property
    def duration_s(self) -> float:
        return sum(self.segment_durations_s)

    def arrival_times_s(self) -> tuple[float, ...]:
        """Return the elapsed time at each point, starting with zero."""
        times = [0.0]
        for duration in self.segment_durations_s:
            times.append(times[-1] + duration)
        return tuple(times)

    def position_at(self, elapsed_s: float) -> np.ndarray:
        """Return the reference point at `elapsed_s`, clamped to the lane."""
        elapsed = min(max(elapsed_s, 0.0), self.duration_s)
        for index, duration in enumerate(self.segment_durations_s):
            start_s = sum(self.segment_durations_s[:index])
            if elapsed < start_s + duration:
                break
        else:
            index = len(self.segment_durations_s) - 1
            start_s = self.duration_s - self.segment_durations_s[-1]
        progress = (elapsed - start_s) / self.segment_durations_s[index]
        eased = progress * progress * (3.0 - 2.0 * progress)
        start = np.asarray(self.points[index], dtype=float)
        end = np.asarray(self.points[index + 1], dtype=float)
        return start + (end - start) * eased
