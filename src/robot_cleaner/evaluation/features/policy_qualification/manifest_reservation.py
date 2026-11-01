"""Repeatable disjoint seed sets and sealed reservation contracts."""

from enum import StrEnum
from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SeedSplit(StrEnum):
    SYNTHESIS = "SYNTHESIS"
    DEVELOPMENT = "DEVELOPMENT"
    VALIDATION = "VALIDATION"
    FUTURE_POLICY_QUALIFICATION = "FUTURE_POLICY_QUALIFICATION"
    CHALLENGE = "CHALLENGE"


class SeedPlanBlock(BaseModel):
    """Preregistered contiguous seeds and profile schedule for one split."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    split: SeedSplit
    seed_start: int = Field(ge=0)
    count: int = Field(ge=1)
    profile_ids: tuple[str, ...] = Field(min_length=1)


class SeedPlan(BaseModel):
    """Outcome-independent seed inputs expanded before generation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    plan_revision: str = Field(min_length=1)
    blocks: tuple[SeedPlanBlock, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_disjoint_complete_blocks(self) -> "SeedPlan":
        splits = tuple(block.split for block in self.blocks)
        if len(splits) != len(set(splits)):
            raise ValueError("SEED_PLAN_SPLIT_DUPLICATE")
        seeds = [
            seed
            for block in self.blocks
            for seed in range(block.seed_start, block.seed_start + block.count)
        ]
        if len(seeds) != len(set(seeds)):
            raise ValueError("SEED_PLAN_SEED_OVERLAP")
        if SeedSplit.SYNTHESIS in splits:
            raise ValueError("SEED_PLAN_SYNTHESIS_FORBIDDEN")
        return self


class SeedEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    entry_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    artifact_reference_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_relative_path: str | None = Field(default=None, min_length=1)
    scene_manifest_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    structural_fingerprint_revision: str = Field(min_length=1)
    structural_fingerprint: str = Field(min_length=1)
    job_specification_digest: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    job_completion_eligible: bool | None = None
    mandatory_job_condition_quotas: tuple[str, ...] = ()
    abnormal_soiling_job_condition_quotas: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_canonical_job_condition_quotas(self) -> "SeedEntry":
        if self.mandatory_job_condition_quotas != tuple(
            sorted(set(self.mandatory_job_condition_quotas))
        ):
            raise ValueError("SEED_MANDATORY_JOB_CONDITION_QUOTAS_NONCANONICAL")
        if self.abnormal_soiling_job_condition_quotas != tuple(
            sorted(set(self.abnormal_soiling_job_condition_quotas))
        ):
            raise ValueError("SEED_SOILING_JOB_CONDITION_QUOTAS_NONCANONICAL")
        return self


class SeedReservation(BaseModel):
    """Kept split reservation; sealed outcomes are unavailable to selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reservation_id: str = Field(min_length=1)
    split: SeedSplit
    entries: tuple[SeedEntry, ...] = Field(min_length=1)
    outcomes_sealed: bool = True
    selected_without_prediction_or_policy_outcomes: bool = True

    @model_validator(mode="after")
    def reject_duplicates_and_versioned_near_duplicates(
        self,
    ) -> "SeedReservation":
        ids = [entry.entry_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("SEED_EXACT_DUPLICATE")
        fingerprints = [
            (entry.structural_fingerprint_revision, entry.structural_fingerprint)
            for entry in self.entries
        ]
        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError("SEED_NEAR_DUPLICATE")
        return self


class SeedCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    catalog_revision: str = Field(min_length=1)
    reservations: tuple[SeedReservation, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_split_overlap(self) -> "SeedCatalog":
        seen: set[str] = set()
        seen_fingerprints: set[tuple[str, str]] = set()
        seen_splits: set[SeedSplit] = set()
        for reservation in self.reservations:
            if reservation.split in seen_splits:
                raise ValueError("SEED_SPLIT_RESERVATION_DUPLICATE")
            seen_splits.add(reservation.split)
            current = {entry.entry_id for entry in reservation.entries}
            if seen & current:
                raise ValueError("SEED_SPLIT_OVERLAP")
            seen |= current
            fingerprints = {
                (
                    entry.structural_fingerprint_revision,
                    entry.structural_fingerprint,
                )
                for entry in reservation.entries
            }
            if seen_fingerprints & fingerprints:
                raise ValueError("SEED_SPLIT_NEAR_DUPLICATE")
            seen_fingerprints |= fingerprints
        return self

    @property
    def digest(self) -> str:
        encoded = dumps(
            self.model_dump(mode="json"),
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
        return sha256(encoded).hexdigest()
