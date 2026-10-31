"""Versioned evidence contracts for Milestone 8 environment qualification.

The qualification layer is deliberately simulator-neutral.  It consumes an
immutable compiled scene and records why a capability predicate passed, failed,
or could not be evaluated; requested profile tags are never evidence.
"""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObjectKind,
    SurfaceMaterial,
)


class CapabilityCategory(StrEnum):
    """Versioned capability-manifest namespaces."""

    GEOMETRY_FORM = "geometry_form"
    AGGREGATE_RELATION = "aggregate_relation"
    REGION_RELATION = "region_relation"
    WINDOW_AXIS = "window_axis"
    TERRAIN_MATERIAL = "terrain_material"
    ASSET = "asset"
    RENDERER_PROFILE = "renderer_profile"
    COMPLEXITY_BOUND = "complexity_bound"


class CapabilityState(StrEnum):
    """Whether a manifest entry is currently supported by the delivered system."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


class PolicyQualificationStatus(StrEnum):
    """A capability outcome; only PASS contributes to qualifying coverage."""

    PASS = "PASS"
    FAIL = "FAIL"
    UNSUPPORTED = "UNSUPPORTED"
    DEFERRED = "DEFERRED"


class CapabilityDefinition(BaseModel):
    """One named capability, including a bounded, inspectable support claim."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    capability_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    category: CapabilityCategory
    capability_state: CapabilityState
    description: Annotated[str, Field(min_length=1)]
    limits: tuple[Annotated[str, Field(min_length=1)], ...] = ()


class CompatibleCapabilityPair(BaseModel):
    """An allowed or explicitly unsupported capability pair."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_capability_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    second_capability_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    capability_state: CapabilityState
    rationale: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def validate_canonical_distinct_pair(self) -> "CompatibleCapabilityPair":
        """Make pair lookup and manifest serialization independent of caller order."""
        if self.first_capability_id >= self.second_capability_id:
            raise ValueError(
                "capability pairs must use ascending distinct capability IDs"
            )
        return self


class CapabilityManifest(BaseModel):
    """The versioned M8 declaration of supported and rejected combinations."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Annotated[int, Field(ge=1)]
    manifest_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    capability_revision: Annotated[str, Field(min_length=1)]
    capabilities: tuple[CapabilityDefinition, ...]
    compatible_pairs: tuple[CompatibleCapabilityPair, ...] = ()

    @model_validator(mode="after")
    def validate_references_and_order(self) -> "CapabilityManifest":
        """Reject ambiguous manifests before they can qualify a scene."""
        capability_ids = tuple(item.capability_id for item in self.capabilities)
        if capability_ids != tuple(sorted(capability_ids)):
            raise ValueError("capabilities must be ordered by capability ID")
        if len(capability_ids) != len(set(capability_ids)):
            raise ValueError("capability IDs must be unique")
        known_ids = set(capability_ids)
        pair_ids = tuple(
            (item.first_capability_id, item.second_capability_id)
            for item in self.compatible_pairs
        )
        if any(set(pair) - known_ids for pair in pair_ids):
            raise ValueError("capability pair references an unknown capability ID")
        if pair_ids != tuple(sorted(pair_ids)):
            raise ValueError("capability pairs must be ordered by capability IDs")
        if len(pair_ids) != len(set(pair_ids)):
            raise ValueError("capability pairs must be unique")
        return self

    @property
    def digest(self) -> str:
        """Return a stable digest of every manifest input that changes qualification."""
        return _digest(self.model_dump(mode="json"))

    def capability(self, capability_id: str) -> CapabilityDefinition:
        """Look up one declared capability or fail closed for unknown identifiers."""
        for capability in self.capabilities:
            if capability.capability_id == capability_id:
                return capability
        raise ValueError(f"unknown capability ID: {capability_id}")


class CoveragePredicate(BaseModel):
    """A typed request for concrete compiled-scene evidence.

    All declared filters must match.  `required_semantic_ids` prevents a broad
    kind/material match from hiding the absence of a required compiled object.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    predicate_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    capability_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    required_kinds: tuple[SceneObjectKind, ...] = ()
    required_materials: tuple[SurfaceMaterial, ...] = ()
    required_semantic_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    require_approach_pose: bool = False

    @model_validator(mode="after")
    def validate_evidence_requirement(self) -> "CoveragePredicate":
        """Prevent a predicate from passing without inspecting scene evidence."""
        if not (
            self.required_kinds
            or self.required_materials
            or self.required_semantic_ids
            or self.require_approach_pose
        ):
            raise ValueError(
                "coverage predicates require at least one evidence condition"
            )
        if len(self.required_semantic_ids) != len(set(self.required_semantic_ids)):
            raise ValueError("required semantic IDs must be unique")
        return self


class DeferredApproval(BaseModel):
    """The traceable authorization required for a deferred qualification outcome."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    owner: Annotated[str, Field(min_length=1)]
    rationale: Annotated[str, Field(min_length=1)]
    approving_reference: Annotated[str, Field(min_length=1)]


class CoveragePredicateResult(BaseModel):
    """One replayable predicate result with its exact matching scene evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    predicate_id: Annotated[str, Field(min_length=1)]
    capability_id: Annotated[str, Field(min_length=1)]
    status: PolicyQualificationStatus
    matching_semantic_ids: tuple[str, ...] = ()
    seed: Annotated[int, Field(ge=0)]
    generator_revision: Annotated[str, Field(min_length=1)]
    asset_catalog_revision: Annotated[str, Field(min_length=1)]
    capability_revision: Annotated[str, Field(min_length=1)]
    deferred_approval: DeferredApproval | None = None
    detail: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def validate_status_metadata(self) -> "CoveragePredicateResult":
        """Keep deferred and unsupported outcomes distinguishable from a pass."""
        if (
            self.status is PolicyQualificationStatus.DEFERRED
            and self.deferred_approval is None
        ):
            raise ValueError("deferred results require owner, rationale, and approval")
        if (
            self.status is not PolicyQualificationStatus.DEFERRED
            and self.deferred_approval
        ):
            raise ValueError("only deferred results may include deferred approval")
        if (
            self.status is PolicyQualificationStatus.PASS
            and not self.matching_semantic_ids
        ):
            raise ValueError(
                "passing results require matching compiled semantic evidence"
            )
        return self


class PolicyQualificationSummary(BaseModel):
    """Outcome counts that cannot collapse unsupported or deferred into pass."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    passed: Annotated[int, Field(ge=0)]
    failed: Annotated[int, Field(ge=0)]
    unsupported: Annotated[int, Field(ge=0)]
    deferred: Annotated[int, Field(ge=0)]


class PolicyQualificationResult(BaseModel):
    """A deterministic evidence bundle for one scene and predicate set."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    policy_qualification_revision: Annotated[str, Field(min_length=1)]
    input_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    results: tuple[CoveragePredicateResult, ...]
    summary: PolicyQualificationSummary

    @model_validator(mode="after")
    def validate_summary(self) -> "PolicyQualificationResult":
        """Guarantee that serialised summary counts reproduce the raw result set."""
        counts = {
            status: sum(item.status is status for item in self.results)
            for status in PolicyQualificationStatus
        }
        expected = PolicyQualificationSummary(
            passed=counts[PolicyQualificationStatus.PASS],
            failed=counts[PolicyQualificationStatus.FAIL],
            unsupported=counts[PolicyQualificationStatus.UNSUPPORTED],
            deferred=counts[PolicyQualificationStatus.DEFERRED],
        )
        if self.summary != expected:
            raise ValueError("qualification summary does not match result statuses")
        return self


class ArtifactEntry(BaseModel):
    """A content-addressed qualification artifact retained for later runners."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    relative_path: Annotated[str, Field(min_length=1)]
    digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    media_type: Annotated[str, Field(min_length=1)]


class ArtifactIndex(BaseModel):
    """The stable index of artifacts emitted by a qualification execution."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Annotated[int, Field(ge=1)]
    policy_qualification_input_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    artifacts: tuple[ArtifactEntry, ...]

    @model_validator(mode="after")
    def validate_artifact_order(self) -> "ArtifactIndex":
        """Keep artifact indexes stable across filesystem iteration order."""
        artifact_ids = tuple(item.artifact_id for item in self.artifacts)
        if artifact_ids != tuple(sorted(artifact_ids)):
            raise ValueError("artifacts must be ordered by artifact ID")
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("artifact IDs must be unique")
        return self

    @property
    def digest(self) -> str:
        """Return the canonical content digest of this index."""
        return _digest(self.model_dump(mode="json"))


def evaluate_coverage_predicate(
    scene: ResidentialSceneSpec,
    manifest: CapabilityManifest,
    predicate: CoveragePredicate,
) -> CoveragePredicateResult:
    """Evaluate one predicate only from compiled scene facts and manifest state."""
    capability = manifest.capability(predicate.capability_id)
    matching_objects = tuple(
        item
        for item in scene.objects
        if (
            not predicate.required_kinds
            or item.scene_object_kind in predicate.required_kinds
        )
        and (
            not predicate.required_materials
            or item.material in predicate.required_materials
        )
        and (
            not predicate.required_semantic_ids
            or item.semantic_id in predicate.required_semantic_ids
        )
    )
    matching_ids = tuple(item.semantic_id for item in matching_objects)
    required_ids_present = set(predicate.required_semantic_ids) <= set(matching_ids)
    approach_present = not predicate.require_approach_pose or bool(scene.approach_poses)
    status = (
        PolicyQualificationStatus.UNSUPPORTED
        if capability.capability_state is CapabilityState.UNSUPPORTED
        else PolicyQualificationStatus.PASS
        if matching_ids and required_ids_present and approach_present
        else PolicyQualificationStatus.FAIL
    )
    detail = (
        "manifest declares this capability unsupported"
        if status is PolicyQualificationStatus.UNSUPPORTED
        else "compiled scene evidence satisfies every predicate condition"
        if status is PolicyQualificationStatus.PASS
        else "compiled scene evidence does not satisfy every predicate condition"
    )
    return CoveragePredicateResult(
        predicate_id=predicate.predicate_id,
        capability_id=predicate.capability_id,
        status=status,
        matching_semantic_ids=matching_ids,
        seed=scene.seed,
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        capability_revision=manifest.capability_revision,
        detail=detail,
    )


def qualify_scene(
    scene: ResidentialSceneSpec,
    manifest: CapabilityManifest,
    predicates: tuple[CoveragePredicate, ...],
    qualification_revision: str,
) -> PolicyQualificationResult:
    """Evaluate a deterministic set of coverage predicates and preserve its digest."""
    input_digest = policy_qualification_input_digest(
        scene, manifest, predicates, qualification_revision
    )
    results = tuple(
        evaluate_coverage_predicate(scene, manifest, predicate)
        for predicate in predicates
    )
    counts = {
        status: sum(result.status is status for result in results)
        for status in PolicyQualificationStatus
    }
    return PolicyQualificationResult(
        policy_qualification_revision=qualification_revision,
        input_digest=input_digest,
        results=results,
        summary=PolicyQualificationSummary(
            passed=counts[PolicyQualificationStatus.PASS],
            failed=counts[PolicyQualificationStatus.FAIL],
            unsupported=counts[PolicyQualificationStatus.UNSUPPORTED],
            deferred=counts[PolicyQualificationStatus.DEFERRED],
        ),
    )


def policy_qualification_input_digest(
    scene: ResidentialSceneSpec,
    manifest: CapabilityManifest,
    predicates: tuple[CoveragePredicate, ...],
    qualification_revision: str,
) -> str:
    """Digest all inputs that can alter scene truth or qualification expectations."""
    return _digest(
        {
            "scene": scene.model_dump(mode="json"),
            "capability_manifest": manifest.model_dump(mode="json"),
            "predicates": [item.model_dump(mode="json") for item in predicates],
            "qualification_revision": qualification_revision,
        }
    )


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()
