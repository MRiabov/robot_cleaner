"""Bind M9 admission to an exact M8 residential source bundle."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    ArtifactReference,
    EnvironmentArtifactBundle,
    EnvironmentFactoryRejection,
    EnvironmentFactoryRejectionCode,
    EnvironmentRevisionBundle,
    FilesystemArtifactVerifier,
    RegisteredEnvironmentArtifacts,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

ENVIRONMENT_REGISTRATION_SCHEMA_REVISION = "m9-residential-source-registration-v1"
ENVIRONMENT_REGISTRATION_CLAIM_BOUNDARY = "ARTIFACT_AND_SPAWN_ADMISSION_ONLY"
USD_NATIVE_LOADER_REVISION = "m8-usd-native-loader-v1"


class ResidentialEnvironmentRegistrationManifest(BaseModel):
    """Serialized ENVF-1 registration without policy-visible scene truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[ENVIRONMENT_REGISTRATION_SCHEMA_REVISION] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        ENVIRONMENT_REGISTRATION_SCHEMA_REVISION
    )
    claim_boundary: Literal[ENVIRONMENT_REGISTRATION_CLAIM_BOUNDARY] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        ENVIRONMENT_REGISTRATION_CLAIM_BOUNDARY
    )
    registration: RegisteredEnvironmentArtifacts
    revisions: EnvironmentRevisionBundle


class ResidentialEnvironmentSourceRejected(ValueError):
    """Structured real-source registration failure before backend startup."""

    def __init__(self, rejections: tuple[EnvironmentFactoryRejection, ...]) -> None:
        super().__init__("residential environment source was rejected")
        self.rejections = rejections


def artifact_reference(path: Path, artifact_id: str) -> ArtifactReference:
    """Address one existing immutable artifact by exact filesystem bytes."""
    resolved = path.resolve()
    if not resolved.is_file():
        raise ValueError(f"ENVF_SOURCE_ARTIFACT_UNAVAILABLE:{artifact_id}")
    return ArtifactReference(
        artifact_id=artifact_id,
        location=str(resolved),
        sha256=sha256(resolved.read_bytes()).hexdigest(),
    )


def build_residential_registration_manifest(
    artifacts: EnvironmentArtifactBundle,
    revisions: EnvironmentRevisionBundle,
) -> ResidentialEnvironmentRegistrationManifest:
    """Derive registered spawn choices and revisions from the exact M8 manifest."""
    scene = _verified_residential_scene(artifacts)
    rejections = _revision_rejections(scene, revisions)
    if rejections:
        raise ResidentialEnvironmentSourceRejected(rejections)
    qualified = tuple(
        candidate.candidate_id
        for candidate in scene.access_plan.spawn_candidates
        if candidate.qualified
    )
    registration = RegisteredEnvironmentArtifacts(
        artifacts=artifacts,
        qualified_spawn_candidate_ids=qualified,
        default_spawn_candidate_id=scene.access_plan.default_spawn_candidate_id,
    )
    return ResidentialEnvironmentRegistrationManifest(
        registration=registration,
        revisions=revisions,
    )


def write_residential_registration_manifest(
    path: Path,
    artifacts: EnvironmentArtifactBundle,
    revisions: EnvironmentRevisionBundle,
) -> ResidentialEnvironmentRegistrationManifest:
    """Write one development or accepted source through the same final contract."""
    manifest = build_residential_registration_manifest(artifacts, revisions)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return manifest


def load_residential_registration_manifest(
    path: Path,
) -> ResidentialEnvironmentRegistrationManifest:
    """Reload and re-derive private spawn truth instead of trusting serialized IDs."""
    try:
        serialized = ResidentialEnvironmentRegistrationManifest.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ResidentialEnvironmentSourceRejected(
            (
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.NEUTRAL_MANIFEST_MISMATCH,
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
        raise ResidentialEnvironmentSourceRejected(
            (
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.SPAWN_SOURCE_MISMATCH,
                    detail=(
                        "serialized spawn registration differs from neutral manifest"
                    ),
                ),
            )
        )
    return serialized


def _verified_residential_scene(
    artifacts: EnvironmentArtifactBundle,
) -> ResidentialSceneSpec:
    rejections = FilesystemArtifactVerifier().verify(artifacts)
    if rejections:
        raise ResidentialEnvironmentSourceRejected(rejections)
    try:
        return ResidentialSceneSpec.model_validate_json(
            Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ResidentialEnvironmentSourceRejected(
            (
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.NEUTRAL_MANIFEST_MISMATCH,
                    detail=f"neutral residential manifest is invalid: {type(error).__name__}",
                ),
            )
        ) from error


def _revision_rejections(
    scene: ResidentialSceneSpec,
    revisions: EnvironmentRevisionBundle,
) -> tuple[EnvironmentFactoryRejection, ...]:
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
        EnvironmentFactoryRejection(
            code=EnvironmentFactoryRejectionCode.UNSUPPORTED_REVISIONS,
            detail=(
                "revision bundle differs from neutral manifest: " + ",".join(mismatches)
            ),
        ),
    )
