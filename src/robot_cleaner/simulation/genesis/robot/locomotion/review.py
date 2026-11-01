"""Rendered, hash-bound R2 wheel-motion acceptance measurement."""
# pyright: reportMissingTypeStubs=false, reportUnknownArgumentType=false

from dataclasses import asdict
from hashlib import sha256
from math import sqrt
from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    GenesisWheelMotionEvaluator,
    WheelDriveParameters,
    WheelMotionResult,
)

R2_COMMANDS = (
    ("forward", 0.20, 0.0),
    ("reverse", -0.20, 0.0),
    ("left_curve", 0.15, 0.30),
    ("right_curve", 0.15, -0.30),
)
R2_FRAME_PHASES = ("start", "intermediate", "actuator_command_release", "settled")


class WheelMotionMetrics(BaseModel):
    """Measured outcome used by the frozen R2 acceptance predicates."""

    model_config = ConfigDict(frozen=True)

    longitudinal_displacement_m: float
    lateral_displacement_m: float
    planar_displacement_m: float
    yaw_change_rad: float
    settled_planar_speed_mps: float
    post_release_travel_m: float
    minimum_wheels_in_contact: int
    wheels_observed_in_contact: tuple[bool, bool, bool, bool]
    chassis_contact_observed: bool
    maximum_abs_roll_rad: float
    maximum_abs_pitch_rad: float
    settled_height_change_m: float
    minimum_wheel_bottom_height_m: float


class WheelMotionCaseResult(BaseModel):
    """One actuator command, its numeric outcome, and ordered rendered frames."""

    model_config = ConfigDict(frozen=True)

    target_linear_velocity_mps: float
    target_angular_velocity_rad_s: float
    numeric_acceptance_pass: bool
    metrics: WheelMotionMetrics
    frames: dict[str, str]
    frame_sha256: dict[str, str]


class WheelMotionReviewManifest(BaseModel):
    """Pydantic-validated file edge for the R2 review result."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r2-wheel-review-v1"
    seed: int
    parameters_revision: str
    parameters: dict[str, object]
    physics_backend: str = "Genesis rigid-body contact"
    propulsion_source: str = "four wheel-joint velocity controllers"
    camera_frame: str = "fixed world frame"
    visual_review_status: str = "PENDING_VISUAL_INSPECTION"
    fixed_seed_episode_replay_planar_error_m: float
    fixed_seed_episode_replay_yaw_error_rad: float
    fixed_seed_episode_replay_pass: bool
    case_set_numeric_acceptance_pass: bool
    cases: dict[str, WheelMotionCaseResult]


def render_wheel_motion_review(
    output_dir: Path,
    *,
    parameters: WheelDriveParameters | None = None,
) -> Path:
    """Run all R2 cases, capture ordered frames, and write the validated result."""
    selected = parameters or WheelDriveParameters()
    output_dir.mkdir(parents=True, exist_ok=True)
    evaluator = GenesisWheelMotionEvaluator(selected, render_frames=True)
    cases: dict[str, WheelMotionCaseResult] = {}
    results: dict[str, WheelMotionResult] = {}
    try:
        for case, linear, angular in R2_COMMANDS:
            frame_paths: dict[str, str] = {}
            frame_digests: dict[str, str] = {}

            def save_frame(phase: str, rgb: object) -> None:
                if phase not in R2_FRAME_PHASES:
                    raise ValueError(f"unexpected R2 frame phase: {phase}")
                pixels = np.asarray(rgb).astype(np.uint8)
                path = output_dir / f"{case}-{phase}.png"
                Image.fromarray(pixels).save(path)
                frame_paths[phase] = path.name
                frame_digests[phase] = sha256(path.read_bytes()).hexdigest()

            result = evaluator.run_case(
                case,
                linear_velocity_mps=linear,
                angular_velocity_rad_s=angular,
                frame_writer=save_frame,
            )
            results[case] = result
            if tuple(frame_paths) != R2_FRAME_PHASES:
                raise RuntimeError(f"incomplete ordered frame sequence for {case}")
            cases[case] = WheelMotionCaseResult(
                target_linear_velocity_mps=linear,
                target_angular_velocity_rad_s=angular,
                numeric_acceptance_pass=wheel_case_passes(result),
                metrics=_metrics(result),
                frames=frame_paths,
                frame_sha256=frame_digests,
            )
        repeated_forward = evaluator.run_case(
            "forward_repeat",
            linear_velocity_mps=0.20,
            angular_velocity_rad_s=0.0,
        )
    finally:
        evaluator.close()

    forward = results["forward"]
    reverse = results["reverse"]
    episode_replay_dx = (
        repeated_forward.settled.position_m[0] - forward.settled.position_m[0]
    )
    episode_replay_dy = (
        repeated_forward.settled.position_m[1] - forward.settled.position_m[1]
    )
    episode_replay_planar_error = sqrt(episode_replay_dx**2 + episode_replay_dy**2)
    episode_replay_yaw_error = abs(
        repeated_forward.yaw_change_rad - forward.yaw_change_rad
    )
    episode_replay_pass = (
        episode_replay_planar_error <= 1.0e-4 and episode_replay_yaw_error <= 1.0e-4
    )
    reverse_ratio = abs(reverse.longitudinal_displacement_m) / abs(
        forward.longitudinal_displacement_m
    )
    manifest = WheelMotionReviewManifest(
        seed=selected.seed,
        parameters_revision=selected.revision,
        parameters=asdict(selected),
        fixed_seed_episode_replay_planar_error_m=episode_replay_planar_error,
        fixed_seed_episode_replay_yaw_error_rad=episode_replay_yaw_error,
        fixed_seed_episode_replay_pass=episode_replay_pass,
        case_set_numeric_acceptance_pass=(
            all(case.numeric_acceptance_pass for case in cases.values())
            and 0.75 <= reverse_ratio <= 1.25
            and episode_replay_pass
        ),
        cases=cases,
    )
    manifest_path = output_dir / "m3-r2-wheel-motion-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def wheel_case_passes(result: WheelMotionResult) -> bool:
    """Evaluate only the per-case R2 predicates; never the episode replay."""
    common = (
        result.settled_planar_speed_mps < 0.02
        and result.post_release_travel_m < 0.10
        and result.minimum_wheels_in_contact >= 3
        and all(result.wheels_observed_in_contact)
        and not result.chassis_contact_observed
        and result.minimum_wheel_bottom_height_m >= -0.002
        and result.maximum_abs_roll_rad < 0.17453292519943295
        and result.maximum_abs_pitch_rad < 0.17453292519943295
        and abs(result.settled_height_change_m) < 0.03
    )
    if result.case == "forward":
        motion = (
            0.25 <= result.longitudinal_displacement_m <= 0.55
            and abs(result.lateral_displacement_m) < 0.05
            and abs(result.yaw_change_rad) < 0.10
        )
    elif result.case == "reverse":
        motion = (
            result.longitudinal_displacement_m < -0.25
            and abs(result.lateral_displacement_m) < 0.05
            and abs(result.yaw_change_rad) < 0.10
        )
    elif result.case == "left_curve":
        motion = (
            0.35 <= result.yaw_change_rad <= 0.85
            and result.planar_displacement_m >= 0.15
        )
    elif result.case == "right_curve":
        motion = (
            -0.85 <= result.yaw_change_rad <= -0.35
            and result.planar_displacement_m >= 0.15
        )
    else:
        raise ValueError(f"unknown R2 wheel case: {result.case}")
    return common and motion


def _metrics(result: WheelMotionResult) -> WheelMotionMetrics:
    return WheelMotionMetrics(
        longitudinal_displacement_m=result.longitudinal_displacement_m,
        lateral_displacement_m=result.lateral_displacement_m,
        planar_displacement_m=result.planar_displacement_m,
        yaw_change_rad=result.yaw_change_rad,
        settled_planar_speed_mps=result.settled_planar_speed_mps,
        post_release_travel_m=result.post_release_travel_m,
        minimum_wheels_in_contact=result.minimum_wheels_in_contact,
        wheels_observed_in_contact=result.wheels_observed_in_contact,
        chassis_contact_observed=result.chassis_contact_observed,
        maximum_abs_roll_rad=result.maximum_abs_roll_rad,
        maximum_abs_pitch_rad=result.maximum_abs_pitch_rad,
        settled_height_change_m=result.settled_height_change_m,
        minimum_wheel_bottom_height_m=result.minimum_wheel_bottom_height_m,
    )
