"""Cheap deterministic M5 trajectory/clearance preflight without Genesis."""

from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass
from json import dumps
from math import ceil, dist, hypot
from pathlib import Path
from typing import Iterable

from robot_cleaner.contracts.control.observations import (
    MeasuredMastGeometry,
    MeasuredToolPose,
)
from robot_cleaner.contracts.jobs.cleaning import CleaningStroke, PanePoint
from robot_cleaner.orchestration.qualification.residential_cleaning import (
    M5_EXACT_SCENE_CLEARANCE_PARAMETERS,
    M5_REVIEW_SWEPT_FRAME_SURFACES,
    _mounted_obstacles,
    build_m5_residential_review_scene,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    MountedClearanceAssessment,
    PredictiveMountedClearanceGate,
)
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.simulation.robot.brush import BrushParameters

_REVISION = "m5-mounted-clearance-preflight-v2"
_MOTION_SPACING_M = 0.20
_STROKE_SPACING_M = 0.25


@dataclass(frozen=True)
class LogicalTarget:
    """One named workflow target before Cartesian interpolation."""

    label: str
    position_m: tuple[float, float, float]
    contact_region_id: str | None


def _stroke_points(stroke: CleaningStroke) -> tuple[PanePoint, ...]:
    delta_x = stroke.end.x_m - stroke.start.x_m
    delta_y = stroke.end.y_m - stroke.start.y_m
    count = max(1, ceil(hypot(delta_x, delta_y) / _STROKE_SPACING_M))
    return tuple(
        PanePoint(
            x_m=stroke.start.x_m + delta_x * index / count,
            y_m=stroke.start.y_m + delta_y * index / count,
        )
        for index in range(count + 1)
    )


def _logical_targets(
    seed: int, profile_id: str
) -> tuple[object, tuple[LogicalTarget, ...]]:
    review = build_m5_residential_review_scene(seed, profile_id)
    provider = review.window_provider
    target = review.target
    brush = BrushParameters(seed=seed)
    plan = TopFirstWindowPlanner(
        brush_width_m=brush.brush_size_m[1],
        brush_height_m=brush.brush_size_m[2],
        frame_surfaces=M5_REVIEW_SWEPT_FRAME_SURFACES,
    ).plan(target.geometry, reachable_lower_y_m=0.286)
    first = plan.strokes[0]
    first_backoff = provider.backoff_head_target_for(target, first.start)
    retracted = provider.head_target_for_pose(target.retracted_pose)
    targets: list[LogicalTarget] = [
        LogicalTarget(
            "initial-lift",
            (retracted[0], retracted[1], first_backoff[2]),
            first.contact_region_id,
        ),
        LogicalTarget("initial-backoff", first_backoff, first.contact_region_id),
        LogicalTarget(
            "initial-contact",
            provider.contact_head_target_for(target, first.start, first.surface),
            first.contact_region_id,
        ),
    ]
    for index, stroke in enumerate(plan.strokes):
        if (
            index > 0
            and stroke.contact_region_id != plan.strokes[index - 1].contact_region_id
        ):
            previous = plan.strokes[index - 1]
            targets.extend(
                (
                    LogicalTarget(
                        f"stroke-{previous.stroke_index}-backoff",
                        provider.backoff_head_target_for(target, previous.end),
                        previous.contact_region_id,
                    ),
                    LogicalTarget(
                        f"stroke-{stroke.stroke_index}-panel-transit",
                        provider.backoff_head_target_for(target, stroke.start),
                        stroke.contact_region_id,
                    ),
                    LogicalTarget(
                        f"stroke-{stroke.stroke_index}-contact",
                        provider.contact_head_target_for(
                            target, stroke.start, stroke.surface
                        ),
                        stroke.contact_region_id,
                    ),
                )
            )
        targets.extend(
            LogicalTarget(
                f"stroke-{stroke.stroke_index}-waypoint-{point_index}",
                provider.contact_head_target_for(target, point, stroke.surface),
                stroke.contact_region_id,
            )
            for point_index, point in enumerate(_stroke_points(stroke))
        )
    last = plan.strokes[-1]
    targets.extend(
        (
            LogicalTarget(
                "final-backoff",
                provider.backoff_head_target_for(target, last.end),
                last.contact_region_id,
            ),
            LogicalTarget("retracted", retracted, last.contact_region_id),
        )
    )
    return review, tuple(targets)


def _interpolate(
    start: tuple[float, float, float], target: LogicalTarget
) -> Iterable[LogicalTarget]:
    count = max(1, ceil(dist(start, target.position_m) / _MOTION_SPACING_M))
    for index in range(1, count + 1):
        yield LogicalTarget(
            f"{target.label}:step-{index}-of-{count}",
            tuple(
                origin + (destination - origin) * index / count
                for origin, destination in zip(start, target.position_m, strict=True)
            ),
            target.contact_region_id,
        )


def run_preflight(seed: int, profile_id: str) -> dict[str, object]:
    """Evaluate the complete nominal workflow under bounded exact-scene inputs."""
    review, logical_targets = _logical_targets(seed, profile_id)
    provider = review.window_provider
    current = provider.head_target_for_pose(review.target.retracted_pose)
    observed_at_s = 0.0

    def pose() -> MeasuredToolPose:
        return MeasuredToolPose(
            reference_frame="simulation.world",
            observed_at_s=observed_at_s,
            position_m=current,
            quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
            linear_velocity_m_s=(0.0, 0.0, 0.0),
            angular_velocity_rad_s=(0.0, 0.0, 0.0),
            position_error_bound_m=0.001,
            orientation_error_bound_rad=0.001,
            state_valid=True,
        )

    def mast() -> MeasuredMastGeometry:
        pivot = provider.mapping.mast_pivot_m
        centerline = tuple(
            tuple(
                origin + (destination - origin) * index / 5
                for origin, destination in zip(pivot, current, strict=True)
            )
            for index in range(6)
        )
        return MeasuredMastGeometry(
            reference_frame="simulation.world",
            observed_at_s=observed_at_s,
            centerline_positions_m=centerline,
            position_error_bound_m=0.001,
            state_valid=True,
        )

    parameters = M5_EXACT_SCENE_CLEARANCE_PARAMETERS
    gate = PredictiveMountedClearanceGate(
        pose_provider=pose,
        mast_geometry_provider=mast,
        mast_pivot_m=provider.mapping.mast_pivot_m,
        obstacles=_mounted_obstacles(review),
        parameters=parameters,
    )
    first_failure: dict[str, object] | None = None
    checked_steps = 0
    for logical in logical_targets:
        for step in _interpolate(current, logical):
            observed_at_s += 0.01
            assessment = gate.authorize(
                step.position_m,
                at_s=observed_at_s,
                contact_region_id=step.contact_region_id,
            )
            checked_steps += 1
            if not assessment.safe:
                first_failure = _failure(step.label, assessment)
                break
            current = step.position_m
            arrival = gate.confirm_arrival(
                current,
                at_s=observed_at_s,
                contact_region_id=step.contact_region_id,
            )
            if not arrival.safe:
                first_failure = _failure(f"{step.label}:arrival", arrival)
                break
        if first_failure is not None:
            break
    geometry = review.target.geometry
    narrowest_panel_m = min(panel.width_m for panel in geometry.panels)
    brush_width_m = BrushParameters(seed=seed).brush_size_m[1]
    return {
        "revision": _REVISION,
        "claim_boundary": (
            "Deterministic analytic preflight using exact M8 bounds, straight measured "
            "mast centerline, and a declared future-flex bound; no Genesis dynamics, "
            "contact, stability, rendering, or cleaning-quality claim."
        ),
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": review.scene_spec_digest,
        "window_geometry_digest": review.window_geometry_digest,
        "window_id": geometry.window_id,
        "brush_width_m": brush_width_m,
        "narrowest_panel_width_m": narrowest_panel_m,
        "narrowest_panel_nominal_total_clearance_m": narrowest_panel_m - brush_width_m,
        "planned_coverage_ratio": TopFirstWindowPlanner(
            brush_width_m=brush_width_m,
            brush_height_m=BrushParameters(seed=seed).brush_size_m[2],
        )
        .plan(geometry, reachable_lower_y_m=0.286)
        .planned_coverage_ratio,
        "reachable_lower_y_m": 0.286,
        "logical_target_count": len(logical_targets),
        "interpolated_step_count": checked_steps,
        "parameter_revision": parameters.revision,
        "uncertainty": {
            "base_pose_error_bound_m": parameters.base_pose_error_bound_m,
            "target_error_bound_m": parameters.target_error_bound_m,
            "geometry_error_bound_m": parameters.geometry_error_bound_m,
            "measured_tool_error_bound_m": pose().position_error_bound_m,
            "future_flex_error_bound_m": parameters.future_flex_error_bound_m,
            "safety_margin_m": parameters.safety_margin_m,
        },
        "status": "PASS" if first_failure is None else "FAIL",
        "first_failure": first_failure,
    }


def _failure(label: str, assessment: MountedClearanceAssessment) -> dict[str, object]:
    return {
        "trajectory_label": label,
        "reason": None if assessment.reason is None else assessment.reason.value,
        "blocking_geometry_id": assessment.blocking_geometry_id,
        "blocking_components": [item.value for item in assessment.blocking_components],
        "target_head_position_m": assessment.target_head_position_m,
        "measured_head_position_m": assessment.measured_head_position_m,
        "uncertainty_inflation_m": assessment.uncertainty_inflation_m,
    }


def main() -> int:
    parser = ArgumentParser()
    parser.add_argument("--seed", type=int, default=701)
    parser.add_argument("--profile-id", default="dublin-zero-setback-bay")
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    report = run_preflight(arguments.seed, arguments.profile_id)
    payload = dumps(report, indent=2, sort_keys=True) + "\n"
    if arguments.output is not None:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
