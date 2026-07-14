"""M9 POP-1 deterministic population catalog and sealed reservation contracts."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PopulationSplit(StrEnum):
    SYNTHESIS = "SYNTHESIS"
    DEVELOPMENT = "DEVELOPMENT"
    VALIDATION = "VALIDATION"
    FUTURE_QUALIFICATION = "FUTURE_QUALIFICATION"
    CHALLENGE = "CHALLENGE"


class PopulationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    entry_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    artifact_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    structural_fingerprint_revision: str = Field(min_length=1)
    structural_fingerprint: str = Field(min_length=1)


class PopulationReservation(BaseModel):
    """Immutable split reservation; sealed outcomes are unavailable to selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reservation_id: str = Field(min_length=1)
    split: PopulationSplit
    entries: tuple[PopulationEntry, ...] = Field(min_length=1)
    outcomes_sealed: bool = True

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
        for reservation in self.reservations:
            current = {entry.entry_id for entry in reservation.entries}
            if seen & current:
                raise ValueError("POPULATION_SPLIT_OVERLAP")
            seen |= current
        return self
