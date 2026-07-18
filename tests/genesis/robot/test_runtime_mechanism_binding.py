"""Real-Genesis acceptance for R5 runtime binding to R2-R4 mechanisms."""

from collections.abc import Iterator
from contextlib import ExitStack
from math import atan2, dist, hypot
from unittest.mock import patch

import pytest
from genesis.engine.entities.rigid_entity.rigid_entity import RigidEntity

from robot_cleaner.contracts.control.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
)
from robot_cleaner.contracts.control.faults import RuntimeFault, RuntimeFaultCode
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.simulation.environment.contracts import ActuatorId
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode
from scripts.robot.drive_genesis_robot import run_manual_drive_smoke

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.fixture
def visual_environment(
    genesis_environment: GenesisEnvironment,
) -> Iterator[GenesisEnvironment]:
    genesis_environment.reset(41)
    yield genesis_environment


@pytest.fixture(scope="module")
def contact_environment() -> Iterator[GenesisEnvironment]:
    environment = GenesisEnvironment(
        seed=41,
        solver_substeps=5,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        include_r4_contact_fixture=True,
    )
    yield environment
    environment.close()


def test_runtime_drive_persists_wheel_targets_and_physically_stops(
    visual_environment: GenesisEnvironment,
) -> None:
    runtime = _mobility_runtime(visual_environment)
    start = visual_environment.observe()

    with _forbid_post_reset_state_writes():
        result = runtime.execute_drive(_drive(1, runtime.clock.now_s, 0.20, 0.0))
        _step_for_duration(visual_environment, 2.0)
        release = visual_environment.observe()
        runtime.update_safety_inputs(SafetyInputs(observed_at_s=runtime.clock.now_s))
        stop = runtime.execute_drive(_drive(2, runtime.clock.now_s, 0.0, 0.0))
        _step_for_duration(visual_environment, 1.0)
    settled = visual_environment.observe()

    assert isinstance(result, CommandResult)
    assert isinstance(stop, CommandResult)
    assert 0.25 <= release.chassis_position_m[0] - start.chassis_position_m[0] <= 0.55
    assert abs(release.chassis_position_m[1] - start.chassis_position_m[1]) < 0.05
    assert hypot(*settled.chassis_velocity[:2]) < 0.02
    assert visual_environment.desired_wheel_targets_rad_s == (0.0, 0.0, 0.0, 0.0)


def test_runtime_accepts_sustained_repeated_manual_drive_commands(
    visual_environment: GenesisEnvironment,
) -> None:
    _step_for_duration(visual_environment, 4.0)

    with _forbid_post_reset_state_writes():
        result = run_manual_drive_smoke(
            visual_environment,
            seed=41,
            idle_cycles=180,
            straight_cycles=20,
            curved_cycles=20,
            stop_cycles=40,
        )

    assert result.command_count == 260
    assert result.curved.chassis_position_m[0] > result.initial.chassis_position_m[0]
    assert result.stopped_speed_samples_mps[-1] < 0.02
    assert visual_environment.faults == ()


@pytest.mark.parametrize(
    ("linear", "angular", "longitudinal_bounds", "yaw_bounds"),
    (
        (-0.20, 0.0, (-0.55, -0.25), (-0.10, 0.10)),
        (0.15, 0.30, (0.15, 0.50), (0.34, 0.85)),
        (0.15, -0.30, (0.15, 0.50), (-0.85, -0.34)),
    ),
)
def test_runtime_reproduces_reverse_and_curved_r2_cases(
    visual_environment: GenesisEnvironment,
    linear: float,
    angular: float,
    longitudinal_bounds: tuple[float, float],
    yaw_bounds: tuple[float, float],
) -> None:
    runtime = _mobility_runtime(visual_environment)
    start = visual_environment.observe()

    with _forbid_post_reset_state_writes():
        runtime.execute_drive(_drive(1, runtime.clock.now_s, linear, angular))
        _step_for_duration(visual_environment, 2.0)
        runtime.update_safety_inputs(SafetyInputs(observed_at_s=runtime.clock.now_s))
        runtime.execute_drive(_drive(2, runtime.clock.now_s, 0.0, 0.0))
        release = visual_environment.observe()
        settled_speeds_mps: list[float] = []
        for _ in range(round(1.0 / visual_environment.time_step_s)):
            observation = visual_environment.step()
            settled_speeds_mps.append(hypot(*observation.chassis_velocity[:2]))
    settled = visual_environment.observe()

    displacement = settled.chassis_position_m[0] - start.chassis_position_m[0]
    yaw_change = _yaw(settled.chassis_quaternion_wxyz) - _yaw(
        start.chassis_quaternion_wxyz
    )
    assert longitudinal_bounds[0] <= displacement <= longitudinal_bounds[1]
    assert yaw_bounds[0] <= yaw_change <= yaw_bounds[1]
    post_release_travel_m = hypot(
        settled.chassis_position_m[0] - release.chassis_position_m[0],
        settled.chassis_position_m[1] - release.chassis_position_m[1],
    )
    assert min(settled_speeds_mps) < 0.02
    assert post_release_travel_m < 0.10


@pytest.mark.genesis_qualification(
    reason="the full runtime mast out-and-return episode exceeds 30 seconds"
)
def test_runtime_mast_uses_multistep_servos_and_deployed_stabilizers(
    visual_environment: GenesisEnvironment,
) -> None:
    runtime = _mast_runtime(visual_environment)
    start_sequence = visual_environment.observe().sequence_id

    with _forbid_post_reset_state_writes():
        result = runtime.execute_mast(
            MastPositionCommand(
                sequence_id=1,
                issued_at_s=runtime.clock.now_s,
                yaw_rad=0.60,
                elevation_rad=0.30,
                extension_m=5.00,
            )
        )
        observation = visual_environment.observe()
        runtime.update_safety_inputs(_loaded_supports(runtime.clock.now_s))
        returned = runtime.execute_mast(
            MastPositionCommand(
                sequence_id=2,
                issued_at_s=runtime.clock.now_s,
                yaw_rad=0.0,
                elevation_rad=0.26,
                extension_m=0.0,
            )
        )
        mobility_hold = visual_environment.observe()
        assert isinstance(returned, ActuatorCommandResult)
        assert returned.status is CommandResultStatus.SUCCEEDED
        if runtime.workflow_state is not WorkflowState.PAUSED:
            runtime.pause()
        _step_for_duration(visual_environment, 0.5)
    held = visual_environment.observe()

    assert isinstance(result, ActuatorCommandResult)
    assert result.status.value == "SUCCEEDED"
    assert observation.sequence_id - start_sequence >= 100
    assert observation.joint_positions[ActuatorId.MAST_YAW] == pytest.approx(
        0.60, abs=0.01
    )
    assert observation.joint_positions[ActuatorId.MAST_ELEVATION] == pytest.approx(
        0.30, abs=0.01
    )
    assert observation.joint_positions[ActuatorId.MAST_EXTENSION] == pytest.approx(
        5.00, abs=0.01
    )
    assert observation.joint_positions[ActuatorId.STABILIZER_LEFT] == pytest.approx(
        0.285, abs=0.005
    )
    assert observation.joint_positions[ActuatorId.STABILIZER_RIGHT] == pytest.approx(
        0.285, abs=0.005
    )
    assert mobility_hold.joint_positions[ActuatorId.MAST_YAW] == pytest.approx(
        0.0, abs=0.01
    )
    assert mobility_hold.joint_positions[ActuatorId.MAST_ELEVATION] == pytest.approx(
        0.26, abs=0.01
    )
    assert mobility_hold.joint_positions[ActuatorId.MAST_EXTENSION] == pytest.approx(
        0.0, abs=0.01
    )
    assert mobility_hold.joint_positions[ActuatorId.STABILIZER_LEFT] == pytest.approx(
        0.0, abs=0.005
    )
    assert mobility_hold.joint_positions[ActuatorId.STABILIZER_RIGHT] == pytest.approx(
        0.0, abs=0.005
    )
    for actuator in (
        ActuatorId.MAST_YAW,
        ActuatorId.MAST_ELEVATION,
        ActuatorId.MAST_EXTENSION,
        ActuatorId.STABILIZER_LEFT,
        ActuatorId.STABILIZER_RIGHT,
    ):
        assert held.joint_positions[actuator] == pytest.approx(
            mobility_hold.joint_positions[actuator], abs=0.005
        )
    assert observation.brush_capability_mode is BrushCapabilityMode.VISUAL_ONLY
    assert observation.brush_revision == "m3-r4-pbd-brush-v1"
    assert visual_environment.drive_controller_revision == "m3-r2-wheel-v2"
    assert (
        visual_environment.articulation_controller_revision == "m3-r3-articulation-v8"
    )


def test_runtime_mast_velocity_crosses_old_waypoint_without_timeout_and_holds(
    visual_environment: GenesisEnvironment,
) -> None:
    """Held manual yaw is persistent motion, not chained settle commands."""
    runtime = _mast_runtime(visual_environment)
    runtime.execute_mast(
        MastPositionCommand(
            sequence_id=1,
            issued_at_s=runtime.clock.now_s,
            yaw_rad=0.0,
            elevation_rad=0.08,
            extension_m=0.0,
        )
    )

    with _forbid_post_reset_state_writes():
        for sequence_id in range(2, 62):
            runtime.update_safety_inputs(_loaded_supports(runtime.clock.now_s))
            result = runtime.execute_mast_velocity(
                MastVelocityCommand(
                    sequence_id=sequence_id,
                    issued_at_s=runtime.clock.now_s,
                    yaw_velocity_radps=-0.3,
                    elevation_velocity_radps=0.0,
                    extension_velocity_mps=0.0,
                )
            )
            assert isinstance(result, ActuatorCommandResult)
            assert result.status is CommandResultStatus.SUCCEEDED
            visual_environment.step(4)
        runtime.update_safety_inputs(_loaded_supports(runtime.clock.now_s))
        hold = runtime.execute_mast_velocity(
            MastVelocityCommand(
                sequence_id=62,
                issued_at_s=runtime.clock.now_s,
                yaw_velocity_radps=0.0,
                elevation_velocity_radps=0.0,
                extension_velocity_mps=0.0,
            )
        )
        _step_for_duration(visual_environment, 0.5)
    observation = visual_environment.observe()

    assert isinstance(hold, ActuatorCommandResult)
    assert hold.status is CommandResultStatus.SUCCEEDED
    assert observation.joint_positions[ActuatorId.MAST_YAW] == pytest.approx(
        -0.9, abs=0.03
    )
    assert not runtime.motion_active
    assert visual_environment.faults == ()


def test_runtime_drive_above_r2_actuator_limit_fails_stopped(
    visual_environment: GenesisEnvironment,
) -> None:
    runtime = _mobility_runtime(visual_environment)

    result = runtime.execute_drive(_drive(1, runtime.clock.now_s, 0.50, 0.0))

    assert isinstance(result, CommandResult)
    assert result.status is CommandResultStatus.REJECTED
    assert result.failure_reason == "ACTUATOR_LIMIT"
    assert runtime.motion_active is False
    assert visual_environment.desired_wheel_targets_rad_s == (0.0, 0.0, 0.0, 0.0)


@pytest.mark.parametrize("safe_action", ("pause", "watchdog", "fault", "e_stop"))
def test_runtime_safe_actions_zero_wheels_and_reach_measured_stop(
    visual_environment: GenesisEnvironment,
    safe_action: str,
) -> None:
    runtime = _mobility_runtime(visual_environment)
    runtime.execute_drive(_drive(1, runtime.clock.now_s, 0.20, 0.0))
    _step_for_duration(visual_environment, 0.6 if safe_action == "watchdog" else 0.2)

    if safe_action == "pause":
        runtime.pause()
    elif safe_action == "watchdog":
        assert runtime.check_watchdog()
    elif safe_action == "fault":
        runtime.raise_fault(
            RuntimeFault(
                code=RuntimeFaultCode.SIMULATED_FAULT,
                occurred_at_s=runtime.clock.now_s,
            )
        )
    else:
        runtime.activate_e_stop()

    assert visual_environment.desired_wheel_targets_rad_s == (0.0, 0.0, 0.0, 0.0)
    release = visual_environment.observe()
    settled_speeds_mps: list[float] = []
    for _ in range(round(1.0 / visual_environment.time_step_s)):
        observation = visual_environment.step()
        settled_speeds_mps.append(hypot(*observation.chassis_velocity[:2]))
    observation = visual_environment.observe()
    post_stop_travel_m = hypot(
        observation.chassis_position_m[0] - release.chassis_position_m[0],
        observation.chassis_position_m[1] - release.chassis_position_m[1],
    )
    assert min(settled_speeds_mps) < 0.02
    assert post_stop_travel_m < 0.10
    if safe_action in {"pause", "watchdog"}:
        assert runtime.workflow_state is WorkflowState.PAUSED


@pytest.mark.genesis_qualification(
    reason="PBD solver bounds are incompatible with the spatial rigid-scene atlas"
)
def test_runtime_soft_contact_reproduces_r4_compression_and_recovery(
    contact_environment: GenesisEnvironment,
) -> None:
    runtime = _mast_runtime(contact_environment)
    rest = contact_environment.observe()

    with _forbid_post_reset_state_writes():
        contact = runtime.execute_mast(
            MastPositionCommand(
                sequence_id=1,
                issued_at_s=runtime.clock.now_s,
                yaw_rad=0.0,
                elevation_rad=contact_environment.brush_parameters.contact_elevation_rad,
                extension_m=0.0,
            )
        )
        approach = contact_environment.observe()
        _step_for_duration(contact_environment, 0.5)
        compressed = contact_environment.observe()
        runtime.update_safety_inputs(_loaded_supports(runtime.clock.now_s))
        retreat = runtime.execute_mast(
            MastPositionCommand(
                sequence_id=2,
                issued_at_s=runtime.clock.now_s,
                yaw_rad=0.0,
                elevation_rad=0.08,
                extension_m=0.0,
            )
        )
        _step_for_duration(contact_environment, 1.0)
    recovered = contact_environment.observe()

    assert isinstance(contact, ActuatorCommandResult)
    assert isinstance(retreat, ActuatorCommandResult)
    assert rest.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
    assert rest.brush_revision == "m3-r4-pbd-brush-v1"
    assert contact_environment.brush_particle_count == 76
    assert rest.brush_compression_m == pytest.approx(0.0, abs=1.0e-6)
    assert compressed.brush_compression_m is not None
    assert 0.002 <= compressed.brush_compression_m <= 0.020
    assert recovered.brush_compression_m == pytest.approx(0.0, abs=0.002)
    assert approach.elastic_mast_deflection_m is not None
    assert compressed.elastic_mast_deflection_m is not None
    assert recovered.elastic_mast_deflection_m is not None
    assert rest.elastic_mast_deflection_m is not None
    assert (
        dist(
            compressed.elastic_mast_deflection_m,
            approach.elastic_mast_deflection_m,
        )
        > 1.0e-6
    )
    assert (
        dist(
            recovered.elastic_mast_deflection_m,
            rest.elastic_mast_deflection_m,
        )
        <= 0.010
    )
    assert compressed.elastic_mast_state_valid
    assert recovered.elastic_mast_state_valid
    assert contact_environment.faults == ()


def _step_for_duration(environment: GenesisEnvironment, duration_s: float) -> None:
    environment.step(round(duration_s / environment.time_step_s))


def _mobility_runtime(environment: GenesisEnvironment) -> RuntimeController:
    environment.reset(seed=41)
    runtime = RuntimeController(
        environment=environment,
        clock=environment.clock,
        safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _mast_runtime(environment: GenesisEnvironment) -> RuntimeController:
    runtime = _mobility_runtime(environment)
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(_loaded_supports(runtime.clock.now_s))
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
    return runtime


def _loaded_supports(observed_at_s: float) -> SafetyInputs:
    return SafetyInputs(
        observed_at_s=observed_at_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=60.0,
        right_support_load_n=60.0,
    )


def _drive(
    sequence_id: int, issued_at_s: float, linear: float, angular: float
) -> DriveVelocityCommand:
    return DriveVelocityCommand(
        sequence_id=sequence_id,
        issued_at_s=issued_at_s,
        linear_velocity_mps=linear,
        angular_velocity_radps=angular,
    )


def _yaw(orientation_wxyz: tuple[float, float, float, float]) -> float:
    w, x, y, z = orientation_wxyz
    return atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def _forbid_post_reset_state_writes() -> ExitStack:
    guards = ExitStack()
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
                    f"forbidden post-reset state write: {method_name}"
                ),
            )
        )
    return guards
