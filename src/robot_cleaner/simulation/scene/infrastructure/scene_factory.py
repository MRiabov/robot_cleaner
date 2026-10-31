"""M9 artifact admission and neutral environment lifecycle contracts.

The factory validates immutable M8 build artifacts before a future ``LOAD-1``
adapter initializes Genesis.  It deliberately does not materialize a neutral
scene, parse OpenUSD, resolve a spawn transform, or expose task/simulator truth
to policy code.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from hashlib import sha256
from pathlib import Path
from typing import Protocol, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    CommandResult,
)
from robot_cleaner.simulation.models import (
    SimulationFault,
    SimulationObservation,
)
from robot_cleaner.simulation.scene.infrastructure.artifact_contracts import (
    AssetClosure,
    UsdStageSidecar,
    canonical_json_sha256,
)

_SHA256_PATTERN = r"^[0-9a-f]{64}$"


class ArtifactReference(BaseModel):
    """One immutable file artifact addressed by location and exact content hash."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_id: str = Field(min_length=1)
    location: str = Field(min_length=1)
    sha256: str = Field(pattern=_SHA256_PATTERN)


class EnvironmentArtifactBundle(BaseModel):
    """Closed M8 build inputs required before simulation materialization.

    The stage-inventory digest represents resolved semantic equivalence, while
    file hashes make the exact replay artifact immutable.  The asset-closure
    artifact and resolver-context digest prevent a root stage from resolving
    different referenced layers on another machine or directory.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    neutral_manifest: ArtifactReference
    openusd_stage: ArtifactReference
    canonical_stage_inventory_digest: str = Field(pattern=_SHA256_PATTERN)
    stage_inventory_schema_revision: str = Field(min_length=1)
    sidecar: ArtifactReference
    sidecar_schema_revision: str = Field(min_length=1)
    asset_closure: ArtifactReference
    asset_closure_schema_revision: str = Field(min_length=1)
    resolver_context_digest: str = Field(pattern=_SHA256_PATTERN)
    openusd_exporter_revision: str = Field(min_length=1)
    usd_loader_revision: str = Field(min_length=1)

    @property
    def digest(self) -> str:
        """Return the canonical artifact-bundle identity."""
        return canonical_model_digest(self)


class EnvironmentRevisionBundle(BaseModel):
    """Every non-file revision that can change an environment's behavior."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    generator_revision: str = Field(min_length=1)
    asset_catalog_revision: str = Field(min_length=1)
    renderer_revision: str = Field(min_length=1)
    terrain_revision: str = Field(min_length=1)
    backend_revision: str = Field(min_length=1)
    sensor_rig_revision: str = Field(min_length=1)
    robot_revision: str = Field(min_length=1)
    task_revision: str = Field(min_length=1)


class EnvironmentFactoryRequest(BaseModel):
    """Private runner input for artifact admission and later materialization."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    simulation_seed: int = Field(ge=0)
    artifacts: EnvironmentArtifactBundle
    revisions: EnvironmentRevisionBundle
    requested_spawn_candidate_id: str | None = Field(default=None, min_length=1)

    @property
    def request_digest(self) -> str:
        """Identify this external request, including its caller-provided ID."""
        return canonical_model_digest(self)

    @property
    def environment_configuration_digest(self) -> str:
        """Identify an equivalent artifact/spawn/backend configuration.

        ``request_id`` is intentionally excluded, so callers can issue distinct
        requests for one reproducible configuration without manufacturing a new
        environment identity.
        """
        return canonical_sha256(self.model_dump(mode="json", exclude={"request_id"}))


class EnvironmentIdentity(BaseModel):
    """Only policy-safe provenance exposed by a lifecycle session."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_digest: str = Field(pattern=_SHA256_PATTERN)
    environment_configuration_digest: str = Field(pattern=_SHA256_PATTERN)


class EnvironmentFactoryRejectionCode(StrEnum):
    """Stable artifact-admission failures emitted before backend startup."""

    NEUTRAL_MANIFEST_NOT_REGISTERED = "NEUTRAL_MANIFEST_NOT_REGISTERED"
    STAGE_ARTIFACT_MISMATCH = "STAGE_ARTIFACT_MISMATCH"
    STAGE_INVENTORY_MISMATCH = "STAGE_INVENTORY_MISMATCH"
    SIDECAR_MISMATCH = "SIDECAR_MISMATCH"
    ASSET_CLOSURE_MISMATCH = "ASSET_CLOSURE_MISMATCH"
    LOADER_REVISION_MISMATCH = "LOADER_REVISION_MISMATCH"
    UNSUPPORTED_REVISIONS = "UNSUPPORTED_REVISIONS"
    UNKNOWN_OR_INCOMPATIBLE_SPAWN = "UNKNOWN_OR_INCOMPATIBLE_SPAWN"
    NEUTRAL_MANIFEST_MISMATCH = "NEUTRAL_MANIFEST_MISMATCH"
    SPAWN_SOURCE_MISMATCH = "SPAWN_SOURCE_MISMATCH"


class EnvironmentFactoryRejection(BaseModel):
    """Structured admission failure without backend or parser exception leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: EnvironmentFactoryRejectionCode
    detail: str = Field(min_length=1)


class EnvironmentFactoryValidation(BaseModel):
    """Inspectable admission result, including the private resolved spawn ID."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    accepted: bool
    resolved_spawn_candidate_id: str | None = None
    rejections: tuple[EnvironmentFactoryRejection, ...] = ()

    @model_validator(mode="after")
    def validate_consistency(self) -> EnvironmentFactoryValidation:
        """Keep success and failure result shapes unambiguous."""
        valid_success = (
            self.accepted
            and not self.rejections
            and self.resolved_spawn_candidate_id is not None
        )
        valid_failure = (
            not self.accepted
            and bool(self.rejections)
            and self.resolved_spawn_candidate_id is None
        )
        if not (valid_success or valid_failure):
            raise ValueError("factory validation must be a complete success or failure")
        return self


class EnvironmentFactoryRejected(ValueError):
    """Raised only after preserving a structured factory-validation result."""

    def __init__(self, validation: EnvironmentFactoryValidation) -> None:
        super().__init__("environment factory request was rejected")
        self.validation = validation


class RegisteredEnvironmentArtifacts(BaseModel):
    """Factory-local registration of one M8 artifact bundle and spawn choices."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifacts: EnvironmentArtifactBundle
    qualified_spawn_candidate_ids: tuple[str, ...] = Field(min_length=1)
    default_spawn_candidate_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_spawn_candidates(self) -> RegisteredEnvironmentArtifacts:
        """Require one unambiguous, qualified deterministic default."""
        if len(set(self.qualified_spawn_candidate_ids)) != len(
            self.qualified_spawn_candidate_ids
        ):
            raise ValueError("qualified spawn candidate IDs must be unique")
        if self.default_spawn_candidate_id not in self.qualified_spawn_candidate_ids:
            raise ValueError("default spawn candidate must be qualified")
        return self


class EnvironmentPhase(StrEnum):
    """Lifecycle state separate from backend and task outcome state machines."""

    READY = "READY"
    TERMINATED = "TERMINATED"
    CLOSED = "CLOSED"


class EnvironmentTerminationReason(StrEnum):
    """Explicit terminal causes available before task-oracle integration."""

    REQUESTED = "REQUESTED"


class EnvironmentOutcome(BaseModel):
    """Neutral lifecycle status with no task-completion result or oracle."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    phase: EnvironmentPhase
    termination_reason: EnvironmentTerminationReason | None = None


class EnvironmentRuntimeObservation(BaseModel):
    """Internal M3 adapter snapshot; this is not a policy observation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    identity: EnvironmentIdentity
    runtime_state_snapshot: SimulationObservation


class EnvironmentStepRequest(BaseModel):
    """A bounded explicit request to advance simulator-owned time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    step_count: int = Field(ge=1, le=10_000)


EnvironmentCommand: TypeAlias = (
    DriveVelocityCommand | MastPositionCommand | WaterSetCommand
)
EnvironmentCommandResult: TypeAlias = CommandResult | ActuatorCommandResult


class EnvironmentRuntimeCommandEnvelope(BaseModel):
    """Internal command/result snapshot; policy-safe records arrive in ``OBS-1``."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    actuator_command: EnvironmentCommand
    result: EnvironmentCommandResult
    runtime_state_snapshot: EnvironmentRuntimeObservation
    faults: tuple[SimulationFault, ...]


class EnvironmentAdapter(Protocol):
    """Backend contract required by a future ``LOAD-1`` materializer."""

    @property
    def faults(self) -> tuple[SimulationFault, ...]: ...

    def reset(self, seed: int | None = None) -> SimulationObservation: ...

    def observe(self) -> SimulationObservation: ...

    def step(self, steps: int = 1) -> SimulationObservation: ...

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult: ...

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult: ...

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult: ...

    def halt_motion(self) -> None: ...

    def close(self) -> None: ...


class EnvironmentAdapterBuilder(Protocol):
    """A ``LOAD-1`` backend materializer, absent until M8 USD sources exist."""

    def build(
        self,
        request: EnvironmentFactoryRequest,
        resolved_spawn_candidate_id: str,
    ) -> EnvironmentAdapter: ...


class FilesystemArtifactVerifier:
    """Verify M8 artifact bytes, sidecar metadata, and complete asset closure."""

    def verify(
        self, artifacts: EnvironmentArtifactBundle
    ) -> tuple[EnvironmentFactoryRejection, ...]:
        """Return every missing or hash-mismatched file with a stable reason."""
        checks = (
            (
                artifacts.neutral_manifest,
                EnvironmentFactoryRejectionCode.NEUTRAL_MANIFEST_NOT_REGISTERED,
            ),
            (
                artifacts.openusd_stage,
                EnvironmentFactoryRejectionCode.STAGE_ARTIFACT_MISMATCH,
            ),
            (artifacts.sidecar, EnvironmentFactoryRejectionCode.SIDECAR_MISMATCH),
            (
                artifacts.asset_closure,
                EnvironmentFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
            ),
        )
        file_rejections = tuple(
            rejection
            for reference, code in checks
            if (rejection := _verify_file_artifact(reference, code)) is not None
        )
        if file_rejections:
            return file_rejections
        return (
            *_verify_sidecar_metadata(artifacts),
            *_verify_asset_closure(artifacts),
        )


class EnvironmentSession:
    """Internal lifecycle facade that never exposes its full admission request."""

    def __init__(
        self,
        *,
        identity: EnvironmentIdentity,
        simulation_seed: int,
        adapter: EnvironmentAdapter,
    ) -> None:
        self._identity = identity
        self._simulation_seed = simulation_seed
        self._adapter = adapter
        self._outcome = EnvironmentOutcome(phase=EnvironmentPhase.READY)

    @property
    def identity(self) -> EnvironmentIdentity:
        """Return policy-safe identity only, never scene artifacts or spawn truth."""
        return self._identity

    @property
    def outcome(self) -> EnvironmentOutcome:
        """Return lifecycle state without implying task success or failure."""
        return self._outcome

    def reset(self) -> EnvironmentRuntimeObservation:
        self._require_active()
        return self._envelope(self._adapter.reset(self._simulation_seed))

    def observe(self) -> EnvironmentRuntimeObservation:
        self._require_active()
        return self._envelope(self._adapter.observe())

    def step(self, request: EnvironmentStepRequest) -> EnvironmentRuntimeObservation:
        self._require_active()
        return self._envelope(self._adapter.step(request.step_count))

    def execute(self, command: EnvironmentCommand) -> EnvironmentRuntimeCommandEnvelope:
        self._require_active()
        result: EnvironmentCommandResult
        if isinstance(command, DriveVelocityCommand):
            result = self._adapter.execute_drive(command)
        elif isinstance(command, MastPositionCommand):
            result = self._adapter.execute_mast(command)
        else:
            result = self._adapter.execute_water(command)
        return EnvironmentRuntimeCommandEnvelope(
            actuator_command=command,
            result=result,
            runtime_state_snapshot=self._envelope(self._adapter.observe()),
            faults=self._adapter.faults,
        )

    def terminate(self) -> EnvironmentOutcome:
        self._require_active()
        self._adapter.halt_motion()
        self._outcome = EnvironmentOutcome(
            phase=EnvironmentPhase.TERMINATED,
            termination_reason=EnvironmentTerminationReason.REQUESTED,
        )
        return self._outcome

    def close(self) -> EnvironmentOutcome:
        if self._outcome.phase is EnvironmentPhase.CLOSED:
            return self._outcome
        self._adapter.close()
        self._outcome = EnvironmentOutcome(phase=EnvironmentPhase.CLOSED)
        return self._outcome

    def _envelope(
        self, observation: SimulationObservation
    ) -> EnvironmentRuntimeObservation:
        return EnvironmentRuntimeObservation(
            identity=self._identity,
            runtime_state_snapshot=observation,
        )

    def _require_active(self) -> None:
        if self._outcome.phase is not EnvironmentPhase.READY:
            raise RuntimeError(f"environment is not active: {self._outcome.phase}")


class RegisteredEnvironmentFactory:
    """Admit registered artifact bundles before a ``LOAD-1`` adapter can run."""

    def __init__(
        self,
        *,
        registered_environments: Iterable[RegisteredEnvironmentArtifacts],
        supported_revisions: Iterable[EnvironmentRevisionBundle],
        adapter_builder: EnvironmentAdapterBuilder,
    ) -> None:
        registrations = tuple(registered_environments)
        self._registered_by_neutral_digest = {
            item.artifacts.neutral_manifest.sha256: item for item in registrations
        }
        if len(self._registered_by_neutral_digest) != len(registrations):
            raise ValueError("neutral manifest digests must identify one registration")
        self._supported_revisions = tuple(supported_revisions)
        self._artifact_verifier = FilesystemArtifactVerifier()
        self._adapter_builder = adapter_builder

    def validate(
        self, request: EnvironmentFactoryRequest
    ) -> EnvironmentFactoryValidation:
        """Verify artifact closure, compatibility, and spawn before materialization."""
        registered = self._registered_by_neutral_digest.get(
            request.artifacts.neutral_manifest.sha256
        )
        rejections: list[EnvironmentFactoryRejection] = []
        if registered is None:
            rejections.append(
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.NEUTRAL_MANIFEST_NOT_REGISTERED,
                    detail="neutral manifest digest is not registered",
                )
            )
        else:
            rejections.extend(
                _artifact_mismatches(request.artifacts, registered.artifacts)
            )
        rejections.extend(self._artifact_verifier.verify(request.artifacts))
        if request.revisions not in self._supported_revisions:
            rejections.append(
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.UNSUPPORTED_REVISIONS,
                    detail="request revision bundle is not supported by this factory",
                )
            )
        if registered is not None:
            resolved_spawn = (
                request.requested_spawn_candidate_id
                or registered.default_spawn_candidate_id
            )
            if resolved_spawn not in registered.qualified_spawn_candidate_ids:
                rejections.append(
                    EnvironmentFactoryRejection(
                        code=EnvironmentFactoryRejectionCode.UNKNOWN_OR_INCOMPATIBLE_SPAWN,
                        detail="requested spawn candidate is not qualified for artifacts",
                    )
                )
        else:
            resolved_spawn = None
        if rejections:
            return EnvironmentFactoryValidation(
                accepted=False, rejections=tuple(rejections)
            )
        if resolved_spawn is None:
            raise RuntimeError("registered environment must resolve a spawn candidate")
        return EnvironmentFactoryValidation(
            accepted=True,
            resolved_spawn_candidate_id=resolved_spawn,
        )

    def create(self, request: EnvironmentFactoryRequest) -> EnvironmentSession:
        """Build only after artifact admission succeeds; the request stays private."""
        validation = self.validate(request)
        if not validation.accepted:
            raise EnvironmentFactoryRejected(validation)
        resolved_spawn = validation.resolved_spawn_candidate_id
        if resolved_spawn is None:
            raise RuntimeError("accepted factory validation must resolve a spawn")
        return EnvironmentSession(
            identity=EnvironmentIdentity(
                request_digest=request.request_digest,
                environment_configuration_digest=request.environment_configuration_digest,
            ),
            simulation_seed=request.simulation_seed,
            adapter=self._adapter_builder.build(request, resolved_spawn),
        )


def canonical_model_digest(value: BaseModel) -> str:
    """Hash a model using sorted-key JSON and finite standard JSON numbers."""
    return canonical_sha256(value.model_dump(mode="json"))


def canonical_sha256(value: object) -> str:
    """Hash canonical JSON with sorted mappings and no NaN/Infinity representation."""
    return canonical_json_sha256(value)


def _artifact_mismatches(
    actual: EnvironmentArtifactBundle,
    expected: EnvironmentArtifactBundle,
) -> tuple[EnvironmentFactoryRejection, ...]:
    """Compare every semantic artifact boundary without collapsing failure causes."""
    checks = (
        (
            actual.openusd_stage != expected.openusd_stage,
            EnvironmentFactoryRejectionCode.STAGE_ARTIFACT_MISMATCH,
            "OpenUSD stage artifact differs from the registered bundle",
        ),
        (
            actual.canonical_stage_inventory_digest
            != expected.canonical_stage_inventory_digest
            or actual.stage_inventory_schema_revision
            != expected.stage_inventory_schema_revision,
            EnvironmentFactoryRejectionCode.STAGE_INVENTORY_MISMATCH,
            "canonical stage inventory differs from the registered bundle",
        ),
        (
            actual.openusd_exporter_revision != expected.openusd_exporter_revision,
            EnvironmentFactoryRejectionCode.STAGE_INVENTORY_MISMATCH,
            "OpenUSD exporter revision differs from the registered bundle",
        ),
        (
            actual.sidecar != expected.sidecar
            or actual.sidecar_schema_revision != expected.sidecar_schema_revision,
            EnvironmentFactoryRejectionCode.SIDECAR_MISMATCH,
            "sidecar artifact or schema differs from the registered bundle",
        ),
        (
            actual.asset_closure != expected.asset_closure
            or actual.asset_closure_schema_revision
            != expected.asset_closure_schema_revision
            or actual.resolver_context_digest != expected.resolver_context_digest,
            EnvironmentFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
            "asset closure or resolver context differs from the registered bundle",
        ),
        (
            actual.usd_loader_revision != expected.usd_loader_revision,
            EnvironmentFactoryRejectionCode.LOADER_REVISION_MISMATCH,
            "USD/native loader revision differs from the registered bundle",
        ),
    )
    return tuple(
        EnvironmentFactoryRejection(code=code, detail=detail)
        for mismatch, code, detail in checks
        if mismatch
    )


def _verify_file_artifact(
    reference: ArtifactReference, code: EnvironmentFactoryRejectionCode
) -> EnvironmentFactoryRejection | None:
    """Return a stable rejection when a declared immutable artifact is unavailable."""
    path = Path(reference.location)
    if not path.is_file():
        return EnvironmentFactoryRejection(
            code=code,
            detail=f"artifact is unavailable: {reference.artifact_id}",
        )
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != reference.sha256:
        return EnvironmentFactoryRejection(
            code=code,
            detail=f"artifact hash differs: {reference.artifact_id}",
        )
    return None


def _verify_sidecar_metadata(
    artifacts: EnvironmentArtifactBundle,
) -> tuple[EnvironmentFactoryRejection, ...]:
    """Bind the P2 sidecar's own revision and inventory claims to the request."""
    try:
        sidecar = UsdStageSidecar.model_validate_json(
            Path(artifacts.sidecar.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        return (
            EnvironmentFactoryRejection(
                code=EnvironmentFactoryRejectionCode.SIDECAR_MISMATCH,
                detail=f"sidecar metadata is invalid: {type(error).__name__}",
            ),
        )
    rejections: list[EnvironmentFactoryRejection] = []
    if sidecar.schema_revision != artifacts.sidecar_schema_revision:
        rejections.append(
            EnvironmentFactoryRejection(
                code=EnvironmentFactoryRejectionCode.SIDECAR_MISMATCH,
                detail="sidecar schema revision differs from the artifact bundle",
            )
        )
    if (
        sidecar.stage_inventory_schema_revision
        != artifacts.stage_inventory_schema_revision
        or sidecar.stage_inventory_digest != artifacts.canonical_stage_inventory_digest
        or sidecar.export_revision != artifacts.openusd_exporter_revision
    ):
        rejections.append(
            EnvironmentFactoryRejection(
                code=EnvironmentFactoryRejectionCode.STAGE_INVENTORY_MISMATCH,
                detail="sidecar stage inventory metadata differs from the artifact bundle",
            )
        )
    return tuple(rejections)


def _verify_asset_closure(
    artifacts: EnvironmentArtifactBundle,
) -> tuple[EnvironmentFactoryRejection, ...]:
    """Verify resolver identity and every file reachable through the closure."""
    try:
        closure = AssetClosure.model_validate_json(
            Path(artifacts.asset_closure.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        return (
            EnvironmentFactoryRejection(
                code=EnvironmentFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
                detail=f"asset closure metadata is invalid: {type(error).__name__}",
            ),
        )
    if (
        closure.schema_revision != artifacts.asset_closure_schema_revision
        or closure.resolver_context_digest != artifacts.resolver_context_digest
    ):
        return (
            EnvironmentFactoryRejection(
                code=EnvironmentFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
                detail="asset closure schema or resolver context differs",
            ),
        )
    rejections = (
        _verify_file_artifact(
            ArtifactReference(
                artifact_id=entry.artifact_id,
                location=entry.resolved_location,
                sha256=entry.sha256,
            ),
            EnvironmentFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
        )
        for entry in closure.entries
    )
    return tuple(rejection for rejection in rejections if rejection is not None)
