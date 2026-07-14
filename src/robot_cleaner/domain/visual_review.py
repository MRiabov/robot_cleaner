"""Digest-bound visual review contracts for Milestone 8 model evidence."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


ISOLATED_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "perspective-north-east",
    "perspective-south-west",
)
SCENE_VIEW_IDS = (
    "overview",
    "street",
    "facade-normal",
    "oblique",
    "robot-height",
    "cleaning-head",
    "side-access",
    "backyard",
)


class ReviewVerdict(StrEnum):
    """The allowed outcome for one inspection criterion."""

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReviewCriterion(StrEnum):
    """Every required visual-inspection concern owned by a review record."""

    GEOMETRY_COHERENCE = "GEOMETRY_COHERENCE"
    PROPORTIONS_SCALE = "PROPORTIONS_SCALE"
    ATTACHMENT_SUPPORT = "ATTACHMENT_SUPPORT"
    INTERSECTIONS_FLOATING = "INTERSECTIONS_FLOATING"
    NORMALS_TOPOLOGY = "NORMALS_TOPOLOGY"
    MATERIAL_UV = "MATERIAL_UV"
    TRANSPARENCY_GLASS = "TRANSPARENCY_GLASS"
    COLLISION_PROXY_FIT = "COLLISION_PROXY_FIT"
    LOD_TRANSITION = "LOD_TRANSITION"
    REPETITION = "REPETITION"
    LIGHTING = "LIGHTING"
    TASK_READABILITY = "TASK_READABILITY"


class ReviewDisposition(StrEnum):
    """The disposition of a defect found in a canonical review view."""

    RESOLVED = "RESOLVED"
    DEFERRED = "DEFERRED"


class ReviewDefect(BaseModel):
    """One defect with its view, affected semantics, and explicit resolution."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    view_id: Annotated[str, Field(min_length=1)]
    criterion: ReviewCriterion
    severity: Annotated[int, Field(ge=1, le=4)]
    description: Annotated[str, Field(min_length=1)]
    affected_semantic_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    disposition: ReviewDisposition
    resolution: Annotated[str, Field(min_length=1)]


class ReviewCheck(BaseModel):
    """A criterion verdict with a short inspection rationale."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    criterion: ReviewCriterion
    verdict: ReviewVerdict
    rationale: Annotated[str, Field(min_length=1)]


class CameraManifest(BaseModel):
    """Stable camera and overlay manifest rendered for one review unit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    camera_revision: Annotated[str, Field(min_length=1)]
    view_ids: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]
    overlays: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]


class ReviewUnit(BaseModel):
    """A visible compiled family that must retain one current review record."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_unit_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    model_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    generator_revision: Annotated[str, Field(min_length=1)]
    asset_catalog_revision: Annotated[str, Field(min_length=1)]
    renderer_revision: Annotated[str, Field(min_length=1)]
    camera_manifest: CameraManifest
    semantic_ids: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]

    @model_validator(mode="after")
    def validate_canonical_views(self) -> "ReviewUnit":
        """Require the mandatory isolated or whole-scene camera set."""
        required = (
            SCENE_VIEW_IDS
            if self.review_unit_id.endswith("complete-scene")
            else ISOLATED_VIEW_IDS
        )
        if self.camera_manifest.view_ids != required:
            raise ValueError(
                "review unit camera manifest is missing or reorders required views"
            )
        return self


class VisualReviewRecord(BaseModel):
    """One inspectable, digest-bound visual approval or failure record."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_unit_id: Annotated[str, Field(min_length=1)]
    model_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reviewer_run_id: Annotated[str, Field(min_length=1)]
    checks: tuple[ReviewCheck, ...]
    defects: tuple[ReviewDefect, ...] = ()
    artifact_digests: dict[
        Annotated[str, Field(min_length=1)],
        Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")],
    ]

    @model_validator(mode="after")
    def validate_complete_record(self) -> "VisualReviewRecord":
        """Forbid incomplete or physically meaningful unresolved approvals."""
        criteria = tuple(item.criterion for item in self.checks)
        if set(criteria) != set(ReviewCriterion) or len(criteria) != len(set(criteria)):
            raise ValueError(
                "review records require exactly one verdict for every criterion"
            )
        failed = {
            item.criterion for item in self.checks if item.verdict is ReviewVerdict.FAIL
        }
        not_implemented = {
            item.criterion
            for item in self.checks
            if item.verdict is ReviewVerdict.NOT_IMPLEMENTED
        }
        unresolved = [
            item
            for item in self.defects
            if item.disposition is not ReviewDisposition.RESOLVED
        ]
        if failed:
            raise ValueError("failing review checks cannot receive a complete record")
        if not_implemented or unresolved:
            raise ValueError(
                "deferred review checks or defects cannot receive a complete record"
            )
        if not self.artifact_digests:
            raise ValueError("review records require inspected artifact digests")
        return self


class ReviewRegistry(BaseModel):
    """The qualification gate for current visual review evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    registry_revision: Annotated[str, Field(min_length=1)]
    units: tuple[ReviewUnit, ...]
    records: tuple[VisualReviewRecord, ...]

    @property
    def digest(self) -> str:
        """Return a canonical digest that invalidates changed review inputs."""
        return sha256(
            dumps(
                self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
            ).encode()
        ).hexdigest()

    def qualification_failures(self) -> tuple[str, ...]:
        """Identify every visible unit without a matching current complete review."""
        by_id = {record.review_unit_id: record for record in self.records}
        failures: list[str] = []
        for unit in self.units:
            record = by_id.get(unit.review_unit_id)
            if any(
                debug_revision in unit.renderer_revision
                for debug_revision in ("bounds-diagram", "reconstructed-bounds")
            ):
                failures.append(f"DEBUG_ONLY_EVIDENCE:{unit.review_unit_id}")
            elif record is None:
                failures.append(f"UNREVIEWED:{unit.review_unit_id}")
            elif record.model_digest != unit.model_digest:
                failures.append(f"STALE:{unit.review_unit_id}")
        return tuple(failures)

    def visible_semantic_failures(
        self, visible_semantic_ids: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Fail closed when a compiled visible semantic object lacks a current unit."""
        current_units = {
            unit.review_unit_id: unit
            for unit in self.units
            if not any(
                failure.endswith(unit.review_unit_id)
                for failure in self.qualification_failures()
            )
        }
        registered_ids = {
            semantic_id
            for unit in current_units.values()
            for semantic_id in unit.semantic_ids
        }
        return tuple(
            f"UNREGISTERED:{semantic_id}:{sha256(semantic_id.encode()).hexdigest()}"
            for semantic_id in visible_semantic_ids
            if semantic_id not in registered_ids
        )
