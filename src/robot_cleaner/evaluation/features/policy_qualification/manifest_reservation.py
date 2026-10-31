"""Deterministic disjoint population and sealed reservation contracts."""

from enum import StrEnum
from hashlib import sha256
from json import dumps

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PopulationSplit(StrEnum):
    SYNTHESIS = "SYNTHESIS"
    DEVELOPMENT = "DEVELOPMENT"
    VALIDATION = "VALIDATION"
    FUTURE_POLICY_QUALIFICATION = "FUTURE_POLICY_QUALIFICATION"
    CHALLENGE = "CHALLENGE"


class PopulationPlanBlock(BaseModel):
    """Preregistered contiguous seeds and profile schedule for one split."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    split: PopulationSplit
    seed_start: int = Field(ge=0)
    count: int = Field(ge=1)
    profile_ids: tuple[str, ...] = Field(min_length=1)


class PopulationPlan(BaseModel):
    """Outcome-independent population inputs expanded before generation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    plan_revision: str = Field(min_length=1)
    blocks: tuple[PopulationPlanBlock, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_disjoint_complete_blocks(self) -> "PopulationPlan":
        splits = tuple(block.split for block in self.blocks)
        if len(splits) != len(set(splits)):
            raise ValueError("POPULATION_PLAN_SPLIT_DUPLICATE")
        seeds = [
            seed
            for block in self.blocks
            for seed in range(block.seed_start, block.seed_start + block.count)
        ]
        if len(seeds) != len(set(seeds)):
            raise ValueError("POPULATION_PLAN_SEED_OVERLAP")
        if PopulationSplit.SYNTHESIS in splits:
            raise ValueError("POPULATION_PLAN_SYNTHESIS_FORBIDDEN")
        return self


class PopulationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    entry_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    artifact_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_relative_path: str | None = Field(default=None, min_length=1)
    scene_manifest_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    structural_fingerprint_revision: str = Field(min_length=1)
    structural_fingerprint: str = Field(min_length=1)
    task_truth_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    completion_eligible: bool | None = None
    mandatory_strata: tuple[str, ...] = ()
    abnormal_soiling_strata: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_canonical_strata(self) -> "PopulationEntry":
        if self.mandatory_strata != tuple(sorted(set(self.mandatory_strata))):
            raise ValueError("POPULATION_MANDATORY_STRATA_NONCANONICAL")
        if self.abnormal_soiling_strata != tuple(
            sorted(set(self.abnormal_soiling_strata))
        ):
            raise ValueError("POPULATION_SOILING_STRATA_NONCANONICAL")
        return self


class PopulationReservation(BaseModel):
    """Immutable split reservation; sealed outcomes are unavailable to selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reservation_id: str = Field(min_length=1)
    split: PopulationSplit
    entries: tuple[PopulationEntry, ...] = Field(min_length=1)
    outcomes_sealed: bool = True
    selected_without_model_or_policy_outcomes: bool = True

    @model_validator(mode="after")
    def reject_duplicates_and_versioned_near_duplicates(
        self,
    ) -> "PopulationReservation":
        ids = [entry.entry_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("POPULATION_EXACT_DUPLICATE")
        fingerprints = [
            (entry.structural_fingerprint_revision, entry.structural_fingerprint)
            for entry in self.entries
        ]
        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError("POPULATION_NEAR_DUPLICATE")
        return self


class PopulationCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    catalog_revision: str = Field(min_length=1)
    reservations: tuple[PopulationReservation, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def reject_split_overlap(self) -> "PopulationCatalog":
        seen: set[str] = set()
        seen_fingerprints: set[tuple[str, str]] = set()
        seen_splits: set[PopulationSplit] = set()
        for reservation in self.reservations:
            if reservation.split in seen_splits:
                raise ValueError("POPULATION_SPLIT_RESERVATION_DUPLICATE")
            seen_splits.add(reservation.split)
            current = {entry.entry_id for entry in reservation.entries}
            if seen & current:
                raise ValueError("POPULATION_SPLIT_OVERLAP")
            seen |= current
            fingerprints = {
                (
                    entry.structural_fingerprint_revision,
                    entry.structural_fingerprint,
                )
                for entry in reservation.entries
            }
            if seen_fingerprints & fingerprints:
                raise ValueError("POPULATION_SPLIT_NEAR_DUPLICATE")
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
