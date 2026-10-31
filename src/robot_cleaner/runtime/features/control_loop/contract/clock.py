"""Clock view required by the authoritative robot runtime."""

from typing import Protocol


class SimulationClock(Protocol):
    """The simulator-owned time view required by runtime code."""

    @property
    def now_s(self) -> float:
        """Return the current simulation timestamp in seconds."""
        ...
