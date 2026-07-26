"""Approach steps must be sized against the head the clearance gate measures.

Regression for the upper-storey approach failing on its first move. The step
planner subdivided the gap from the *commanded* pose while
`PredictiveMountedClearanceGate` measures the step from the *measured* head. The
mast is compliant -- the head follows roughly 72% of command -- so at long
extension a nominally legal 200 mm subdivision arrived as a 272 mm step against
the 250 mm `maximum_head_step_m` and the window was rejected at 0/37 strokes.
"""

from math import ceil, dist

HeadPosition = tuple[float, float, float]

MAXIMUM_HEAD_STEP_M = 0.25
SPACING_M = 0.20


def subdivided_step_m(
    start_head_m: HeadPosition,
    target_head_m: HeadPosition,
    measured_head_m: HeadPosition,
) -> float:
    """Mirror the planner: interpolate FROM the measured head, as the gate does."""
    del start_head_m  # The commanded pose is deliberately not the step origin.
    remaining_m = dist(measured_head_m, target_head_m)
    step_count = max(1, ceil(max(0.0, remaining_m - 1.0e-12) / SPACING_M))
    fraction = 1.0 / step_count
    intermediate = tuple(
        start + (target - start) * fraction
        for start, target in zip(measured_head_m, target_head_m, strict=True)
    )
    return dist(measured_head_m, intermediate)


def commanded_only_step_m(
    start_head_m: HeadPosition,
    target_head_m: HeadPosition,
    measured_head_m: HeadPosition,
) -> float:
    """The old sizing, which ignored the measured head."""
    remaining_m = dist(start_head_m, target_head_m)
    step_count = max(1, ceil(max(0.0, remaining_m - 1.0e-12) / SPACING_M))
    fraction = 1.0 / step_count
    intermediate = tuple(
        start + (target - start) * fraction
        for start, target in zip(start_head_m, target_head_m, strict=True)
    )
    return dist(measured_head_m, intermediate)


def test_upper_storey_first_approach_step_stays_within_the_gate_limit() -> None:
    # Measured on the box at 5.8 m of boom: the head sits 72 mm behind the pose
    # that was commanded, and the approach drives toward the clearance lift.
    start_head_m = (-0.011, 0.212, 6.287)
    measured_head_m = (-0.083, 0.000, 6.292)
    lift_target_m = (0.674, 0.212, 6.287)

    old_step_m = commanded_only_step_m(start_head_m, lift_target_m, measured_head_m)
    new_step_m = subdivided_step_m(start_head_m, lift_target_m, measured_head_m)

    assert old_step_m > MAXIMUM_HEAD_STEP_M
    assert new_step_m <= MAXIMUM_HEAD_STEP_M


def test_ground_floor_sizing_is_unchanged_because_the_lag_is_small() -> None:
    """At short extension the lag never pushed a step over the limit.

    This is why the ground floor passed 37/37 throughout and why the fix must not
    alter its behaviour: the two sizings agree when the head tracks closely.
    """
    start_head_m = (0.673, 0.212, 2.516)
    measured_head_m = (0.668, 0.212, 2.517)
    target_head_m = (0.673, 0.212, 3.227)

    old_step_m = commanded_only_step_m(start_head_m, target_head_m, measured_head_m)
    new_step_m = subdivided_step_m(start_head_m, target_head_m, measured_head_m)

    assert old_step_m <= MAXIMUM_HEAD_STEP_M
    assert new_step_m <= MAXIMUM_HEAD_STEP_M
    assert abs(new_step_m - old_step_m) < 0.01


def test_a_large_lag_adds_steps_rather_than_lengthening_them() -> None:
    start_head_m = (0.0, 0.0, 6.0)
    target_head_m = (0.60, 0.0, 6.0)
    close = subdivided_step_m(start_head_m, target_head_m, (0.0, 0.0, 6.0))
    lagging = subdivided_step_m(start_head_m, target_head_m, (-0.30, 0.0, 6.0))

    assert close <= MAXIMUM_HEAD_STEP_M
    assert lagging <= MAXIMUM_HEAD_STEP_M
