"""Single-slot native Salad queue worker with fail-closed attempt semantics."""

from __future__ import annotations

import json
import os
import platform
import resource
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.developer_compute.cache_policy import authorize_cache_promotion
from scripts.developer_compute.command_policy import validate_validation_command
from scripts.developer_compute.salad_contracts import (
    SaladArtifact,
    SaladCacheInput,
    SaladCacheObservation,
    SaladJobEnvelope,
    SaladJobResult,
    SaladJobStatus,
    SaladObjectUpload,
)
from scripts.developer_compute.salad_source import extract_salad_source_archive


class OpenUrl(Protocol):
    def __call__(self, request: Request, *, timeout: int) -> object: ...


class SaladWorker:
    """Execute one queue job at a time while preserving only explicit caches."""

    def __init__(
        self,
        *,
        work_root: Path = Path("/work/jobs"),
        cache_root: Path = Path("/cache"),
        opener: OpenUrl = urlopen,
    ) -> None:
        self.work_root = work_root
        self.cache_root = cache_root
        self.opener = opener
        self._lock = threading.Lock()

    def execute(self, envelope: SaladJobEnvelope) -> SaladJobResult:
        """Prepare inputs, claim the attempt, execute, and publish evidence."""
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("SALAD_WORKER_BUSY")
        started = datetime.now(tz=UTC)
        directory = Path(tempfile.mkdtemp(prefix="salad-job-", dir=self._work_root()))
        caches: list[SaladCacheObservation] = []
        try:
            if started >= envelope.expires_at:
                raise ValueError("SALAD_JOB_URLS_EXPIRED")
            source_archive = directory / "source.tar.gz"
            self._download(envelope.source.download_url, source_archive)
            if (
                source_archive.stat().st_size != envelope.source.size_bytes
                or _file_sha256(source_archive) != envelope.source.sha256
            ):
                raise ValueError("SALAD_SOURCE_DOWNLOAD_MISMATCH")
            extracted = directory / "checkout"
            extract_salad_source_archive(source_archive, extracted)
            source_root = extracted / "source"
            caches.extend(self._restore_caches(envelope.cache_inputs, source_root))
            command = validate_validation_command(envelope.request.command)
            claim = json.dumps(
                {
                    "request_id": envelope.request.request_id,
                    "instance_id": _instance_id(),
                    "started_at": started.isoformat(),
                },
                sort_keys=True,
            ).encode()
            if not self._upload(envelope.claim, claim):
                result = self._result(
                    envelope,
                    started,
                    SaladJobStatus.INTERRUPTED,
                    125,
                    "SALAD_WORKER_INTERRUPTED",
                    caches,
                )
                self._publish_result(envelope, result)
                return result
            result = self._run(envelope, source_root, command, started, caches)
            if result.status is SaladJobStatus.SUCCEEDED:
                caches.extend(self._publish_caches(envelope, source_root))
                artifact = self._publish_artifacts(envelope, source_root, directory)
                result = result.model_copy(
                    update={"caches": tuple(caches), "artifact": artifact}
                )
            self._publish_result(envelope, result)
            return result
        finally:
            shutil.rmtree(directory, ignore_errors=True)
            self._evict_l1()
            self._lock.release()

    def _run(
        self,
        envelope: SaladJobEnvelope,
        root: Path,
        command: tuple[str, ...],
        started: datetime,
        caches: list[SaladCacheObservation],
    ) -> SaladJobResult:
        command_started = time.monotonic()
        environment = self._environment(root)
        stdout_path = root.parent / "attempt.stdout"
        stderr_path = root.parent / "attempt.stderr"
        with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            try:
                completed = subprocess.run(
                    command,
                    cwd=root,
                    env=environment,
                    check=False,
                    timeout=envelope.request.timeout_seconds,
                    stdout=stdout,
                    stderr=stderr,
                )
                exit_code = completed.returncode
                status = (
                    SaladJobStatus.SUCCEEDED
                    if exit_code == 0
                    else SaladJobStatus.FAILED
                )
                failure = None if exit_code == 0 else "SALAD_COMMAND_FAILED"
            except subprocess.TimeoutExpired:
                exit_code = 124
                status = SaladJobStatus.TIMED_OUT
                failure = "SALAD_COMMAND_TIMEOUT"
        return self._result(
            envelope,
            started,
            status,
            exit_code,
            failure,
            caches,
            command_seconds=round(time.monotonic() - command_started, 6),
            attempt_evidence={
                "stdout_sha256": _file_sha256(stdout_path),
                "stdout_bytes": stdout_path.stat().st_size,
                "stderr_sha256": _file_sha256(stderr_path),
                "stderr_bytes": stderr_path.stat().st_size,
            },
        )

    def _result(
        self,
        envelope: SaladJobEnvelope,
        started: datetime,
        status: SaladJobStatus,
        exit_code: int,
        failure_code: str | None,
        caches: list[SaladCacheObservation],
        *,
        command_seconds: float = 0.0,
        attempt_evidence: dict[str, str | int] | None = None,
    ) -> SaladJobResult:
        return SaladJobResult(
            request_id=envelope.request.request_id,
            status=status,
            exit_code=exit_code,
            failure_code=failure_code,
            started_at=started,
            finished_at=datetime.now(tz=UTC),
            salad_instance_id=_instance_id(),
            salad_machine_id=os.environ.get("SALAD_MACHINE_ID", "local-machine"),
            cpu_model=_cpu_model(),
            cpu_features=_cpu_features(),
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            * 1024,
            timings_seconds={"command": command_seconds},
            attempt_evidence=attempt_evidence or {},
            caches=tuple(caches),
        )

    def _restore_caches(
        self, inputs: tuple[SaladCacheInput, ...], source_root: Path
    ) -> list[SaladCacheObservation]:
        observations: list[SaladCacheObservation] = []
        lock_digest = _optional_file_digest(source_root / "uv.lock")
        for item in inputs:
            started = time.monotonic()
            reason = _cache_compatibility(item, lock_digest)
            if reason is not None:
                observations.append(
                    SaladCacheObservation(
                        namespace=item.manifest.namespace,
                        outcome="rejected",
                        reason=reason,
                        duration_seconds=round(time.monotonic() - started, 6),
                    )
                )
                continue
            archive = self.cache_root / "downloads" / f"{item.archive.sha256}.tar.gz"
            self._download(item.archive.download_url, archive)
            if (
                archive.stat().st_size != item.archive.size_bytes
                or _file_sha256(archive) != item.archive.sha256
            ):
                raise ValueError("SALAD_CACHE_DOWNLOAD_MISMATCH")
            target = _safe_child(self.cache_root, item.destination)
            _extract_tar(archive, target)
            observations.append(
                SaladCacheObservation(
                    namespace=item.manifest.namespace,
                    outcome="hit",
                    reason="CACHE_COMPATIBLE",
                    bytes=item.archive.size_bytes,
                    duration_seconds=round(time.monotonic() - started, 6),
                )
            )
        return observations

    def _publish_caches(
        self, envelope: SaladJobEnvelope, source_root: Path
    ) -> list[SaladCacheObservation]:
        observations: list[SaladCacheObservation] = []
        for item in envelope.cache_outputs:
            allowed, reason = authorize_cache_promotion(
                namespace=item.namespace,
                origin=envelope.request.origin,
                job_succeeded=True,
                cache_builder=envelope.trusted_cache_builder,
                authoritative_full_main=envelope.trusted_cache_builder,
            )
            if not allowed:
                observations.append(
                    SaladCacheObservation(
                        namespace=item.namespace, outcome="rejected", reason=reason
                    )
                )
                continue
            source = _safe_child(self.cache_root, item.source)
            if not source.exists():
                continue
            started = time.monotonic()
            archive = source_root.parent / f"cache-{item.namespace}.tar.gz"
            _archive_path(source, archive)
            self._upload_required(item.target, archive.read_bytes())
            observations.append(
                SaladCacheObservation(
                    namespace=item.namespace,
                    outcome="published",
                    reason=reason,
                    bytes=archive.stat().st_size,
                    duration_seconds=round(time.monotonic() - started, 6),
                )
            )
        return observations

    def _publish_artifacts(
        self, envelope: SaladJobEnvelope, root: Path, directory: Path
    ) -> SaladArtifact | None:
        if envelope.artifacts is None or not envelope.request.artifact_paths:
            return None
        archive = directory / "artifacts.tar.gz"
        with tarfile.open(archive, "w:gz") as stream:
            for value in envelope.request.artifact_paths:
                source = _safe_child(root, value)
                if source.exists():
                    stream.add(source, arcname=value, recursive=True)
        self._upload_required(envelope.artifacts, archive.read_bytes())
        return SaladArtifact(
            object_key=envelope.artifacts.object_key,
            sha256=_file_sha256(archive),
            size_bytes=archive.stat().st_size,
        )

    def _publish_result(
        self, envelope: SaladJobEnvelope, result: SaladJobResult
    ) -> None:
        self._upload_required(
            envelope.result, (result.model_dump_json(indent=2) + "\n").encode()
        )

    def _environment(self, root: Path) -> dict[str, str]:
        environment = os.environ.copy()
        cpu_key = sha256(" ".join(_cpu_features()).encode()).hexdigest()[:16]
        lock_key = _optional_file_digest(root / "uv.lock") or "no-lock"
        baked_lock = _optional_text(Path("/opt/robot-lock-digest"))
        project_environment = (
            Path("/opt/robot-venv")
            if baked_lock == lock_key and Path("/opt/robot-venv").is_dir()
            else self.cache_root / "venvs" / lock_key
        )
        paths = {
            "UV_CACHE_DIR": self.cache_root / "uv",
            "UV_PROJECT_ENVIRONMENT": project_environment,
            "NUMBA_CACHE_DIR": self.cache_root / "numba" / cpu_key,
            "GENESIS_CACHE_DIR": self.cache_root / "genesis" / cpu_key,
            "XDG_CACHE_HOME": self.cache_root / "xdg" / cpu_key,
            "ROBOT_CLEANER_SCENE_CACHE": self.cache_root / "scenes",
        }
        for name, path in paths.items():
            path.mkdir(parents=True, exist_ok=True)
            environment[name] = str(path)
        environment["UV_NO_SYNC"] = "1"
        environment["PYTHONPATH"] = os.pathsep.join((str(root / "src"), str(root)))
        return environment

    def _download(self, url: str, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        request = Request(url, method="GET")
        try:
            with self.opener(request, timeout=120) as response:  # type: ignore[attr-defined]
                destination.write_bytes(response.read())  # type: ignore[attr-defined]
        except (HTTPError, URLError) as error:
            raise RuntimeError("SALAD_OBJECT_DOWNLOAD_FAILED") from error

    def _upload(self, target: SaladObjectUpload, payload: bytes) -> bool:
        headers = {"Content-Type": target.media_type}
        if target.if_none_match:
            headers["If-None-Match"] = "*"
        request = Request(
            target.upload_url, data=payload, headers=headers, method="PUT"
        )
        try:
            with self.opener(request, timeout=120):
                return True
        except HTTPError as error:
            if target.if_none_match and error.code in {409, 412}:
                return False
            raise RuntimeError("SALAD_OBJECT_UPLOAD_FAILED") from error
        except URLError as error:
            raise RuntimeError("SALAD_OBJECT_UPLOAD_FAILED") from error

    def _upload_required(self, target: SaladObjectUpload, payload: bytes) -> None:
        if not self._upload(target, payload):
            raise RuntimeError("SALAD_OBJECT_IMMUTABLE_CONFLICT")

    def _work_root(self) -> Path:
        self.work_root.mkdir(parents=True, exist_ok=True)
        return self.work_root

    def _evict_l1(self) -> None:
        self.cache_root.mkdir(parents=True, exist_ok=True)
        while shutil.disk_usage(self.cache_root).free < 5 * 1024**3:
            candidates = [path for path in self.cache_root.iterdir() if path.exists()]
            if not candidates:
                break
            oldest = min(candidates, key=lambda path: path.stat().st_mtime)
            shutil.rmtree(
                oldest, ignore_errors=True
            ) if oldest.is_dir() else oldest.unlink()


def _cache_compatibility(item: SaladCacheInput, lock_digest: str | None) -> str | None:
    manifest = item.manifest
    if manifest.architecture != platform.machine():
        return "CACHE_ARCHITECTURE_MISMATCH"
    if lock_digest is not None and manifest.lock_digest != lock_digest:
        return "CACHE_LOCK_DIGEST_MISMATCH"
    if item.native and manifest.cpu_features != _cpu_features():
        return "CACHE_CPU_FEATURES_MISMATCH"
    return None


def _safe_child(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("SALAD_WORKER_PATH_INVALID")
    return root.joinpath(*path.parts)


def _extract_tar(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream.getmembers():
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or member.issym()
                or member.islnk()
            ):
                raise ValueError("SALAD_CACHE_ARCHIVE_INVALID")
        stream.extractall(destination, filter="data")


def _archive_path(source: Path, destination: Path) -> None:
    with tarfile.open(destination, "w:gz") as stream:
        stream.add(source, arcname=".", recursive=True)


def _cpu_model() -> str:
    for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
        if line.lower().startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown-cpu"


def _cpu_features() -> tuple[str, ...]:
    for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
        if line.lower().startswith(("flags", "features")):
            return tuple(sorted(set(line.split(":", 1)[1].split())))
    return ()


def _instance_id() -> str:
    return os.environ.get("SALAD_INSTANCE_ID", "local-instance")


def _optional_file_digest(path: Path) -> str | None:
    return _file_sha256(path) if path.is_file() else None


def _optional_text(path: Path) -> str | None:
    return path.read_text(encoding="utf-8").strip() if path.is_file() else None


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
