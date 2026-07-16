"""Fast deterministic checks for the simulator-neutral R3E contract."""

from dataclasses import replace
from math import nan

import pytest

from robot_cleaner.simulation.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    ElasticMastParameters,
    ElasticMastStageParameters,
    analytical_load_case_deflection_m,
    analytical_tip_deflection_m,
)
from robot_cleaner.simulation.genesis.elastic_mast import (
    ElasticMastMechanicsError,
    GenesisElasticMastEvaluator,
    validate_load,
)


def test_five_nested_tubes_preserve_contracted_and_full_reach_geometry() -> None:
    parameters = ElasticMastParameters()

    assert parameters.contracted_length_m == 1.5
    assert parameters.maximum_extension_m == 5.0
    assert parameters.full_length_m == 6.5
    assert parameters.active_stages_at(0.75, 0.0) == (0, 1, 2, 3, 4)
    assert parameters.active_stages_at(1.40, 5.0) == (0, 1)
    assert parameters.active_stages_at(6.40, 5.0) == (4,)
    assert parameters.physical_tube_mass_kg == pytest.approx(1.35127754)


def test_tube_section_properties_are_derived_from_versioned_dimensions() -> None:
    outer = ElasticMastParameters().stages[0]

    assert outer.inside_diameter_m == pytest.approx(0.048)
    assert outer.mass_kg == pytest.approx(0.3579059, rel=1.0e-5)
    assert outer.bending_rigidity_nm2 == pytest.approx(5777.49, rel=1.0e-4)


def test_independent_beam_reference_reflects_overlap_and_extension() -> None:
    parameters = ElasticMastParameters()
    contracted = analytical_tip_deflection_m(
        parameters, extension_m=0.0, tip_load_n=5.0
    )
    intermediate = analytical_tip_deflection_m(
        parameters, extension_m=2.5, tip_load_n=5.0
    )
    full = analytical_tip_deflection_m(
        parameters, extension_m=5.0, tip_load_n=5.0
    )

    assert contracted == pytest.approx(0.000391, abs=2.0e-6)
    assert intermediate == pytest.approx(0.01699, rel=2.0e-3)
    assert full == pytest.approx(0.11266, rel=2.0e-3)
    assert contracted < intermediate < full


def test_invalid_or_excessive_loads_fail_closed_with_structured_codes() -> None:
    parameters = ElasticMastParameters()

    invalid = validate_load(parameters, (nan, 0.0))
    excessive = validate_load(parameters, (0.0, 10.01))
    assert invalid is not None
    assert invalid.code is ElasticMastFaultCode.INVALID_MECHANICS
    assert excessive is not None
    assert excessive.code is ElasticMastFaultCode.EXCESSIVE_DEFLECTION
    assert validate_load(parameters, (6.0, 8.0)) is None


def test_named_reference_combines_contact_hose_and_lateral_loads() -> None:
    parameters = ElasticMastParameters()
    load = ElasticMastLoadCase(name="brush-hose-lateral-reference-v1")

    assert load.tip_force_n == (2.0, 3.0)
    assert load.hose_drag_force_n_m == (0.0, 0.15)
    assert analytical_load_case_deflection_m(
        parameters, extension_m=5.0, load_case=load
    ) == pytest.approx(0.08732, rel=0.002)


def test_invalid_mechanical_parameters_are_rejected() -> None:
    with pytest.raises(ValueError):
        replace(ElasticMastParameters(), maximum_extension_m=nan)
    with pytest.raises(ValueError):
        replace(ElasticMastParameters(), maximum_validated_load_n=4.0)
    with pytest.raises(ValueError):
        ElasticMastStageParameters(
            name="invalid", outside_diameter_m=0.002, wall_thickness_m=0.001
        )


def test_evaluator_rejects_excessive_load_before_initializing_genesis() -> None:
    with pytest.raises(ElasticMastMechanicsError) as caught:
        GenesisElasticMastEvaluator().evaluate(
            extension_m=5.0, lateral_load_n=(0.0, 10.01)
        )

    assert caught.value.fault.code is ElasticMastFaultCode.EXCESSIVE_DEFLECTION
