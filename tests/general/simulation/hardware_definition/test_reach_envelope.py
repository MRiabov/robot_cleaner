"""The stroke a pose may use falls as the mast comes down."""

from __future__ import annotations

from math import radians

import pytest

from robot_cleaner.simulation.hardware_definition.reach_envelope import (
    P0_MAST_STROKE_ENVELOPE,
    MastStrokeEnvelope,
    MastStrokePoint,
)


def test_full_stroke_is_available_at_the_top_of_the_working_elevation_band() -> None:
    """Fifty-five degrees above the ground and above carries the whole stroke."""
    for tilt_deg in (55.0, 70.0, 80.0):
        elevation_rad = radians(90.0 - tilt_deg)
        assert P0_MAST_STROKE_ENVELOPE.allowed_stroke_m(elevation_rad) == 5.0


def test_the_bottom_of_the_working_elevation_band_carries_the_short_stroke() -> None:
    """Thirty degrees above the ground is the shipped set's 3.92 m pose."""
    assert P0_MAST_STROKE_ENVELOPE.allowed_stroke_m(
        radians(90.0 - 30.0)
    ) == pytest.approx(3.92)


def test_between_two_points_the_limit_interpolates() -> None:
    """The table is a piecewise line, not a step."""
    assert P0_MAST_STROKE_ENVELOPE.allowed_stroke_m(
        radians(90.0 - 37.5)
    ) == pytest.approx((4.07 + 4.28) / 2.0)


def test_below_the_working_elevation_band_no_stroke_is_permitted() -> None:
    """A pose lower than the working elevation band is not a working pose."""
    assert P0_MAST_STROKE_ENVELOPE.allowed_stroke_m(radians(70.0)) == 0.0


def test_a_pose_outside_the_joint_travel_is_refused() -> None:
    assert not P0_MAST_STROKE_ENVELOPE.permits(0.0, radians(70.0), 0.0)
    assert P0_MAST_STROKE_ENVELOPE.permits(0.0, radians(90.0 - 45.0), 3.5)
    # Yaw and the telescope's lower stop are part of the joint travel too.
    assert not P0_MAST_STROKE_ENVELOPE.permits(3.5, radians(90.0 - 45.0), 3.5)
    assert not P0_MAST_STROKE_ENVELOPE.permits(0.0, radians(90.0 - 45.0), -0.01)


def test_the_extension_limit_is_refused_above_the_curve() -> None:
    elevation_rad = radians(90.0 - 40.0)
    allowed = P0_MAST_STROKE_ENVELOPE.allowed_stroke_m(elevation_rad)
    assert P0_MAST_STROKE_ENVELOPE.permits(0.0, elevation_rad, allowed)
    assert not P0_MAST_STROKE_ENVELOPE.permits(0.0, elevation_rad, allowed + 0.01)


def test_a_flat_envelope_does_not_raise_the_limit() -> None:
    envelope = MastStrokeEnvelope(
        revision="test-flat",
        points=(
            MastStrokePoint(tilt_deg=30.0, stroke_m=2.0),
            MastStrokePoint(tilt_deg=60.0, stroke_m=2.0),
        ),
    )
    assert envelope.allowed_stroke_m(radians(90.0 - 45.0)) == 2.0
    assert not envelope.permits(0.0, radians(90.0 - 45.0), 2.01)
