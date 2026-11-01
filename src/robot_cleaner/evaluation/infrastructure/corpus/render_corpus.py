"""Actual Genesis multi-channel capture measurements for generated scene units."""

from hashlib import sha256
from json import dumps
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

GENESIS_CORPUS_RENDERER_REVISION = "m8-genesis-corpus-renderer-v1"


class CaptureChannelFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    relative_path: str = Field(min_length=1)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    media_type: str = Field(min_length=1)
    dtype: str = Field(min_length=1)
    shape: tuple[int, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def require_positive_shape(self) -> "CaptureChannelFile":
        if any(dimension <= 0 for dimension in self.shape):
            raise ValueError("CAPTURE_CHANNEL_FILE_SHAPE_INVALID")
        return self


class GenesisFrameCapture(BaseModel):
    """One real rasterizer frame; fast preview fields cannot imply physics."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: str = Field(min_length=1)
    scene_manifest_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    generator_revision: str = Field(min_length=1)
    renderer_revision: str = GENESIS_CORPUS_RENDERER_REVISION
    capture_mode: str = "FAST_KINEMATIC_VISUAL"
    camera_id: str = "job-site-overview"
    resolution_px: tuple[int, int]
    camera_position_m: tuple[float, float, float]
    camera_lookat_m: tuple[float, float, float]
    camera_up: tuple[float, float, float]
    vertical_fov_deg: float = Field(gt=0.0, lt=180.0)
    focal_length_px: tuple[float, float]
    principal_point_px: tuple[float, float]
    near_plane_m: float = Field(gt=0.0)
    far_plane_m: float = Field(gt=0.0)
    semantic_label_granularity: Literal["SCENE_OBJECT_TYPE"] = "SCENE_OBJECT_TYPE"
    rgb: CaptureChannelFile
    depth: CaptureChannelFile
    semantic: CaptureChannelFile
    normal: CaptureChannelFile
    semantic_index: dict[int, str]
    visible_semantic_labels: tuple[str, ...]
    kinematic_entity_count: int = Field(ge=1)
    rigid_entity_count: int = Field(ge=0)
    build_elapsed_s: float = Field(ge=0.0)
    render_elapsed_s: float = Field(ge=0.0)

    @model_validator(mode="after")
    def require_fast_preview_claim_limit(self) -> "GenesisFrameCapture":
        if self.capture_mode == "FAST_KINEMATIC_VISUAL" and self.rigid_entity_count:
            raise ValueError("CAPTURE_FAST_PREVIEW_RIGID_ENTITY_PRESENT")
        if self.far_plane_m <= self.near_plane_m:
            raise ValueError("CAPTURE_CAMERA_CLIP_RANGE_INVALID")
        if any(value <= 0.0 for value in self.focal_length_px):
            raise ValueError("CAPTURE_CAMERA_FOCAL_LENGTH_INVALID")
        if self.visible_semantic_labels != tuple(
            sorted(set(self.visible_semantic_labels))
        ):
            raise ValueError("CAPTURE_VISIBLE_SEMANTIC_LABELS_NONCANONICAL")
        if not set(self.visible_semantic_labels) <= set(self.semantic_index.values()):
            raise ValueError("CAPTURE_VISIBLE_SEMANTIC_LABEL_UNKNOWN")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class GenesisCaptureFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class GenesisCaptureReport(BaseModel):
    """Unfiltered result of capturing an exact ordered neutral corpus prefix."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: str = "m8-genesis-capture-report-v1"
    neutral_report_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    requested_unit_ids: tuple[str, ...] = Field(min_length=1)
    captures: tuple[GenesisFrameCapture, ...]
    failures: tuple[GenesisCaptureFailure, ...]

    @model_validator(mode="after")
    def require_exact_unfiltered_accounting(self) -> "GenesisCaptureReport":
        if len(self.requested_unit_ids) != len(set(self.requested_unit_ids)):
            raise ValueError("CAPTURE_REQUESTED_UNIT_DUPLICATE")
        captured = {item.unit_id for item in self.captures}
        failed = {item.unit_id for item in self.failures}
        if captured & failed:
            raise ValueError("CAPTURE_UNIT_HAS_SUCCESS_AND_FAILURE")
        if len(captured) != len(self.captures) or len(failed) != len(self.failures):
            raise ValueError("CAPTURE_UNIT_DUPLICATE")
        if captured | failed != set(self.requested_unit_ids):
            raise ValueError("CAPTURE_UNIT_ACCOUNTING_MISMATCH")
        return self

    @property
    def complete(self) -> bool:
        return len(self.captures) == len(self.requested_unit_ids) and not self.failures

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class FinalSceneCorpusCapture(BaseModel):
    """One ordered neutral unit rendered by the integrated O1--O9 path."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: str = Field(min_length=1)
    scene_manifest_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    renderer_revision: str = Field(min_length=1)
    render_manifest_relative_path: str = Field(min_length=1)
    render_manifest_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    camera_ids: tuple[str, ...] = Field(min_length=1)
    frame_count: int = Field(ge=1)


class FinalSceneCorpusCaptureReport(BaseModel):
    """Unfiltered O1--O9 rendering result for an exact neutral corpus prefix."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: str = "m8-final-scene-corpus-capture-v1"
    neutral_report_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    requested_unit_ids: tuple[str, ...] = Field(min_length=1)
    captures: tuple[FinalSceneCorpusCapture, ...]
    failures: tuple[GenesisCaptureFailure, ...]

    @model_validator(mode="after")
    def require_exact_unfiltered_accounting(self) -> "FinalSceneCorpusCaptureReport":
        requested = set(self.requested_unit_ids)
        captured = {item.unit_id for item in self.captures}
        failed = {item.unit_id for item in self.failures}
        if len(requested) != len(self.requested_unit_ids):
            raise ValueError("FINAL_CAPTURE_REQUESTED_UNIT_DUPLICATE")
        if len(captured) != len(self.captures) or len(failed) != len(self.failures):
            raise ValueError("FINAL_CAPTURE_UNIT_DUPLICATE")
        if captured & failed or captured | failed != requested:
            raise ValueError("FINAL_CAPTURE_UNIT_ACCOUNTING_MISMATCH")
        return self

    @property
    def complete(self) -> bool:
        return len(self.captures) == len(self.requested_unit_ids) and not self.failures

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


def _digest(value: object) -> str:
    encoded = dumps(
        value, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()
    return sha256(encoded).hexdigest()
