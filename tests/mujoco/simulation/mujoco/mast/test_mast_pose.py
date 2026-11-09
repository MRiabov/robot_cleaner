"""PHY-010: the mast lead belongs to the push that made it.

The lead is a prediction of where the arm would be, so a released or reversed
axis that had reached the lead is re-based onto the measurement at that step. A
lead short of the bound is tracking lag, and the ordinary ramp already returns
it, so a mid-stroke retarget keeps the contact its setpoint asks for.
"""

import pytest

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_MAST_EXTENSION_MPS,
)
from robot_cleaner.simulation.hardware_definition.kinematics import (
    MAST_LEAD_EXTENSION_M,
)
from robot_cleaner.simulation.mujoco.models import (
    CONTROL_TICK_S,
    MastPose,
)

MEASURED = (0.0, 0.0, 0.5)
EXTENSION_STEP_M = MAXIMUM_MAST_EXTENSION_MPS * CONTROL_TICK_S


def _pushed_to_the_lead() -> MastPose:
    pose = MastPose.at(MEASURED)
    pose.install_velocity((0.0, 0.0, MAXIMUM_MAST_EXTENSION_MPS))
    for _ in range(40):
        pose.advance(MEASURED)
    assert pose.applied[2] == pytest.approx(MEASURED[2] + MAST_LEAD_EXTENSION_M)
    return pose


def test_a_released_axis_at_its_lead_drops_the_press_in_one_tick() -> None:
    pose = _pushed_to_the_lead()

    pose.install_velocity((0.0, 0.0, 0.0))
    assert pose.advance(MEASURED)[2] == pytest.approx(MEASURED[2])

    # The target restarts from the joints, so the position servo is no longer
    # commanded to press and the lead is not left as a wound-up spring.
    assert pose.target[2] == pytest.approx(MEASURED[2])
    assert pose.push == (0, 0, 0)


def test_a_released_axis_short_of_its_lead_keeps_its_tracking_lag() -> None:
    pose = MastPose.at(MEASURED)
    pose.install_velocity((0.0, 0.0, MAXIMUM_MAST_EXTENSION_MPS))
    pose.advance(MEASURED)

    pose.install_velocity((0.0, 0.0, 0.0))
    assert pose.advance(MEASURED)[2] == pytest.approx(MEASURED[2] + EXTENSION_STEP_M)


def test_a_reversed_axis_at_its_lead_moves_from_the_next_tick() -> None:
    pose = _pushed_to_the_lead()

    pose.install_velocity((0.0, 0.0, -MAXIMUM_MAST_EXTENSION_MPS))
    assert pose.advance(MEASURED)[2] == pytest.approx(MEASURED[2] - EXTENSION_STEP_M)


def test_a_reversed_pose_command_rebases_at_the_lead_but_keeps_its_target() -> None:
    pose = MastPose.at(MEASURED)
    pose.install_position((0.0, 0.0, 5.0))
    for _ in range(40):
        pose.advance(MEASURED)
    assert pose.applied[2] == pytest.approx(MEASURED[2] + MAST_LEAD_EXTENSION_M)

    pose.install_position((0.0, 0.0, 0.4))
    assert pose.advance(MEASURED)[2] == pytest.approx(MEASURED[2] - EXTENSION_STEP_M)
    assert pose.target[2] == pytest.approx(0.4)


def test_a_mid_stroke_retarget_below_the_lead_keeps_the_contact() -> None:
    pose = MastPose.at(MEASURED)
    pose.install_position((0.0, 0.0, 0.52))
    pose.advance(MEASURED)

    pose.install_position((0.0, 0.0, 0.502))
    pose.advance(MEASURED)

    # The setpoint still asks for contact, so the applied pose is not rebased
    # onto the joints and the cleaning preload survives the turn.
    assert pose.applied[2] == pytest.approx(0.502)


def test_a_held_pose_does_not_follow_a_falling_measurement() -> None:
    pose = MastPose.at(MEASURED)
    pose.install_position(MEASURED)

    for sagged in (0.499, 0.495, 0.490, 0.480):
        pose.advance((0.0, 0.0, sagged))

    assert pose.applied[2] == pytest.approx(MEASURED[2])


def test_a_zero_velocity_does_not_release_a_pose_command() -> None:
    pose = MastPose.at(MEASURED)
    pose.install_position((0.0, 0.0, 1.0))

    pose.install_velocity((0.0, 0.0, 0.0))
    assert not pose.velocity_driven
    assert pose.advance(MEASURED)[2] == pytest.approx(MEASURED[2] + EXTENSION_STEP_M)
