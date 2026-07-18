"""Fast deterministic checks for the R3 articulation-control contract."""

from dataclasses import replace
from math import nan

import pytest

from robot_cleaner.contracts.control.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
    MOBILITY_HOLD_ELEVATION_RAD,
    MOBILITY_HOLD_EXTENSION_M,
    MOBILITY_HOLD_YAW_RAD,
)
from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    MOBILITY_HOLD_TARGETS,
)
from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    EXTENSION_JOINT_NAMES,
    ArticulationParameters,
    AxisParameters,
    move_towards,
)


def test_manual_control_bounds_match_the_accepted_robot_contract() -> None:
    parameters = ArticulationParameters()
    mobility = dict(MOBILITY_HOLD_TARGETS)

    assert (MAST_YAW_MIN_RAD, MAST_YAW_MAX_RAD) == (
        parameters.yaw.lower,
        parameters.yaw.upper,
    )
    assert (MAST_ELEVATION_MIN_RAD, MAST_ELEVATION_MAX_RAD) == (
        parameters.elevation.lower,
        parameters.elevation.upper,
    )
    assert (MAST_EXTENSION_MIN_M, MAST_EXTENSION_MAX_M) == (
        parameters.extension.lower,
        parameters.extension.upper,
    )
    assert MOBILITY_HOLD_YAW_RAD == mobility["mast_yaw"]
    assert MOBILITY_HOLD_ELEVATION_RAD == mobility["mast_elevation"]
    assert MOBILITY_HOLD_EXTENSION_M == sum(
        mobility[name] for name in parameters.extension.joint_names
    )
    assert MAXIMUM_MAST_YAW_RADPS == parameters.yaw.maximum_velocity
    assert MAXIMUM_MAST_ELEVATION_RADPS == parameters.elevation.maximum_velocity
    assert MAXIMUM_MAST_EXTENSION_MPS == parameters.extension.maximum_velocity


def test_extension_coordinate_is_distributed_across_four_nested_stages() -> None:
    axis = ArticulationParameters().extension

    assert axis.joint_names == EXTENSION_JOINT_NAMES
    assert axis.actuator_joint_names == ("mast_extension",)
    assert axis.force_limits == (200.0,)
    assert axis.position_gain == 75000.0
    assert axis.physical_targets(0.0) == (0.0, 0.0, 0.0, 0.0)
    assert axis.physical_targets(2.5) == (0.625, 0.625, 0.625, 0.625)
    assert axis.physical_targets(5.0) == (1.25, 1.25, 1.25, 1.25)
    assert axis.semantic_position((0.25, 0.50, 0.75, 1.0)) == 2.5
    assert axis.controller_target(0.0) == 0.01
    assert axis.controller_target(5.0) == 4.999
    assert axis.physical_limits == ((0.0, 1.25),) * 4
    assert axis.physical_positions_inside_limits((1.25, 1.25, 1.25, 1.25))
    assert not axis.physical_positions_inside_limits((1.30, 1.20, 1.25, 1.25))
    assert axis.physical_target_reached((1.248, 1.248, 1.248, 1.248), 5.0)
    assert not axis.physical_target_reached((1.247, 1.249, 1.249, 1.249), 5.0)
    assert axis.actuator_targets(2.5) == (0.625,)
    assert axis.measured_actuator_targets((0.61, 0.62, 0.63, 0.64)) == (0.61,)


def test_stabilizer_support_target_is_bounded_and_takes_at_least_half_second() -> None:
    parameters = ArticulationParameters()
    axis = parameters.stabilizers

    assert axis.lower < parameters.stabilizer_support_target_m < axis.upper
    assert axis.physical_targets(parameters.stabilizer_support_target_m) == (
        parameters.stabilizer_support_target_m,
        parameters.stabilizer_support_target_m,
    )
    assert parameters.stabilizer_support_target_m / axis.maximum_velocity >= 0.5
    assert axis.physical_target_reached((0.280, 0.290), 0.285)
    assert not axis.physical_target_reached((0.279, 0.291), 0.285)


def test_every_axis_declares_bounded_controller_and_failure_parameters() -> None:
    parameters = ArticulationParameters()

    assert {axis.name for axis in parameters.axes} == {
        "yaw",
        "elevation",
        "extension",
        "stabilizers",
    }
    for axis in parameters.axes:
        assert axis.lower < axis.upper
        assert axis.maximum_velocity > 0.0
        assert axis.position_gain > 0.0
        assert axis.velocity_gain > 0.0
        assert axis.tolerance > 0.0
        assert axis.residual_speed > 0.0
        assert axis.timeout_s > 0.0
        assert len(axis.force_limits) == len(axis.actuator_joint_names)


def test_velocity_limited_profile_progresses_without_endpoint_assignment() -> None:
    values = [0.0]
    for _ in range(25):
        values.append(move_towards(values[-1], 1.0, 0.03))

    assert values[1] == 0.03
    assert values[-1] == pytest.approx(0.75)
    assert all(current > previous for previous, current in zip(values, values[1:]))
    assert move_towards(0.99, 1.0, 0.03) == 1.0
    assert move_towards(0.01, -1.0, 0.03) == pytest.approx(-0.02)


@pytest.mark.parametrize(
    ("current", "target", "maximum_delta"),
    ((nan, 1.0, 0.1), (0.0, nan, 0.1), (0.0, 1.0, nan), (0.0, 1.0, 0.0)),
)
def test_velocity_limited_profile_rejects_invalid_inputs(
    current: float, target: float, maximum_delta: float
) -> None:
    with pytest.raises(ValueError):
        move_towards(current, target, maximum_delta)


def test_invalid_axis_configuration_fails_closed() -> None:
    valid = ArticulationParameters().yaw

    with pytest.raises(ValueError):
        replace(valid, lower=1.0, upper=1.0)
    with pytest.raises(ValueError):
        replace(valid, force_limits=(100.0, 100.0))
    with pytest.raises(ValueError):
        replace(valid, actuated_joint_names=("missing",))
    with pytest.raises(ValueError):
        replace(valid, lower_target_margin=2.0, upper_target_margin=2.0)
    with pytest.raises(ValueError):
        AxisParameters(
            name="invalid",
            joint_names=("one", "two"),
            lower=0.0,
            upper=1.0,
            home=0.0,
            maximum_velocity=1.0,
            position_gain=1.0,
            velocity_gain=1.0,
            force_limits=(1.0, 1.0),
            tolerance=0.1,
            residual_speed=0.1,
            timeout_s=1.0,
        )
