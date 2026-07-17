"""Full-physics acceptance tests for R3 stabilizer and mast control."""

from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from math import isfinite
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    ArticulationMotionResult,
    ArticulationParameters,
    ArticulationSequenceResult,
    GenesisArticulationEvaluator,
    MotionStatus,
    planar_drift_m,
    roll_pitch_rad,
    run_nominal_sequence,
)
from robot_cleaner.simulation.genesis.robot.manipulation.review import (
    failure_numeric_passes,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import GenesisSceneSession

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.xdist_group(name="genesis"),
]


@dataclass(frozen=True)
class _R3Runs:
    sequence: ArticulationSequenceResult
    stopped: ArticulationMotionResult
    timed_out: ArticulationMotionResult
    rejected: ArticulationMotionResult
    forbidden_write_guard_exercised: bool


@pytest.fixture(scope="module")
def r3_runs(genesis_scene_session: GenesisSceneSession) -> Iterator[_R3Runs]:
    lease_stack = ExitStack()
    lease_stack.enter_context(genesis_scene_session.lease(("robot",), seed=41))
    evaluator = GenesisArticulationEvaluator()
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
            sequence = run_nominal_sequence(evaluator)
            evaluator.reset()
            stopped = evaluator.command("yaw", 0.8, stop_after_s=0.25)
            timed_out = evaluator.command("elevation", 0.3, timeout_s=0.05)
            rejected = evaluator.command("extension", 5.1)
        yield _R3Runs(
            sequence=sequence,
            stopped=stopped,
            timed_out=timed_out,
            rejected=rejected,
            forbidden_write_guard_exercised=True,
        )
    finally:
        evaluator.close()
        lease_stack.close()


def test_stabilizers_deploy_progressively_into_bilateral_support(
    r3_runs: _R3Runs,
) -> None:
    deployment = r3_runs.sequence.commands[0]

    assert deployment.axis == "stabilizers"
    assert deployment.status is MotionStatus.COMPLETED
    assert (
        deployment.samples[-1].simulation_time_s
        - deployment.samples[0].simulation_time_s
        >= 0.5
    )
    assert deployment.final_position == pytest.approx(
        deployment.requested_target, abs=0.005
    )
    assert deployment.samples[-1].stabilizer_foot_contacts == (True, True)


def test_yaw_elevation_and_extension_have_sampled_controller_trajectories(
    r3_runs: _R3Runs,
) -> None:
    for result in r3_runs.sequence.commands[1:4]:
        tolerance = 0.01
        assert result.status is MotionStatus.COMPLETED
        assert result.nonterminal_progress_samples >= 20
        assert result.monotonically_progresses
        assert result.samples[1].semantic_positions[result.axis] != pytest.approx(
            result.requested_target, abs=1.0e-6
        )
        assert result.final_position == pytest.approx(
            result.requested_target, abs=tolerance
        )
        assert (
            result.final_speed
            <= {
                "yaw": 0.02,
                "elevation": 0.02,
                "extension": 0.03,
            }[result.axis]
        )


def test_extension_retracts_through_the_same_controller_without_teleporting(
    r3_runs: _R3Runs,
) -> None:
    extension = r3_runs.sequence.commands[3]
    retraction = r3_runs.sequence.commands[4]

    assert extension.requested_target == 5.0
    assert retraction.requested_target == 0.0
    assert retraction.status is MotionStatus.COMPLETED
    assert retraction.nonterminal_progress_samples >= 20
    assert retraction.monotonically_progresses
    assert retraction.final_position == pytest.approx(0.0, abs=0.01)
    assert retraction.final_speed <= 0.03
    assert len(set(retraction.commanded_targets)) >= 20


def test_nominal_sequence_remains_inside_limits_and_stability_envelope(
    r3_runs: _R3Runs,
) -> None:
    sequence = r3_runs.sequence
    parameters = ArticulationParameters()

    for sample in sequence.samples:
        assert sample.has_finite_state()
        assert sample.remains_inside_limits(parameters)
        roll, pitch = roll_pitch_rad(sample)
        assert abs(roll) < 0.08726646259971647
        assert abs(pitch) < 0.08726646259971647
        assert planar_drift_m(sequence.start, sample) < 0.02

    full_extension = sequence.commands[3].samples[-1]
    assert full_extension.physical_positions["extension"] == pytest.approx(
        (1.25, 1.25, 1.25, 1.25), abs=0.01
    )


def test_stop_timeout_and_limit_rejection_leave_finite_held_state(
    r3_runs: _R3Runs,
) -> None:
    assert r3_runs.stopped.status is MotionStatus.STOPPED
    assert r3_runs.timed_out.status is MotionStatus.TIMED_OUT
    assert r3_runs.rejected.status is MotionStatus.REJECTED
    assert r3_runs.rejected.commanded_targets == ()
    assert r3_runs.rejected.rejected_reason is not None
    assert 0.0 <= r3_runs.rejected.final_position <= 5.0

    parameters = ArticulationParameters()
    for result in (r3_runs.stopped, r3_runs.timed_out, r3_runs.rejected):
        assert result.terminal_hold_positions is not None
        assert failure_numeric_passes(result, parameters)
        final = result.samples[-1]
        values = (
            *final.base_position_m,
            *final.base_quaternion_wxyz,
            *final.base_velocity_mps_radps,
            *final.semantic_positions.values(),
            *final.semantic_speeds.values(),
        )
        assert all(isfinite(value) for value in values)
        axis = next(axis for axis in parameters.axes if axis.name == result.axis)
        assert final.semantic_speeds[result.axis] <= axis.residual_speed


def test_accepted_trajectory_uses_no_post_reset_state_setter(
    r3_runs: _R3Runs,
) -> None:
    assert r3_runs.forbidden_write_guard_exercised
