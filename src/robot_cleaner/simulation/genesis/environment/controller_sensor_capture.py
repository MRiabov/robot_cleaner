"""Capture calibrated raster sequences from the controller-backed M9 runtime."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedSensorRig,
)
from robot_cleaner.simulation.genesis.environment.loading import ResidentialLoadResult
from robot_cleaner.simulation.genesis.environment.sensor_artifacts import (
    CaptureCamera,
    CaptureRobot,
    capture_all_camera_channels,
)
from robot_cleaner.simulation.genesis.geometry.openusd import RuntimeEntityProtocol
from robot_cleaner.simulation.infrastructure.bindings.sensor_sequence import (
    ControllerCaptureAction,
    ControllerSensorEnvironment,
    ControllerSensorFrame,
    ControllerSensorSequenceManifest,
    execute_capture_action,
    validate_runtime_alignment,
    write_json_artifact,
)
from robot_cleaner.simulation.models import SimulationObservation
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    EnvironmentCommand,
    EnvironmentCommandResult,
)


def capture_controller_sensor_sequence(
    loaded: ResidentialLoadResult,
    environment: ControllerSensorEnvironment,
    rig: RobotMountedSensorRig,
    actions: tuple[ControllerCaptureAction, ...],
    output_dir: Path,
) -> Path:
    """Record initial state plus every bounded command's post-step sensor frame."""
    if not actions:
        raise ValueError("SENSOR_SEQUENCE_ACTIONS_EMPTY")
    if loaded.sensor_rig_revision != rig.revision:
        raise ValueError("SENSOR_SEQUENCE_RIG_REVISION_MISMATCH")
    if loaded.sensor_cameras is None or loaded.sensor_calibrations is None:
        raise ValueError("SENSOR_SEQUENCE_RIG_NOT_MATERIALIZED")
    output_dir.mkdir(parents=True, exist_ok=True)
    initial = environment.observe()
    require_safe_initial_capture_state(initial)
    frames = [
        _capture_frame(
            loaded,
            environment,
            initial,
            output_dir,
            command=None,
            result=None,
        )
    ]
    for action in actions:
        result, observation = execute_capture_action(environment, action)
        frames.append(
            _capture_frame(
                loaded,
                environment,
                observation,
                output_dir,
                command=action.actuator_command,
                result=result,
            )
        )
    manifest = ControllerSensorSequenceManifest(
        capture_mode="CONTROLLER_BACKED_RIGID_SENSOR_SEQUENCE",
        claim_boundary=(
            "Calibrated RGB/depth policy payloads, separately stored semantic/normal "
            "training truth, exact measured simulator state, and controller command/"
            "result alignment. Task completion, instruction quality, evaluator truth, "
            "policy behavior, data representativeness, and milestone acceptance are "
            "NOT_EVALUATED."
        ),
        sensor_rig_revision=rig.revision,
        environment_configuration_digest=loaded.environment_configuration_digest,
        stage_inventory_digest=loaded.stage_inventory_digest,
        sidecar_inventory_digest=loaded.sidecar_inventory_digest,
        runtime_mapping_revision=loaded.runtime_mapping_revision,
        runtime_mapping_digest=loaded.runtime_mapping_digest,
        scene_id=loaded.scene_id,
        spawn_candidate_id=loaded.spawn_candidate_id,
        frames=tuple(frames),
        policy_observation_emitted=False,
        training_truth_emitted=True,
        evaluator_truth_emitted=False,
    )
    path = output_dir / "controller-sensor-sequence-manifest.json"
    path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def _capture_frame(
    loaded: ResidentialLoadResult,
    environment: ControllerSensorEnvironment,
    observation: SimulationObservation,
    output_dir: Path,
    *,
    command: EnvironmentCommand | None,
    result: EnvironmentCommandResult | None,
) -> ControllerSensorFrame:
    validate_runtime_alignment(observation, command, result)
    frame_relative = Path("frames") / f"{observation.sequence_id:08d}"
    frame_dir = output_dir / frame_relative
    captures, review_digests = capture_all_camera_channels(
        cast(dict[CameraRole, CaptureCamera], loaded.sensor_cameras),
        loaded.sensor_calibrations or {},
        cast(dict[str, RuntimeEntityProtocol], loaded.runtime_entities),
        cast(CaptureRobot, loaded.robot),
        frame_dir,
        artifact_root=output_dir,
    )
    observation_ref = write_json_artifact(
        output_dir,
        frame_relative / "measured-observation.json",
        observation.model_dump(mode="json"),
    )
    faults_ref = write_json_artifact(
        output_dir,
        frame_relative / "faults.json",
        [fault.model_dump(mode="json") for fault in environment.faults],
    )
    command_ref = None
    result_ref = None
    if command is not None and result is not None:
        command_ref = write_json_artifact(
            output_dir,
            frame_relative / "command.json",
            command.model_dump(mode="json"),
        )
        result_ref = write_json_artifact(
            output_dir,
            frame_relative / "command-result.json",
            result.model_dump(mode="json"),
        )
    return ControllerSensorFrame(
        sequence_id=observation.sequence_id,
        simulation_time_s=observation.simulation_time_s,
        runtime_state_snapshot=observation_ref,
        actuator_command=command_ref,
        command_result=result_ref,
        faults=faults_ref,
        captures=captures,
        review_artifact_digests=review_digests,
    )


def require_safe_initial_capture_state(observation: SimulationObservation) -> None:
    """Apply LOAD-1's reset gate before producing an episode-shaped artifact."""
    planar_speed = (
        sum(value * value for value in observation.chassis_velocity[:2]) ** 0.5
    )
    angular_speed = (
        sum(value * value for value in observation.chassis_velocity[3:]) ** 0.5
    )
    if planar_speed > 0.02:
        raise RuntimeError(f"LOAD_RESET_PLANAR_SPEED_EXCEEDED:{planar_speed:.9f}")
    if angular_speed > 0.05:
        raise RuntimeError(f"LOAD_RESET_ANGULAR_SPEED_EXCEEDED:{angular_speed:.9f}")
