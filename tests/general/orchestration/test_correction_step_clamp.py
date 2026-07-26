"""A Cartesian correction must be reachable in the step the gate will allow.

Compensation adds the whole measured error back into the command, so the corrected
pose sits about one lag beyond nominal while the clearance gate measures the step
from the *measured* head. The commanded step is therefore roughly twice the lag,
and past half the step limit it is unreachable by construction -- which paused the
upper-storey approach at 0/37 with a 272 mm step against a 250 mm limit.
"""

from math import dist

import pytest

MAXIMUM_MOUNTED_HEAD_STEP_M = 0.25
CORRECTION_STEP_MARGIN_M = 0.010

HeadPosition = tuple[float, float, float]


def compensated_head_m(
    nominal_head_m: HeadPosition,
    desired_head_m: HeadPosition,
    measured_head_m: HeadPosition,
) -> HeadPosition:
    """`nominal + (desired - measured)`, as the provider computes it."""
    return tuple(
        nominal + desired - measured
        for nominal, desired, measured in zip(
            nominal_head_m, desired_head_m, measured_head_m, strict=True
        )
    )


def clamped_head_m(
    corrected_head_m: HeadPosition, measured_head_m: HeadPosition
) -> HeadPosition:
    step_m = dist(measured_head_m, corrected_head_m)
    limit_m = MAXIMUM_MOUNTED_HEAD_STEP_M - CORRECTION_STEP_MARGIN_M
    if step_m <= limit_m or step_m <= 0.0:
        return corrected_head_m
    scale = limit_m / step_m
    return tuple(
        measured + (corrected - measured) * scale
        for measured, corrected in zip(measured_head_m, corrected_head_m, strict=True)
    )


def test_compensation_commands_about_twice_the_lag() -> None:
    """The amplification is structural, not a tuning artefact."""
    nominal = (0.0, 0.0, 6.0)
    desired = (0.0, 0.0, 6.0)
    lag_m = 0.136
    measured = (-lag_m, 0.0, 6.0)

    corrected = compensated_head_m(nominal, desired, measured)

    assert dist(measured, corrected) == pytest.approx(2.0 * lag_m)


def test_a_lag_past_half_the_step_limit_is_unreachable_unclamped() -> None:
    nominal = (-0.011, 0.0, 6.29)
    desired = (0.0, 0.0, 6.29)
    measured = (-0.0832, 0.0, 6.29)

    corrected = compensated_head_m(nominal, desired, measured)
    unclamped_step_m = dist(measured, corrected)
    clamped_step_m = dist(measured, clamped_head_m(corrected, measured))

    # Half the limit is the threshold, so ~136 mm of lag overshoots it.
    assert unclamped_step_m > MAXIMUM_MOUNTED_HEAD_STEP_M / 2.0
    assert clamped_step_m <= MAXIMUM_MOUNTED_HEAD_STEP_M


def test_clamping_preserves_the_correction_direction() -> None:
    """Converging over more attempts is fine; steering elsewhere is not."""
    # Lag large enough on two axes that the clamp genuinely engages.
    nominal = (-0.011, 0.05, 6.29)
    desired = (0.0, 0.0, 6.29)
    measured = (-0.160, 0.150, 6.29)

    corrected = compensated_head_m(nominal, desired, measured)
    clamped = clamped_head_m(corrected, measured)

    full = tuple(c - m for c, m in zip(corrected, measured, strict=True))
    part = tuple(c - m for c, m in zip(clamped, measured, strict=True))
    # Same ray from the measured head, shorter.
    assert dist(measured, clamped) < dist(measured, corrected)
    for full_axis, part_axis in zip(full, part, strict=True):
        assert full_axis * part_axis >= 0.0


def test_a_small_lag_is_left_untouched() -> None:
    """The ground floor tracks closely and must not be re-shaped by the clamp."""
    nominal = (0.673, 0.212, 2.516)
    desired = (0.673, 0.212, 2.516)
    measured = (0.668, 0.212, 2.517)

    corrected = compensated_head_m(nominal, desired, measured)

    assert clamped_head_m(corrected, measured) == corrected
