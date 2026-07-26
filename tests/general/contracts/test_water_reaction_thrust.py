"""Nozzle reaction sizing carried by the water command contract."""

from math import pi

import pytest
from pydantic import ValidationError

from robot_cleaner.contracts.control.commands import WaterSetCommand


def _orifice_area_mm2(diameter_mm: float) -> float:
    return pi * (diameter_mm / 2.0) ** 2


def _command(**overrides: object) -> WaterSetCommand:
    fields: dict[str, object] = {
        "sequence_id": 1,
        "issued_at_s": 0.0,
        "enabled": True,
    }
    fields.update(overrides)
    return WaterSetCommand(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("flow_rate_l_min", "diameter_mm", "expected_n"),
    [(1.0, 2.0, 0.09), (6.0, 4.0, 0.80)],
)
def test_documented_sizing_endpoints_reproduce(
    flow_rate_l_min: float, diameter_mm: float, expected_n: float
) -> None:
    """`rho * Q^2 / A` matches the 0.09 N and 0.8 N documented envelope."""
    command = _command(
        flow_rate_l_min=flow_rate_l_min,
        nozzle_area_mm2=_orifice_area_mm2(diameter_mm),
    )
    assert command.reaction_thrust_n == pytest.approx(expected_n, abs=0.005)


def test_thrust_is_zero_while_water_is_disabled() -> None:
    """A disabled command carries no reaction regardless of its flow terms."""
    command = _command(enabled=False, flow_rate_l_min=6.0, nozzle_area_mm2=1.0)
    assert command.reaction_thrust_n == 0.0


def test_thrust_grows_with_the_square_of_flow_rate() -> None:
    """Doubling flow at fixed area quadruples the reaction, not doubles it."""
    single = _command(flow_rate_l_min=1.5).reaction_thrust_n
    doubled = _command(flow_rate_l_min=3.0).reaction_thrust_n
    assert doubled == pytest.approx(4.0 * single, rel=1e-9)


def test_zero_flow_yields_no_reaction_even_when_enabled() -> None:
    """An enabled command with no flow cannot load the drift budget."""
    assert _command(flow_rate_l_min=0.0).reaction_thrust_n == 0.0


@pytest.mark.parametrize(
    "overrides",
    [
        {"flow_rate_l_min": -0.1},
        {"flow_rate_l_min": 6.1},
        {"nozzle_area_mm2": 0.0},
        {"nozzle_area_mm2": -1.0},
    ],
)
def test_out_of_envelope_flow_terms_are_rejected(overrides: dict[str, object]) -> None:
    """Bounds keep the reaction inside the documented sizing envelope."""
    with pytest.raises(ValidationError):
        _command(**overrides)
