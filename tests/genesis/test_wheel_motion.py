"""Full-physics acceptance tests for R2 wheel-ground propulsion."""

from contextlib import ExitStack
from dataclasses import dataclass
from math import radians
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    GenesisWheelMotionEvaluator,
    WheelMotionResult,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import GenesisSceneSession

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.xdist_group(name="genesis"),
]


@dataclass(frozen=True)
class _R2Runs:
    cases: dict[str, WheelMotionResult]
    repeated_forward: WheelMotionResult
    forbidden_write_guard_exercised: bool


@pytest.fixture(scope="module")
def r2_runs(genesis_scene_session: GenesisSceneSession) -> _R2Runs:
    with genesis_scene_session.lease(("robot",), seed=41):
        evaluator = GenesisWheelMotionEvaluator()
        commands = (
            ("forward", 0.20, 0.0),
            ("reverse", -0.20, 0.0),
            ("left_curve", 0.15, 0.30),
            ("right_curve", 0.15, -0.30),
        )
        try:
            cases = {
                name: evaluator.run_case(
                    name,
                    linear_velocity_mps=linear,
                    angular_velocity_rad_s=angular,
                )
                for name, linear, angular in commands
            }
            forbidden = (
                "set_pos",
                "set_quat",
                "set_qpos",
                "set_dofs_position",
                "set_dofs_velocity",
            )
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
                repeated = evaluator.run_case(
                    "forward_repeat",
                    linear_velocity_mps=0.20,
                    angular_velocity_rad_s=0.0,
                )
            return _R2Runs(
                cases=cases,
                repeated_forward=repeated,
                forbidden_write_guard_exercised=True,
            )
        finally:
            evaluator.close()


def test_wheels_physically_drive_forward_and_reverse(r2_runs: _R2Runs) -> None:
    forward = r2_runs.cases["forward"]
    reverse = r2_runs.cases["reverse"]

    assert 0.25 <= forward.longitudinal_displacement_m <= 0.55
    assert abs(forward.lateral_displacement_m) < 0.05
    assert abs(forward.yaw_change_rad) < 0.10
    assert reverse.longitudinal_displacement_m < 0.0
    assert abs(reverse.longitudinal_displacement_m) == pytest.approx(
        forward.longitudinal_displacement_m,
        rel=0.25,
    )
    assert abs(reverse.lateral_displacement_m) < 0.05
    assert abs(reverse.yaw_change_rad) < 0.10


def test_differential_wheels_produce_bounded_left_and_right_curves(
    r2_runs: _R2Runs,
) -> None:
    left = r2_runs.cases["left_curve"]
    right = r2_runs.cases["right_curve"]

    assert 0.35 <= left.yaw_change_rad <= 0.85
    assert -0.85 <= right.yaw_change_rad <= -0.35
    assert left.planar_displacement_m >= 0.15
    assert right.planar_displacement_m >= 0.15


def test_zero_targets_stop_and_robot_remains_supported_and_stable(
    r2_runs: _R2Runs,
) -> None:
    for result in r2_runs.cases.values():
        assert result.settled_planar_speed_mps < 0.02
        assert result.post_release_travel_m < 0.10
        assert result.minimum_wheels_in_contact >= 3
        assert all(result.wheels_observed_in_contact)
        assert not result.chassis_contact_observed
        assert result.minimum_wheel_bottom_height_m >= -0.002
        assert result.maximum_abs_roll_rad < radians(10.0)
        assert result.maximum_abs_pitch_rad < radians(10.0)
        assert abs(result.settled_height_change_m) < 0.03


def test_fixed_seed_replay_reproduces_final_planar_pose(r2_runs: _R2Runs) -> None:
    first = r2_runs.cases["forward"]
    repeated = r2_runs.repeated_forward

    assert repeated.settled.position_m[:2] == pytest.approx(
        first.settled.position_m[:2], abs=1.0e-4
    )
    assert repeated.yaw_change_rad == pytest.approx(first.yaw_change_rad, abs=1.0e-4)


def test_accepted_trajectory_uses_no_post_reset_state_setter(
    r2_runs: _R2Runs,
) -> None:
    assert r2_runs.forbidden_write_guard_exercised
