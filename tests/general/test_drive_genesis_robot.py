"""Fast tests for the developer Genesis driving controls."""

from scripts.drive_genesis_robot import DriveTarget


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
