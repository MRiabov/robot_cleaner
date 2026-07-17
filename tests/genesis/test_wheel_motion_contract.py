"""Fast controller and metric contracts for direct R2 wheel motion."""

from math import pi

import pytest

from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    GenesisWheelMotionEvaluator,
    WheelDriveParameters,
    WheelMotionResult,
    WheelMotionSample,
    _roll_pitch_yaw,
)

pytestmark = pytest.mark.genesis


def test_differential_targets_follow_radius_track_calibration_and_signs() -> None:
    evaluator = object.__new__(GenesisWheelMotionEvaluator)
    evaluator.parameters = WheelDriveParameters()

    assert evaluator.wheel_targets(
        linear_velocity_mps=0.20, angular_velocity_rad_s=0.0
    ) == pytest.approx((2.0, 2.0, 2.0, 2.0))
    assert evaluator.wheel_targets(
        linear_velocity_mps=-0.20, angular_velocity_rad_s=0.0
    ) == pytest.approx((-2.0, -2.0, -2.0, -2.0))
    assert evaluator.wheel_targets(
        linear_velocity_mps=0.15, angular_velocity_rad_s=0.30
    ) == pytest.approx((0.2625, 0.2625, 2.7375, 2.7375))
    assert evaluator.wheel_targets(
        linear_velocity_mps=0.15, angular_velocity_rad_s=-0.30
    ) == pytest.approx((2.7375, 2.7375, 0.2625, 0.2625))


def test_differential_targets_fail_closed_above_wheel_speed_limit() -> None:
    evaluator = object.__new__(GenesisWheelMotionEvaluator)
    evaluator.parameters = WheelDriveParameters(maximum_wheel_speed_rad_s=2.0)

    with pytest.raises(ValueError, match="wheel target exceeds"):
        evaluator.wheel_targets(linear_velocity_mps=0.15, angular_velocity_rad_s=0.30)


def test_result_metrics_are_relative_to_start_heading_and_release_pose() -> None:
    start = _sample(position=(1.0, 2.0, 0.1), yaw_rad=pi / 2.0)
    release = _sample(position=(1.0, 2.3, 0.1), yaw_rad=pi / 2.0 + 0.4)
    settled = _sample(position=(1.0, 2.4, 0.1), yaw_rad=pi / 2.0 + 0.5)
    result = WheelMotionResult(
        case="left_curve",
        seed=41,
        parameters_revision="test",
        target_linear_velocity_mps=0.15,
        target_angular_velocity_rad_s=0.30,
        start=start,
        command_release=release,
        settled=settled,
        minimum_wheels_in_contact=4,
        wheels_observed_in_contact=(True, True, True, True),
        chassis_contact_observed=False,
        maximum_abs_roll_rad=0.0,
        maximum_abs_pitch_rad=0.0,
        minimum_wheel_bottom_height_m=0.0,
    )

    assert result.longitudinal_displacement_m == pytest.approx(0.4)
    assert result.lateral_displacement_m == pytest.approx(0.0, abs=1.0e-12)
    assert result.planar_displacement_m == pytest.approx(0.4)
    assert result.yaw_change_rad == pytest.approx(0.5)
    assert result.post_release_travel_m == pytest.approx(0.1)


def test_quaternion_conversion_preserves_roll_pitch_yaw_signs() -> None:
    half = pi / 4.0
    assert _roll_pitch_yaw((1.0, 0.0, 0.0, 0.0)) == pytest.approx((0.0, 0.0, 0.0))
    assert _roll_pitch_yaw((2**-0.5, 0.0, 0.0, 2**-0.5)) == pytest.approx(
        (0.0, 0.0, 2.0 * half)
    )


def _sample(
    *, position: tuple[float, float, float], yaw_rad: float
) -> WheelMotionSample:
    from math import cos, sin

    return WheelMotionSample(
        simulation_time_s=0.0,
        position_m=position,
        quaternion_wxyz=(cos(yaw_rad / 2.0), 0.0, 0.0, sin(yaw_rad / 2.0)),
        velocity_mps_radps=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        wheel_positions_rad=(0.0, 0.0, 0.0, 0.0),
        wheel_velocities_rad_s=(0.0, 0.0, 0.0, 0.0),
        wheel_center_heights_m=(0.1, 0.1, 0.1, 0.1),
        wheel_supports=(True, True, True, True),
        wheel_contacts=(True, True, True, True),
        chassis_contact=False,
    )
