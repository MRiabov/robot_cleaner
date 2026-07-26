"""Small numeric helpers for deterministic window-cleaning execution."""

from math import ceil, hypot

from robot_cleaner.contracts.control.stability import StabilityAssessment
from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStroke,
    MastTargetPose,
    PanePoint,
    WindowCleaningPathPlan,
)
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    CONTACT_TARGET_TOLERANCE_M,
    MAXIMUM_CONTACT_RECOVERY_ATTEMPTS,
    MAXIMUM_CONTACT_RELEASE_HOLD_CALLS,
    MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS,
    MAXIMUM_CONTACT_RELEASE_STEPS,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedClearanceAssessment,
)


def clearance_fault_evidence(
    assessment: MountedClearanceAssessment, correction_attempt: int
) -> dict[str, object]:
    """Flatten measured clearance evidence for the structured event boundary."""
    evidence: dict[str, object] = {"correction_attempt": correction_attempt}
    for key, value in (
        ("tracking_error_m", assessment.tracking_error_m),
        ("blocking_geometry_id", assessment.blocking_geometry_id),
        ("geometry_consistency_component", assessment.geometry_consistency_component),
        ("geometry_consistency_error_m", assessment.geometry_consistency_error_m),
    ):
        if value is not None:
            evidence[key] = value
    if assessment.blocking_components:
        evidence["blocking_components"] = ",".join(
            component.value for component in assessment.blocking_components
        )
    for prefix, position in (
        ("target_head", assessment.target_head_position_m),
        ("measured_head", assessment.measured_head_position_m),
    ):
        if position is not None:
            evidence.update(
                {
                    f"{prefix}_x_m": position[0],
                    f"{prefix}_y_m": position[1],
                    f"{prefix}_z_m": position[2],
                }
            )
    return evidence


def apply_tangent_offset(
    desired_head_m: tuple[float, float, float], offset_m: tuple[float, float]
) -> tuple[float, float, float]:
    """Apply a command compensation only in the facade tangent plane."""
    offset_y_m, offset_z_m = offset_m
    return (
        desired_head_m[0],
        desired_head_m[1] + offset_y_m,
        desired_head_m[2] + offset_z_m,
    )


def required_contact_compression(
    minimum_m: float, target_m: float, *, acquiring: bool
) -> float:
    """Select tolerance-bounded acquisition or the hard cleaning minimum."""
    return (
        max(minimum_m, target_m - CONTACT_TARGET_TOLERANCE_M - 1.0e-12)
        if acquiring
        else minimum_m
    )


def stroke_waypoints(
    stroke: CleaningStroke, maximum_spacing_m: float
) -> tuple[PanePoint, ...]:
    """Interpolate a pane-local stroke without exceeding the spacing bound."""
    delta_x = stroke.end.x_m - stroke.start.x_m
    delta_y = stroke.end.y_m - stroke.start.y_m
    segment_count = max(1, ceil(hypot(delta_x, delta_y) / maximum_spacing_m))
    return tuple(
        PanePoint(
            x_m=stroke.start.x_m + delta_x * index / segment_count,
            y_m=stroke.start.y_m + delta_y * index / segment_count,
        )
        for index in range(segment_count + 1)
    )


def episode_step_budget(
    plan: WindowCleaningPathPlan,
    *,
    stroke_waypoint_spacing_m: float,
    contact_motion_waypoint_spacing_m: float,
    fixed_workflow_overhead: int = 128,
    recovery_allowance: int = MAXIMUM_CONTACT_RECOVERY_ATTEMPTS
    * (
        MAXIMUM_CONTACT_RELEASE_NORMAL_STEPS * (MAXIMUM_CONTACT_RELEASE_HOLD_CALLS + 1)
        + MAXIMUM_CONTACT_RELEASE_STEPS
    ),
) -> int:
    """Bound nominal contact commands, workflow overhead, and allowed recovery.

    The budget has to cover the recoveries the policy is explicitly permitted to
    run, not just the nominal path. One recovery costs up to
    `MAXIMUM_CONTACT_RECOVERY_ATTEMPTS` cycles of a bounded release plus a
    bounded re-acquisition, which is far more than the fixed overhead alone: with
    a 128-step overhead a 33-stroke plan budgeted 538 steps and stopped at 28/33
    with `fault=NONE` after seven legitimate recoveries simply exhausted it.
    Attributing recovery cost to the recovery bounds keeps the episode finite
    while letting a run that recovers correctly still finish.
    """
    if (
        stroke_waypoint_spacing_m <= 0.0
        or contact_motion_waypoint_spacing_m <= 0.0
        or fixed_workflow_overhead < 0
        or recovery_allowance < 0
    ):
        raise ValueError("invalid window-cleaning episode budget parameters")
    previous = plan.strokes[0].start
    contact_command_count = 0
    for stroke in plan.strokes:
        for point in stroke_waypoints(stroke, stroke_waypoint_spacing_m):
            distance_m = hypot(point.x_m - previous.x_m, point.y_m - previous.y_m)
            contact_command_count += max(
                1,
                ceil(
                    max(0.0, distance_m - 1.0e-12) / contact_motion_waypoint_spacing_m
                ),
            )
            previous = point
    return contact_command_count + fixed_workflow_overhead + recovery_allowance


def unsafe_stability_reason(
    assessment: StabilityAssessment, pose: MastTargetPose
) -> str | None:
    """Return the first deterministic stability refusal for a mast target."""
    if not assessment.safe_to_clean:
        return (
            assessment.reasons[0].value
            if assessment.reasons
            else "SAFE_TO_CLEAN_DENIED"
        )
    if pose.extension_m > assessment.maximum_extension_m:
        return "SAFETY_EXTENSION_LIMIT"
    if abs(pose.yaw_rad) > assessment.maximum_yaw_rad:
        return "SAFETY_YAW_LIMIT"
    if pose.elevation_rad > assessment.maximum_elevation_rad:
        return "SAFETY_ELEVATION_LIMIT"
    return None
