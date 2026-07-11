"""A deterministic simulation clock that never reads wall-clock time."""

from dataclasses import dataclass
from typing import Protocol


class SimulationClock(Protocol):
    """The simulator-owned time view required by runtime code."""

    @property
    def now_s(self) -> float:
        """Return the current simulation timestamp in seconds."""
        ...


@dataclass
class FakeSimulationClock:
    """Mutable fake simulation time for deterministic tests and demonstrations."""

    now_s: float = 0.0

    def advance(self, duration_s: float) -> float:
        """Advance simulation time by a non-negative duration."""
        if duration_s < 0.0:
            msg = "simulation time cannot move backwards"
            raise ValueError(msg)
        self.now_s += duration_s
        return self.now_s
