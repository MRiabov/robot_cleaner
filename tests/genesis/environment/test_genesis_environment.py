"""Headless CPU integration acceptance for the Genesis environment adapter."""

from pathlib import Path

import pytest
from structlog.testing import capture_logs
from typer.testing import CliRunner

from robot_cleaner.contracts.control.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
)
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.results import (
    ActuatorCommandResult,
    CommandResult,
    CommandResultStatus,
)
from robot_cleaner.contracts.control.state import PhysicalMode
from robot_cleaner.orchestration.cli.main import app
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.simulation.environment.contracts import ActuatorId, SensorId
from robot_cleaner.simulation.genesis import GenesisEnvironment, run_fixed_seed_smoke

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]

pytestmark.extend(
    (
        pytest.mark.genesis_case("robot"),
        pytest.mark.genesis_robot_mode("rigid"),
    )
)


def test_fixed_seed_replay_maps_time_state_contacts_and_limits(
    genesis_environment: GenesisEnvironment,
) -> None:
    """Repeated seeded runs produce equivalent simulator-neutral observations."""
    first = run_fixed_seed_smoke(genesis_environment, seed=17, steps=8)
    second = run_fixed_seed_smoke(genesis_environment, seed=17, steps=8)

    assert first.final_observation.simulation_time_s == pytest.approx(
        8 * genesis_environment.time_step_s
    )
    assert second.final_observation.chassis_position_m == pytest.approx(
        first.final_observation.chassis_position_m, abs=1.0e-7
    )
    assert second.final_observation.chassis_velocity == pytest.approx(
        first.final_observation.chassis_velocity, abs=1.0e-7
    )
    assert second.final_observation.joint_positions == pytest.approx(
        first.final_observation.joint_positions, abs=1.0e-7
    )
    assert first.final_observation.joint_limits[ActuatorId.MAST_EXTENSION] == (
        0.0,
        5.0,
    )
    assert set(first.final_observation.contacts) == {
        SensorId.CHASSIS_CONTACT,
        SensorId.STABILIZER_LEFT_CONTACT,
        SensorId.STABILIZER_RIGHT_CONTACT,
        SensorId.WHEEL_FRONT_LEFT_CONTACT,
        SensorId.WHEEL_FRONT_RIGHT_CONTACT,
        SensorId.WHEEL_REAR_LEFT_CONTACT,
        SensorId.WHEEL_REAR_RIGHT_CONTACT,
    }
    assert second.final_observation.contacts == first.final_observation.contacts
    # The smoke replay never deploys the deliberately abstract P0 support proxies.
    # A false reading here is the expected retracted-state observation, not a failed
    # model contract or evidence about physical support capacity.
    assert not first.final_observation.contacts[SensorId.CHASSIS_CONTACT]
    assert not first.final_observation.contacts[SensorId.STABILIZER_LEFT_CONTACT]
    assert not first.final_observation.contacts[SensorId.STABILIZER_RIGHT_CONTACT]
    assert first.faults == second.faults == ()


def test_runtime_kernel_executes_bounded_drive_against_genesis(
    genesis_environment: GenesisEnvironment,
) -> None:
    """The runtime reaches Genesis through the simulator-neutral environment protocol."""
    genesis_environment.reset(seed=23)
    runtime = RuntimeController(
        environment=genesis_environment,
        clock=genesis_environment.clock,
        safety_inputs=SafetyInputs(observed_at_s=genesis_environment.clock.now_s),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()

    result = runtime.execute_drive(
        DriveVelocityCommand(
            sequence_id=1,
            issued_at_s=genesis_environment.clock.now_s,
            linear_velocity_mps=0.1,
            angular_velocity_radps=0.0,
        )
    )

    assert isinstance(result, CommandResult)
    assert result.completed_at_s == pytest.approx(genesis_environment.time_step_s)
    assert genesis_environment.observe().simulation_time_s == pytest.approx(
        genesis_environment.time_step_s
    )


def test_aggregate_mast_extension_distributes_across_physical_stages(
    genesis_environment: GenesisEnvironment,
) -> None:
    """The stable extension actuator reports total nested-stage travel."""
    genesis_environment.reset(seed=27)
    result = genesis_environment.execute_mast(
        MastPositionCommand(
            sequence_id=1,
            issued_at_s=genesis_environment.clock.now_s,
            yaw_rad=0.0,
            elevation_rad=0.0,
            extension_m=2.0,
        )
    )

    assert result.status is CommandResultStatus.SUCCEEDED
    assert genesis_environment.observe().joint_positions[
        ActuatorId.MAST_EXTENSION
    ] == pytest.approx(2.0, abs=0.01)


def test_joint_limit_failure_maps_to_typed_result_and_fault(
    genesis_environment: GenesisEnvironment,
) -> None:
    """Genesis-specific command failure does not leak as an untyped exception."""
    genesis_environment.reset(seed=29)
    runtime = RuntimeController(
        environment=genesis_environment,
        clock=genesis_environment.clock,
        safety_inputs=SafetyInputs(
            observed_at_s=genesis_environment.clock.now_s,
            mast_head_mobility_safe=True,
            stabilizers_retracted=True,
        ),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(
        SafetyInputs(
            observed_at_s=genesis_environment.clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=60.0,
            right_support_load_n=60.0,
        )
    )
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
    with capture_logs() as logs:
        result = runtime.execute_mast(
            MastPositionCommand(
                sequence_id=1,
                issued_at_s=genesis_environment.clock.now_s,
                yaw_rad=0.0,
                elevation_rad=0.0,
                extension_m=6.0,
            )
        )

    assert isinstance(result, ActuatorCommandResult)
    assert result.status is CommandResultStatus.REJECTED
    assert result.failure_reason == "JOINT_LIMIT"
    assert genesis_environment.faults[-1].semantic_id is ActuatorId.MAST_EXTENSION
    assert next(
        event for event in logs if event["event"] == "simulation.command_rejected"
    ) == {
        "event": "simulation.command_rejected",
        "command_sequence_id": 1,
        "fault_code": "JOINT_LIMIT",
        "semantic_id": "mast.extension",
        "simulation_time_s": 0.0,
        "detail": "target 6.0 outside [0.0, 5.0]",
        "log_level": "warning",
    }


def test_genesis_cli_writes_runtime_event_artifact(tmp_path: Path) -> None:
    """The delivered demonstration runs the runtime lifecycle against Genesis."""
    events_path = tmp_path / "genesis-events.jsonl"
    result = CliRunner().invoke(
        app,
        [
            "--logs-dir",
            str(tmp_path / "logs"),
            "genesis-demo",
            "--seed",
            "37",
            "--steps",
            "4",
            "--events-path",
            str(events_path),
        ],
    )

    assert result.exit_code == 0
    assert "completed 4 Genesis CPU steps" in result.stdout
    assert len(events_path.read_text(encoding="utf-8").splitlines()) == 8
    application_log = tmp_path / "logs" / "application.jsonl"
    assert "simulation.environment_ready" in application_log.read_text(encoding="utf-8")
