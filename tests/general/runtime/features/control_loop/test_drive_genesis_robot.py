"""Fast tests for the developer Genesis robot controls."""

from collections.abc import Callable
from typing import cast

import pytest
from structlog.testing import capture_logs

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    DriveTarget,
    ManualInputEvent,
    MastTarget,
    MastVelocityTarget,
)
from robot_cleaner.simulation.genesis import GenesisBackend
from robot_cleaner.simulation.infrastructure.fakes.actuators import FakeSimulatorBackend
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot
from scripts.robot.drive_genesis_robot import (
    ViewerKeys,
    _enter_mast_mode,
    _enter_mobility_mode,
    _mobility_runtime,
    _require_mast_velocity,
    run_manual_control_loop,
    run_manual_drive_smoke,
)


class _FakeViewerEnvironment:
    def __init__(self) -> None:
        self.callback: Callable[[ManualInputEvent], None] | None = None

    def register_manual_viewer_controls(
        self, on_event: Callable[[ManualInputEvent], None]
    ) -> None:
        self.callback = on_event


class _SmokeEnvironment:
    """Small simulator-neutral environment for the scripted WASD sequence."""

    time_step_s = 0.01

    def __init__(self) -> None:
        self.clock = FakeSimulationClock()
        self.received_commands: list[DriveVelocityActuatorCommand] = []
        self.position_x_m = 0.0
        self.linear_velocity_mps = 0.0
        self.angular_velocity_radps = 0.0
        self.sequence_id = 0
        self.motion_halt_count = 0
        self.faults: tuple[object, ...] = ()

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        self.received_commands.append(actuator_command)
        self.linear_velocity_mps = actuator_command.linear_velocity_mps
        self.angular_velocity_radps = actuator_command.angular_velocity_radps
        self.step()
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=actuator_command.linear_velocity_mps,
            applied_angular_velocity_radps=actuator_command.angular_velocity_radps,
        )

    def step(self, count: int = 1) -> SimulationRuntimeStateSnapshot:
        self.position_x_m += self.linear_velocity_mps * self.time_step_s * count
        self.clock.advance(self.time_step_s * count)
        self.sequence_id += count
        return self.observe()

    def observe(self) -> SimulationRuntimeStateSnapshot:
        return SimulationRuntimeStateSnapshot(
            sequence_id=self.sequence_id,
            simulation_time_s=self.clock.now_s,
            chassis_position_m=(self.position_x_m, 0.0, 0.0),
            chassis_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
            chassis_velocity=(
                self.linear_velocity_mps,
                0.0,
                0.0,
                0.0,
                0.0,
                self.angular_velocity_radps,
            ),
            joint_positions={},
            joint_limits={},
            contacts={},
            water_enabled=False,
        )

    def halt_motion(self) -> None:
        self.motion_halt_count += 1
        self.linear_velocity_mps = 0.0
        self.angular_velocity_radps = 0.0


def test_viewer_keys_are_buffered_for_the_simulation_loop() -> None:
    simulator_backend = _FakeViewerEnvironment()

    with capture_logs() as logs:
        with ViewerKeys(simulator_backend) as controls:
            assert simulator_backend.callback is not None
            simulator_backend.callback(ManualInputEvent("w", True))
            simulator_backend.callback(ManualInputEvent("w", False))
            assert controls.read_available() == (
                ManualInputEvent("w", True),
                ManualInputEvent("w", False),
            )
            assert controls.read_available() == ()

    assert [entry["event"] for entry in logs] == [
        "simulation.manual_viewer_input_registering",
        "simulation.manual_viewer_input_registered",
        "simulation.manual_viewer_input_waiting_for_first_event",
        "simulation.manual_viewer_input_received",
        "simulation.manual_viewer_input_received",
        "simulation.manual_viewer_input_closed",
    ]
    received = logs[-3:-1]
    assert [(entry["key"], entry["pressed"]) for entry in received] == [
        ("w", True),
        ("w", False),
    ]
    assert logs[-1]["received_event_count"] == 2
    assert logs[-1]["received_any_event"] is True


def test_held_drive_keys_command_full_speed_until_release() -> None:
    assert DriveTarget.from_pressed({"w", "a"}) == DriveTarget(
        linear_mps=0.2,
        angular_radps=0.3,
    )
    assert DriveTarget.from_pressed({"a"}) == DriveTarget(angular_radps=0.3)
    assert DriveTarget.from_pressed(set()) == DriveTarget()


def test_repeated_viewer_hold_is_coalesced_before_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Runtime:
        physical_mode = PhysicalMode.MOBILITY

    class _Controls:
        continuous = True

        def __init__(self) -> None:
            self._batches = iter(
                (
                    (
                        ManualInputEvent("w", True),
                        ManualInputEvent("w", True),
                        ManualInputEvent("w", True),
                        ManualInputEvent("w", False),
                    ),
                    (ManualInputEvent("q", True),),
                )
            )

        def __enter__(self) -> "_Controls":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read_available(self) -> tuple[ManualInputEvent, ...]:
            return next(self._batches)

    class _Environment:
        time_step_s = 0.01

        def __init__(self) -> None:
            self.step_counts: list[int] = []

        def step(self, count: int = 1) -> None:
            self.step_counts.append(count)

        def halt_motion(self) -> None:
            return None

        def close(self) -> None:
            return None

    applied: list[DriveTarget] = []
    simulator_backend = _Environment()

    def mobility_runtime(_simulator_backend: object, _seed: int) -> _Runtime:
        return _Runtime()

    def viewer_keys(_simulator_backend: object) -> _Controls:
        return _Controls()

    def record_drive_target(
        _runtime: object,
        _simulator_backend: object,
        _sequence_id: int,
        target: DriveTarget,
    ) -> None:
        applied.append(target)

    def ignore_arguments(*_args: object) -> None:
        return None

    def ignore_keyword_arguments(**_kwargs: object) -> None:
        return None

    def no_pause(_seconds: float) -> None:
        return None

    monkeypatch.setattr(
        "scripts.robot.drive_genesis_robot._mobility_runtime", mobility_runtime
    )
    monkeypatch.setattr("scripts.robot.drive_genesis_robot.ViewerKeys", viewer_keys)
    monkeypatch.setattr(
        "scripts.robot.drive_genesis_robot._require_drive", record_drive_target
    )
    monkeypatch.setattr("scripts.robot.drive_genesis_robot._stop", ignore_arguments)
    monkeypatch.setattr(
        "scripts.robot.drive_genesis_robot._print_controls", ignore_keyword_arguments
    )
    monkeypatch.setattr(
        "scripts.robot.drive_genesis_robot._print_status", ignore_arguments
    )
    monkeypatch.setattr("scripts.robot.drive_genesis_robot.time.sleep", no_pause)

    with capture_logs() as logs:
        run_manual_control_loop(
            cast(GenesisBackend, simulator_backend), seed=41, viewer_controls=True
        )

    assert applied == [DriveTarget(linear_mps=0.2), DriveTarget()]
    assert simulator_backend.step_counts == [4, 4]
    transition_log = next(
        entry
        for entry in logs
        if entry["event"] == "simulation.manual_drive_transition_applied"
    )
    assert transition_log["drive_linear_mps"] == 0.2
    assert transition_log["reason"] == "coalesced_viewer_input"
    input_log = next(
        entry for entry in logs if entry["event"] == "simulation.manual_input_applied"
    )
    assert input_log["repeated_hold_event_count"] == 2


def test_scripted_manual_smoke_uses_sustained_wasd_and_release_targets() -> None:
    simulator_backend = _SmokeEnvironment()

    result = run_manual_drive_smoke(
        cast(GenesisBackend, simulator_backend),
        seed=41,
        idle_cycles=2,
        straight_cycles=2,
        curved_cycles=2,
        stop_cycles=2,
    )

    targets = [
        (actuator_command.linear_velocity_mps, actuator_command.angular_velocity_radps)
        for actuator_command in simulator_backend.received_commands[:8]
    ]
    assert targets == [
        (0.0, 0.0),
        (0.0, 0.0),
        (0.2, 0.0),
        (0.2, 0.0),
        (0.2, 0.3),
        (0.2, 0.3),
        (0.0, 0.0),
        (0.0, 0.0),
    ]
    assert result.actuator_command_count == 8
    assert result.curved.chassis_position_m[0] > result.initial.chassis_position_m[0]
    assert result.stopped_speed_samples_mps[-1] == 0.0
    assert simulator_backend.motion_halt_count == 1


def test_scripted_manual_smoke_rejects_empty_stages() -> None:
    with pytest.raises(ValueError, match="cycles must be positive"):
        run_manual_drive_smoke(
            cast(GenesisBackend, _SmokeEnvironment()),
            seed=41,
            idle_cycles=0,
        )


def test_opposed_drive_keys_fail_closed_to_zero() -> None:
    assert DriveTarget.from_pressed({"w", "s", "a", "d"}) == DriveTarget()


def test_drive_keys_build_bounded_curved_target() -> None:
    target = DriveTarget()

    for key in "wwwwaaaa":
        target, exit_requested = target.apply(key)
        assert not exit_requested

    assert target == DriveTarget(linear_mps=0.2, angular_radps=0.3)


def test_reverse_straighten_and_stop_controls_are_explicit() -> None:
    target = DriveTarget(linear_mps=0.1, angular_radps=0.2)

    target, _ = target.apply("s")
    target, _ = target.apply("c")
    stopped, exit_requested = target.apply(" ")

    assert target == DriveTarget(linear_mps=0.05, angular_radps=0.0)
    assert stopped == DriveTarget()
    assert not exit_requested


def test_quit_and_escape_request_a_zero_target() -> None:
    moving = DriveTarget(linear_mps=0.2, angular_radps=-0.3)

    assert moving.apply("q") == (DriveTarget(), True)
    assert moving.apply("\x1b") == (DriveTarget(), True)


def test_unknown_key_preserves_target() -> None:
    target = DriveTarget(linear_mps=-0.1, angular_radps=0.1)

    assert target.apply("?") == (target, False)


def test_mast_keys_move_every_axis_in_both_directions() -> None:
    target = MastTarget()

    for key in "jjiiuu":
        target = target.apply(key)
    for key in "lko":
        target = target.apply(key)

    assert target == MastTarget(
        yaw_rad=0.1,
        elevation_rad=0.13,
        extension_m=0.25,
    )


def test_held_mast_keys_command_velocity_and_release_holds() -> None:
    assert MastVelocityTarget.from_pressed({"j", "i", "u"}) == MastVelocityTarget(
        yaw_radps=0.3,
        elevation_radps=0.2,
        extension_mps=0.6,
    )
    assert MastVelocityTarget.from_pressed(set()) == MastVelocityTarget()
    assert (
        MastVelocityTarget.from_pressed({"j", "l", "i", "k", "u", "o"})
        == MastVelocityTarget()
    )


def test_mast_keys_remain_inside_accepted_articulation_limits() -> None:
    maximum = MastTarget()
    minimum = MastTarget()

    for _ in range(100):
        for key in "jiu":
            maximum = maximum.apply(key)
        for key in "lko":
            minimum = minimum.apply(key)

    assert maximum == MastTarget(yaw_rad=1.57, elevation_rad=1.047, extension_m=5.0)
    assert minimum == MastTarget(yaw_rad=-1.57, elevation_rad=0.0, extension_m=0.0)


def test_operating_home_and_mobility_hold_are_distinct_explicit_targets() -> None:
    moved = MastTarget(yaw_rad=0.4, elevation_rad=0.5, extension_m=2.0)

    assert moved.apply("0") == MastTarget()
    assert MastTarget.mobility_hold() == MastTarget(
        yaw_rad=0.0,
        elevation_rad=0.26,
        extension_m=0.0,
    )


def test_mode_switches_stop_drive_and_park_mast_before_mobility() -> None:
    simulator_backend = FakeSimulatorBackend(clock=FakeSimulationClock())
    # The scripted loop needs only the environment surface the fake provides.
    genesis_environment = cast(GenesisBackend, simulator_backend)
    runtime = _mobility_runtime(genesis_environment, seed=41)

    sequence_id, target = _enter_mast_mode(runtime, genesis_environment, sequence_id=0)

    assert sequence_id == 2
    assert target == MastTarget()
    assert runtime.physical_mode is PhysicalMode.MAST_OPERATION
    assert simulator_backend.received_commands[-1].linear_velocity_mps == 0.0
    assert simulator_backend.received_mast_commands[-1].elevation_rad == 0.08

    _require_mast_velocity(
        runtime,
        genesis_environment,
        sequence_id=3,
        target=MastVelocityTarget(yaw_radps=-0.3),
    )
    assert (
        simulator_backend.received_mast_velocity_commands[-1].yaw_velocity_radps == -0.3
    )

    sequence_id = _enter_mobility_mode(runtime, genesis_environment, sequence_id=3)

    assert sequence_id == 4
    assert runtime.physical_mode == PhysicalMode.MOBILITY
    parked = simulator_backend.received_mast_commands[-1]
    assert (parked.yaw_rad, parked.elevation_rad, parked.extension_m) == (
        0.0,
        0.26,
        0.0,
    )
