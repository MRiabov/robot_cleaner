"""Targeted direct-Genesis acceptance test for R3E mechanics."""

from contextlib import ExitStack
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.simulation.elastic_mast import ElasticMastLoadCase
from robot_cleaner.simulation.genesis.robot.manipulation.elastic_evaluation import (
    GenesisElasticMastEvaluator,
)

pytestmark = [pytest.mark.genesis, pytest.mark.xdist_group(name="genesis-r3e")]


def test_full_reach_mast_bends_in_two_axes_and_recovers_passively() -> None:
    with ExitStack() as guards:
        for method_name in (
            "set_pos",
            "set_quat",
            "set_qpos",
            "set_dofs_position",
            "set_dofs_velocity",
        ):
            guards.enter_context(
                patch.object(
                    RigidEntity,
                    method_name,
                    side_effect=AssertionError(
                        f"forbidden elastic-state write: {method_name}"
                    ),
                )
            )
        result = GenesisElasticMastEvaluator().evaluate(
            extension_m=5.0,
            load_case=ElasticMastLoadCase(name="brush-hose-lateral-reference-v1"),
        )

    assert result.accepted
    assert result.elastic_dof_count == 52
    assert result.collision_geometry_count == 27
    assert result.gravity.finite
    assert result.gravity_deflection_m > 0.01
    assert result.loaded.deflection_from_gravity_m[0] > 0.04
    assert result.loaded.deflection_from_gravity_m[1] > 0.08
    assert result.loaded.deflection_magnitude_m == pytest.approx(
        result.analytical_lateral_deflection_m, rel=0.20
    )
    assert (
        result.loaded.maximum_curvature_rad_m > result.gravity.maximum_curvature_rad_m
    )
    assert result.recovered.deflection_magnitude_m < 0.001
    assert result.recovered.head_speed_m_s < 0.005
