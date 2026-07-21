"""Simulation-time scheduling for development-only Genesis safety diagnostics."""

from dataclasses import dataclass, field
from enum import StrEnum
from math import isclose

DEVELOPMENT_ELASTIC_SAFETY_RATE_HZ = 10


class GenesisExecutionProfile(StrEnum):
    """Select runtime-faithful or explicitly reduced development diagnostics."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"

    @property
    def elastic_safety_rate_hz(self) -> int | None:
        """Return ``None`` for every-tick sampling or the development rate."""
        return (
            DEVELOPMENT_ELASTIC_SAFETY_RATE_HZ
            if self is GenesisExecutionProfile.DEVELOPMENT
            else None
        )


@dataclass(slots=True)
class ElasticSafetySampleScheduler:
    """Select a fixed diagnostic cadence without consulting wall-clock time."""

    time_step_s: float
    sample_rate_hz: int | None
    _physics_rate_hz: int = field(init=False)
    _phase: int = field(init=False)

    def __post_init__(self) -> None:
        if self.time_step_s <= 0.0:
            raise ValueError("safety scheduler timestep must be positive")
        self._physics_rate_hz = round(1.0 / self.time_step_s)
        if not isclose(
            self._physics_rate_hz * self.time_step_s,
            1.0,
            rel_tol=0.0,
            abs_tol=1e-9,
        ):
            raise ValueError("safety scheduler requires an integral physics rate")
        if self.sample_rate_hz is not None:
            if self.sample_rate_hz <= 0:
                raise ValueError("safety sample rate must be positive")
            if self.sample_rate_hz > self._physics_rate_hz:
                raise ValueError("safety sample rate cannot exceed physics rate")
            if self._physics_rate_hz % self.sample_rate_hz != 0:
                raise ValueError("safety sample rate must divide physics rate")
        self.reset()

    @property
    def sample_period_s(self) -> float:
        """Return the simulation-time interval represented by one sample."""
        return (
            self.time_step_s
            if self.sample_rate_hz is None
            else 1.0 / self.sample_rate_hz
        )

    def take_sample(self) -> bool:
        """Select every tick by default or the configured diagnostic cadence."""
        if self.sample_rate_hz is None:
            return True
        self._phase += self.sample_rate_hz
        if self._phase < self._physics_rate_hz:
            return False
        self._phase -= self._physics_rate_hz
        return True

    def reset(self) -> None:
        """Restart the deterministic phase with an immediate first sample."""
        rate = (
            self._physics_rate_hz
            if self.sample_rate_hz is None
            else self.sample_rate_hz
        )
        self._phase = self._physics_rate_hz - rate
