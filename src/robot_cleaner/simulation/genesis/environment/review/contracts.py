"""Typed provenance and verdict contracts for real Genesis runtime review."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    ReviewCriterion,
    ReviewVerdict,
)


class RuntimeReviewEvidenceKind(StrEnum):
    """The physical source of a candidate visual-review artifact."""

    GENESIS_CAMERA = "GENESIS_CAMERA"
    BOUNDS_DIAGRAM = "BOUNDS_DIAGRAM"
    RECONSTRUCTED_BOUNDS_IMAGE = "RECONSTRUCTED_BOUNDS_IMAGE"


class RuntimeReviewCheck(BaseModel):
    """A verdict for one visual concern in a runtime-review scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    criterion: ReviewCriterion
    verdict: ReviewVerdict
    rationale: Annotated[str, Field(min_length=1)]
    evidence_passes: tuple[Annotated[str, Field(min_length=1)], ...] = ()


class RuntimeReviewEvidence(BaseModel):
    """Digest-bound review provenance that refuses non-runtime imagery."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_revision: Annotated[str, Field(min_length=1)]
    scene_id: Annotated[str, Field(min_length=1)]
    evidence_kind: RuntimeReviewEvidenceKind
    runtime_scene_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    runtime_mapping_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    artifact_digests: dict[
        Annotated[str, Field(min_length=1)],
        Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")],
    ]
    checks: tuple[RuntimeReviewCheck, ...]

    @model_validator(mode="after")
    def validate_runtime_evidence(self) -> "RuntimeReviewEvidence":
        """Reject diagrams and reconstructed bounds before they can be reviewed."""
        if self.evidence_kind is not RuntimeReviewEvidenceKind.GENESIS_CAMERA:
            raise ValueError(
                f"P3_NON_RUNTIME_REVIEW_EVIDENCE:{self.evidence_kind.value}"
            )
        if not self.artifact_digests:
            raise ValueError("P3_RUNTIME_REVIEW_ARTIFACTS_MISSING")
        criteria = tuple(check.criterion for check in self.checks)
        if set(criteria) != set(ReviewCriterion) or len(criteria) != len(set(criteria)):
            raise ValueError("P3_RUNTIME_REVIEW_VERDICTS_INCOMPLETE")
        return self

    @property
    def digest(self) -> str:
        """Bind future acceptance records to all review inputs and verdicts."""
        return sha256(
            dumps(
                self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
            ).encode()
        ).hexdigest()


def neutral_fixture_checks() -> tuple[RuntimeReviewCheck, ...]:
    """State exactly which P3 conclusions a neutral fixture cannot make."""
    unavailable = {
        ReviewCriterion.MATERIAL_UV: "No P4 material or UV asset is loaded.",
        ReviewCriterion.TRANSPARENCY_GLASS: "The P2 fixture has no glass.",
        ReviewCriterion.LOD_TRANSITION: "The P2 fixture has no LOD chain.",
        ReviewCriterion.LIGHTING: "The fixture uses diagnostic lighting only.",
        ReviewCriterion.REPETITION: "The fixture is not a residential repeated form.",
        ReviewCriterion.TASK_READABILITY: "The fixture has no task overlay or pane.",
    }
    inspectable = {
        ReviewCriterion.GEOMETRY_COHERENCE: ("shaded", "edge", "world-bounds"),
        ReviewCriterion.PROPORTIONS_SCALE: ("shaded", "world-bounds"),
        ReviewCriterion.ATTACHMENT_SUPPORT: ("shaded", "world-bounds"),
        ReviewCriterion.INTERSECTIONS_FLOATING: ("shaded", "edge", "world-bounds"),
        ReviewCriterion.NORMALS_TOPOLOGY: ("normal", "edge"),
        ReviewCriterion.COLLISION_PROXY_FIT: ("collision", "shaded"),
    }
    checks: list[RuntimeReviewCheck] = []
    for criterion in ReviewCriterion:
        if criterion in unavailable:
            checks.append(
                RuntimeReviewCheck(
                    criterion=criterion,
                    verdict=ReviewVerdict.NOT_APPLICABLE,
                    rationale=unavailable[criterion],
                )
            )
        elif criterion in inspectable:
            checks.append(
                RuntimeReviewCheck(
                    criterion=criterion,
                    verdict=ReviewVerdict.NOT_IMPLEMENTED,
                    rationale="Camera evidence exists; a named human reviewer must set this verdict.",
                    evidence_passes=inspectable[criterion],
                )
            )
        else:
            raise RuntimeError(f"P3_UNCLASSIFIED_REVIEW_CRITERION:{criterion}")
    return tuple(checks)
