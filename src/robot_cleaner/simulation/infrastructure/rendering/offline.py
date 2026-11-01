"""Typed contracts for prepared-scene offline rendering."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from math import sqrt
from pathlib import Path
from typing import Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SHA256_PATTERN = r"^[0-9a-f]{64}$"
OFFLINE_RENDER_SCHEMA_REVISION = "offline-render-v2"

Matrix4 = tuple[
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
    float,
]
Bounds3 = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
]


class RenderPass(StrEnum):
    """Renderer-neutral channels emitted from one scene evaluation."""

    RGB = "rgb"
    DEPTH = "depth"
    NORMAL = "normal"
    SEMANTIC_ID = "semantic_id"
    MATERIAL_ID = "material_id"


class RenderTextureChannel(StrEnum):
    """Prepared PBR texture channels admitted to an offline package."""

    DIFFUSE = "diffuse"
    ROUGHNESS = "roughness"
    NORMAL = "normal"
    DISPLACEMENT = "displacement"


class RenderFailureCode(StrEnum):
    """Stable host-visible reasons for a requested sample failure."""

    BACKEND_EXECUTION_FAILED = "BACKEND_EXECUTION_FAILED"
    BACKEND_RESULT_INVALID = "BACKEND_RESULT_INVALID"
    CACHE_MISSING = "CACHE_MISSING"
    CAMERA_INVALID = "CAMERA_INVALID"
    OUTPUT_MISSING = "OUTPUT_MISSING"
    PACKAGE_INVALID = "PACKAGE_INVALID"
    SAMPLE_UNSUPPORTED = "SAMPLE_UNSUPPORTED"
    TIMEOUT = "TIMEOUT"


class ArtifactReferenceIdentity(BaseModel):
    """One exact local output with a stable logical identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_reference_id: str = Field(min_length=1)
    path: Path
    sha256: str = Field(pattern=SHA256_PATTERN)

    def content_digest(self) -> dict[str, str]:
        """Return the location-independent entry used by package identities."""
        return {
            "artifact_reference_id": self.artifact_reference_id,
            "sha256": self.sha256,
        }


class RenderLighting(BaseModel):
    """Repeatable presentation lighting, separate from scene truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    lighting_id: str = Field(min_length=1)
    sky_map: ArtifactReferenceIdentity
    sky_strength: float = Field(gt=0.0)
    sky_rotation_deg: float
    sun_rotation_deg: tuple[float, float, float]
    sun_energy: float = Field(ge=0.0)
    sun_angle_deg: float = Field(gt=0.0, le=180.0)
    area_position_m: tuple[float, float, float]
    area_energy: float = Field(ge=0.0)
    area_size_m: float = Field(gt=0.0)

    @property
    def digest(self) -> str:
        """Identify the complete lighting presentation without local paths."""
        return canonical_digest(
            {
                **self.model_dump(mode="json", exclude={"sky_map"}),
                "sky_map": self.sky_map.content_digest(),
            }
        )


class RenderMaterial(BaseModel):
    """Renderer-neutral prepared appearance for procedural geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    material_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    mounting_surface_material: str = Field(min_length=1)
    base_colour: tuple[float, float, float]
    opacity: float = Field(ge=0.0, le=1.0)
    roughness: float = Field(ge=0.0, le=1.0)
    metallic: float = Field(ge=0.0, le=1.0)
    emission_strength: float = Field(ge=0.0)
    visual_size_m: tuple[float, float]
    textures: dict[RenderTextureChannel, ArtifactReferenceIdentity] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_material(self) -> Self:
        """Require bounded colour/scale and a complete supported PBR texture set."""
        if any(value < 0.0 or value > 1.0 for value in self.base_colour):
            raise ValueError("RENDER_MATERIAL_COLOUR_INVALID")
        if any(value <= 0.0 for value in self.visual_size_m):
            raise ValueError("RENDER_MATERIAL_VISUAL_SIZE_INVALID")
        if self.textures and set(self.textures) != set(RenderTextureChannel):
            raise ValueError("RENDER_MATERIAL_TEXTURE_SET_INCOMPLETE")
        return self

    def content_digest(self) -> dict[str, object]:
        """Return the location-independent material identity."""
        return {
            **self.model_dump(mode="json", exclude={"textures"}),
            "textures": {
                channel.value: scene_artifact.content_digest()
                for channel, scene_artifact in sorted(
                    self.textures.items(), key=lambda item: item[0].value
                )
            },
        }


class RenderScenePackage(BaseModel):
    """Closed OpenUSD presentation package consumed by an offline backend."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[OFFLINE_RENDER_SCHEMA_REVISION] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        OFFLINE_RENDER_SCHEMA_REVISION
    )
    package_revision: str = Field(min_length=1)
    openusd_stage: ArtifactReferenceIdentity
    sidecar: ArtifactReferenceIdentity
    asset_closure: ArtifactReferenceIdentity | None = None
    source_artifacts: tuple[ArtifactReferenceIdentity, ...]
    presentation_layers: tuple[ArtifactReferenceIdentity, ...]
    semantic_ids: tuple[str, ...] = Field(min_length=1)
    semantic_prim_paths: dict[str, str]
    semantic_bounds_m: dict[str, Bounds3]
    materials: tuple[RenderMaterial, ...]
    semantic_materials: dict[str, str]
    render_profile: str = Field(min_length=1)
    lighting: RenderLighting
    include_robot: bool = False
    claim_limits: str = Field(min_length=1)
    package_digest: str = Field(pattern=SHA256_PATTERN)

    @model_validator(mode="after")
    def validate_package_identity(self) -> Self:
        """Reject ambiguous inventory, paths, bounds, or stale package digests."""
        if self.semantic_ids != tuple(sorted(set(self.semantic_ids))):
            raise ValueError("RENDER_PACKAGE_SEMANTIC_INVENTORY_NONCANONICAL")
        expected_ids = set(self.semantic_ids)
        if (
            set(self.semantic_prim_paths) != expected_ids
            or set(self.semantic_bounds_m) != expected_ids
        ):
            raise ValueError("RENDER_PACKAGE_SEMANTIC_MAPPING_MISMATCH")
        if len(set(self.semantic_prim_paths.values())) != len(self.semantic_prim_paths):
            raise ValueError("RENDER_PACKAGE_PRIM_PATH_COLLISION")
        material_ids = tuple(item.material_id for item in self.materials)
        if material_ids != tuple(sorted(set(material_ids))):
            raise ValueError("RENDER_PACKAGE_MATERIAL_INVENTORY_NONCANONICAL")
        if not set(self.semantic_materials) <= expected_ids or not set(
            self.semantic_materials.values()
        ) <= set(material_ids):
            raise ValueError("RENDER_PACKAGE_MATERIAL_MAPPING_MISMATCH")
        artifacts = (
            self.openusd_stage,
            self.sidecar,
            *(self.source_artifacts),
            *(self.presentation_layers),
            *((self.asset_closure,) if self.asset_closure is not None else ()),
            *(
                scene_artifact
                for material in self.materials
                for scene_artifact in material.textures.values()
            ),
        )
        artifact_reference_ids = tuple(item.artifact_reference_id for item in artifacts)
        if len(artifact_reference_ids) != len(set(artifact_reference_ids)):
            raise ValueError("RENDER_PACKAGE_ARTIFACT_REFERENCE_ID_COLLISION")
        for minimum, maximum in self.semantic_bounds_m.values():
            if any(low > high for low, high in zip(minimum, maximum, strict=True)):
                raise ValueError("RENDER_PACKAGE_BOUNDS_INVALID")
        if self.package_digest != self.expected_digest:
            raise ValueError("RENDER_PACKAGE_DIGEST_MISMATCH")
        return self

    @property
    def expected_digest(self) -> str:
        """Return the location-independent content identity of this package."""
        return canonical_digest(
            {
                "schema_revision": self.schema_revision,
                "package_revision": self.package_revision,
                "openusd_stage": self.openusd_stage.content_digest(),
                "sidecar": self.sidecar.content_digest(),
                "asset_closure": (
                    self.asset_closure.content_digest()
                    if self.asset_closure is not None
                    else None
                ),
                "source_artifacts": [
                    item.content_digest() for item in self.source_artifacts
                ],
                "presentation_layers": [
                    item.content_digest() for item in self.presentation_layers
                ],
                "semantic_ids": self.semantic_ids,
                "semantic_prim_paths": self.semantic_prim_paths,
                "semantic_bounds_m": self.semantic_bounds_m,
                "materials": [item.content_digest() for item in self.materials],
                "semantic_materials": self.semantic_materials,
                "render_profile": self.render_profile,
                "lighting_digest": self.lighting.digest,
                "include_robot": self.include_robot,
                "claim_limits": self.claim_limits,
            }
        )


class RenderCamera(BaseModel):
    """One calibrated camera expressed as a Blender-compatible world frame matrix."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    camera_id: str = Field(min_length=1)
    matrix_world: Matrix4
    resolution_px: tuple[int, int]
    vertical_fov_deg: float = Field(gt=0.0, lt=180.0)
    near_plane_m: float = Field(gt=0.0)
    far_plane_m: float = Field(gt=0.0)

    @model_validator(mode="after")
    def validate_camera(self) -> Self:
        """Reject invalid clip ranges, sizes, and non-affine matrices."""
        if any(value <= 0 for value in self.resolution_px):
            raise ValueError("RENDER_CAMERA_RESOLUTION_INVALID")
        if self.far_plane_m <= self.near_plane_m:
            raise ValueError("RENDER_CAMERA_CLIP_RANGE_INVALID")
        if any(
            abs(actual - expected) > 1e-9
            for actual, expected in zip(
                self.matrix_world[12:], (0.0, 0.0, 0.0, 1.0), strict=True
            )
        ):
            raise ValueError("RENDER_CAMERA_MATRIX_NOT_AFFINE")
        return self

    @classmethod
    def look_at(
        cls,
        *,
        camera_id: str,
        position_m: tuple[float, float, float],
        look_at_m: tuple[float, float, float],
        up: tuple[float, float, float],
        resolution_px: tuple[int, int],
        vertical_fov_deg: float,
        near_plane_m: float = 0.05,
        far_plane_m: float = 220.0,
    ) -> Self:
        """Build a camera using local minus-Z forward and plus-Y up."""
        return cls(
            camera_id=camera_id,
            matrix_world=camera_world_frame_matrix(position_m, look_at_m, up),
            resolution_px=resolution_px,
            vertical_fov_deg=vertical_fov_deg,
            near_plane_m=near_plane_m,
            far_plane_m=far_plane_m,
        )


class RenderFrameSnapshot(BaseModel):
    """One repeatable transform/visibility override applied before rendering."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    frame_id: str = Field(min_length=1)
    frame_index: int = Field(ge=0)
    time_s: float = Field(ge=0.0)
    semantic_transforms: dict[str, Matrix4] = Field(default_factory=dict)
    semantic_visibility: dict[str, bool] = Field(default_factory=dict)


class RenderSampleRequest(BaseModel):
    """One exact camera/frame sample in a request."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    camera_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)


class PreparedRenderScene(BaseModel):
    """Content-addressed backend data reusable across requests."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    prepared_scene_id: str = Field(pattern=SHA256_PATTERN)
    package_digest: str = Field(pattern=SHA256_PATTERN)
    cache_key: str = Field(pattern=SHA256_PATTERN)
    cache_path: Path
    cache_sha256: str = Field(pattern=SHA256_PATTERN)
    cache_hit: bool
    backend_id: str = Field(min_length=1)
    backend_version: str = Field(min_length=1)
    worker_revision: str = Field(min_length=1)
    semantic_ids: tuple[str, ...]
    semantic_bounds_m: dict[str, Bounds3]
    timings_s: dict[str, float]
    counts: dict[str, int]
    peak_rss_bytes: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_measurements(self) -> Self:
        """Require canonical imported inventory and nonnegative measurements."""
        if self.semantic_ids != tuple(sorted(set(self.semantic_ids))):
            raise ValueError("RENDER_PREPARED_SEMANTIC_INVENTORY_NONCANONICAL")
        if set(self.semantic_bounds_m) != set(self.semantic_ids):
            raise ValueError("RENDER_PREPARED_SEMANTIC_BOUNDS_MISMATCH")
        for minimum, maximum in self.semantic_bounds_m.values():
            if any(low > high for low, high in zip(minimum, maximum, strict=True)):
                raise ValueError("RENDER_PREPARED_BOUNDS_INVALID")
        if any(value < 0.0 for value in self.timings_s.values()):
            raise ValueError("RENDER_PREPARE_TIMING_INVALID")
        if any(value < 0 for value in self.counts.values()):
            raise ValueError("RENDER_PREPARE_COUNT_INVALID")
        return self


class OfflineRenderRequest(BaseModel):
    """Explicit, fully accounted render request against one prepared scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    prepared_scene_id: str = Field(pattern=SHA256_PATTERN)
    package_digest: str = Field(pattern=SHA256_PATTERN)
    cameras: tuple[RenderCamera, ...] = Field(min_length=1)
    frames: tuple[RenderFrameSnapshot, ...] = Field(min_length=1)
    samples: tuple[RenderSampleRequest, ...] = Field(min_length=1)
    passes: tuple[RenderPass, ...] = Field(min_length=1)
    samples_per_pixel: int = Field(ge=1, le=4096)
    output_dir: Path

    @model_validator(mode="after")
    def validate_request_inventory(self) -> Self:
        """Reject duplicates and dangling camera/frame references."""
        camera_ids = tuple(item.camera_id for item in self.cameras)
        frame_ids = tuple(item.frame_id for item in self.frames)
        sample_ids = tuple(item.sample_id for item in self.samples)
        if len(camera_ids) != len(set(camera_ids)):
            raise ValueError("RENDER_REQUEST_CAMERA_DUPLICATE")
        if len(frame_ids) != len(set(frame_ids)):
            raise ValueError("RENDER_REQUEST_FRAME_DUPLICATE")
        if len(sample_ids) != len(set(sample_ids)):
            raise ValueError("RENDER_REQUEST_SAMPLE_DUPLICATE")
        if len(self.passes) != len(set(self.passes)):
            raise ValueError("RENDER_REQUEST_PASS_DUPLICATE")
        if any(
            sample.camera_id not in set(camera_ids)
            or sample.frame_id not in set(frame_ids)
            for sample in self.samples
        ):
            raise ValueError("RENDER_REQUEST_SAMPLE_REFERENCE_UNKNOWN")
        return self


class RenderPassOutput(BaseModel):
    """One emitted pass output."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pass_id: RenderPass
    path: Path
    sha256: str = Field(pattern=SHA256_PATTERN)
    media_type: str = Field(min_length=1)
    dtype: str = Field(min_length=1)
    shape: tuple[int, ...] = Field(min_length=2)
    index: dict[int, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_shape(self) -> Self:
        """Reject zero-sized or incompletely indexed artifacts."""
        if any(value <= 0 for value in self.shape):
            raise ValueError("RENDER_ARTIFACT_REFERENCE_SHAPE_INVALID")
        indexed = self.pass_id in {RenderPass.SEMANTIC_ID, RenderPass.MATERIAL_ID}
        if indexed != bool(self.index):
            raise ValueError("RENDER_ARTIFACT_REFERENCE_INDEX_MAPPING_INVALID")
        if self.index and (
            any(key <= 0 for key in self.index)
            or tuple(self.index) != tuple(sorted(self.index))
            or len(set(self.index.values())) != len(self.index)
        ):
            raise ValueError("RENDER_ARTIFACT_REFERENCE_INDEX_NONCANONICAL")
        return self


class RenderSampleSuccess(BaseModel):
    """Complete output for one requested sample."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    camera_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)
    camera_world_frame_matrix: Matrix4
    artifacts: tuple[RenderPassOutput, ...] = Field(min_length=1)
    timings_s: dict[str, float]
    depth_landmarks_m: tuple[float | None, ...]
    semantic_pixel_counts: dict[str, int] = Field(default_factory=dict)
    material_pixel_counts: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_indexed_pixel_counts(self) -> Self:
        """Require requested indexed outputs to contain mapped visible pixels."""
        indexed_counts = {
            RenderPass.SEMANTIC_ID: self.semantic_pixel_counts,
            RenderPass.MATERIAL_ID: self.material_pixel_counts,
        }
        artifacts = {
            scene_artifact.pass_id: scene_artifact for scene_artifact in self.artifacts
        }
        for pass_id, counts in indexed_counts.items():
            scene_artifact = artifacts.get(pass_id)
            if scene_artifact is None:
                if counts:
                    raise ValueError(
                        "RENDER_SAMPLE_INDEX_COUNTS_WITHOUT_ARTIFACT_REFERENCE"
                    )
                continue
            if not counts or any(value <= 0 for value in counts.values()):
                raise ValueError("RENDER_SAMPLE_INDEX_PASS_BLANK")
            if not set(counts).issubset(scene_artifact.index.values()):
                raise ValueError("RENDER_SAMPLE_INDEX_COUNTS_UNKNOWN")
        return self


class RenderSampleFailure(BaseModel):
    """Structured terminal failure for one requested sample."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sample_id: str = Field(min_length=1)
    code: RenderFailureCode
    detail: str = Field(min_length=1, max_length=8000)


class OfflineRenderResult(BaseModel):
    """Backend-neutral result with exact success/failure accounting."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[OFFLINE_RENDER_SCHEMA_REVISION] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        OFFLINE_RENDER_SCHEMA_REVISION
    )
    request_id: str = Field(min_length=1)
    package_digest: str = Field(pattern=SHA256_PATTERN)
    prepared_scene_id: str = Field(pattern=SHA256_PATTERN)
    backend_id: str = Field(min_length=1)
    backend_version: str = Field(min_length=1)
    worker_revision: str = Field(min_length=1)
    requested_sample_ids: tuple[str, ...] = Field(min_length=1)
    requested_passes: tuple[RenderPass, ...] = Field(min_length=1)
    successes: tuple[RenderSampleSuccess, ...]
    failures: tuple[RenderSampleFailure, ...]
    timings_s: dict[str, float]
    counts: dict[str, int]
    peak_rss_bytes: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_complete_accounting(self) -> Self:
        """Require every request exactly once and every success to have all passes."""
        requested = set(self.requested_sample_ids)
        succeeded = {item.sample_id for item in self.successes}
        failed = {item.sample_id for item in self.failures}
        if len(requested) != len(self.requested_sample_ids):
            raise ValueError("RENDER_RESULT_REQUEST_DUPLICATE")
        if len(succeeded) != len(self.successes) or len(failed) != len(self.failures):
            raise ValueError("RENDER_RESULT_SAMPLE_DUPLICATE")
        if succeeded & failed or succeeded | failed != requested:
            raise ValueError("RENDER_RESULT_ACCOUNTING_MISMATCH")
        expected_passes = set(self.requested_passes)
        for sample in self.successes:
            actual = tuple(item.pass_id for item in sample.artifacts)
            if len(actual) != len(set(actual)) or set(actual) != expected_passes:
                raise ValueError("RENDER_RESULT_PASS_ACCOUNTING_MISMATCH")
        if any(value < 0.0 for value in self.timings_s.values()):
            raise ValueError("RENDER_RESULT_TIMING_INVALID")
        if any(value < 0 for value in self.counts.values()):
            raise ValueError("RENDER_RESULT_COUNT_INVALID")
        return self

    @property
    def complete(self) -> bool:
        """Return whether every requested sample succeeded."""
        return not self.failures and len(self.successes) == len(
            self.requested_sample_ids
        )


class RendererCapabilities(BaseModel):
    """Discoverable offline backend capabilities."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    backend_id: str = Field(min_length=1)
    supported_profiles: tuple[str, ...] = Field(min_length=1)
    supported_passes: tuple[RenderPass, ...] = Field(min_length=1)
    supports_frame_sequences: bool
    supports_content_cache: bool
    supports_persistent_worker: bool


class OfflineRenderer(Protocol):
    """Lifecycle seam implemented by offline rendering backends."""

    @property
    def capabilities(self) -> RendererCapabilities:
        """Return never-overwritten backend capabilities."""

    def prepare(
        self, package: RenderScenePackage, work_dir: Path
    ) -> PreparedRenderScene:
        """Prepare and cache one never-overwritten scene package."""

    def render(
        self, prepared: PreparedRenderScene, request: OfflineRenderRequest
    ) -> OfflineRenderResult:
        """Render explicit samples from one prepared scene."""

    def release(self, prepared: PreparedRenderScene) -> None:
        """Release transient backend data without deleting shared caches."""


def camera_world_frame_matrix(
    position: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up: tuple[float, float, float],
) -> Matrix4:
    """Return the camera world frame transform using Blender's local minus-Z and plus-Y axes."""
    backward = _unit_vector(
        (
            position[0] - look_at[0],
            position[1] - look_at[1],
            position[2] - look_at[2],
        )
    )
    right = _unit_vector(_cross(up, backward))
    camera_up = _cross(backward, right)
    return (
        right[0],
        camera_up[0],
        backward[0],
        position[0],
        right[1],
        camera_up[1],
        backward[1],
        position[1],
        right[2],
        camera_up[2],
        backward[2],
        position[2],
        0.0,
        0.0,
        0.0,
        1.0,
    )


def canonical_digest(value: object) -> str:
    """Hash canonical finite JSON for cache and package identities."""
    return sha256(
        dumps(
            value,
            allow_nan=False,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()


def _cross(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _unit_vector(
    value: tuple[float, float, float],
) -> tuple[float, float, float]:
    magnitude = sqrt(sum(component * component for component in value))
    if magnitude <= 1e-12:
        raise ValueError("RENDER_CAMERA_DEGENERATE_POSE")
    x_m, y_m, z_m = (component / magnitude for component in value)
    return (x_m, y_m, z_m)
