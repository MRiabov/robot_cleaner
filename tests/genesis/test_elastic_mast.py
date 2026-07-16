"""Targeted direct-Genesis acceptance test for R3E mechanics."""

import pytest

from robot_cleaner.simulation.genesis.elastic_mast import GenesisElasticMastEvaluator

pytestmark = [pytest.mark.genesis, pytest.mark.xdist_group(name="genesis-r3e")]


def test_full_reach_mast_bends_in_two_axes_and_recovers_passively() -> None:
    result = GenesisElasticMastEvaluator().evaluate(extension_m=5.0)

    assert result.accepted
    assert result.elastic_dof_count == 52
    assert result.collision_geometry_count == 27
    assert result.gravity.finite
    assert result.gravity_deflection_m > 0.01
    assert result.loaded.deflection_from_gravity_m[1] > 0.10
    assert result.loaded.deflection_magnitude_m == pytest.approx(
        result.analytical_lateral_deflection_m, rel=0.20
    )
    assert result.loaded.maximum_curvature_rad_m > result.gravity.maximum_curvature_rad_m
    assert result.recovered.deflection_magnitude_m < 0.001
    assert result.recovered.head_speed_m_s < 0.005
