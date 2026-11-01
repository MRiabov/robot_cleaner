"""Bind M9 admission to the exact M8 residential source scene artifacts."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    ArtifactReference,
    FilesystemSceneArtifactsVerifier,
    RegisteredSceneArtifacts,
    SceneArtifacts,
    SceneFactoryRejection,
    SceneFactoryRejectionCode,
    SceneRevisions,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

SCENE_REGISTRATION_SCHEMA_REVISION = "m9-residential-source-registration-v1"
SCENE_REGISTRATION_CLAIM_SCOPE = "SCENE_ARTIFACTS_AND_SPAWN_ADMISSION_ONLY"
USD_NATIVE_LOADER_REVISION = "m8-usd-native-loader-v1"


class ResidentialSceneRegistrationManifest(BaseModel):
    """Serialized ENVF-1 registration without policy-visible scene truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[SCENE_REGISTRATION_SCHEMA_REVISION] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        SCENE_REGISTRATION_SCHEMA_REVISION
    )
    claim_limits: Literal[SCENE_REGISTRATION_CLAIM_SCOPE] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        SCENE_REGISTRATION_CLAIM_SCOPE
    )
    registration: RegisteredSceneArtifacts
    revisions: SceneRevisions


class ResidentialSceneSourceRejected(ValueError):
    """Structured real-source registration failure before backend startup."""

    def __init__(self, rejections: tuple[SceneFactoryRejection, ...]) -> None:
        super().__init__("residential scene source was rejected")
        self.rejections = rejections


def artifact_reference(path: Path, artifact_reference_id: str) -> ArtifactReference:
    """Address one existing kept file as an artifact reference by exact bytes."""
    resolved = path.resolve()
    if not resolved.is_file():
        raise ValueError(
            f"ENVF_SOURCE_ARTIFACT_REFERENCE_UNAVAILABLE:{artifact_reference_id}"
        )
    return ArtifactReference(
        artifact_reference_id=artifact_reference_id,
        location=str(resolved),
        sha256=sha256(resolved.read_bytes()).hexdigest(),
    )


def build_residential_registration_manifest(
    artifacts: SceneArtifacts,
    revisions: SceneRevisions,
) -> ResidentialSceneRegistrationManifest:
    """Derive registered spawn choices and revisions from the exact M8 manifest."""
    scene = _verified_residential_scene(artifacts)
    rejections = _revision_rejections(scene, revisions)
    if rejections:
        raise ResidentialSceneSourceRejected(rejections)
    qualified = tuple(
        candidate.candidate_id
        for candidate in scene.access_plan.spawn_candidates
        if candidate.qualified
    )
    registration = RegisteredSceneArtifacts(
        artifacts=artifacts,
        qualified_spawn_candidate_ids=qualified,
        default_spawn_candidate_id=scene.access_plan.default_spawn_candidate_id,
    )
    return ResidentialSceneRegistrationManifest(
        registration=registration,
        revisions=revisions,
    )


def write_residential_registration_manifest(
    path: Path,
    artifacts: SceneArtifacts,
    revisions: SceneRevisions,
) -> ResidentialSceneRegistrationManifest:
    """Write one development or accepted source through the same final contract."""
    manifest = build_residential_registration_manifest(artifacts, revisions)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return manifest


def load_residential_registration_manifest(
    path: Path,
) -> ResidentialSceneRegistrationManifest:
    """Reload and re-derive private spawn truth instead of trusting serialized IDs."""
    try:
        serialized = ResidentialSceneRegistrationManifest.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ResidentialSceneSourceRejected(
            (
                SceneFactoryRejection(
                    code=SceneFactoryRejectionCode.NEUTRAL_MANIFEST_MISMATCH,
                    detail=(
                        "registration manifest is unavailable or invalid: "
                        f"{type(error).__name__}"
                    ),
                ),
            )
        ) from error
    derived = build_residential_registration_manifest(
        serialized.registration.artifacts,
        serialized.revisions,
    )
    if derived.registration != serialized.registration:
        raise ResidentialSceneSourceRejected(
            (
                SceneFactoryRejection(
                    code=SceneFactoryRejectionCode.SPAWN_SOURCE_MISMATCH,
                    detail=(
                        "serialized spawn registration differs from neutral manifest"
                    ),
                ),
            )
        )
    return serialized


def _verified_residential_scene(
    artifacts: SceneArtifacts,
) -> ResidentialSceneSpec:
    rejections = FilesystemSceneArtifactsVerifier().verify(artifacts)
    if rejections:
        raise ResidentialSceneSourceRejected(rejections)
    try:
        return ResidentialSceneSpec.model_validate_json(
            Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ResidentialSceneSourceRejected(
            (
                SceneFactoryRejection(
                    code=SceneFactoryRejectionCode.NEUTRAL_MANIFEST_MISMATCH,
                    detail=f"neutral residential manifest is invalid: {type(error).__name__}",
                ),
            )
        ) from error


def _revision_rejections(
    scene: ResidentialSceneSpec,
    revisions: SceneRevisions,
) -> tuple[SceneFactoryRejection, ...]:
    expected = {
        "generator_revision": scene.generator_revision,
        "asset_catalog_revision": scene.asset_catalog_revision,
        "robot_revision": scene.access_plan.robot_revision,
        "task_revision": scene.job_specification.task_revision,
    }
    mismatches = tuple(
        field
        for field, expected_value in expected.items()
        if getattr(revisions, field) != expected_value
    )
    if not mismatches:
        return ()
    return (
        SceneFactoryRejection(
            code=SceneFactoryRejectionCode.UNSUPPORTED_REVISIONS,
            detail=(
                "revision set differs from neutral manifest: " + ",".join(mismatches)
            ),
        ),
    )
