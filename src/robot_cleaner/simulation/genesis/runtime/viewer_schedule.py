"""Constant-cost scheduling for the interactive Genesis viewer boundary."""

from dataclasses import dataclass, field
from math import isclose

MANUAL_VIEWER_REFRESH_RATE_HZ = 30


@dataclass(slots=True)
class ManualViewerUpdateScheduler:
    """Select approximately ``refresh_rate_hz`` ticks without wall-clock reads."""

    time_step_s: float
    refresh_rate_hz: int
    enabled: bool
    _physics_rate_hz: int = field(init=False)
    _phase: int = field(init=False)

    def __post_init__(self) -> None:
        if self.time_step_s <= 0.0:
            raise ValueError("viewer scheduler timestep must be positive")
        if self.refresh_rate_hz <= 0:
            raise ValueError("viewer scheduler refresh rate must be positive")
        self._physics_rate_hz = round(1.0 / self.time_step_s)
        if not isclose(
            self._physics_rate_hz * self.time_step_s,
            1.0,
            rel_tol=0.0,
            abs_tol=1e-9,
        ):
            raise ValueError("viewer scheduler requires an integral physics rate")
        if self.refresh_rate_hz > self._physics_rate_hz:
            raise ValueError("viewer refresh rate cannot exceed physics rate")
        self.reset()

    def take_update(self) -> bool:
        """Return the precomputed cadence decision for one physics tick."""
        if not self.enabled:
            return True
        self._phase += self.refresh_rate_hz
        if self._phase < self._physics_rate_hz:
            return False
        self._phase -= self._physics_rate_hz
        return True

    def resolve(self, override: bool | None) -> bool:
        """Apply an explicit diagnostic override or select the normal cadence."""
        return self.take_update() if override is None else override

    def reset(self) -> None:
        self._phase = self._physics_rate_hz - self.refresh_rate_hz
