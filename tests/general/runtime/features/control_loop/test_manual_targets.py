"""The held-key targets: the manual vocabulary as pure arithmetic."""

from __future__ import annotations

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MastVelocityTarget,
)


def test_the_letter_keys_move_the_mast_axes() -> None:
    assert MastVelocityTarget.from_pressed({"i"}).elevation_radps > 0.0
    assert MastVelocityTarget.from_pressed({"k"}).elevation_radps < 0.0
    assert MastVelocityTarget.from_pressed({"j"}).yaw_radps > 0.0
    assert MastVelocityTarget.from_pressed({"l"}).yaw_radps < 0.0
    assert MastVelocityTarget.from_pressed({"u"}).extension_mps > 0.0
    assert MastVelocityTarget.from_pressed({"o"}).extension_mps < 0.0


def test_the_drive_keys_do_not_mean_a_joint() -> None:
    """WASD and Space/control move the brush through space, not an actuator."""
    for key in ("w", "s", "a", "d", " ", "control"):
        assert MastVelocityTarget.from_pressed({key}) == MastVelocityTarget()


def test_opposed_keys_hold_the_mast_still() -> None:
    assert MastVelocityTarget.from_pressed({"i", "k"}) == MastVelocityTarget()
    assert MastVelocityTarget.from_pressed({"j", "l"}) == MastVelocityTarget()
    assert MastVelocityTarget.from_pressed({"u", "o"}) == MastVelocityTarget()
