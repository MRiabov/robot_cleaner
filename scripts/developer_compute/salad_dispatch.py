"""Submit explicit development jobs to a warm native Salad queue session."""

from __future__ import annotations

import json
import subprocess
import tarfile
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Protocol, Sequence
from uuid import uuid4

from robot_cleaner.simulation.asset_store import R2Credentials, make_r2_client
from scripts.asset_store import credential_files
from scripts.developer_compute.contracts import JobOrigin, RemoteJobRequest
from scripts.developer_compute.object_store import (
    ImmutableObjectStore,
    StoredObject,
    r2_bucket,
)
from scripts.developer_compute.remote_dispatch import execution_profile
from scripts.developer_compute.salad_api import SaladClient
from scripts.developer_compute.salad_contracts import (
    SaladCacheInput,
    SaladCacheOutput,
    SaladJobEnvelope,
    SaladJobResult,
    SaladObjectDownload,
    SaladObjectUpload,
)
from scripts.developer_compute.salad_session import SaladSettings
from scripts.developer_compute.salad_source import create_salad_source_archive


class PresignClient(Protocol):
    """Subset of an S3 client used to issue short-lived object capabilities."""

    def generate_presigned_url(
        self,
        client_method: str,
        *,
        Params: dict[str, object],
        ExpiresIn: int,
    ) -> str: ...


class SaladDispatcher:
    """Package source, enqueue one job, and restore its verified artifact."""

    def __init__(
        self,
        *,
        salad: SaladClient,
        settings: SaladSettings,
        store: ImmutableObjectStore,
        presigner: PresignClient,
    ) -> None:
        self.salad = salad
        self.settings = settings
        self.store = store
        self.presigner = presigner

    def submit(
        self,
        *,
        root: Path,
        command: Sequence[str],
        source_revision: str,
        source_dirty: bool,
        source_digest: str,
        artifact_paths: tuple[str, ...] = (),
        cache_inputs: tuple[SaladCacheInput, ...] = (),
        cache_outputs: tuple[SaladCacheOutput, ...] = (),
        trusted_cache_builder: bool = False,
    ) -> tuple[RemoteJobRequest, str, SaladJobResult]:
        """Require a ready explicit session; this method never scales up workers."""
        group = self.salad.get_container_group(self.settings.group_name)
        instances = self.salad.instances(self.settings.group_name)
        if group.replicas < 1 or not any(instance.ready for instance in instances):
            raise RuntimeError("SALAD_SESSION_NOT_READY")
        created = datetime.now(tz=UTC)
        request_id = f"salad-{created:%y%m%d%H%M%S}-{uuid4().hex[:8]}"
        with tempfile.TemporaryDirectory(prefix="salad-dispatch-") as directory:
            archive = create_salad_source_archive(
                root, Path(directory) / "source.tar.gz"
            )
            source = self.store.publish_file(
                archive.path,
                namespace="salad-source",
                media_type="application/gzip",
            )
            request = RemoteJobRequest(
                request_id=request_id,
                origin=JobOrigin.DEVELOPMENT,
                base_revision=source_revision,
                source_dirty=source_dirty,
                source_digest=source_digest,
                bundle_key=source.object_key if source_dirty else None,
                bundle_sha256=source.sha256 if source_dirty else None,
                profile=execution_profile(command),
                command=tuple(command),
                timeout_seconds=1800,
                artifact_prefix=f"salad-results/{request_id}",
                artifact_paths=artifact_paths,
                created_at=created,
            )
            envelope = self.build_envelope(
                request,
                source,
                artifact_paths=artifact_paths,
                cache_inputs=cache_inputs,
                cache_outputs=cache_outputs,
                trusted_cache_builder=trusted_cache_builder,
            )
            job = self.salad.submit_job(
                self.settings.queue_name,
                envelope.model_dump(mode="json"),
                metadata={"request_id": request_id, "profile": request.profile.value},
            )
            result = self._wait(
                job.job_id,
                request.request_id,
                request.timeout_seconds + 1800,
                submitted_at=_provider_time(job.create_time) or created,
            )
            self._restore_artifact(root, result, Path(directory))
        if result.exit_code != 0:
            raise subprocess.CalledProcessError(result.exit_code, tuple(command))
        return request, job.job_id, result

    def build_envelope(
        self,
        request: RemoteJobRequest,
        source: StoredObject,
        *,
        artifact_paths: tuple[str, ...] = (),
        cache_inputs: tuple[SaladCacheInput, ...] = (),
        cache_outputs: tuple[SaladCacheOutput, ...] = (),
        trusted_cache_builder: bool = False,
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
            source=SaladObjectDownload(
                object_key=source.object_key,
                sha256=source.sha256,
                size_bytes=source.size_bytes,
                download_url=self.presigner.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.store.bucket, "Key": source.object_key},
                    ExpiresIn=expires_seconds,
                ),
            ),
            claim=claim,
            result=result,
            artifacts=artifacts,
            cache_inputs=cache_inputs,
            cache_outputs=cache_outputs,
            trusted_cache_builder=trusted_cache_builder,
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
            if time.monotonic() >= deadline:
                self.salad.cancel_job(self.settings.queue_name, job_id)
                raise TimeoutError("SALAD_QUEUE_JOB_TIMEOUT")
            time.sleep(self.salad.rate_limit.poll_seconds)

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
    source_digest: str,
    artifact_paths: tuple[str, ...] = (),
) -> tuple[RemoteJobRequest, str, SaladJobResult]:
    """Construct the real provider boundary from local ignored credentials."""
    settings = SaladSettings()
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
    ).submit(
        root=root,
        command=command,
        source_revision=source_revision,
        source_dirty=source_dirty,
        source_digest=source_digest,
        artifact_paths=artifact_paths,
    )


def _provider_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
