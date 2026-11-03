"""PHY-010: the applied mast value stops at its lead over the measurement."""

import pytest

from robot_cleaner.simulation.hardware_definition.kinematics import (
    MAST_LEAD_EXTENSION_M,
    limit_mast_lead,
)

LEAD = MAST_LEAD_EXTENSION_M


def test_a_command_that_runs_away_stops_at_the_lead() -> None:
    assert limit_mast_lead(1.0, 0.5, 0.4, lead=LEAD) == pytest.approx(0.52)


def test_a_command_already_beyond_the_lead_is_held_not_pulled_back() -> None:
    """A held mast must not follow gravity sag, so the value never comes back."""
    assert limit_mast_lead(1.0, 0.9, 0.4, lead=LEAD) == pytest.approx(0.9)


def test_reversing_is_never_blocked() -> None:
    """Backing off spends the lead, not the whole wound-up distance."""
    assert limit_mast_lead(0.35, 0.5, 0.4, lead=LEAD) == pytest.approx(0.35)


def test_reversing_past_the_measurement_stops_at_the_opposite_lead() -> None:
    assert limit_mast_lead(0.1, 0.9, 0.4, lead=LEAD) == pytest.approx(0.28)


def test_the_lead_is_symmetric() -> None:
    assert limit_mast_lead(-1.0, -0.5, -0.4, lead=LEAD) == pytest.approx(-0.52)


@pytest.mark.parametrize("lead", (0.0, -1.0, float("nan")))
def test_an_invalid_lead_is_refused(lead: float) -> None:
    with pytest.raises(ValueError):
        limit_mast_lead(1.0, 0.0, 0.0, lead=lead)
