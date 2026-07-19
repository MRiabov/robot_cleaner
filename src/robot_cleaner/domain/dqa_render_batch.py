"""Deterministic accounting for scalable DQA raster-source batches."""

from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, model_validator

DQA_RENDER_BATCH_REVISION = "dqa-render-batch-v1"


class DqaRenderSample(BaseModel):
    """One predeclared scene/view sample in a reproducible render batch."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    ordinal: int = Field(ge=0)
    seed: int = Field(ge=0)
    profile_id: str = Field(min_length=1)
    frontage_grade_deg: float
    camera_id: str = Field(min_length=1)
    reconstruction_group_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_non_flat_grade(self) -> "DqaRenderSample":
        if self.frontage_grade_deg == 0.0:
            raise ValueError("DQA_RENDER_SAMPLE_FLAT_GRADE")
        return self


class DqaRenderCapture(BaseModel):
    """One successfully rendered RGB frame and its full channel manifest."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    camera_id: str = Field(min_length=1)
    reconstruction_group_id: str = Field(min_length=1)
    scene_manifest_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    render_manifest_relative_path: str = Field(min_length=1)
    render_manifest_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    rgb_relative_path: str = Field(min_length=1)
    rgb_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class DqaRenderFailure(BaseModel):
    """One retained sample failure; failed samples are never replaced."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class DqaRenderBatchReport(BaseModel):
    """Exact requested-versus-produced accounting for one deterministic shard."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: str = DQA_RENDER_BATCH_REVISION
    renderer_revision: str = Field(min_length=1)
    global_seed_start: int = Field(ge=0)
    global_seed_count: int = Field(ge=1)
    images_per_seed: int = Field(ge=1)
    shard_index: int = Field(ge=0)
    shard_count: int = Field(ge=1)
    requested_samples: tuple[DqaRenderSample, ...] = Field(min_length=1)
    captures: tuple[DqaRenderCapture, ...]
    failures: tuple[DqaRenderFailure, ...]
    claim_boundary: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_exact_shard_accounting(self) -> "DqaRenderBatchReport":
        if self.shard_index >= self.shard_count:
            raise ValueError("DQA_RENDER_SHARD_INDEX_OUT_OF_RANGE")
        requested_by_id = {item.sample_id: item for item in self.requested_samples}
        requested = set(requested_by_id)
        captured = {item.sample_id for item in self.captures}
        failed = {item.sample_id for item in self.failures}
        if len(requested) != len(self.requested_samples):
            raise ValueError("DQA_RENDER_REQUESTED_SAMPLE_DUPLICATE")
        if len(captured) != len(self.captures) or len(failed) != len(self.failures):
            raise ValueError("DQA_RENDER_RESULT_SAMPLE_DUPLICATE")
        if captured & failed or captured | failed != requested:
            raise ValueError("DQA_RENDER_SAMPLE_ACCOUNTING_MISMATCH")
        for capture in self.captures:
            requested_sample = requested_by_id[capture.sample_id]
            if (
                capture.seed != requested_sample.seed
                or capture.camera_id != requested_sample.camera_id
                or capture.reconstruction_group_id
                != requested_sample.reconstruction_group_id
            ):
                raise ValueError("DQA_RENDER_CAPTURE_IDENTITY_MISMATCH")
        return self

    @property
    def complete(self) -> bool:
        return len(self.captures) == len(self.requested_samples) and not self.failures

    @property
    def digest(self) -> str:
        payload = dumps(
            self.model_dump(mode="json"),
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
        return sha256(payload).hexdigest()
