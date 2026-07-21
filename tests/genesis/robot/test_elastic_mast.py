"""Targeted direct-Genesis acceptance test for R3E mechanics."""

from contextlib import ExitStack
from math import nan
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.simulation.genesis.robot.manipulation.elastic_evaluation import (
    ElasticMastMechanicsError,
    GenesisElasticMastEvaluator,
    validate_load,
)
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    ElasticMastParameters,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="direct R3E uses its own reduced-beam topology"
    ),
    pytest.mark.xdist_group(name="genesis-r3e"),
]


def test_invalid_or_excessive_loads_fail_closed_with_structured_codes() -> None:
    parameters = ElasticMastParameters()

    invalid = validate_load(parameters, (nan, 0.0))
    excessive = validate_load(parameters, (0.0, 10.01))
    assert invalid is not None
    assert invalid.code is ElasticMastFaultCode.INVALID_MECHANICS
    assert excessive is not None
    assert excessive.code is ElasticMastFaultCode.EXCESSIVE_DEFLECTION
    assert validate_load(parameters, (6.0, 8.0)) is None


def test_evaluator_rejects_excessive_load_before_initializing_genesis() -> None:
    with pytest.raises(ElasticMastMechanicsError) as caught:
        GenesisElasticMastEvaluator().evaluate(
            extension_m=5.0, lateral_load_n=(0.0, 10.01)
        )

    assert caught.value.fault.code is ElasticMastFaultCode.EXCESSIVE_DEFLECTION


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
