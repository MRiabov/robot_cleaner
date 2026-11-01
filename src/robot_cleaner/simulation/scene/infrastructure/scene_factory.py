"""Admission of M9 scene artifacts and neutral scene lifecycle contracts.

The factory validates kept M8 build scene artifacts before a future ``LOAD-1``
adapter initializes a simulator.  It deliberately does not create a neutral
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
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.simulation.models import (
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    AssetClosure,
    UsdSidecar,
    canonical_json_sha256,
)

_SHA256_PATTERN = r"^[0-9a-f]{64}$"


class ArtifactReference(BaseModel):
    """One kept file artifact reference addressed by location and exact content hash."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifact_reference_id: str = Field(min_length=1)
    location: str = Field(min_length=1)
    sha256: str = Field(pattern=_SHA256_PATTERN)


class SceneArtifacts(BaseModel):
    """Closed M8 build inputs required before the simulation scene is created.

    The inventory digest of the OpenUSD file represents resolved semantic equivalence, while
    file hashes keep the exact episode replay scene artifacts.  The asset-closure
    file reference and resolver-context digest stop a root OpenUSD file from
    resolving different referenced layers on another machine or directory.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    neutral_manifest: ArtifactReference
    openusd_stage: ArtifactReference
    canonical_openusd_stage_inventory_digest: str = Field(pattern=_SHA256_PATTERN)
    openusd_stage_inventory_schema_revision: str = Field(min_length=1)
    sidecar: ArtifactReference
    sidecar_schema_revision: str = Field(min_length=1)
    asset_closure: ArtifactReference
    asset_closure_schema_revision: str = Field(min_length=1)
    resolver_context_digest: str = Field(pattern=_SHA256_PATTERN)
    openusd_exporter_revision: str = Field(min_length=1)
    usd_loader_revision: str = Field(min_length=1)

    @property
    def digest(self) -> str:
        """Return the canonical identity of these scene artifacts."""
        return canonical_data_model_digest(self)


class SceneRevisions(BaseModel):
    """Every non-file revision that can change a scene's behavior."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    generator_revision: str = Field(min_length=1)
    asset_catalog_revision: str = Field(min_length=1)
    renderer_revision: str = Field(min_length=1)
    terrain_revision: str = Field(min_length=1)
    backend_revision: str = Field(min_length=1)
    sensor_rig_revision: str = Field(min_length=1)
    robot_revision: str = Field(min_length=1)
    task_revision: str = Field(min_length=1)


class SceneFactoryRequest(BaseModel):
    """Private runner input for admission of scene artifacts and later scene creation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    simulation_seed: int = Field(ge=0)
    artifacts: SceneArtifacts
    revisions: SceneRevisions
    requested_spawn_candidate_id: str | None = Field(default=None, min_length=1)

    @property
    def request_digest(self) -> str:
        """Identify this external request, including its caller-provided ID."""
        return canonical_data_model_digest(self)

    @property
    def scene_configuration_digest(self) -> str:
        """Identify an equivalent scene artifacts/spawn/backend configuration.

        ``request_id`` is intentionally excluded, so callers can issue distinct
        requests for one reproducible configuration without manufacturing a new
        scene identity.
        """
        return canonical_sha256(self.model_dump(mode="json", exclude={"request_id"}))


class SceneIdentity(BaseModel):
    """Only the policy-safe source identity exposed by a lifecycle session."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_digest: str = Field(pattern=_SHA256_PATTERN)
    scene_configuration_digest: str = Field(pattern=_SHA256_PATTERN)


class SceneFactoryRejectionCode(StrEnum):
    """Stable admission failures for scene artifacts, emitted before backend startup."""

    NEUTRAL_MANIFEST_NOT_REGISTERED = "NEUTRAL_MANIFEST_NOT_REGISTERED"
    OPENUSD_STAGE_FILE_MISMATCH = "OPENUSD_STAGE_FILE_MISMATCH"
    OPENUSD_STAGE_INVENTORY_MISMATCH = "OPENUSD_STAGE_INVENTORY_MISMATCH"
    SIDECAR_MISMATCH = "SIDECAR_MISMATCH"
    ASSET_CLOSURE_MISMATCH = "ASSET_CLOSURE_MISMATCH"
    LOADER_REVISION_MISMATCH = "LOADER_REVISION_MISMATCH"
    UNSUPPORTED_REVISIONS = "UNSUPPORTED_REVISIONS"
    UNKNOWN_OR_INCOMPATIBLE_SPAWN = "UNKNOWN_OR_INCOMPATIBLE_SPAWN"
    NEUTRAL_MANIFEST_MISMATCH = "NEUTRAL_MANIFEST_MISMATCH"
    SPAWN_SOURCE_MISMATCH = "SPAWN_SOURCE_MISMATCH"


class SceneFactoryRejection(BaseModel):
    """Structured admission failure without backend or parser exception leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: SceneFactoryRejectionCode
    detail: str = Field(min_length=1)


class SceneFactoryValidation(BaseModel):
    """Inspectable admission result, including the private resolved spawn ID."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    accepted: bool
    resolved_spawn_candidate_id: str | None = None
    rejections: tuple[SceneFactoryRejection, ...] = ()

    @model_validator(mode="after")
    def validate_consistency(self) -> SceneFactoryValidation:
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


class SceneFactoryRejected(ValueError):
    """Raised only after preserving a structured factory-validation result."""

    def __init__(self, validation: SceneFactoryValidation) -> None:
        super().__init__("scene factory request was rejected")
        self.validation = validation


class RegisteredSceneArtifacts(BaseModel):
    """Factory-local registration of the M8 scene artifacts and spawn choices."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    artifacts: SceneArtifacts
    qualified_spawn_candidate_ids: tuple[str, ...] = Field(min_length=1)
    default_spawn_candidate_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_spawn_candidates(self) -> RegisteredSceneArtifacts:
        """Require one unambiguous, qualified, repeatable default."""
        if len(set(self.qualified_spawn_candidate_ids)) != len(
            self.qualified_spawn_candidate_ids
        ):
            raise ValueError("qualified spawn candidate IDs must be unique")
        if self.default_spawn_candidate_id not in self.qualified_spawn_candidate_ids:
            raise ValueError("default spawn candidate must be qualified")
        return self


class ScenePhase(StrEnum):
    """Lifecycle run state, separate from the backend and task outcome workflow states."""

    READY = "READY"
    TERMINATED = "TERMINATED"
    CLOSED = "CLOSED"


class SceneTerminationReason(StrEnum):
    """Explicit terminal causes available before oracle truth is integrated."""

    REQUESTED = "REQUESTED"


class SceneOutcome(BaseModel):
    """Neutral lifecycle status with no job completion result or oracle truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    phase: ScenePhase
    termination_reason: SceneTerminationReason | None = None


class SceneRuntimeStateSnapshot(BaseModel):
    """Internal M3 adapter snapshot; this is not a policy observation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    identity: SceneIdentity
    runtime_state_snapshot: SimulationRuntimeStateSnapshot


class SceneStepRequest(BaseModel):
    """A bounded explicit request to advance simulator-owned time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    step_count: int = Field(ge=1, le=10_000)


SimulatorBackendActuatorCommand: TypeAlias = (
    DriveVelocityActuatorCommand
    | MastPositionActuatorCommand
    | MastVelocityActuatorCommand
    | WaterSetActuatorCommand
)
SimulatorBackendActuatorCommandResult: TypeAlias = (
    DriveActuatorCommandResult | ActuatorCommandResult
)


class SceneRuntimeActuatorCommandEnvelope(BaseModel):
    """Internal actuator command/result snapshot; policy observations arrive in ``OBS-1``."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    actuator_command: SimulatorBackendActuatorCommand
    result: SimulatorBackendActuatorCommandResult
    runtime_state_snapshot: SceneRuntimeStateSnapshot
    faults: tuple[SimulationFault, ...]


class SceneAdapter(Protocol):
    """Backend contract required by a future ``LOAD-1`` materializer."""

    @property
    def clock(self) -> SimulationClock: ...

    @property
    def faults(self) -> tuple[SimulationFault, ...]: ...

    def reset(self, seed: int | None = None) -> SimulationRuntimeStateSnapshot: ...

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult: ...

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult: ...

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult: ...

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult: ...

    def halt_motion(self) -> None: ...

    def close(self) -> None: ...


class SceneAdapterBuilder(Protocol):
    """A ``LOAD-1`` backend materializer, absent until M8 USD sources exist."""

    def build(
        self,
        request: SceneFactoryRequest,
        resolved_spawn_candidate_id: str,
    ) -> SceneAdapter: ...


class FilesystemSceneArtifactsVerifier:
    """Verify the bytes of the M8 scene artifacts, sidecar metadata, and complete asset closure."""

    def verify(self, artifacts: SceneArtifacts) -> tuple[SceneFactoryRejection, ...]:
        """Return every missing or hash-mismatched file with a stable reason."""
        checks = (
            (
                artifacts.neutral_manifest,
                SceneFactoryRejectionCode.NEUTRAL_MANIFEST_NOT_REGISTERED,
            ),
            (
                artifacts.openusd_stage,
                SceneFactoryRejectionCode.OPENUSD_STAGE_FILE_MISMATCH,
            ),
            (artifacts.sidecar, SceneFactoryRejectionCode.SIDECAR_MISMATCH),
            (
                artifacts.asset_closure,
                SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
            ),
        )
        file_rejections = tuple(
            rejection
            for reference, code in checks
            if (rejection := _verify_artifact_reference(reference, code)) is not None
        )
        if file_rejections:
            return file_rejections
        return (
            *_verify_sidecar_metadata(artifacts),
            *_verify_asset_closure(artifacts),
        )


class SceneSession:
    """Internal lifecycle wrapper that never exposes its full admission request."""

    def __init__(
        self,
        *,
        identity: SceneIdentity,
        simulation_seed: int,
        adapter: SceneAdapter,
    ) -> None:
        self._identity = identity
        self._simulation_seed = simulation_seed
        self._adapter = adapter
        self._outcome = SceneOutcome(phase=ScenePhase.READY)

    @property
    def identity(self) -> SceneIdentity:
        """Return policy-safe identity only, never scene artifacts or spawn truth."""
        return self._identity

    @property
    def outcome(self) -> SceneOutcome:
        """Return the lifecycle run state without implying task success or failure."""
        return self._outcome

    @property
    def clock(self) -> SimulationClock:
        """Expose simulator-owned time so the session is a runtime port.

        The adapter is still the clock owner; the session only forwards it. This
        is what lets `RuntimeController` drive a factory-built session instead of
        a second adapter path.
        """
        return self._adapter.clock

    def reset(self) -> SceneRuntimeStateSnapshot:
        self._require_active()
        return self._envelope(self._adapter.reset(self._simulation_seed))

    def observe(self) -> SceneRuntimeStateSnapshot:
        self._require_active()
        return self._envelope(self._adapter.observe())

    def step(self, request: SceneStepRequest) -> SceneRuntimeStateSnapshot:
        self._require_active()
        return self._envelope(self._adapter.step(request.step_count))

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        self._require_active()
        return self._adapter.execute_drive(actuator_command)

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        self._require_active()
        return self._adapter.execute_mast(actuator_command)

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        self._require_active()
        return self._adapter.execute_mast_velocity(actuator_command)

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        self._require_active()
        return self._adapter.execute_water(actuator_command)

    def halt_motion(self) -> None:
        self._require_active()
        self._adapter.halt_motion()

    def execute(
        self, actuator_command: SimulatorBackendActuatorCommand
    ) -> SceneRuntimeActuatorCommandEnvelope:
        self._require_active()
        result: SimulatorBackendActuatorCommandResult
        if isinstance(actuator_command, DriveVelocityActuatorCommand):
            result = self._adapter.execute_drive(actuator_command)
        elif isinstance(actuator_command, MastPositionActuatorCommand):
            result = self._adapter.execute_mast(actuator_command)
        elif isinstance(actuator_command, MastVelocityActuatorCommand):
            result = self._adapter.execute_mast_velocity(actuator_command)
        else:
            result = self._adapter.execute_water(actuator_command)
        return SceneRuntimeActuatorCommandEnvelope(
            actuator_command=actuator_command,
            result=result,
            runtime_state_snapshot=self._envelope(self._adapter.observe()),
            faults=self._adapter.faults,
        )

    def terminate(self) -> SceneOutcome:
        self._require_active()
        self._adapter.halt_motion()
        self._outcome = SceneOutcome(
            phase=ScenePhase.TERMINATED,
            termination_reason=SceneTerminationReason.REQUESTED,
        )
        return self._outcome

    def close(self) -> SceneOutcome:
        if self._outcome.phase is ScenePhase.CLOSED:
            return self._outcome
        self._adapter.close()
        self._outcome = SceneOutcome(phase=ScenePhase.CLOSED)
        return self._outcome

    def _envelope(
        self, runtime_snapshot: SimulationRuntimeStateSnapshot
    ) -> SceneRuntimeStateSnapshot:
        return SceneRuntimeStateSnapshot(
            identity=self._identity,
            runtime_state_snapshot=runtime_snapshot,
        )

    def _require_active(self) -> None:
        if self._outcome.phase is not ScenePhase.READY:
            raise RuntimeError(f"backend is not active: {self._outcome.phase}")


class RegisteredSceneFactory:
    """Admit registered scene artifacts before a ``LOAD-1`` adapter can run."""

    def __init__(
        self,
        *,
        registered_environments: Iterable[RegisteredSceneArtifacts],
        supported_revisions: Iterable[SceneRevisions],
        adapter_builder: SceneAdapterBuilder,
    ) -> None:
        registrations = tuple(registered_environments)
        self._registered_by_neutral_digest = {
            item.artifacts.neutral_manifest.sha256: item for item in registrations
        }
        if len(self._registered_by_neutral_digest) != len(registrations):
            raise ValueError("neutral manifest digests must identify one registration")
        self._supported_revisions = tuple(supported_revisions)
        self._scene_artifacts_verifier = FilesystemSceneArtifactsVerifier()
        self._adapter_builder = adapter_builder

    def validate(self, request: SceneFactoryRequest) -> SceneFactoryValidation:
        """Verify scene artifacts closure, compatibility, and spawn before the scene is created."""
        registered = self._registered_by_neutral_digest.get(
            request.artifacts.neutral_manifest.sha256
        )
        rejections: list[SceneFactoryRejection] = []
        if registered is None:
            rejections.append(
                SceneFactoryRejection(
                    code=SceneFactoryRejectionCode.NEUTRAL_MANIFEST_NOT_REGISTERED,
                    detail="neutral manifest digest is not registered",
                )
            )
        else:
            rejections.extend(
                _scene_artifacts_mismatches(request.artifacts, registered.artifacts)
            )
        rejections.extend(self._scene_artifacts_verifier.verify(request.artifacts))
        if request.revisions not in self._supported_revisions:
            rejections.append(
                SceneFactoryRejection(
                    code=SceneFactoryRejectionCode.UNSUPPORTED_REVISIONS,
                    detail="request revision set is not supported by this factory",
                )
            )
        if registered is not None:
            resolved_spawn = (
                request.requested_spawn_candidate_id
                or registered.default_spawn_candidate_id
            )
            if resolved_spawn not in registered.qualified_spawn_candidate_ids:
                rejections.append(
                    SceneFactoryRejection(
                        code=SceneFactoryRejectionCode.UNKNOWN_OR_INCOMPATIBLE_SPAWN,
                        detail="requested spawn candidate is not qualified for artifacts",
                    )
                )
        else:
            resolved_spawn = None
        if rejections:
            return SceneFactoryValidation(accepted=False, rejections=tuple(rejections))
        if resolved_spawn is None:
            raise RuntimeError("registered scene must resolve a spawn candidate")
        return SceneFactoryValidation(
            accepted=True,
            resolved_spawn_candidate_id=resolved_spawn,
        )

    def create(self, request: SceneFactoryRequest) -> SceneSession:
        """Build only after scene artifacts admission succeeds; the request stays private."""
        validation = self.validate(request)
        if not validation.accepted:
            raise SceneFactoryRejected(validation)
        resolved_spawn = validation.resolved_spawn_candidate_id
        if resolved_spawn is None:
            raise RuntimeError("accepted factory validation must resolve a spawn")
        return SceneSession(
            identity=SceneIdentity(
                request_digest=request.request_digest,
                scene_configuration_digest=request.scene_configuration_digest,
            ),
            simulation_seed=request.simulation_seed,
            adapter=self._adapter_builder.build(request, resolved_spawn),
        )


def canonical_data_model_digest(value: BaseModel) -> str:
    """Hash a data model using sorted-key JSON and finite standard JSON numbers."""
    return canonical_sha256(value.model_dump(mode="json"))


def canonical_sha256(value: object) -> str:
    """Hash canonical JSON with sorted mappings and no NaN/Infinity representation."""
    return canonical_json_sha256(value)


def _scene_artifacts_mismatches(
    actual: SceneArtifacts,
    expected: SceneArtifacts,
) -> tuple[SceneFactoryRejection, ...]:
    """Compare the scene artifacts component by component without merging failure causes."""
    checks = (
        (
            actual.openusd_stage != expected.openusd_stage,
            SceneFactoryRejectionCode.OPENUSD_STAGE_FILE_MISMATCH,
            "the OpenUSD file differs from the registered scene artifacts",
        ),
        (
            actual.canonical_openusd_stage_inventory_digest
            != expected.canonical_openusd_stage_inventory_digest
            or actual.openusd_stage_inventory_schema_revision
            != expected.openusd_stage_inventory_schema_revision,
            SceneFactoryRejectionCode.OPENUSD_STAGE_INVENTORY_MISMATCH,
            "the canonical OpenUSD inventory differs from the registered scene artifacts",
        ),
        (
            actual.openusd_exporter_revision != expected.openusd_exporter_revision,
            SceneFactoryRejectionCode.OPENUSD_STAGE_INVENTORY_MISMATCH,
            "OpenUSD exporter revision differs from the registered scene artifacts",
        ),
        (
            actual.sidecar != expected.sidecar
            or actual.sidecar_schema_revision != expected.sidecar_schema_revision,
            SceneFactoryRejectionCode.SIDECAR_MISMATCH,
            "sidecar file or schema differs from the registered scene artifacts",
        ),
        (
            actual.asset_closure != expected.asset_closure
            or actual.asset_closure_schema_revision
            != expected.asset_closure_schema_revision
            or actual.resolver_context_digest != expected.resolver_context_digest,
            SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
            "asset closure or resolver context differs from the registered scene artifacts",
        ),
        (
            actual.usd_loader_revision != expected.usd_loader_revision,
            SceneFactoryRejectionCode.LOADER_REVISION_MISMATCH,
            "USD/native loader revision differs from the registered scene artifacts",
        ),
    )
    return tuple(
        SceneFactoryRejection(code=code, detail=detail)
        for mismatch, code, detail in checks
        if mismatch
    )


def _verify_artifact_reference(
    reference: ArtifactReference, code: SceneFactoryRejectionCode
) -> SceneFactoryRejection | None:
    """Return a stable rejection when a declared kept file is unavailable."""
    path = Path(reference.location)
    if not path.is_file():
        return SceneFactoryRejection(
            code=code,
            detail=f"artifact reference is unavailable: {reference.artifact_reference_id}",
        )
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != reference.sha256:
        return SceneFactoryRejection(
            code=code,
            detail=f"artifact reference hash differs: {reference.artifact_reference_id}",
        )
    return None


def _verify_sidecar_metadata(
    artifacts: SceneArtifacts,
) -> tuple[SceneFactoryRejection, ...]:
    """Bind the P2 sidecar's own revision and inventory claims to the request."""
    try:
        sidecar = UsdSidecar.model_validate_json(
            Path(artifacts.sidecar.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        return (
            SceneFactoryRejection(
                code=SceneFactoryRejectionCode.SIDECAR_MISMATCH,
                detail=f"sidecar metadata is invalid: {type(error).__name__}",
            ),
        )
    rejections: list[SceneFactoryRejection] = []
    if sidecar.schema_revision != artifacts.sidecar_schema_revision:
        rejections.append(
            SceneFactoryRejection(
                code=SceneFactoryRejectionCode.SIDECAR_MISMATCH,
                detail="sidecar schema revision differs from the scene artifacts",
            )
        )
    if (
        sidecar.openusd_stage_inventory_schema_revision
        != artifacts.openusd_stage_inventory_schema_revision
        or sidecar.openusd_stage_inventory_digest
        != artifacts.canonical_openusd_stage_inventory_digest
        or sidecar.export_revision != artifacts.openusd_exporter_revision
    ):
        rejections.append(
            SceneFactoryRejection(
                code=SceneFactoryRejectionCode.OPENUSD_STAGE_INVENTORY_MISMATCH,
                detail="sidecar OpenUSD inventory metadata differs from the scene artifacts",
            )
        )
    return tuple(rejections)


def _verify_asset_closure(
    artifacts: SceneArtifacts,
) -> tuple[SceneFactoryRejection, ...]:
    """Verify resolver identity and every file reachable through the closure."""
    try:
        closure = AssetClosure.model_validate_json(
            Path(artifacts.asset_closure.location).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, ValueError) as error:
        return (
            SceneFactoryRejection(
                code=SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
                detail=f"asset closure metadata is invalid: {type(error).__name__}",
            ),
        )
    if (
        closure.schema_revision != artifacts.asset_closure_schema_revision
        or closure.resolver_context_digest != artifacts.resolver_context_digest
    ):
        return (
            SceneFactoryRejection(
                code=SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
                detail="asset closure schema or resolver context differs",
            ),
        )
    rejections = (
        _verify_artifact_reference(
            ArtifactReference(
                artifact_reference_id=entry.artifact_reference_id,
                location=entry.resolved_location,
                sha256=entry.sha256,
            ),
            SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
        )
        for entry in closure.entries
    )
    return tuple(rejection for rejection in rejections if rejection is not None)
