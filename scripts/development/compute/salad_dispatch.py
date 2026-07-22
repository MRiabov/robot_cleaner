"""Submit explicit development jobs to a warm native Salad queue session."""

from __future__ import annotations

import json
import subprocess
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Callable, Protocol, Sequence
from uuid import uuid4

from botocore.exceptions import ClientError

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.development.compute.object_store import (
    ImmutableObjectStore,
    StoredObject,
    r2_bucket,
)
from scripts.development.compute.salad_api import SaladClient
from scripts.development.compute.salad_contracts import (
    SaladJobEnvelope,
    SaladJobResult,
    SaladObjectDownload,
    SaladObjectUpload,
)
from scripts.development.compute.salad_session import (
    SaladDispatchSettings,
    load_salad_dispatch_settings,
)
from scripts.development.compute.salad_source import (
    create_salad_source_overlay,
    source_tree_digest,
)


def execution_profile(command: Sequence[str]) -> ExecutionProfile:
    """Map an allowlisted command to the worker capability it needs."""
    values = tuple(command)
    if values[:2] == ("just", "check"):
        return ExecutionProfile.LOCAL_CHECK
    if len(values) == 2 and values[0] == "just" and values[1].startswith("ml-cpu-"):
        return ExecutionProfile.ML_CPU
    if any("render" in value for value in values):
        return ExecutionProfile.RENDER
    if any("genesis" in value for value in values):
        return ExecutionProfile.GENESIS
    if values[:2] in {("just", "ci"), ("just", "test")}:
        return ExecutionProfile.GENESIS
    return ExecutionProfile.GENERAL_TESTS


class PresignClient(Protocol):
    """Subset of an S3 client used to issue short-lived object capabilities."""

    def generate_presigned_url(
        self,
        client_method: str,
        *,
        Params: dict[str, object],
        ExpiresIn: int,
    ) -> str: ...


@dataclass(frozen=True)
class SaladJobSpec:
    """One command in a batch sharing one exact source identity."""

    command: tuple[str, ...]
    artifact_paths: tuple[str, ...] = ()
    timeout_seconds: int = 1800
    requested_shards: int = 1


class SaladDispatcher:
    """Package source, enqueue one job, and restore its verified artifact."""

    def __init__(
        self,
        *,
        salad: SaladClient,
        settings: SaladDispatchSettings,
        store: ImmutableObjectStore,
        presigner: PresignClient,
        claim_reader: Callable[[str], str | None] | None = None,
    ) -> None:
        self.salad = salad
        self.settings = settings
        self.store = store
        self.presigner = presigner
        self.claim_reader = claim_reader

    def submit(
        self,
        *,
        root: Path,
        command: Sequence[str],
        source_revision: str,
        source_dirty: bool,
        source_digest: str | None,
        source_ref: str | None = None,
        artifact_paths: tuple[str, ...] = (),
        origin: JobOrigin = JobOrigin.DEVELOPMENT,
        timeout_seconds: int = 1800,
    ) -> tuple[RemoteJobRequest, str, SaladJobResult]:
        """Submit one command while reusing the batch implementation."""
        submitted = self.submit_batch(
            root=root,
            specs=(
                SaladJobSpec(
                    command=tuple(command),
                    artifact_paths=artifact_paths,
                    timeout_seconds=timeout_seconds,
                ),
            ),
            source_revision=source_revision,
            source_dirty=source_dirty,
            source_digest=source_digest,
            source_ref=source_ref,
            origin=origin,
        )
        request, job_id, result = submitted[0]
        if result.exit_code != 0:
            raise subprocess.CalledProcessError(result.exit_code, tuple(command))
        return request, job_id, result

    def submit_batch(
        self,
        *,
        root: Path,
        specs: tuple[SaladJobSpec, ...],
        source_revision: str,
        source_dirty: bool,
        source_digest: str | None,
        origin: JobOrigin,
        source_ref: str | None = None,
    ) -> tuple[tuple[RemoteJobRequest, str, SaladJobResult], ...]:
        """Upload one optional overlay, enqueue commands, and collect results."""
        if not specs or len(specs) > 4:
            raise ValueError("SALAD_BATCH_SIZE_INVALID")
        group = self.salad.get_container_group(self.settings.group_name)
        instances = self.salad.instances(self.settings.group_name)
        if group.replicas < 1 or not any(instance.ready for instance in instances):
            raise RuntimeError("SALAD_SESSION_NOT_READY")
        with tempfile.TemporaryDirectory(prefix="salad-dispatch-") as directory:
            observed_digest = source_tree_digest(root, source_revision)
            if source_digest is not None and observed_digest != source_digest:
                raise RuntimeError("SALAD_SOURCE_DIGEST_CHANGED")
            source: StoredObject | None = None
            if source_dirty:
                overlay = create_salad_source_overlay(
                    root, source_revision, Path(directory) / "source-overlay.tar.gz"
                )
                if overlay.manifest.source_digest != observed_digest:
                    raise RuntimeError("SALAD_SOURCE_DIGEST_CHANGED")
                source = self.store.publish_file(
                    overlay.path,
                    namespace="salad-overlay",
                    media_type="application/gzip",
                )
            queued = []
            for spec in specs:
                created = datetime.now(tz=UTC)
                request_id = f"salad-{created:%y%m%d%H%M%S}-{uuid4().hex[:8]}"
                request = RemoteJobRequest(
                    request_id=request_id,
                    origin=origin,
                    base_revision=source_revision,
                    source_ref=source_ref,
                    source_dirty=source_dirty,
                    source_digest=observed_digest,
                    profile=execution_profile(spec.command),
                    command=spec.command,
                    timeout_seconds=spec.timeout_seconds,
                    artifact_paths=spec.artifact_paths,
                    created_at=created,
                )
                envelope = self.build_envelope(
                    request,
                    source,
                    artifact_paths=spec.artifact_paths,
                )
                job = self.salad.submit_job(
                    self.settings.queue_name,
                    envelope.model_dump(mode="json"),
                    metadata={
                        "request_id": request_id,
                        "profile": request.profile.value,
                    },
                )
                queued.append((request, job, envelope.claim.object_key, created))
            completed = []
            for request, job, claim_object_key, created in queued:
                result = self._wait(
                    job.job_id,
                    request.request_id,
                    request.timeout_seconds + 1800,
                    claim_object_key=claim_object_key,
                    submitted_at=_provider_time(job.create_time) or created,
                )
                self._restore_artifact(root, result, Path(directory))
                completed.append((request, job.job_id, result))
        return tuple(completed)

    def build_envelope(
        self,
        request: RemoteJobRequest,
        source: StoredObject | None,
        *,
        artifact_paths: tuple[str, ...] = (),
    ) -> SaladJobEnvelope:
        """Create fixed object capabilities without logging their query strings."""
        expires_seconds = 28_800
        claim = self._upload_target(
            f"salad-claims/{request.request_id}.json",
            "application/json",
            expires_seconds,
            immutable=True,
        )
        result = self._upload_target(
            f"salad-results/{request.request_id}.json",
            "application/json",
            expires_seconds,
        )
        artifacts = (
            self._upload_target(
                f"salad-artifacts/{request.request_id}.tar.gz",
                "application/gzip",
                expires_seconds,
            )
            if artifact_paths
            else None
        )
        return SaladJobEnvelope(
            request=request,
            source=(
                SaladObjectDownload(
                    object_key=source.object_key,
                    sha256=source.sha256,
                    size_bytes=source.size_bytes,
                    download_url=self.presigner.generate_presigned_url(
                        "get_object",
                        Params={"Bucket": self.store.bucket, "Key": source.object_key},
                        ExpiresIn=expires_seconds,
                    ),
                )
                if source is not None
                else None
            ),
            claim=claim,
            result=result,
            artifacts=artifacts,
            expires_at=request.created_at + timedelta(seconds=expires_seconds),
        )

    def _upload_target(
        self,
        relative_key: str,
        media_type: str,
        expires_seconds: int,
        *,
        immutable: bool = False,
    ) -> SaladObjectUpload:
        key = f"{self.store.prefix}/{relative_key}"
        parameters: dict[str, object] = {
            "Bucket": self.store.bucket,
            "Key": key,
            "ContentType": media_type,
        }
        if immutable:
            parameters["IfNoneMatch"] = "*"
        return SaladObjectUpload(
            object_key=key,
            upload_url=self.presigner.generate_presigned_url(
                "put_object", Params=parameters, ExpiresIn=expires_seconds
            ),
            media_type=media_type,
            if_none_match=immutable,
        )

    def _wait(
        self,
        job_id: str,
        request_id: str,
        timeout_seconds: int,
        *,
        claim_object_key: str,
        submitted_at: datetime,
    ) -> SaladJobResult:
        deadline = time.monotonic() + timeout_seconds
        while True:
            job = self.salad.queue_job(self.settings.queue_name, job_id)
            status = job.status.casefold()
            if status == "succeeded":
                if isinstance(job.output, str):
                    result = SaladJobResult.model_validate_json(job.output)
                else:
                    result = SaladJobResult.model_validate_json(json.dumps(job.output))
                if result.request_id != request_id:
                    raise ValueError("SALAD_JOB_RESULT_REQUEST_MISMATCH")
                queue_seconds = max(
                    0.0, (result.started_at - submitted_at).total_seconds()
                )
                return result.model_copy(
                    update={
                        "timings_seconds": {
                            **result.timings_seconds,
                            "queue": round(queue_seconds, 6),
                        }
                    }
                )
            if status in {"failed", "cancelled"}:
                raise RuntimeError(f"SALAD_QUEUE_JOB_{status.upper()}")
            if status == "running" and self._claimed_instance_disappeared(
                claim_object_key
            ):
                current = self.salad.queue_job(self.settings.queue_name, job_id)
                if current.status.casefold() == "running":
                    self.salad.cancel_job(self.settings.queue_name, job_id)
                    raise RuntimeError("SALAD_WORKER_INSTANCE_LOST")
            if time.monotonic() >= deadline:
                self.salad.cancel_job(self.settings.queue_name, job_id)
                raise TimeoutError("SALAD_QUEUE_JOB_TIMEOUT")
            time.sleep(self.salad.rate_limit.poll_seconds)

    def _claimed_instance_disappeared(self, claim_object_key: str) -> bool:
        """Confirm a claimed worker UUID is absent in two provider observations."""
        if self.claim_reader is None:
            return False
        try:
            instance_id = self.claim_reader(claim_object_key)
        except Exception:
            return False
        if not instance_id:
            return False
        first = {
            item.instance_id for item in self.salad.instances(self.settings.group_name)
        }
        if instance_id in first:
            return False
        time.sleep(self.salad.rate_limit.poll_seconds)
        second = {
            item.instance_id for item in self.salad.instances(self.settings.group_name)
        }
        return instance_id not in second

    def _restore_artifact(
        self, root: Path, result: SaladJobResult, temporary: Path
    ) -> None:
        if result.artifact is None:
            return
        archive = self.store.fetch(
            StoredObject(
                object_key=result.artifact.object_key,
                sha256=result.artifact.sha256,
                size_bytes=result.artifact.size_bytes,
                media_type="application/gzip",
            ),
            temporary / "artifacts.tar.gz",
        )
        with tarfile.open(archive, "r:gz") as stream:
            for member in stream.getmembers():
                path = PurePosixPath(member.name)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or member.issym()
                    or member.islnk()
                ):
                    raise ValueError("SALAD_ARTIFACT_ARCHIVE_INVALID")
            stream.extractall(root, filter="data")


def submit_salad_job(
    *,
    root: Path,
    command: Sequence[str],
    source_revision: str,
    source_dirty: bool,
    source_digest: str | None,
    source_ref: str | None = None,
    artifact_paths: tuple[str, ...] = (),
    origin: JobOrigin = JobOrigin.DEVELOPMENT,
    timeout_seconds: int = 1800,
) -> tuple[RemoteJobRequest, str, SaladJobResult]:
    """Construct the real provider boundary from local ignored credentials."""
    settings = load_salad_dispatch_settings(root)
    salad = SaladClient(
        organization=settings.organization,
        project=settings.project,
        credential_path=settings.credential_path,
        api_url=settings.api_url,
    )
    credentials = R2Credentials(_env_file=credential_files(root))
    client = make_r2_client(credentials)
    store = ImmutableObjectStore(client, r2_bucket(root), prefix="developer-compute/v1")
    return SaladDispatcher(
        salad=salad,
        settings=settings,
        store=store,
        presigner=client,
        claim_reader=_claim_instance_reader(client, store.bucket),
    ).submit(
        root=root,
        command=command,
        source_revision=source_revision,
        source_dirty=source_dirty,
        source_digest=source_digest,
        source_ref=source_ref,
        artifact_paths=artifact_paths,
        origin=origin,
        timeout_seconds=timeout_seconds,
    )


def submit_salad_batch(
    *,
    root: Path,
    specs: tuple[SaladJobSpec, ...],
    source_revision: str,
    source_dirty: bool,
    source_digest: str | None,
    origin: JobOrigin,
    source_ref: str | None = None,
) -> tuple[tuple[RemoteJobRequest, str, SaladJobResult], ...]:
    """Construct the provider boundary and fan out one source to several jobs."""
    settings = load_salad_dispatch_settings(root)
    salad = SaladClient(
        organization=settings.organization,
        project=settings.project,
        credential_path=settings.credential_path,
        api_url=settings.api_url,
    )
    credentials = R2Credentials(_env_file=credential_files(root))
    client = make_r2_client(credentials)
    store = ImmutableObjectStore(client, r2_bucket(root), prefix="developer-compute/v1")
    return SaladDispatcher(
        salad=salad,
        settings=settings,
        store=store,
        presigner=client,
        claim_reader=_claim_instance_reader(client, store.bucket),
    ).submit_batch(
        root=root,
        specs=specs,
        source_revision=source_revision,
        source_dirty=source_dirty,
        source_digest=source_digest,
        source_ref=source_ref,
        origin=origin,
    )


def _provider_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _claim_instance_reader(client: object, bucket: str) -> Callable[[str], str | None]:
    """Read only the immutable worker UUID from a coordinator-owned claim."""

    def read(object_key: str) -> str | None:
        try:
            response = client.get_object(Bucket=bucket, Key=object_key)  # type: ignore[attr-defined]
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise
        body = response.get("Body") if isinstance(response, dict) else None
        if body is None or not hasattr(body, "read"):
            raise ValueError("SALAD_CLAIM_RESPONSE_INVALID")
        try:
            payload = json.loads(body.read())
        except (json.JSONDecodeError, TypeError):
            raise ValueError("SALAD_CLAIM_RESPONSE_INVALID") from None
        instance_id = payload.get("instance_id") if isinstance(payload, dict) else None
        return instance_id if isinstance(instance_id, str) and instance_id else None

    return read
