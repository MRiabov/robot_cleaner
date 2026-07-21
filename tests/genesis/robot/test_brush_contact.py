"""Full-physics acceptance tests for the R4 coarse attached PBD brush."""

from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.simulation.genesis.robot.cleaning.contact import (
    BrushContactResult,
    GenesisBrushContactEvaluator,
    brush_contact_passes,
)
from robot_cleaner.simulation.robot.brush import BrushParameters

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="PBD solver bounds are incompatible with the spatial rigid-scene atlas"
    ),
    pytest.mark.xdist_group(name="genesis"),
]


@dataclass(frozen=True)
class _BrushRun:
    parameters: BrushParameters
    result: BrushContactResult
    soft_entity_count: int
    forbidden_write_guard_exercised: bool


@pytest.fixture(scope="module")
def brush_run() -> Iterator[_BrushRun]:
    parameters = BrushParameters()
    evaluator = GenesisBrushContactEvaluator(parameters)
    forbidden = (
        "set_pos",
        "set_quat",
        "set_qpos",
        "set_dofs_position",
        "set_dofs_velocity",
    )
    try:
        with ExitStack() as guards:
            for method_name in forbidden:
                guards.enter_context(
                    patch.object(
                        RigidEntity,
                        method_name,
                        side_effect=AssertionError(
                            f"forbidden post-reset state write: {method_name}"
                        ),
                    )
                )
            result = evaluator.run_contact_case()
        yield _BrushRun(
            parameters=parameters,
            result=result,
            soft_entity_count=evaluator.soft_entity_count,
            forbidden_write_guard_exercised=True,
        )
    finally:
        evaluator.close()


def test_soft_contact_has_exactly_one_bounded_backing_attached_brush(
    brush_run: _BrushRun,
) -> None:
    result = brush_run.result

    assert brush_run.soft_entity_count == 1
    assert 0 < result.particle_count <= brush_run.parameters.maximum_particles
    assert 0 < len(result.attached_particle_indices) < result.particle_count
    assert 0 < len(result.exposed_particle_indices) < result.particle_count
    assert set(result.attached_particle_indices).isdisjoint(
        result.exposed_particle_indices
    )


def test_facade_normal_contact_compresses_without_carrier_or_particle_crossing(
    brush_run: _BrushRun,
) -> None:
    result = brush_run.result
    samples = (
        result.rest,
        *result.approach,
        *result.hold,
        *result.retreat,
        *result.recovery,
    )

    assert result.maximum_compression_m == pytest.approx(0.010, abs=0.003)
    assert min(sample.carrier_clearance_m for sample in samples) >= 0.002
    assert all(sample.finite_state for sample in samples)


def test_hold_and_recovery_remain_attached_and_bounded(brush_run: _BrushRun) -> None:
    result = brush_run.result

    assert len(result.hold) * brush_run.parameters.timestep_s >= 0.5
    assert len(result.recovery) * brush_run.parameters.timestep_s <= 1.0
    assert (
        max(
            sample.maximum_backing_attachment_error_m
            for sample in (
                result.rest,
                *result.approach,
                *result.hold,
                *result.retreat,
                *result.recovery,
            )
        )
        <= brush_run.parameters.maximum_attachment_error_m
    )
    assert result.recovery_error_m <= 0.002


def test_complete_r4_numeric_acceptance_passes(brush_run: _BrushRun) -> None:
    assert brush_contact_passes(brush_run.result, brush_run.parameters)


def test_contact_trajectory_uses_no_post_reset_state_setter(
    brush_run: _BrushRun,
) -> None:
    assert brush_run.forbidden_write_guard_exercised
