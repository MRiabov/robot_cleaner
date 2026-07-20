"""Fast tests for the developer Genesis robot controls."""

from collections.abc import Callable

import pytest
from structlog.testing import capture_logs

from robot_cleaner.contracts.control.commands import DriveVelocityCommand
from robot_cleaner.contracts.control.manual import (
    DriveTarget,
    ManualInputEvent,
    MastTarget,
    MastVelocityTarget,
)
from robot_cleaner.contracts.control.results import CommandResult
from robot_cleaner.contracts.control.state import PhysicalMode
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock
from robot_cleaner.simulation.adapters.fake import FakeEnvironment
from robot_cleaner.simulation.environment.contracts import SimulationObservation
from scripts.robot.drive_genesis_robot import (
    RawTerminal,
    ViewerKeys,
    _enter_mast_mode,
    _enter_mobility_mode,
    _mobility_runtime,
    _require_mast_velocity,
    control_environment,
    run_manual_drive_smoke,
)


class _FakeViewerEnvironment:
    def __init__(self) -> None:
        self.callback: Callable[[ManualInputEvent], None] | None = None

    def register_manual_viewer_controls(
        self, callback: Callable[[ManualInputEvent], None]
    ) -> None:
        self.callback = callback


class _SmokeEnvironment:
    """Small simulator-neutral environment for the scripted WASD sequence."""

    time_step_s = 0.01

    def __init__(self) -> None:
        self.clock = FakeSimulationClock()
        self.received_commands: list[DriveVelocityCommand] = []
        self.position_x_m = 0.0
        self.linear_velocity_mps = 0.0
        self.angular_velocity_radps = 0.0
        self.sequence_id = 0
        self.motion_halt_count = 0
        self.faults: tuple[object, ...] = ()

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        self.received_commands.append(command)
        self.linear_velocity_mps = command.linear_velocity_mps
        self.angular_velocity_radps = command.angular_velocity_radps
        self.step()
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )

    def step(self, count: int = 1) -> SimulationObservation:
        self.position_x_m += self.linear_velocity_mps * self.time_step_s * count
        self.clock.advance(self.time_step_s * count)
        self.sequence_id += count
        return self.observe()

    def observe(self) -> SimulationObservation:
        return SimulationObservation(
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
    environment = _FakeViewerEnvironment()

    with capture_logs() as logs:
        with ViewerKeys(environment) as controls:
            assert environment.callback is not None
            environment.callback(ManualInputEvent("w", True))
            environment.callback(ManualInputEvent("w", False))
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


def test_raw_terminal_captures_buffered_keys_without_blocking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Stream:
        def isatty(self) -> bool:
            return True

        def fileno(self) -> int:
            return 17

    monkeypatch.setattr(
        "scripts.drive_genesis_robot.termios.tcgetattr", lambda _fd: [object()]
    )
    monkeypatch.setattr(
        "scripts.drive_genesis_robot.termios.tcsetattr", lambda *_args: None
    )
    monkeypatch.setattr("scripts.drive_genesis_robot.tty.setcbreak", lambda _fd: None)
    monkeypatch.setattr(
        "scripts.drive_genesis_robot.select.select",
        lambda *_args: ([17], [], []),
    )
    monkeypatch.setattr("scripts.drive_genesis_robot.os.read", lambda *_args: b"wa")

    with capture_logs() as logs:
        with RawTerminal(_Stream()) as controls:  # type: ignore[arg-type]
            assert controls.read_available() == (
                ManualInputEvent("w", True),
                ManualInputEvent("a", True),
            )

    assert [entry["event"] for entry in logs] == [
        "simulation.manual_terminal_input_registered",
        "simulation.manual_terminal_input_received",
        "simulation.manual_terminal_input_closed",
    ]
    assert logs[1]["keys"] == ("w", "a")
    assert logs[-1]["received_event_count"] == 2


def test_held_drive_keys_command_full_speed_until_release() -> None:
    assert DriveTarget.from_pressed({"w", "a"}) == DriveTarget(
        linear_mps=0.2,
        angular_radps=0.3,
    )
    assert DriveTarget.from_pressed({"a"}) == DriveTarget(angular_radps=0.3)
    assert DriveTarget.from_pressed(set()) == DriveTarget()


def test_viewer_tap_is_applied_before_a_coalesced_release(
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
    environment = _Environment()
    monkeypatch.setattr(
        "scripts.drive_genesis_robot._mobility_runtime",
        lambda _environment, _seed: _Runtime(),
    )
    monkeypatch.setattr(
        "scripts.drive_genesis_robot.ViewerKeys", lambda _environment: _Controls()
    )
    monkeypatch.setattr(
        "scripts.drive_genesis_robot._require_drive",
        lambda _runtime, _environment, _sequence_id, target: applied.append(target),
    )
    monkeypatch.setattr("scripts.drive_genesis_robot._stop", lambda *_args: None)
    monkeypatch.setattr(
        "scripts.drive_genesis_robot._print_controls", lambda **_kwargs: None
    )
    monkeypatch.setattr(
        "scripts.drive_genesis_robot._print_status", lambda *_args: None
    )
    monkeypatch.setattr("scripts.drive_genesis_robot.time.sleep", lambda _seconds: None)

    with capture_logs() as logs:
        control_environment(  # type: ignore[arg-type]
            environment, seed=41, viewer_controls=True
        )

    assert applied == [DriveTarget(linear_mps=0.2), DriveTarget()]
    assert environment.step_counts == [4, 4]
    transition_log = next(
        entry
        for entry in logs
        if entry["event"] == "simulation.manual_drive_transition_applied"
    )
    assert transition_log["drive_linear_mps"] == 0.2
    assert transition_log["reason"] == "coalesced_viewer_input"


def test_scripted_manual_smoke_uses_sustained_wasd_and_release_targets() -> None:
    environment = _SmokeEnvironment()

    result = run_manual_drive_smoke(
        environment,  # type: ignore[arg-type]
        seed=41,
        idle_cycles=2,
        straight_cycles=2,
        curved_cycles=2,
        stop_cycles=2,
    )

    targets = [
        (command.linear_velocity_mps, command.angular_velocity_radps)
        for command in environment.received_commands[:8]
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
    assert result.command_count == 8
    assert result.curved.chassis_position_m[0] > result.initial.chassis_position_m[0]
    assert result.stopped_speed_samples_mps[-1] == 0.0
    assert environment.motion_halt_count == 1


def test_scripted_manual_smoke_rejects_empty_stages() -> None:
    with pytest.raises(ValueError, match="cycles must be positive"):
        run_manual_drive_smoke(  # type: ignore[arg-type]
            _SmokeEnvironment(), seed=41, idle_cycles=0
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

    assert maximum == MastTarget(yaw_rad=1.57, elevation_rad=0.61, extension_m=5.0)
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
    environment = FakeEnvironment(clock=FakeSimulationClock())
    runtime = _mobility_runtime(environment, seed=41)  # type: ignore[arg-type]

    sequence_id, target = _enter_mast_mode(  # type: ignore[arg-type]
        runtime, environment, sequence_id=0
    )

    assert sequence_id == 2
    assert target == MastTarget()
    assert runtime.physical_mode is PhysicalMode.MAST_OPERATION
    assert environment.received_commands[-1].linear_velocity_mps == 0.0
    assert environment.received_mast_commands[-1].elevation_rad == 0.08

    _require_mast_velocity(
        runtime,
        environment,  # type: ignore[arg-type]
        sequence_id=3,
        target=MastVelocityTarget(yaw_radps=-0.3),
    )
    assert environment.received_mast_velocity_commands[-1].yaw_velocity_radps == -0.3

    sequence_id = _enter_mobility_mode(  # type: ignore[arg-type]
        runtime, environment, sequence_id=3
    )

    assert sequence_id == 4
    assert runtime.physical_mode is PhysicalMode.MOBILITY
    parked = environment.received_mast_commands[-1]
    assert (parked.yaw_rad, parked.elevation_rad, parked.extension_m) == (
        0.0,
        0.26,
        0.0,
    )
