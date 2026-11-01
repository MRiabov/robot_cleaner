"""Controller-aligned robot sensor sequence capture contracts and writer."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraCapture,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    DriveActuatorCommandResult,
)
from robot_cleaner.simulation.models import (
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SimulatorBackendActuatorCommand,
    SimulatorBackendActuatorCommandResult,
)

ControllerCaptureActuatorCommand = (
    DriveVelocityActuatorCommand | MastPositionActuatorCommand | WaterSetActuatorCommand
)


class JsonArtifactReference(BaseModel):
    """Content-addressed JSON data stored beside a captured frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    relative_path: str = Field(min_length=1)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    media_type: Literal["application/json"] = "application/json"


class ControllerCaptureAction(BaseModel):
    """One authorized actuator command followed by bounded simulator-owned stepping."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    actuator_command: ControllerCaptureActuatorCommand
    post_actuator_command_steps: int = Field(default=1, ge=1, le=10_000)


class ControllerSensorFrame(BaseModel):
    """One synchronized multi-camera frame and its exact runtime alignment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)
    runtime_state_snapshot: JsonArtifactReference
    actuator_command: JsonArtifactReference | None = None
    actuator_command_result: JsonArtifactReference | None = None
    faults: JsonArtifactReference
    captures: tuple[RobotMountedCameraCapture, ...]
    review_artifact_reference_digests: dict[str, str]

    @model_validator(mode="after")
    def require_aligned_complete_frame(self) -> "ControllerSensorFrame":
        if (self.actuator_command is None) != (self.actuator_command_result is None):
            raise ValueError("SENSOR_SEQUENCE_ACTUATOR_COMMAND_RESULT_ALIGNMENT")
        roles = tuple(capture.role for capture in self.captures)
        if set(roles) != set(CameraRole) or len(roles) != len(CameraRole):
            raise ValueError("SENSOR_SEQUENCE_ROLE_SET_INCOMPLETE")
        if not self.review_artifact_reference_digests:
            raise ValueError("SENSOR_SEQUENCE_REVIEW_ARTIFACTS_MISSING")
        return self


class ControllerSensorSequenceManifest(BaseModel):
    """Measured controller episode with calibrated policy observation/action alignment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    manifest_revision: str = "m9-controller-sensor-sequence-v1"
    capture_mode: Literal["CONTROLLER_BACKED_RIGID_SENSOR_SEQUENCE"]
    claim_limits: str = Field(min_length=1)
    sensor_rig_revision: str = Field(min_length=1)
    scene_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_revision: str = Field(min_length=1)
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    scene_id: str = Field(min_length=1)
    spawn_candidate_id: str = Field(min_length=1)
    frames: tuple[ControllerSensorFrame, ...] = Field(min_length=1)
    policy_observation_emitted: Literal[False]
    training_truth_emitted: Literal[True]
    evaluator_truth_emitted: Literal[False]

    @model_validator(mode="after")
    def require_append_only_simulation_time(self) -> "ControllerSensorSequenceManifest":
        previous: ControllerSensorFrame | None = None
        for frame in self.frames:
            if previous is not None:
                if frame.sequence_id <= previous.sequence_id:
                    raise ValueError("SENSOR_SEQUENCE_NOT_APPEND_ONLY")
                if frame.simulation_time_s <= previous.simulation_time_s:
                    raise ValueError("SENSOR_SEQUENCE_TIME_NOT_INCREASING")
            previous = frame
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class ControllerSensorBackend(Protocol):
    """Narrow runtime capability needed by the sequence recorder."""

    @property
    def faults(self) -> tuple[SimulationFault, ...]: ...

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult: ...

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult: ...

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult: ...

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult: ...


def execute_capture_action(
    simulator_backend: ControllerSensorBackend,
    action: ControllerCaptureAction,
) -> tuple[SimulatorBackendActuatorCommandResult, SimulationRuntimeStateSnapshot]:
    """Execute through accepted adapters and return the post-step policy observation."""
    actuator_command: SimulatorBackendActuatorCommand = action.actuator_command
    if isinstance(actuator_command, DriveVelocityActuatorCommand):
        result = simulator_backend.execute_drive(actuator_command)
    elif isinstance(actuator_command, MastPositionActuatorCommand):
        result = simulator_backend.execute_mast(actuator_command)
    elif isinstance(actuator_command, MastVelocityActuatorCommand):
        result = simulator_backend.execute_mast_velocity(actuator_command)
    else:
        result = simulator_backend.execute_water(actuator_command)
    if action.post_actuator_command_steps:
        runtime_snapshot = simulator_backend.step(action.post_actuator_command_steps)
    else:
        runtime_snapshot = simulator_backend.observe()
    if result.actuator_command_sequence_id != actuator_command.sequence_id:
        raise RuntimeError("SENSOR_SEQUENCE_ACTUATOR_COMMAND_RESULT_ID_MISMATCH")
    if result.completed_at_s > runtime_snapshot.simulation_time_s:
        raise RuntimeError("SENSOR_SEQUENCE_RESULT_FROM_FUTURE")
    return result, runtime_snapshot


def write_json_document(
    root: Path, relative_path: Path, value: object
) -> JsonArtifactReference:
    """Write canonical JSON and return its verified relative identity."""
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    document = (
        dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n"
    ).encode()
    path.write_bytes(document)
    return JsonArtifactReference(
        relative_path=relative_path.as_posix(),
        digest=sha256(document).hexdigest(),
    )


def validate_runtime_alignment(
    runtime_snapshot: SimulationRuntimeStateSnapshot,
    actuator_command: SimulatorBackendActuatorCommand | None,
    result: SimulatorBackendActuatorCommandResult | None,
) -> None:
    """Refuse with a reason on action/result/time mismatches before writing a frame."""
    if (actuator_command is None) != (result is None):
        raise ValueError("SENSOR_SEQUENCE_ACTUATOR_COMMAND_RESULT_ALIGNMENT")
    if actuator_command is None or result is None:
        return
    if actuator_command.sequence_id != result.actuator_command_sequence_id:
        raise ValueError("SENSOR_SEQUENCE_ACTUATOR_COMMAND_RESULT_ID_MISMATCH")
    if actuator_command.issued_at_s > result.completed_at_s:
        raise ValueError("SENSOR_SEQUENCE_RESULT_PRECEDES_ACTUATOR_COMMAND")
    if result.completed_at_s > runtime_snapshot.simulation_time_s:
        raise ValueError("SENSOR_SEQUENCE_RESULT_FROM_FUTURE")


def _digest(value: object) -> str:
    return sha256(
        dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
