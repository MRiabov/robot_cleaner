"""The convex brush bed's geometry and its engaged width."""

from __future__ import annotations

import pytest

from robot_cleaner.simulation.hardware_definition.brush import BrushParameters


def test_the_bed_is_concentric_and_its_engaged_width_follows_the_tip_radius() -> None:
    """Hardware ADR 12: tips on a quarter cylinder, 3 in of bristle radially."""
    parameters = BrushParameters()

    assert parameters.root_radius_m + parameters.bristle_length_m == pytest.approx(
        parameters.tip_radius_m
    )
    assert parameters.carrier_arc_deg == 90.0
    # 2 sqrt(2 R delta) at the 2, 10, and 20 mm compression points.
    assert parameters.engaged_width_m(0.002) == pytest.approx(0.0451, abs=1e-3)
    assert parameters.engaged_width_m(0.010) == pytest.approx(0.1008, abs=1e-3)
    assert parameters.engaged_width_m(0.020) == pytest.approx(0.1425, abs=1e-3)
    assert parameters.engaged_width_m(0.0) == 0.0


def test_a_bed_whose_radii_do_not_add_up_is_refused() -> None:
    with pytest.raises(ValueError, match="invalid R4 brush parameters"):
        BrushParameters(bristle_length_m=0.070)


def test_the_bed_parameters_carry_the_documented_layout_and_compliance() -> None:
    """The simulation data model's bed fields are parameters, not literals."""
    parameters = BrushParameters()

    assert parameters.bed_arc_length_m == pytest.approx(0.1995, abs=1e-3)
    assert parameters.bed_chord_m == pytest.approx(0.1796, abs=1e-3)
    assert parameters.side_face_tufts
    assert parameters.tuft_count == 40
    assert BrushParameters(side_face_tufts=False).tuft_count == 30
    assert parameters.tuft_stiffness_n_m == 100.0
    assert parameters.tuft_damping_ratio == 0.5
