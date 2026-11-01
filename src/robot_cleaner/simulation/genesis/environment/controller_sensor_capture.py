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
    ControllerSensorBackend,
    ControllerSensorFrame,
    ControllerSensorSequenceManifest,
    execute_capture_action,
    validate_runtime_alignment,
    write_json_document,
)
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SimulatorBackendActuatorCommand,
    SimulatorBackendActuatorCommandResult,
)


def capture_controller_sensor_sequence(
    loaded: ResidentialLoadResult,
    simulator_backend: ControllerSensorBackend,
    rig: RobotMountedSensorRig,
    actions: tuple[ControllerCaptureAction, ...],
    output_dir: Path,
) -> Path:
    """Capture the initial pose and each actuator command's post-step sensor frame."""
    if not actions:
        raise ValueError("SENSOR_SEQUENCE_ACTIONS_EMPTY")
    if loaded.sensor_rig_revision != rig.revision:
        raise ValueError("SENSOR_SEQUENCE_RIG_REVISION_MISMATCH")
    if loaded.sensor_cameras is None or loaded.sensor_calibrations is None:
        raise ValueError("SENSOR_SEQUENCE_RIG_NOT_BUILT")
    output_dir.mkdir(parents=True, exist_ok=True)
    initial = simulator_backend.observe()
    require_safe_initial_capture_snapshot(initial)
    frames = [
        _capture_frame(
            loaded,
            simulator_backend,
            initial,
            output_dir,
            actuator_command=None,
            result=None,
        )
    ]
    for action in actions:
        result, runtime_snapshot = execute_capture_action(simulator_backend, action)
        frames.append(
            _capture_frame(
                loaded,
                simulator_backend,
                runtime_snapshot,
                output_dir,
                actuator_command=action.actuator_command,
                result=result,
            )
        )
    manifest = ControllerSensorSequenceManifest(
        capture_mode="CONTROLLER_BACKED_RIGID_SENSOR_SEQUENCE",
        claim_limits=(
            "Calibrated RGB/depth policy payloads, separately stored semantic/normal "
            "training truth, the exact measured runtime snapshot, and actuator command/"
            "result alignment. Job completion, instruction quality, evaluator truth, "
            "policy behavior, data representativeness, and milestone acceptance are "
            "NOT_EVALUATED."
        ),
        sensor_rig_revision=rig.revision,
        scene_configuration_digest=loaded.scene_configuration_digest,
        openusd_stage_inventory_digest=loaded.openusd_stage_inventory_digest,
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
    simulator_backend: ControllerSensorBackend,
    runtime_snapshot: SimulationRuntimeStateSnapshot,
    output_dir: Path,
    *,
    actuator_command: SimulatorBackendActuatorCommand | None,
    result: SimulatorBackendActuatorCommandResult | None,
) -> ControllerSensorFrame:
    validate_runtime_alignment(runtime_snapshot, actuator_command, result)
    frame_relative = Path("frames") / f"{runtime_snapshot.sequence_id:08d}"
    frame_dir = output_dir / frame_relative
    captures, review_digests = capture_all_camera_channels(
        cast(dict[CameraRole, CaptureCamera], loaded.sensor_cameras),
        loaded.sensor_calibrations or {},
        cast(dict[str, RuntimeEntityProtocol], loaded.runtime_entities),
        cast(CaptureRobot, loaded.robot),
        frame_dir,
        scene_artifacts_root=output_dir,
    )
    runtime_snapshot_ref = write_json_document(
        output_dir,
        frame_relative / "measured-snapshot.json",
        runtime_snapshot.model_dump(mode="json"),
    )
    faults_ref = write_json_document(
        output_dir,
        frame_relative / "faults.json",
        [fault.model_dump(mode="json") for fault in simulator_backend.faults],
    )
    actuator_command_ref = None
    result_ref = None
    if actuator_command is not None and result is not None:
        actuator_command_ref = write_json_document(
            output_dir,
            frame_relative / "actuator-command.json",
            actuator_command.model_dump(mode="json"),
        )
        result_ref = write_json_document(
            output_dir,
            frame_relative / "actuator-command-result.json",
            result.model_dump(mode="json"),
        )
    return ControllerSensorFrame(
        sequence_id=runtime_snapshot.sequence_id,
        simulation_time_s=runtime_snapshot.simulation_time_s,
        runtime_state_snapshot=runtime_snapshot_ref,
        actuator_command=actuator_command_ref,
        actuator_command_result=result_ref,
        faults=faults_ref,
        captures=captures,
        review_artifact_reference_digests=review_digests,
    )


def require_safe_initial_capture_snapshot(
    runtime_snapshot: SimulationRuntimeStateSnapshot,
) -> None:
    """Apply LOAD-1's reset gate before producing an episode-shaped capture."""
    planar_speed = (
        sum(value * value for value in runtime_snapshot.chassis_velocity[:2]) ** 0.5
    )
    angular_speed = (
        sum(value * value for value in runtime_snapshot.chassis_velocity[3:]) ** 0.5
    )
    if planar_speed > 0.02:
        raise RuntimeError(f"LOAD_RESET_PLANAR_SPEED_EXCEEDED:{planar_speed:.9f}")
    if angular_speed > 0.05:
        raise RuntimeError(f"LOAD_RESET_ANGULAR_SPEED_EXCEEDED:{angular_speed:.9f}")
