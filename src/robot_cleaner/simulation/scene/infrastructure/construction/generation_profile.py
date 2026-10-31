"""The profile and difficulty controls the residential generator reads."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EnvironmentDifficulty(BaseModel):
    """Explicit orthogonal controls used to produce reproducible scene variation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    terrain: Annotated[int, Field(ge=0, le=3)] = 1
    access: Annotated[int, Field(ge=0, le=3)] = 1
    occlusion: Annotated[int, Field(ge=0, le=3)] = 1
    clutter: Annotated[int, Field(ge=0, le=3)] = 1
    vehicle_proximity: Annotated[int, Field(ge=0, le=3)] = 1


class ResidentialGenerationProfile(BaseModel):
    """Constraints supplied to the compositional residential grammar.

    A profile describes a family of valid sites rather than a complete scene.
    A fixed seed selects one building form and a bounded subset of optional
    features, which permits large deterministic evaluation sets without losing
    the reference-derived constraints that motivated the profile.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    profile_id: Annotated[str, Field(min_length=1)]
    building_forms: Annotated[tuple[str, ...], Field(min_length=1)]
    required_features: tuple[str, ...] = ()
    optional_features: tuple[str, ...] = ()
    min_optional_features: Annotated[int, Field(ge=0)] = 0
    max_optional_features: Annotated[int, Field(ge=0)] = 0
    difficulty: EnvironmentDifficulty = EnvironmentDifficulty()
    source_reference: str | None = None

    @model_validator(mode="after")
    def validate_feature_sampling(self) -> "ResidentialGenerationProfile":
        """Keep supplied grammar constraints unambiguous and sampleable."""
        if len(set(self.building_forms)) != len(self.building_forms):
            raise ValueError("building forms must be unique")
        if len(set(self.required_features)) != len(self.required_features):
            raise ValueError("required features must be unique")
        if len(set(self.optional_features)) != len(self.optional_features):
            raise ValueError("optional features must be unique")
        if set(self.required_features) & set(self.optional_features):
            raise ValueError("required and optional features must not overlap")
        if self.min_optional_features > self.max_optional_features:
            raise ValueError("minimum optional features cannot exceed maximum")
        if self.max_optional_features > len(self.optional_features):
            raise ValueError("maximum optional features exceeds available features")
        return self
