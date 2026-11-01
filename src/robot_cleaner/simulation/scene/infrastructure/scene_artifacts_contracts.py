"""Simulator-neutral contracts for the kept M8 scene artifacts."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.models import InteractionRole

SHA256_PATTERN = r"^[0-9a-f]{64}$"
USD_SIDECAR_SCHEMA_REVISION = "m8-usd-sidecar-v1"
OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION = "m8-resolved-openusd-stage-inventory-v1"
ASSET_CLOSURE_SCHEMA_REVISION = "m8-asset-closure-v1"


def canonical_json_sha256(value: object) -> str:
    """Hash sorted, compact, finite JSON with stable ASCII encoding."""
    encoded = json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


class UsdSidecarEntry(BaseModel):
    """One neutral semantic scene object mapped to its delivered USD/runtime identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str
    prim_path: str
    geometry_prim_path: str
    geometry_digest: str = Field(pattern=SHA256_PATTERN)
    interaction_role: InteractionRole
    geometry_form: Literal["cube", "mesh"]
    visible: bool = True
    collision_enabled: bool
    entity_name: str = Field(min_length=1)
    entity_locator: str

    @model_validator(mode="after")
    def validate_runtime_delivery(self) -> UsdSidecarEntry:
        """Keep runtime identity and collision semantics explicit and refuse with a reason."""
        if self.entity_name != self.semantic_id:
            raise ValueError("USD_SIDECAR_ENTITY_NAME_MISMATCH")
        if self.entity_locator != f"backend.entity:{self.semantic_id}":
            raise ValueError("USD_SIDECAR_RUNTIME_LOCATOR_MISMATCH")
        if not self.visible:
            raise ValueError("USD_SIDECAR_INVISIBLE_GEOMETRY")
        expected_collision = (
            self.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        )
        if self.collision_enabled is not expected_collision:
            raise ValueError("USD_SIDECAR_COLLISION_ROLE_MISMATCH")
        return self


class UsdSidecar(BaseModel):
    """Versioned neutral inventory accompanying one resolved OpenUSD file."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[USD_SIDECAR_SCHEMA_REVISION] = USD_SIDECAR_SCHEMA_REVISION  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
    openusd_stage_inventory_schema_revision: Literal[
        "m8-resolved-openusd-stage-inventory-v1"
    ] = OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION
    export_revision: str
    inventory_digest: str = Field(pattern=SHA256_PATTERN)
    openusd_stage_inventory_digest: str = Field(pattern=SHA256_PATTERN)
    entries: tuple[UsdSidecarEntry, ...]

    @model_validator(mode="after")
    def validate_inventory(self) -> UsdSidecar:
        """Reject stale, reordered, or duplicate semantic inventory metadata."""
        semantic_ids = tuple(entry.semantic_id for entry in self.entries)
        if semantic_ids != tuple(sorted(semantic_ids)):
            raise ValueError("USD_SIDECAR_NONCANONICAL_ORDER")
        if len(semantic_ids) != len(set(semantic_ids)):
            raise ValueError("USD_SIDECAR_SEMANTIC_ID_COLLISION")
        expected = canonical_json_sha256(
            [entry.model_dump(mode="json") for entry in self.entries]
        )
        if self.inventory_digest != expected:
            raise ValueError("USD_SIDECAR_STALE_INVENTORY")
        return self


class AssetClosureEntry(BaseModel):
    """One exact file reached through an authored OpenUSD asset reference."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_reference_id: str = Field(min_length=1)
    authored_reference: str = Field(min_length=1)
    resolved_location: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)


class AssetClosure(BaseModel):
    """Closed, versioned dependency set and its canonical resolver identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal[ASSET_CLOSURE_SCHEMA_REVISION] = (  # pyrefly: ignore[not-a-type] — pyrefly 1.4.0 rejects a constant inside Literal.
        ASSET_CLOSURE_SCHEMA_REVISION
    )
    resolver_context_digest: str = Field(pattern=SHA256_PATTERN)
    entries: tuple[AssetClosureEntry, ...]

    @model_validator(mode="after")
    def validate_resolver_context(self) -> AssetClosure:
        """Require one canonical mapping from authored references to exact bytes."""
        keys = tuple(
            (entry.authored_reference, entry.artifact_reference_id)
            for entry in self.entries
        )
        if keys != tuple(sorted(keys)):
            raise ValueError("ASSET_CLOSURE_NONCANONICAL_ORDER")
        references = tuple(entry.authored_reference for entry in self.entries)
        artifact_reference_ids = tuple(
            entry.artifact_reference_id for entry in self.entries
        )
        if len(references) != len(set(references)) or len(
            artifact_reference_ids
        ) != len(set(artifact_reference_ids)):
            raise ValueError("ASSET_CLOSURE_REFERENCE_COLLISION")
        if self.resolver_context_digest != asset_resolver_context_digest(self.entries):
            raise ValueError("ASSET_CLOSURE_RESOLVER_CONTEXT_MISMATCH")
        return self


def asset_resolver_context_digest(entries: tuple[AssetClosureEntry, ...]) -> str:
    """Identify the exact authored-reference resolution mapping."""
    return canonical_json_sha256([entry.model_dump(mode="json") for entry in entries])


def write_asset_closure(
    output_path: Path, entries: tuple[AssetClosureEntry, ...]
) -> AssetClosure:
    """Write a repeatable closure after sorting and verifying every member."""
    ordered = tuple(
        sorted(
            entries,
            key=lambda item: (item.authored_reference, item.artifact_reference_id),
        )
    )
    for entry in ordered:
        path = Path(entry.resolved_location)
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != entry.sha256:
            raise ValueError(
                f"ASSET_CLOSURE_MEMBER_MISMATCH:{entry.artifact_reference_id}"
            )
    closure = AssetClosure(
        resolver_context_digest=asset_resolver_context_digest(ordered), entries=ordered
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(closure.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return closure
