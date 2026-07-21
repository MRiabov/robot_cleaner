"""Single-slot native Salad queue worker with fail-closed attempt semantics."""

from __future__ import annotations

import json
import logging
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
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.development.compute.command_policy import validate_validation_command
from scripts.development.compute.contracts import ExecutionProfile
from scripts.development.compute.salad_contracts import (
    SaladArtifact,
    SaladJobEnvelope,
    SaladJobResult,
    SaladJobStatus,
    SaladObjectUpload,
)
from scripts.development.compute.salad_source import (
    apply_salad_source_overlay,
    source_tree_digest,
)

_SOURCE_SECRET_NAMES = {
    "GITHUB_TOKEN",
    "SALAD_GITHUB_SOURCE_TOKEN",
    "GIT_ASKPASS",
    "GIT_ASKPASS_REQUIRE",
}

_GITHUB_ASKPASS = """#!/bin/sh
case "$1" in
  *Username*) printf '%s\\n' 'x-access-token' ;;
  *Password*) printf '%s\\n' "$SALAD_GITHUB_SOURCE_TOKEN" ;;
  *) exit 1 ;;
esac
"""

_GIT_TIMEOUT_SECONDS = 120
logger = logging.getLogger(__name__)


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
        source_preparer: Callable[[SaladJobEnvelope, Path], Path] | None = None,
    ) -> None:
        self.work_root = work_root
        self.cache_root = cache_root
        self.opener = opener
        self.source_preparer = source_preparer or self._prepare_git_source
        self._lock = threading.Lock()

    def execute(self, envelope: SaladJobEnvelope) -> SaladJobResult:
        """Claim the attempt, prepare inputs, execute, and publish evidence."""
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("SALAD_WORKER_BUSY")
        started = datetime.now(tz=UTC)
        directory = Path(tempfile.mkdtemp(prefix="salad-job-", dir=self._work_root()))
        try:
            if started >= envelope.expires_at:
                raise ValueError("SALAD_JOB_URLS_EXPIRED")
            claim = json.dumps(
                {
                    "request_id": envelope.request.request_id,
                    "instance_id": _instance_id(),
                    "started_at": started.isoformat(),
                },
                sort_keys=True,
            ).encode()
            if not self._upload(envelope.claim, claim):
                return self._join_claim_owner(envelope)
            try:
                source_root = self.source_preparer(envelope, directory)
                self._link_testmon_cache(source_root, envelope.request.profile)
                command = validate_validation_command(envelope.request.command)
                result = self._run(envelope, source_root, command, started)
                artifact = self._publish_artifacts(envelope, source_root, directory)
                result = result.model_copy(update={"artifact": artifact})
            except Exception:
                logger.exception(
                    "salad_worker_attempt_failed request_id=%s",
                    envelope.request.request_id,
                )
                result = self._result(
                    envelope,
                    started,
                    SaladJobStatus.FAILED,
                    1,
                    "SALAD_WORKER_ATTEMPT_FAILED",
                )
            self._publish_result(envelope, result)
            return result
        finally:
            self._remove_git_worktree(directory / "checkout")
            shutil.rmtree(directory, ignore_errors=True)
            self._evict_l1()
            self._lock.release()

    def _prepare_git_source(self, envelope: SaladJobEnvelope, directory: Path) -> Path:
        """Fetch the exact commit into a warm bare cache and apply an overlay."""
        request = envelope.request
        source_token = os.environ.get("SALAD_GITHUB_SOURCE_TOKEN")
        if not source_token:
            raise RuntimeError("SALAD_GITHUB_SOURCE_AUTH_MISSING")
        askpass = directory / "github-askpass"
        askpass.write_text(_GITHUB_ASKPASS, encoding="utf-8")
        askpass.chmod(0o700)
        git_environment = os.environ.copy()
        git_environment["GIT_TERMINAL_PROMPT"] = "0"
        git_environment["GIT_ASKPASS"] = str(askpass)
        git_environment["GIT_ASKPASS_REQUIRE"] = "force"
        bare = self.cache_root / "git" / "robot-cleaner.git"
        checkout = directory / "checkout"
        try:
            if not bare.is_dir():
                bare.parent.mkdir(parents=True, exist_ok=True)
                self._git(("init", "--bare", str(bare)), env=git_environment)
            self._git(
                ("--git-dir", str(bare), "remote", "remove", "origin"),
                env=git_environment,
                check=False,
            )
            self._git(
                (
                    "--git-dir",
                    str(bare),
                    "remote",
                    "add",
                    "origin",
                    request.source_repository,
                ),
                env=git_environment,
            )
            self._git(
                (
                    "--git-dir",
                    str(bare),
                    "fetch",
                    "--force",
                    "--no-tags",
                    "--depth=1",
                    "origin",
                    request.source_ref or request.base_revision,
                ),
                env=git_environment,
            )
            if not self._git_commit_exists(
                bare, request.base_revision, git_environment
            ):
                self._git(
                    (
                        "--git-dir",
                        str(bare),
                        "fetch",
                        "--force",
                        "--no-tags",
                        "--depth=1",
                        "origin",
                        request.base_revision,
                    ),
                    env=git_environment,
                )
            if not self._git_commit_exists(
                bare, request.base_revision, git_environment
            ):
                raise RuntimeError("SALAD_SOURCE_REVISION_UNAVAILABLE")
            self._git(
                (
                    "--git-dir",
                    str(bare),
                    "worktree",
                    "add",
                    "--detach",
                    str(checkout),
                    request.base_revision,
                ),
                env=git_environment,
            )
        finally:
            askpass.unlink(missing_ok=True)
            for name in _SOURCE_SECRET_NAMES:
                git_environment.pop(name, None)
        if _git_text(checkout, "rev-parse", "HEAD") != request.base_revision:
            raise RuntimeError("SALAD_SOURCE_REVISION_MISMATCH")
        if envelope.source is not None:
            overlay = directory / "source-overlay.tar.gz"
            self._download(envelope.source.download_url, overlay)
            if (
                overlay.stat().st_size != envelope.source.size_bytes
                or _file_sha256(overlay) != envelope.source.sha256
            ):
                raise ValueError("SALAD_SOURCE_DOWNLOAD_MISMATCH")
            apply_salad_source_overlay(overlay, checkout)
        if source_tree_digest(checkout, request.base_revision) != request.source_digest:
            raise ValueError("SALAD_SOURCE_DIGEST_MISMATCH")
        return checkout

    def _git_commit_exists(
        self, bare: Path, revision: str, environment: dict[str, str]
    ) -> bool:
        completed = self._git(
            ("--git-dir", str(bare), "cat-file", "-e", f"{revision}^{{commit}}"),
            env=environment,
            check=False,
        )
        return completed.returncode == 0

    @staticmethod
    def _git(
        arguments: tuple[str, ...], *, env: dict[str, str], check: bool = True
    ) -> subprocess.CompletedProcess[bytes]:
        operation = next(
            (
                value.upper().replace("-", "_")
                for value in arguments
                if value in {"init", "remote", "fetch", "worktree"}
            ),
            "COMMAND",
        )
        try:
            completed = subprocess.run(
                ("git", *arguments),
                check=False,
                capture_output=True,
                env=env,
                timeout=_GIT_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"SALAD_GIT_{operation}_TIMEOUT") from error
        if check and completed.returncode != 0:
            raise RuntimeError(
                f"SALAD_GIT_{operation}_{_git_failure_suffix(completed.stderr)}"
            )
        return completed

    def _remove_git_worktree(self, checkout: Path) -> None:
        bare = self.cache_root / "git" / "robot-cleaner.git"
        if checkout.exists() and bare.is_dir():
            subprocess.run(
                (
                    "git",
                    "--git-dir",
                    str(bare),
                    "worktree",
                    "remove",
                    "--force",
                    str(checkout),
                ),
                check=False,
                capture_output=True,
            )
            subprocess.run(
                ("git", "--git-dir", str(bare), "worktree", "prune"),
                check=False,
                capture_output=True,
            )

    def _run(
        self,
        envelope: SaladJobEnvelope,
        root: Path,
        command: tuple[str, ...],
        started: datetime,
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
        log_root = root / "artifacts" / "ci"
        log_root.mkdir(parents=True, exist_ok=True)
        prefix = envelope.request.request_id
        shutil.copyfile(stdout_path, log_root / f"{prefix}.stdout")
        shutil.copyfile(stderr_path, log_root / f"{prefix}.stderr")
        return self._result(
            envelope,
            started,
            status,
            exit_code,
            failure,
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
        )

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

    def _join_claim_owner(self, envelope: SaladJobEnvelope) -> SaladJobResult:
        """Return the immutable claim owner's result without competing writes."""
        remaining_capability = max(
            0.0, (envelope.expires_at - datetime.now(tz=UTC)).total_seconds()
        )
        deadline = time.monotonic() + min(
            remaining_capability,
            envelope.request.timeout_seconds + 1800,
        )
        while time.monotonic() < deadline:
            result = self._read_claim_owner_result(envelope)
            if result is not None:
                return result
            time.sleep(1.0)
        raise RuntimeError("SALAD_CLAIM_OWNER_RESULT_TIMEOUT")

    def _read_claim_owner_result(
        self, envelope: SaladJobEnvelope
    ) -> SaladJobResult | None:
        request = Request(envelope.result_read.download_url, method="GET")
        try:
            with self.opener(request, timeout=120) as response:  # type: ignore[attr-defined]
                payload = response.read()  # type: ignore[attr-defined]
        except HTTPError as error:
            if error.code == 404:
                return None
            raise RuntimeError("SALAD_CLAIM_OWNER_RESULT_READ_FAILED") from error
        except URLError as error:
            raise RuntimeError("SALAD_CLAIM_OWNER_RESULT_READ_FAILED") from error
        try:
            result = SaladJobResult.model_validate_json(payload)
        except ValueError as error:
            raise RuntimeError("SALAD_CLAIM_OWNER_RESULT_INVALID") from error
        if result.request_id != envelope.request.request_id:
            raise RuntimeError("SALAD_CLAIM_OWNER_RESULT_REQUEST_MISMATCH")
        return result

    def _environment(self, root: Path) -> dict[str, str]:
        environment = os.environ.copy()
        for name in _SOURCE_SECRET_NAMES:
            environment.pop(name, None)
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

    def _link_testmon_cache(self, root: Path, profile: ExecutionProfile) -> None:
        """Keep affected-test state across fresh worktrees on one warm worker."""
        tier = {
            ExecutionProfile.GENERAL_TESTS: "general",
            ExecutionProfile.GENESIS: "genesis",
        }.get(profile)
        if tier is None:
            return
        target = self.cache_root / "testmon" / f"{tier}.sqlite"
        target.parent.mkdir(parents=True, exist_ok=True)
        link = root / ".testmondata"
        link.unlink(missing_ok=True)
        link.symlink_to(target)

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


def _safe_child(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("SALAD_WORKER_PATH_INVALID")
    return root.joinpath(*path.parts)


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


def _git_text(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _git_failure_suffix(stderr: bytes) -> str:
    """Classify Git/HTTPS stderr without returning provider or credential text."""
    message = stderr.decode("utf-8", errors="replace").lower()
    categories = (
        (
            "DNS_FAILED",
            ("could not resolve host", "name or service not known"),
        ),
        (
            "NETWORK_FAILED",
            (
                "connection timed out",
                "connection refused",
                "failed to connect",
                "couldn't connect",
                "network is unreachable",
                "no route to host",
            ),
        ),
        (
            "AUTH_FAILED",
            (
                "authentication failed",
                "http basic: access denied",
                "requested url returned error: 401",
                "requested url returned error: 403",
            ),
        ),
        ("REF_FAILED", ("couldn't find remote ref", "not our ref")),
    )
    return next(
        (
            category
            for category, markers in categories
            if any(item in message for item in markers)
        ),
        "FAILED",
    )


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
