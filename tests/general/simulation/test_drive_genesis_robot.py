"""Fast tests for the developer Genesis robot controls."""

from collections.abc import Callable

from robot_cleaner.contracts.control.manual import (
    DriveTarget,
    ManualInputEvent,
    MastTarget,
    MastVelocityTarget,
)
from robot_cleaner.contracts.control.state import PhysicalMode
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock
from robot_cleaner.simulation.adapters.fake import FakeEnvironment
from scripts.robot.drive_genesis_robot import (
    ViewerKeys,
    _enter_mast_mode,
    _enter_mobility_mode,
    _mobility_runtime,
    _require_mast_velocity,
)


class _FakeViewerEnvironment:
    def __init__(self) -> None:
        self.callback: Callable[[ManualInputEvent], None] | None = None

    def register_manual_viewer_controls(
        self, callback: Callable[[ManualInputEvent], None]
    ) -> None:
        self.callback = callback


def test_viewer_keys_are_buffered_for_the_simulation_loop() -> None:
    environment = _FakeViewerEnvironment()

    with ViewerKeys(environment) as controls:
        assert environment.callback is not None
        environment.callback(ManualInputEvent("w", True))
        environment.callback(ManualInputEvent("w", False))
        assert controls.read_available() == (
            ManualInputEvent("w", True),
            ManualInputEvent("w", False),
        )
        assert controls.read_available() == ()


def test_held_drive_keys_command_full_speed_until_release() -> None:
    assert DriveTarget.from_pressed({"w", "a"}) == DriveTarget(
        linear_mps=0.2,
        angular_radps=0.3,
    )
    assert DriveTarget.from_pressed({"a"}) == DriveTarget(angular_radps=0.3)
    assert DriveTarget.from_pressed(set()) == DriveTarget()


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
