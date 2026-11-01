"""Versioned M9 robot-mounted camera rig and capture measurement contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    CaptureChannelFile,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
)


class CameraRole(StrEnum):
    FRONT_DRIVE = "front_drive"
    REAR_DRIVE = "rear_drive"
    ELEVATED_CONTEXT = "elevated_context"
    CLEANING_HEAD = "cleaning_head"


class RobotMountedCameraSpec(BaseModel):
    """One camera's stable role, link binding and intrinsic contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    role: CameraRole
    sensor_id: str = Field(min_length=1)
    sensor_frame_id: str = Field(min_length=1)
    link_name: str = Field(min_length=1)
    link_from_sensor_translation_m: tuple[float, float, float]
    resolution_px: tuple[int, int]
    vertical_fov_deg: float = Field(gt=0.0, lt=180.0)
    near_plane_m: float = Field(gt=0.0)
    far_plane_m: float = Field(gt=0.0)

    @model_validator(mode="after")
    def validate_camera_geometry(self) -> "RobotMountedCameraSpec":
        if any(dimension <= 0 for dimension in self.resolution_px):
            raise ValueError("M9_SENSOR_RIG_RESOLUTION_INVALID")
        if self.far_plane_m <= self.near_plane_m:
            raise ValueError("M9_SENSOR_RIG_CLIP_RANGE_INVALID")
        return self


class RobotMountedSensorRig(BaseModel):
    """Complete four-role M9 rig bound to semantic robot links."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str = Field(min_length=1)
    robot_revision: str = Field(min_length=1)
    robot_frame_id: str = Field(min_length=1)
    job_site_frame_id: str = Field(min_length=1)
    cameras: tuple[RobotMountedCameraSpec, ...]

    @model_validator(mode="after")
    def require_complete_unique_roles(self) -> "RobotMountedSensorRig":
        roles = tuple(camera.role for camera in self.cameras)
        if set(roles) != set(CameraRole) or len(roles) != len(CameraRole):
            raise ValueError("M9_SENSOR_RIG_ROLE_SET_INCOMPLETE")
        for values, reason in (
            ((camera.sensor_id for camera in self.cameras), "SENSOR_ID_DUPLICATE"),
            ((camera.sensor_frame_id for camera in self.cameras), "FRAME_DUPLICATE"),
            ((camera.link_name for camera in self.cameras), "LINK_DUPLICATE"),
        ):
            created = tuple(values)
            if len(created) != len(set(created)):
                raise ValueError(f"M9_SENSOR_RIG_{reason}")
        return self


class RobotMountedCameraCapture(BaseModel):
    """Synchronized raster outputs for one attached camera."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    role: CameraRole
    calibration: CameraCalibration
    rgb: CaptureChannelFile
    depth: CaptureChannelFile
    semantic: CaptureChannelFile
    normal: CaptureChannelFile
    semantic_index: dict[int, str]
    visible_semantic_labels: tuple[str, ...]
    render_elapsed_s: float = Field(ge=0.0)

    @model_validator(mode="after")
    def validate_capture_identity(self) -> "RobotMountedCameraCapture":
        if self.calibration.sensor_id != self.role.value:
            raise ValueError("M9_SENSOR_CAPTURE_ROLE_ID_MISMATCH")
        expected = (self.calibration.height_px, self.calibration.width_px)
        if any(
            scene_artifact.shape[:2] != expected
            for scene_artifact in (self.rgb, self.depth, self.semantic, self.normal)
        ):
            raise ValueError("M9_SENSOR_CAPTURE_RESOLUTION_MISMATCH")
        if self.visible_semantic_labels != tuple(
            sorted(set(self.visible_semantic_labels))
        ):
            raise ValueError("M9_SENSOR_CAPTURE_VISIBLE_LABELS_NONCANONICAL")
        if not set(self.visible_semantic_labels) <= set(self.semantic_index.values()):
            raise ValueError("M9_SENSOR_CAPTURE_VISIBLE_LABEL_UNKNOWN")
        return self


class RobotMountedSensorCaptureManifest(BaseModel):
    """One visual-only synchronized four-camera capture of an admitted scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    manifest_revision: str = "m9-robot-mounted-capture-manifest-v1"
    capture_mode: Literal["FAST_VISUAL_ONLY_SENSOR_CAPTURE"]
    claim_limits: str = Field(min_length=1)
    sensor_rig_revision: str = Field(min_length=1)
    robot_revision: str = Field(min_length=1)
    scene_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_mapping_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    scene_id: str = Field(min_length=1)
    spawn_candidate_id: str = Field(min_length=1)
    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)
    captures: tuple[RobotMountedCameraCapture, ...]
    review_artifact_reference_digests: dict[str, str]
    scene_kinematic_entity_count: int = Field(ge=1)
    robot_kinematic_entity_count: int = Field(ge=1)
    rigid_entity_count: int = Field(ge=0)
    build_elapsed_s: float = Field(ge=0.0)
    total_elapsed_s: float = Field(ge=0.0)
    policy_observation_emitted: Literal[False]
    measured_robot_run_state: Literal["NOT_EVALUATED"]
    review_status: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_visual_only_complete_rig(self) -> "RobotMountedSensorCaptureManifest":
        if self.rigid_entity_count:
            raise ValueError("M9_SENSOR_CAPTURE_RIGID_ENTITY_PRESENT")
        if not self.review_artifact_reference_digests:
            raise ValueError("M9_SENSOR_CAPTURE_REVIEW_ARTIFACTS_MISSING")
        roles = tuple(capture.role for capture in self.captures)
        if set(roles) != set(CameraRole) or len(roles) != len(CameraRole):
            raise ValueError("M9_SENSOR_CAPTURE_ROLE_SET_INCOMPLETE")
        if any(
            capture.calibration.sensor_frame_id == capture.calibration.robot_frame_id
            for capture in self.captures
        ):
            raise ValueError("M9_SENSOR_CAPTURE_FRAME_COLLISION")
        return self
