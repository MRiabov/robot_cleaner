"""Focused full-physics acceptance for the integrated R5E mast."""

from contextlib import ExitStack
from math import asin, atan2, dist, hypot
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.contracts.control.commands import (
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.results import CommandResultStatus
from robot_cleaner.contracts.control.stability import WindProfile, WindProfileKind
from robot_cleaner.simulation.environment.contracts import (
    ActuatorId,
    SimulationFaultCode,
)
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastLoadCase,
    RuntimeElasticMastParameters,
    analytical_tip_deflection_m,
    wind_force_in_mast_frame,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="R5E convergence requires five solver substeps"
    ),
    pytest.mark.xdist_group(name="genesis"),
]


def test_r5e_articulates_loads_recovers_and_fails_closed() -> None:
    """One entity closes the R3/R3E/R5 observation and fault boundary."""
    environment = GenesisEnvironment(seed=41, solver_substeps=5)
    parameters = RuntimeElasticMastParameters()
    forbidden = (
        "set_pos",
        "set_quat",
        "set_qpos",
        "set_dofs_position",
        "set_dofs_velocity",
    )
    try:
        assert environment.elastic_mast_dof_count == 10
        assert environment.elastic_mast_revision == parameters.revision
        initial = environment.observe()
        assert initial.measured_cleaning_head_pose is not None
        assert initial.measured_cleaning_head_pose.state_valid
        assert initial.measured_cleaning_head_pose.position_m is not None
        assert initial.measured_cleaning_head_pose.reference_frame == "simulation.world"
        assert initial.measured_cleaning_head_pose.observed_at_s == pytest.approx(
            initial.simulation_time_s
        )
        assert initial.measured_mast_geometry is not None
        assert initial.measured_mast_geometry.state_valid
        assert initial.measured_mast_geometry.centerline_positions_m is not None
        assert len(initial.measured_mast_geometry.centerline_positions_m) == 6
        assert initial.measured_mast_geometry.centerline_positions_m[-1] == (
            pytest.approx(initial.measured_cleaning_head_pose.position_m)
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
            for sequence_id, extension_m in enumerate((0.0, 2.5, 5.0), start=1):
                result = environment.execute_mast(
                    MastPositionCommand(
                        sequence_id=sequence_id,
                        issued_at_s=environment.clock.now_s,
                        yaw_rad=0.0,
                        elevation_rad=0.30,
                        extension_m=extension_m,
                    )
                )
                assert result.status is CommandResultStatus.SUCCEEDED
                _step_for_duration(environment, 3.0)
                gravity = environment.observe()
                assert gravity.elastic_mast_state_valid
                assert gravity.joint_positions[
                    ActuatorId.MAST_EXTENSION
                ] == pytest.approx(extension_m, abs=0.01)
                roll, pitch = _roll_pitch(gravity.chassis_quaternion_wxyz)
                assert (
                    hypot(
                        gravity.chassis_position_m[0] - initial.chassis_position_m[0],
                        gravity.chassis_position_m[1] - initial.chassis_position_m[1],
                    )
                    < 0.02
                )
                assert abs(roll) < 0.08726646259971647
                assert abs(pitch) < 0.08726646259971647

                environment.set_elastic_mast_diagnostic_load(
                    ElasticMastLoadCase(
                        name=f"r5e-{extension_m:g}m-transverse-y",
                        brush_contact_force_n=(0.0, 0.0),
                        lateral_tip_force_n=(0.0, 5.0),
                        hose_drag_force_n_m=(0.0, 0.0),
                    )
                )
                _step_for_duration(environment, 5.0)
                loaded = environment.observe()
                assert loaded.elastic_mast_state_valid
                assert gravity.measured_cleaning_head_pose is not None
                assert loaded.measured_cleaning_head_pose is not None
                assert gravity.measured_cleaning_head_pose.position_m is not None
                assert loaded.measured_cleaning_head_pose.position_m is not None
                assert loaded.measured_cleaning_head_pose.state_valid
                assert gravity.measured_mast_geometry is not None
                assert loaded.measured_mast_geometry is not None
                assert gravity.measured_mast_geometry.centerline_positions_m is not None
                assert loaded.measured_mast_geometry.centerline_positions_m is not None
                if extension_m >= 2.5:
                    assert (
                        abs(
                            loaded.measured_cleaning_head_pose.position_m[1]
                            - gravity.measured_cleaning_head_pose.position_m[1]
                        )
                        > 0.001
                    )
                    assert any(
                        dist(before, after) > 0.001
                        for before, after in zip(
                            gravity.measured_mast_geometry.centerline_positions_m,
                            loaded.measured_mast_geometry.centerline_positions_m,
                            strict=True,
                        )
                    )
                assert gravity.elastic_mast_deflection_m is not None
                assert loaded.elastic_mast_deflection_m is not None
                measured = abs(
                    loaded.elastic_mast_deflection_m[1]
                    - gravity.elastic_mast_deflection_m[1]
                )
                reference = analytical_tip_deflection_m(
                    parameters.beam,
                    extension_m=extension_m,
                    tip_load_n=5.0,
                )
                assert measured == pytest.approx(reference, rel=0.20)

                environment.set_elastic_mast_diagnostic_load(None)
                _step_for_duration(environment, 5.0)
                recovered = environment.observe()
                assert recovered.elastic_mast_deflection_m is not None
                assert (
                    dist(
                        recovered.elastic_mast_deflection_m,
                        gravity.elastic_mast_deflection_m,
                    )
                    <= parameters.beam.recovery_tolerance_m
                )
                assert recovered.elastic_mast_head_speed_m_s is not None
                assert (
                    recovered.elastic_mast_head_speed_m_s
                    <= parameters.beam.residual_speed_m_s
                )

            full_gravity = environment.observe()
            environment.set_wind_profile(
                WindProfile(
                    kind=WindProfileKind.MEAN,
                    observed_at_s=environment.clock.now_s,
                    started_at_s=environment.clock.now_s,
                    mean_force_n=5.0,
                )
            )
            environment.set_elastic_mast_diagnostic_load(
                ElasticMastLoadCase(name="brush-hose-lateral-reference-v1")
            )
            _step_for_duration(environment, 5.0)
            two_axis = environment.observe()
            assert full_gravity.elastic_mast_deflection_m is not None
            assert two_axis.elastic_mast_deflection_m is not None
            assert (
                abs(
                    two_axis.elastic_mast_deflection_m[0]
                    - full_gravity.elastic_mast_deflection_m[0]
                )
                > 0.001
            )
            assert (
                abs(
                    two_axis.elastic_mast_deflection_m[1]
                    - full_gravity.elastic_mast_deflection_m[1]
                )
                > 0.001
            )
            assert two_axis.elastic_mast_state_valid
            assert two_axis.elastic_mast_wind_force_robot_n == pytest.approx((5.0, 0.0))
            assert two_axis.elastic_mast_wind_force_mast_n is not None
            expected_wind_mast_n = wind_force_in_mast_frame(
                (5.0, 0.0),
                mast_yaw_rad=two_axis.joint_positions[ActuatorId.MAST_YAW],
                elevation_tilt_rad=two_axis.joint_positions[ActuatorId.MAST_ELEVATION],
            )
            assert two_axis.elastic_mast_wind_force_mast_n[0] == pytest.approx(
                expected_wind_mast_n[0],
                rel=1.0e-3,
            )
            assert two_axis.elastic_mast_wind_force_mast_n[1] == pytest.approx(
                expected_wind_mast_n[1], rel=1.0e-3
            )
            environment.set_wind_profile(None)
            environment.set_elastic_mast_diagnostic_load(None)
            _step_for_duration(environment, 5.0)
            named_recovered = environment.observe()
            assert named_recovered.elastic_mast_deflection_m is not None
            assert (
                dist(
                    named_recovered.elastic_mast_deflection_m,
                    full_gravity.elastic_mast_deflection_m,
                )
                <= parameters.beam.recovery_tolerance_m
            )
            assert named_recovered.elastic_mast_head_speed_m_s is not None
            assert (
                named_recovered.elastic_mast_head_speed_m_s
                <= parameters.beam.residual_speed_m_s
            )

            environment.set_elastic_mast_diagnostic_load(
                ElasticMastLoadCase(
                    name="r5e-forced-excessive-deflection",
                    brush_contact_force_n=(0.0, 0.0),
                    lateral_tip_force_n=(0.0, 50.0),
                    hose_drag_force_n_m=(0.0, 0.0),
                )
            )
            _step_for_duration(environment, 2.0)
            faulted = environment.observe()
            assert not faulted.elastic_mast_state_valid
            assert environment.faults[-1].code is (
                SimulationFaultCode.ELASTIC_MAST_EXCESSIVE_DEFLECTION
            )
            water = environment.execute_water(
                WaterSetCommand(
                    sequence_id=4,
                    issued_at_s=environment.clock.now_s,
                    enabled=True,
                )
            )
            assert water.status is CommandResultStatus.REJECTED
            assert not environment.observe().water_enabled
    finally:
        environment.close()


def _roll_pitch(
    quaternion_wxyz: tuple[float, float, float, float],
) -> tuple[float, float]:
    w, x, y, z = quaternion_wxyz
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch = asin(max(-1.0, min(1.0, 2.0 * (w * y - z * x))))
    return roll, pitch


def _step_for_duration(environment: GenesisEnvironment, duration_s: float) -> None:
    environment.step(round(duration_s / environment.time_step_s))
