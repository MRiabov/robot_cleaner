"""Physically separated, never-overwritten M9 records and append-only raw traces."""

from __future__ import annotations

from fcntl import LOCK_EX, LOCK_SH, LOCK_UN, flock
from hashlib import sha256
from json import dumps
from os import fsync
from pathlib import Path
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.features.job_records.trace import RawTrace, RawTraceEntry
from robot_cleaner.evaluation.features.job_records.truth import (
    AuthorizedEvaluationPair,
    AuthorizedTrainingPair,
    EvaluatorTruth,
    PolicyObservationRecord,
    TrainingTruth,
)

EntryT = TypeVar("EntryT", bound=BaseModel)
StorageView = Literal["policy", "training", "evaluator"]


class EpisodeStorageRoots(BaseModel):
    """Four distinct filesystem capabilities for one M9 storage deployment."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    policy_root: Path
    training_root: Path
    evaluator_root: Path
    trace_root: Path

    @model_validator(mode="after")
    def require_distinct_roots(self) -> "EpisodeStorageRoots":
        roots = tuple(
            path.resolve()
            for path in (
                self.policy_root,
                self.training_root,
                self.evaluator_root,
                self.trace_root,
            )
        )
        if len(set(roots)) != len(roots):
            raise ValueError("M9_STORAGE_ROOTS_NOT_PHYSICALLY_SEPARATE")
        return self


class StoredContentReference(BaseModel):
    """Opaque content identity that never discloses a local filesystem path."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    namespace: StorageView
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @property
    def uri(self) -> str:
        return f"artifact-reference:m9-{self.namespace}:sha256:{self.sha256}"


class StoredTraceEntryReference(BaseModel):
    """Opaque identity for one entry in an append-only raw trace."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    trace_id_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sequence_id: int = Field(ge=0)
    entry_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @property
    def uri(self) -> str:
        return (
            "artifact-reference:m9-raw-trace:sha256:"
            f"{self.trace_id_sha256}#sequence={self.sequence_id}:"
            f"sha256={self.entry_sha256}"
        )


class _TraceLineEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    entry: RawTraceEntry
    entry_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    previous_entry_sha256: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
    )


class _ContentAddressedEntryStore(Generic[EntryT]):
    def __init__(
        self,
        root: Path,
        namespace: StorageView,
        entry_data_model_type: type[EntryT],
    ) -> None:
        self.root = root.resolve()
        self.namespace = namespace
        self._entry_data_model_type = entry_data_model_type
        self._records = self.root / "records"
        self._records.mkdir(mode=0o700, parents=True, exist_ok=True)

    def append(self, entry: EntryT) -> StoredContentReference:
        validated = self._entry_data_model_type.model_validate(entry)
        document = _canonical_data_model_bytes(validated)
        digest = sha256(document).hexdigest()
        destination = self._records / f"{digest}.json"
        try:
            with destination.open("xb") as stream:
                stream.write(document)
                stream.flush()
                fsync(stream.fileno())
        except FileExistsError:
            if destination.read_bytes() != document:
                raise RuntimeError(
                    "M9_CONTENT_ADDRESSED_ENTRY_DIGEST_COLLISION"
                ) from None
        return StoredContentReference(namespace=self.namespace, sha256=digest)

    def read(self, reference: StoredContentReference) -> EntryT:
        if reference.namespace != self.namespace:
            raise ValueError("M9_STORAGE_REFERENCE_NAMESPACE_MISMATCH")
        source = self._records / f"{reference.sha256}.json"
        try:
            document = source.read_bytes()
        except OSError as error:
            raise ValueError("M9_STORAGE_ENTRY_UNAVAILABLE") from error
        if sha256(document).hexdigest() != reference.sha256:
            raise ValueError("M9_STORAGE_ENTRY_DIGEST_MISMATCH")
        return self._entry_data_model_type.model_validate_json(document)


class PolicyObservationStore(_ContentAddressedEntryStore[PolicyObservationRecord]):
    """The only entry store capability supplied to policy consumers."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, "policy", PolicyObservationRecord)


class TrainingTruthStore(_ContentAddressedEntryStore[TrainingTruth]):
    """Training-only truth capability, separate from policy and evaluation."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, "training", TrainingTruth)


class EvaluatorTruthStore(_ContentAddressedEntryStore[EvaluatorTruth]):
    """Evaluator-only truth capability, separate from policy and training."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, "evaluator", EvaluatorTruth)


class AuthorizedTrainingReader:
    """Explicitly join policy and training stores by complete policy observation identity."""

    def __init__(
        self,
        policy: PolicyObservationStore,
        truth: TrainingTruthStore,
    ) -> None:
        _require_distinct_store_roots(policy.root, truth.root)
        self._policy = policy
        self._truth = truth

    def read(
        self,
        policy_reference: StoredContentReference,
        truth_reference: StoredContentReference,
    ) -> AuthorizedTrainingPair:
        return AuthorizedTrainingPair(
            policy=self._policy.read(policy_reference),
            truth=self._truth.read(truth_reference),
        )


class AuthorizedEvaluationReader:
    """Evaluator-only join; policy readers never receive this capability."""

    def __init__(
        self,
        policy: PolicyObservationStore,
        truth: EvaluatorTruthStore,
    ) -> None:
        _require_distinct_store_roots(policy.root, truth.root)
        self._policy = policy
        self._truth = truth

    def read(
        self,
        policy_reference: StoredContentReference,
        truth_reference: StoredContentReference,
    ) -> AuthorizedEvaluationPair:
        return AuthorizedEvaluationPair(
            policy=self._policy.read(policy_reference),
            truth=self._truth.read(truth_reference),
        )


class RawTraceStore:
    """Locked append-only JSONL storage with repeatable validated episode replay."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self._traces = self.root / "traces"
        self._traces.mkdir(mode=0o700, parents=True, exist_ok=True)

    def append(self, trace_id: str, entry: RawTraceEntry) -> StoredTraceEntryReference:
        validated = RawTraceEntry.model_validate(entry)
        directory, trace_digest = self._trace_directory(trace_id)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._ensure_metadata(directory, trace_id)
        lock_path = directory / ".append.lock"
        with lock_path.open("a+b") as lock:
            flock(lock.fileno(), LOCK_EX)
            try:
                records = self._read_records(directory)
                RawTrace(trace_id=trace_id, records=records + (validated,))
                entry_bytes = _canonical_data_model_bytes(validated)
                entry_digest = sha256(entry_bytes).hexdigest()
                previous_digest = (
                    None
                    if not records
                    else sha256(_canonical_data_model_bytes(records[-1])).hexdigest()
                )
                document = _canonical_data_model_bytes(
                    _TraceLineEnvelope(
                        entry=validated,
                        entry_sha256=entry_digest,
                        previous_entry_sha256=previous_digest,
                    )
                )
                with (directory / "records.jsonl").open("ab", buffering=0) as stream:
                    if stream.write(document) != len(document):
                        raise OSError("M9_TRACE_APPEND_INCOMPLETE")
                    fsync(stream.fileno())
            finally:
                flock(lock.fileno(), LOCK_UN)
        return StoredTraceEntryReference(
            trace_id_sha256=trace_digest,
            sequence_id=validated.sequence_id,
            entry_sha256=entry_digest,
        )

    def episode_replay(self, trace_id: str) -> RawTrace:
        directory, _ = self._trace_directory(trace_id)
        self._validate_metadata(directory, trace_id)
        lock_path = directory / ".append.lock"
        with lock_path.open("a+b") as lock:
            flock(lock.fileno(), LOCK_SH)
            try:
                records = self._read_records(directory)
            finally:
                flock(lock.fileno(), LOCK_UN)
        return RawTrace(trace_id=trace_id, records=records)

    def _trace_directory(self, trace_id: str) -> tuple[Path, str]:
        if not trace_id:
            raise ValueError("M9_TRACE_ID_EMPTY")
        digest = sha256(trace_id.encode()).hexdigest()
        return self._traces / digest, digest

    @staticmethod
    def _ensure_metadata(directory: Path, trace_id: str) -> None:
        path = directory / "metadata.json"
        document = _canonical_json_bytes({"trace_id": trace_id})
        try:
            with path.open("xb") as stream:
                stream.write(document)
                stream.flush()
                fsync(stream.fileno())
        except FileExistsError:
            if path.read_bytes() != document:
                raise ValueError("M9_TRACE_ID_DIGEST_COLLISION") from None

    @staticmethod
    def _validate_metadata(directory: Path, trace_id: str) -> None:
        try:
            document = (directory / "metadata.json").read_bytes()
        except OSError as error:
            raise ValueError("M9_TRACE_UNAVAILABLE") from error
        if document != _canonical_json_bytes({"trace_id": trace_id}):
            raise ValueError("M9_TRACE_ID_DIGEST_COLLISION")

    @staticmethod
    def _read_records(directory: Path) -> tuple[RawTraceEntry, ...]:
        path = directory / "records.jsonl"
        if not path.exists():
            return ()
        try:
            lines = path.read_bytes().splitlines()
            envelopes = tuple(
                _TraceLineEnvelope.model_validate_json(line) for line in lines
            )
            previous_digest: str | None = None
            records: list[RawTraceEntry] = []
            for envelope in envelopes:
                actual_digest = sha256(
                    _canonical_data_model_bytes(envelope.entry)
                ).hexdigest()
                if (
                    envelope.entry_sha256 != actual_digest
                    or envelope.previous_entry_sha256 != previous_digest
                ):
                    raise ValueError("M9_TRACE_HASH_CHAIN_MISMATCH")
                records.append(envelope.entry)
                previous_digest = actual_digest
            return tuple(records)
        except (OSError, ValueError) as error:
            raise ValueError("M9_TRACE_STORAGE_CORRUPT") from error


class SeparatedEpisodeStores:
    """Construct all capabilities only at the trusted storage composition root."""

    def __init__(self, scene_arrangement: EpisodeStorageRoots) -> None:
        self.policy = PolicyObservationStore(scene_arrangement.policy_root)
        self.training = TrainingTruthStore(scene_arrangement.training_root)
        self.evaluator = EvaluatorTruthStore(scene_arrangement.evaluator_root)
        self.trace = RawTraceStore(scene_arrangement.trace_root)


def _require_distinct_store_roots(first: Path, second: Path) -> None:
    if first.resolve() == second.resolve():
        raise ValueError("M9_STORAGE_ROOTS_NOT_PHYSICALLY_SEPARATE")


def _canonical_data_model_bytes(data_model: BaseModel) -> bytes:
    return _canonical_json_bytes(data_model.model_dump(mode="json"))


def _canonical_json_bytes(value: object) -> bytes:
    return (
        dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n"
    ).encode()
