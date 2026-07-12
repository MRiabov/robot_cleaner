"""Neutral M9 environment-factory contracts over the existing M3 boundary.

This module deliberately owns request validation and lifecycle envelopes only.
It neither imports Genesis nor interprets scene truth for a policy.  A backend
adapter owns materialization, reset, simulation time, and command execution.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from hashlib import sha256
from typing import Protocol, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.domain.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.results import ActuatorCommandResult, CommandResult
from robot_cleaner.simulation.contracts import SimulationFault, SimulationObservation


class EnvironmentRevisionBundle(BaseModel):
    """Every revision that can change one M9 environment's observable behavior."""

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
    """Immutable input required to build one simulator-neutral environment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    scene_manifest: ResidentialSceneSpec
    revisions: EnvironmentRevisionBundle

    @model_validator(mode="after")
    def validate_scene_provenance(self) -> EnvironmentFactoryRequest:
        """Reject a request that relabels the generated scene's provenance."""
        if self.revisions.generator_revision != self.scene_manifest.generator_revision:
            raise ValueError("generator revision must match the scene manifest")
        if (
            self.revisions.asset_catalog_revision
            != self.scene_manifest.asset_catalog_revision
        ):
            raise ValueError("asset catalog revision must match the scene manifest")
        if self.seed != self.scene_manifest.seed:
            raise ValueError("request seed must match the scene manifest")
        return self

    @property
    def scene_digest(self) -> str:
        """Return the stable digest used to select a registered scene manifest."""
        return _digest(self.scene_manifest)

    @property
    def digest(self) -> str:
        """Return the stable identity for an equivalent factory request."""
        return _digest(self)


class EnvironmentFactoryRejectionCode(StrEnum):
    """Stable failure reasons emitted before a backend can be initialized."""

    SCENE_NOT_REGISTERED = "SCENE_NOT_REGISTERED"
    SCENE_MANIFEST_MISMATCH = "SCENE_MANIFEST_MISMATCH"
    UNSUPPORTED_REVISIONS = "UNSUPPORTED_REVISIONS"


class EnvironmentFactoryRejection(BaseModel):
    """Structured request-validation failure without a backend exception leak."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: EnvironmentFactoryRejectionCode
    detail: str = Field(min_length=1)


class EnvironmentFactoryValidation(BaseModel):
    """Inspectable factory validation result used before materialization."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    accepted: bool
    rejections: tuple[EnvironmentFactoryRejection, ...] = ()

    @model_validator(mode="after")
    def validate_consistency(self) -> EnvironmentFactoryValidation:
        """Keep success and failure result shapes unambiguous."""
        if self.accepted == bool(self.rejections):
            raise ValueError("accepted validation must have no rejections")
        return self


class EnvironmentFactoryRejected(ValueError):
    """Raised only after preserving a structured factory-validation result."""

    def __init__(self, validation: EnvironmentFactoryValidation) -> None:
        super().__init__("environment factory request was rejected")
        self.validation = validation


class EnvironmentPhase(StrEnum):
    """Lifecycle state exposed independently of backend-specific state machines."""

    READY = "READY"
    TERMINATED = "TERMINATED"
    CLOSED = "CLOSED"


class EnvironmentTerminationReason(StrEnum):
    """Explicit terminal causes available before M9 outcome/oracle separation."""

    REQUESTED = "REQUESTED"


class EnvironmentOutcome(BaseModel):
    """Neutral environment lifecycle status with no task-completion oracle."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    phase: EnvironmentPhase
    termination_reason: EnvironmentTerminationReason | None = None


class EnvironmentObservation(BaseModel):
    """M9 envelope around the existing M3 primitive simulator observation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request_digest: str = Field(min_length=1)
    scene_digest: str = Field(min_length=1)
    revisions: EnvironmentRevisionBundle
    observation: SimulationObservation


class EnvironmentStepRequest(BaseModel):
    """A bounded explicit request to advance simulator-owned time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    step_count: int = Field(ge=1, le=10_000)


EnvironmentCommand: TypeAlias = (
    DriveVelocityCommand | MastPositionCommand | WaterSetCommand
)
EnvironmentCommandResult: TypeAlias = CommandResult | ActuatorCommandResult


class EnvironmentCommandEnvelope(BaseModel):
    """One bounded command, result, observation, and fault snapshot."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    command: EnvironmentCommand
    result: EnvironmentCommandResult
    observation: EnvironmentObservation
    faults: tuple[SimulationFault, ...]


class EnvironmentAdapter(Protocol):
    """Backend contract required by a policy-ready environment session."""

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        """Return faults since the most recent reset."""
        ...

    def reset(self, seed: int | None = None) -> SimulationObservation:
        """Reset backend state and return its first simulator-time observation."""
        ...

    def observe(self) -> SimulationObservation:
        """Return the current simulator-time observation."""
        ...

    def step(self, steps: int = 1) -> SimulationObservation:
        """Advance backend simulation time by a bounded explicit step count."""
        ...

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Execute an already-authorized bounded drive command."""
        ...

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        """Execute an already-authorized bounded mast command."""
        ...

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        """Execute an already-authorized bounded water command."""
        ...

    def halt_motion(self) -> None:
        """Put the backend in its deterministic safe stopped condition."""
        ...

    def close(self) -> None:
        """Release backend resources owned by this environment."""
        ...


class EnvironmentAdapterBuilder(Protocol):
    """Backend-owned materializer kept outside policy and runtime modules."""

    def build(self, request: EnvironmentFactoryRequest) -> EnvironmentAdapter:
        """Materialize the registered scene and robot for one validated request."""
        ...


class PolicyReadyEnvironment:
    """Neutral lifecycle facade over a validated, backend-owned environment."""

    def __init__(
        self, request: EnvironmentFactoryRequest, adapter: EnvironmentAdapter
    ) -> None:
        self._request = request
        self._adapter = adapter
        self._outcome = EnvironmentOutcome(phase=EnvironmentPhase.READY)

    @property
    def request(self) -> EnvironmentFactoryRequest:
        """Return the immutable request that created this environment."""
        return self._request

    @property
    def outcome(self) -> EnvironmentOutcome:
        """Return lifecycle state without exposing task-completion truth."""
        return self._outcome

    def reset(self) -> EnvironmentObservation:
        """Reset the backend to the request's fixed seed."""
        self._require_active()
        return self._envelope(self._adapter.reset(self._request.seed))

    def observe(self) -> EnvironmentObservation:
        """Read the current simulator-owned observation."""
        self._require_active()
        return self._envelope(self._adapter.observe())

    def step(self, request: EnvironmentStepRequest) -> EnvironmentObservation:
        """Advance backend time through an explicit bounded request."""
        self._require_active()
        return self._envelope(self._adapter.step(request.step_count))

    def execute(self, command: EnvironmentCommand) -> EnvironmentCommandEnvelope:
        """Dispatch one already-bounded semantic command without policy logic."""
        self._require_active()
        result: EnvironmentCommandResult
        if isinstance(command, DriveVelocityCommand):
            result = self._adapter.execute_drive(command)
        elif isinstance(command, MastPositionCommand):
            result = self._adapter.execute_mast(command)
        else:
            result = self._adapter.execute_water(command)
        return EnvironmentCommandEnvelope(
            command=command,
            result=result,
            observation=self._envelope(self._adapter.observe()),
            faults=self._adapter.faults,
        )

    def terminate(self) -> EnvironmentOutcome:
        """Stop motion without implying task success, failure, or evaluator truth."""
        self._require_active()
        self._adapter.halt_motion()
        self._outcome = EnvironmentOutcome(
            phase=EnvironmentPhase.TERMINATED,
            termination_reason=EnvironmentTerminationReason.REQUESTED,
        )
        return self._outcome

    def close(self) -> EnvironmentOutcome:
        """Release the backend after termination or direct caller cleanup."""
        if self._outcome.phase is EnvironmentPhase.CLOSED:
            return self._outcome
        self._adapter.close()
        self._outcome = EnvironmentOutcome(phase=EnvironmentPhase.CLOSED)
        return self._outcome

    def _envelope(self, observation: SimulationObservation) -> EnvironmentObservation:
        return EnvironmentObservation(
            request_digest=self._request.digest,
            scene_digest=self._request.scene_digest,
            revisions=self._request.revisions,
            observation=observation,
        )

    def _require_active(self) -> None:
        if self._outcome.phase is not EnvironmentPhase.READY:
            raise RuntimeError(f"environment is not active: {self._outcome.phase}")


class RegisteredEnvironmentFactory:
    """Factory that admits only registered manifests and exact supported revisions."""

    def __init__(
        self,
        *,
        registered_scenes: Iterable[ResidentialSceneSpec],
        supported_revisions: Iterable[EnvironmentRevisionBundle],
        adapter_builder: EnvironmentAdapterBuilder,
    ) -> None:
        self._registered_scenes = {_digest(scene): scene for scene in registered_scenes}
        self._supported_revisions = tuple(supported_revisions)
        self._adapter_builder = adapter_builder

    def validate(
        self, request: EnvironmentFactoryRequest
    ) -> EnvironmentFactoryValidation:
        """Reject unknown scenes and stale revision bundles before backend startup."""
        registered_scene = self._registered_scenes.get(request.scene_digest)
        rejections: list[EnvironmentFactoryRejection] = []
        if registered_scene is None:
            rejections.append(
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.SCENE_NOT_REGISTERED,
                    detail=f"scene digest {request.scene_digest} is not registered",
                )
            )
        elif registered_scene != request.scene_manifest:
            rejections.append(
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.SCENE_MANIFEST_MISMATCH,
                    detail="registered scene digest resolved to a different manifest",
                )
            )
        if request.revisions not in self._supported_revisions:
            rejections.append(
                EnvironmentFactoryRejection(
                    code=EnvironmentFactoryRejectionCode.UNSUPPORTED_REVISIONS,
                    detail="request revision bundle is not supported by this factory",
                )
            )
        return EnvironmentFactoryValidation(
            accepted=not rejections,
            rejections=tuple(rejections),
        )

    def create(self, request: EnvironmentFactoryRequest) -> PolicyReadyEnvironment:
        """Build a backend only after structured request validation succeeds."""
        validation = self.validate(request)
        if not validation.accepted:
            raise EnvironmentFactoryRejected(validation)
        return PolicyReadyEnvironment(request, self._adapter_builder.build(request))


def _digest(value: BaseModel) -> str:
    """Hash canonical JSON-mode model data without incidental Python representation."""
    return sha256(value.model_dump_json().encode("utf-8")).hexdigest()
