"""Fast contracts for development and production safety sampling profiles."""

import pytest

from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    DEVELOPMENT_ELASTIC_SAFETY_RATE_HZ,
    ElasticSafetySampleScheduler,
    GenesisExecutionProfile,
)


def test_development_profile_selects_ten_of_one_hundred_physics_ticks() -> None:
    scheduler = ElasticSafetySampleScheduler(
        0.01, GenesisExecutionProfile.DEVELOPMENT.elastic_safety_rate_hz
    )

    selected = tuple(index for index in range(100) if scheduler.take_sample())

    assert DEVELOPMENT_ELASTIC_SAFETY_RATE_HZ == 10
    assert selected == tuple(range(0, 100, 10))
    assert scheduler.sample_period_s == pytest.approx(0.1)


def test_production_profile_selects_every_physics_tick() -> None:
    scheduler = ElasticSafetySampleScheduler(
        0.01, GenesisExecutionProfile.PRODUCTION.elastic_safety_rate_hz
    )

    assert all(scheduler.take_sample() for _ in range(100))
    assert scheduler.sample_period_s == pytest.approx(0.01)


def test_safety_scheduler_rejects_nonintegral_or_excessive_rates() -> None:
    with pytest.raises(ValueError, match="must divide physics rate"):
        ElasticSafetySampleScheduler(0.01, 30)
    with pytest.raises(ValueError, match="cannot exceed physics rate"):
        ElasticSafetySampleScheduler(0.01, 101)
