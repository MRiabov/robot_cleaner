"""Rendered, hash-bound R3 articulation-motion acceptance measurement."""
# pyright: reportMissingTypeStubs=false, reportUnknownArgumentType=false

from collections.abc import Callable
from dataclasses import asdict
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.genesis.robot.data_model.rendering import (
    ROBOT_INITIAL_HEIGHT_M,
    _pose_robot,
    _write_collision_review_urdf,
)
from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    ArticulationMotionResult,
    ArticulationParameters,
    ArticulationSequenceResult,
    AxisParameters,
    GenesisArticulationEvaluator,
    MotionStatus,
    planar_drift_m,
    roll_pitch_rad,
    run_nominal_sequence,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)

COLLISION_REVIEW_POSES = {
    "minimum": (
        ("mast_yaw", 0.0),
        ("mast_elevation", 0.0),
        ("mast_extension", 0.0),
        ("stabilizer_left", 0.0),
        ("stabilizer_right", 0.0),
    ),
    "midpoint": (
        ("mast_yaw", 0.60),
        ("mast_elevation", 0.30),
        ("mast_extension", 2.5),
        ("stabilizer_left", 0.285),
        ("stabilizer_right", 0.285),
    ),
    "maximum": (
        ("mast_yaw", 0.60),
        ("mast_elevation", 0.30),
        ("mast_extension", 5.0),
        ("stabilizer_left", 0.285),
        ("stabilizer_right", 0.285),
    ),
}


class ArticulationActuatorCommandResult(BaseModel):
    """Measured terminal outcome for one ordered R3 controller actuator command."""

    model_config = ConfigDict(frozen=True)

    axis: str
    requested_target: float
    status: MotionStatus
    duration_s: float
    sample_count: int
    nonterminal_progress_samples: int
    monotonically_progresses: bool
    final_position: float
    final_speed: float
    commanded_target_count: int
    final_stabilizer_foot_contacts: tuple[bool, bool]


class ArticulationFailureResult(BaseModel):
    """Finite held-pose measurement for one non-nominal controller outcome."""

    model_config = ConfigDict(frozen=True)

    status: MotionStatus
    final_position: float
    final_speed: float
    values_finite: bool
    commanded_target_count: int
    rejected_reason: str | None


class ArticulationMotionReviewManifest(BaseModel):
    """Pydantic-validated file edge for the R3 review result."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r3-articulation-review-v1"
    seed: int
    parameters_revision: str
    parameters: dict[str, object]
    genesis_revision: str = "1.2.2"
    physics_backend: str = "Genesis rigid-body dynamics and joint PD controllers"
    actuator_command_source: str = (
        "persistent bounded position targets; no snapshot assignment"
    )
    camera_frames: tuple[str, str, str] = (
        "fixed world-frame wide articulation sequence",
        "fixed world-frame support and mast-base detail",
        "fixed low stabilizer linkage and foot detail",
    )
    robot_description_sha256: str
    visual_review_status: str = "PENDING_VISUAL_INSPECTION"
    maximum_base_drift_m: float
    maximum_abs_roll_rad: float
    maximum_abs_pitch_rad: float
    case_set_numeric_acceptance_pass: bool
    commands: tuple[ArticulationActuatorCommandResult, ...]
    failures: dict[str, ArticulationFailureResult]
    frames: tuple[str, ...]
    frame_sha256: dict[str, str]


def render_articulation_motion_review(
    output_dir: Path,
    *,
    parameters: ArticulationParameters | None = None,
) -> Path:
    """Run R3 once, capture ordered wide/detail frames, and write the result."""
    selected = parameters or ArticulationParameters()
    output_dir.mkdir(parents=True, exist_ok=True)
    evaluator = GenesisArticulationEvaluator(selected, render_frames=True)
    frame_names: list[str] = []
    frame_digests: dict[str, str] = {}

    def save_pixels(name: str, rgb: object) -> None:
        path = output_dir / f"{name}.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(path)
        frame_names.append(path.name)
        frame_digests[path.name] = sha256(path.read_bytes()).hexdigest()

    def frame_writer_factory(prefix: str) -> Callable[[str, object], None]:
        def save_frame(phase: str, rgb: object) -> None:
            save_pixels(f"{prefix}-{phase}-wide", rgb)
            needs_detail = (
                (prefix == "01-stabilizers" and phase == "start")
                or (
                    prefix in {"01-stabilizers", "02-yaw", "03-elevation"}
                    and phase == MotionStatus.COMPLETED.value
                )
                or (
                    prefix == "04-extension"
                    and phase in {"midpoint", MotionStatus.COMPLETED.value}
                )
                or (prefix == "05-extension" and phase == MotionStatus.COMPLETED.value)
            )
            if needs_detail:
                evaluator.capture_detail_frame(
                    f"{prefix}-{phase}-detail",
                    lambda detail_phase, detail_rgb: save_pixels(
                        detail_phase, detail_rgb
                    ),
                )
            if prefix == "01-stabilizers" and phase in {
                "start",
                MotionStatus.COMPLETED.value,
            }:
                evaluator.capture_support_frame(
                    f"{prefix}-{phase}-support",
                    lambda support_phase, support_rgb: save_pixels(
                        support_phase, support_rgb
                    ),
                )

        return save_frame

    try:
        sequence = run_nominal_sequence(
            evaluator, frame_writer_factory=frame_writer_factory
        )
        evaluator.reset()
        stopped = evaluator.actuator_command("yaw", 0.8, stop_after_s=0.25)
        timed_out = evaluator.actuator_command("elevation", 0.3, timeout_s=0.05)
        rejected = evaluator.actuator_command("extension", 5.1)
    finally:
        evaluator.close()

    for collision_path in _render_collision_pose_frames(output_dir, selected):
        frame_names.append(collision_path.name)
        frame_digests[collision_path.name] = sha256(
            collision_path.read_bytes()
        ).hexdigest()
    blend_sources = {
        "minimum": "01-stabilizers-start-wide.png",
        "midpoint": "04-extension-midpoint-wide.png",
        "maximum": "04-extension-completed-wide.png",
    }
    for pose, source_name in blend_sources.items():
        blended_image_path = output_dir / f"collision-{pose}-overlay.png"
        with (
            Image.open(output_dir / source_name) as robot_image,
            Image.open(output_dir / f"collision-{pose}-only.png") as collision_image,
        ):
            Image.blend(
                robot_image.convert("RGB"), collision_image.convert("RGB"), 0.42
            ).save(blended_image_path)
        frame_names.append(blended_image_path.name)
        frame_digests[blended_image_path.name] = sha256(
            blended_image_path.read_bytes()
        ).hexdigest()

    max_drift, max_roll, max_pitch = _stability_metrics(sequence)
    failures = {
        "stop": _failure_result(stopped),
        "timeout": _failure_result(timed_out),
        "out_of_limit": _failure_result(rejected),
    }
    manifest = ArticulationMotionReviewManifest(
        seed=selected.seed,
        parameters_revision=selected.revision,
        parameters=asdict(selected),
        robot_description_sha256=sha256(
            robot_description_path().read_bytes()
        ).hexdigest(),
        maximum_base_drift_m=max_drift,
        maximum_abs_roll_rad=max_roll,
        maximum_abs_pitch_rad=max_pitch,
        case_set_numeric_acceptance_pass=sequence_numeric_passes(sequence, selected)
        and stopped.status is MotionStatus.STOPPED
        and timed_out.status is MotionStatus.TIMED_OUT
        and rejected.status is MotionStatus.REJECTED
        and all(item.values_finite for item in failures.values())
        and all(
            failure_numeric_passes(result, selected)
            for result in (stopped, timed_out, rejected)
        ),
        commands=tuple(_actuator_command_result(item) for item in sequence.commands),
        failures=failures,
        frames=tuple(frame_names),
        frame_sha256=frame_digests,
    )
    manifest_path = output_dir / "m3-r3-articulation-motion-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def sequence_numeric_passes(
    sequence: ArticulationSequenceResult, parameters: ArticulationParameters
) -> bool:
    """Evaluate the frozen nominal R3 numeric predicates."""
    deployment = sequence.commands[0]
    outbound = sequence.commands[1:4]
    retraction = sequence.commands[4]
    max_drift, max_roll, max_pitch = _stability_metrics(sequence)
    samples_inside_limits = all(
        sample.remains_inside_limits(parameters) for sample in sequence.samples
    )
    return (
        all(item.status is MotionStatus.COMPLETED for item in sequence.commands)
        and deployment.samples[-1].stabilizer_foot_contacts == (True, True)
        and deployment.samples[-1].simulation_time_s
        - deployment.samples[0].simulation_time_s
        >= 0.5
        and all(
            item.nonterminal_progress_samples >= 20
            and item.monotonically_progresses
            and abs(item.final_position - item.requested_target)
            <= _axis(parameters, item.axis).tolerance
            and item.final_speed <= _axis(parameters, item.axis).residual_speed
            for item in outbound
        )
        and retraction.monotonically_progresses
        and abs(retraction.final_position - retraction.requested_target)
        <= parameters.extension.tolerance
        and retraction.final_speed <= parameters.extension.residual_speed
        and samples_inside_limits
        and max_drift < parameters.maximum_base_drift_m
        and max_roll < parameters.maximum_tilt_rad
        and max_pitch < parameters.maximum_tilt_rad
    )


def failure_numeric_passes(
    result: ArticulationMotionResult, parameters: ArticulationParameters
) -> bool:
    """Prove a non-nominal actuator command replaced actuation with a finite held pose."""
    axis = _axis(parameters, result.axis)
    return (
        result.status
        in {MotionStatus.STOPPED, MotionStatus.TIMED_OUT, MotionStatus.REJECTED}
        and result.terminal_hold_positions is not None
        and set(result.terminal_hold_positions)
        == {item.name for item in parameters.axes}
        and all(
            isfinite(value)
            for positions in result.terminal_hold_positions.values()
            for value in positions
        )
        and all(sample.has_finite_values() for sample in result.samples)
        and result.final_speed <= axis.residual_speed
    )


def _axis(parameters: ArticulationParameters, name: str) -> AxisParameters:
    return next(axis for axis in parameters.axes if axis.name == name)


def _actuator_command_result(
    result: ArticulationMotionResult,
) -> ArticulationActuatorCommandResult:
    return ArticulationActuatorCommandResult(
        axis=result.axis,
        requested_target=result.requested_target,
        status=result.status,
        duration_s=(
            result.samples[-1].simulation_time_s - result.samples[0].simulation_time_s
        ),
        sample_count=len(result.samples),
        nonterminal_progress_samples=result.nonterminal_progress_samples,
        monotonically_progresses=result.monotonically_progresses,
        final_position=result.final_position,
        final_speed=result.final_speed,
        commanded_target_count=len(result.commanded_targets),
        final_stabilizer_foot_contacts=(result.samples[-1].stabilizer_foot_contacts),
    )


def _failure_result(result: ArticulationMotionResult) -> ArticulationFailureResult:
    final = result.samples[-1]
    values = (
        *final.base_position_m,
        *final.base_quaternion_wxyz,
        *final.base_velocity_mps_radps,
        *final.semantic_positions.values(),
        *final.semantic_speeds.values(),
    )
    return ArticulationFailureResult(
        status=result.status,
        final_position=result.final_position,
        final_speed=result.final_speed,
        values_finite=all(isfinite(value) for value in values),
        commanded_target_count=len(result.commanded_targets),
        rejected_reason=result.rejected_reason,
    )


def _stability_metrics(
    sequence: ArticulationSequenceResult,
) -> tuple[float, float, float]:
    rolls_pitches = [roll_pitch_rad(sample) for sample in sequence.samples]
    return (
        max(planar_drift_m(sequence.start, sample) for sample in sequence.samples),
        max(abs(item[0]) for item in rolls_pitches),
        max(abs(item[1]) for item in rolls_pitches),
    )


def _render_collision_pose_frames(
    output_dir: Path, parameters: ArticulationParameters
) -> tuple[Path, ...]:
    """Render canonical active collision proxies at accepted trajectory poses."""
    with TemporaryDirectory(prefix="robot-cleaner-r3-") as temporary_dir:
        collision_urdf = Path(temporary_dir) / "p0_robot_collision_review.urdf"
        _write_collision_review_urdf(robot_description_path(), collision_urdf)
        gs = get_genesis_module(parameters.seed)
        scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(
                dt=parameters.timestep_s, gravity=(0.0, 0.0, -9.81)
            ),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.60, 0.60, 0.60),
                shadow=False,
                plane_reflection=False,
            ),
            show_viewer=False,
        )
        scene.add_entity(
            gs.morphs.Box(pos=(0.0, 0.0, -0.01), size=(20.0, 20.0, 0.02), fixed=True),
            surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
        )
        robot = scene.add_entity(
            gs.morphs.URDF(
                file=str(collision_urdf),
                pos=(0.0, 0.0, ROBOT_INITIAL_HEIGHT_M),
                fixed=True,
                merge_fixed_links=False,
            )
        )
        camera = scene.add_camera(
            res=(960, 720),
            pos=(8.0, -8.0, 5.0),
            lookat=(0.0, 0.0, 3.0),
            up=(0.0, 0.0, 1.0),
            fov=50.0,
            GUI=False,
        )
        paths: list[Path] = []
        try:
            build_genesis_scene(scene)
            for pose, targets in COLLISION_REVIEW_POSES.items():
                _pose_robot(robot, targets)
                scene.step()
                rgb, _, _, _ = camera.render(rgb=True, force_render=True)
                if rgb is None:
                    raise RuntimeError("Genesis collision camera returned no RGB frame")
                path = output_dir / f"collision-{pose}-only.png"
                Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(path)
                paths.append(path)
        finally:
            scene.destroy()
    return tuple(paths)
