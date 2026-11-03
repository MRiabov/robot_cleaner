"""The held-key targets: the manual vocabulary as pure arithmetic."""

from __future__ import annotations

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
    MastVelocityTarget,
)


def test_the_drive_keys_jog_the_mast_axes() -> None:
    """Mobility and mast operation are exclusive, so WASD reaches the mast."""
    assert MastVelocityTarget.from_pressed({"w"}).elevation_radps > 0.0
    assert MastVelocityTarget.from_pressed({"s"}).elevation_radps < 0.0
    assert MastVelocityTarget.from_pressed({"a"}).yaw_radps > 0.0
    assert MastVelocityTarget.from_pressed({"d"}).yaw_radps < 0.0
    assert MastVelocityTarget.from_pressed({" "}).extension_mps > 0.0
    assert MastVelocityTarget.from_pressed({"control"}).extension_mps < 0.0


def test_the_telescope_is_space_up_and_control_down() -> None:
    assert MastVelocityTarget.from_pressed({" "}) == MastVelocityTarget(
        extension_mps=MAXIMUM_MAST_EXTENSION_MPS
    )
    assert MastVelocityTarget.from_pressed({"control"}) == MastVelocityTarget(
        extension_mps=-MAXIMUM_MAST_EXTENSION_MPS
    )


def test_the_letter_keys_stay_aliases_for_the_mast_axes() -> None:
    assert MastVelocityTarget.from_pressed({"i"}) == MastVelocityTarget(
        elevation_radps=MAXIMUM_MAST_ELEVATION_RADPS
    )
    assert MastVelocityTarget.from_pressed({"j"}) == MastVelocityTarget(
        yaw_radps=MAXIMUM_MAST_YAW_RADPS
    )
    assert MastVelocityTarget.from_pressed({"u"}) == MastVelocityTarget(
        extension_mps=MAXIMUM_MAST_EXTENSION_MPS
    )


def test_opposed_keys_hold_the_mast_still() -> None:
    assert MastVelocityTarget.from_pressed({"w", "s"}) == MastVelocityTarget()
    assert MastVelocityTarget.from_pressed({"a", "d"}) == MastVelocityTarget()
    assert MastVelocityTarget.from_pressed({" ", "control"}) == MastVelocityTarget()
    # A drive key and its letter alias are the same axis, not two: holding both
    # is still one positive jog rather than a cancel.
    assert MastVelocityTarget.from_pressed({"w", "i"}) == MastVelocityTarget(
        elevation_radps=MAXIMUM_MAST_ELEVATION_RADPS
    )
