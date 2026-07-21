from __future__ import annotations

import json
import shutil
import subprocess
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from scripts.development.compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.development.compute.salad_contracts import (
    SaladJobEnvelope,
    SaladJobResult,
    SaladJobStatus,
    SaladObjectRead,
    SaladObjectUpload,
)
from scripts.development.compute.salad_source import source_tree_digest
from scripts.development.compute.salad_worker import (
    _GITHUB_ASKPASS,
    SaladWorker,
    _git_failure_suffix,
)
from scripts.development.compute.salad_worker_server import parse_job_envelope


class _Response:
    def __init__(self, payload: bytes = b"") -> None:
        self.payload = payload

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


class _ObjectTransport:
    def __init__(
        self, downloads: dict[str, bytes], *, conflict_claim: bool = False
    ) -> None:
        self.downloads = downloads
        self.uploads: dict[str, bytes] = {}
        self.conflict_claim = conflict_claim
        self.claim_uploaded = threading.Event()

    def __call__(self, request: Request, *, timeout: int) -> _Response:
        assert timeout == 120
        if request.method == "GET":
            return _Response(self.downloads[request.full_url])
        if self.conflict_claim and "/claim" in request.full_url:
            raise HTTPError(request.full_url, 412, "exists", {}, None)
        self.uploads[request.full_url] = request.data
        if "/claim" in request.full_url:
            self.claim_uploaded.set()
        return _Response()


def _source(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repository"
    root.mkdir(parents=True)
    subprocess.run(("git", "init", "-q"), cwd=root, check=True)
    subprocess.run(
        ("git", "config", "user.email", "test@example.com"), cwd=root, check=True
    )
    subprocess.run(("git", "config", "user.name", "Test"), cwd=root, check=True)
    (root / "uv.lock").write_text("lock\n", encoding="utf-8")
    (root / "result.txt").write_text("artifact\n", encoding="utf-8")
    subprocess.run(("git", "add", "."), cwd=root, check=True)
    subprocess.run(("git", "commit", "-qm", "source"), cwd=root, check=True)
    revision = subprocess.run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return root, revision


def _source_preparer(source: Path) -> Callable[[SaladJobEnvelope, Path], Path]:
    def prepare(_envelope: SaladJobEnvelope, directory: Path) -> Path:
        checkout = directory / "checkout"
        shutil.copytree(source, checkout)
        return checkout

    return prepare


def _envelope(
    tmp_path: Path,
    transport: _ObjectTransport,
    *,
    command: tuple[str, ...] = ("just", "check"),
) -> tuple[SaladJobEnvelope, Path]:
    source_root, revision = _source(tmp_path)
    created = datetime.now(tz=UTC)
    request = RemoteJobRequest(
        request_id="salad-job-0001",
        origin=JobOrigin.DEVELOPMENT,
        base_revision=revision,
        source_digest="a" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=command,
        artifact_paths=("result.txt",),
        created_at=created,
    )
    return SaladJobEnvelope(
        request=request,
        claim=_upload("claim", immutable=True),
        result=_upload("result", immutable=True),
        result_read=_read("result"),
        artifacts=_upload("artifacts", media_type="application/gzip"),
        expires_at=created + timedelta(hours=8),
    ), source_root


def _upload(
    name: str, *, immutable: bool = False, media_type: str = "application/json"
) -> SaladObjectUpload:
    return SaladObjectUpload(
        object_key=f"developer-compute/{name}/object",
        upload_url=f"https://objects.invalid/{name}",
        media_type=media_type,
        if_none_match=immutable,
    )


def _read(name: str) -> SaladObjectRead:
    return SaladObjectRead(
        object_key=f"developer-compute/{name}/object",
        download_url=f"https://objects.invalid/{name}",
        media_type="application/json",
    )


def test_salad_worker_server_accepts_queue_json_wrapper(tmp_path: Path) -> None:
    envelope, _ = _envelope(tmp_path, _ObjectTransport({}))
    body = json.dumps({"input": envelope.model_dump(mode="json")}).encode()

    parsed = parse_job_envelope(body)

    assert parsed == envelope


def test_salad_worker_never_syncs_or_exposes_source_token_to_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SALAD_GITHUB_SOURCE_TOKEN", "repository-read-token")
    worker = SaladWorker(work_root=tmp_path / "work", cache_root=tmp_path / "cache")

    environment = worker._environment(tmp_path)

    assert environment["UV_NO_SYNC"] == "1"
    assert "SALAD_GITHUB_SOURCE_TOKEN" not in environment


def test_salad_worker_askpass_reads_token_without_embedding_it(
    tmp_path: Path,
) -> None:
    askpass = tmp_path / "github-askpass"
    askpass.write_text(_GITHUB_ASKPASS, encoding="utf-8")
    askpass.chmod(0o700)
    environment = {"SALAD_GITHUB_SOURCE_TOKEN": "repository-read-token"}

    username = subprocess.run(
        (str(askpass), "Username for GitHub"),
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )
    password = subprocess.run(
        (str(askpass), "Password for GitHub"),
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )

    assert username.stdout == "x-access-token\n"
    assert password.stdout == "repository-read-token\n"
    assert "repository-read-token" not in _GITHUB_ASKPASS


def test_salad_worker_links_separate_warm_testmon_databases(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    worker = SaladWorker(work_root=tmp_path / "work", cache_root=tmp_path / "cache")

    worker._link_testmon_cache(root, ExecutionProfile.GENERAL_TESTS)
    general = (root / ".testmondata").resolve(strict=False)
    (root / ".testmondata").write_bytes(b"general-db")
    worker._link_testmon_cache(root, ExecutionProfile.GENESIS)
    genesis = (root / ".testmondata").resolve(strict=False)

    assert general == tmp_path / "cache/testmon/general.sqlite"
    assert general.read_bytes() == b"general-db"
    assert genesis == tmp_path / "cache/testmon/genesis.sqlite"


def test_salad_worker_publishes_claim_result_and_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope, source = _envelope(tmp_path, transport)
    monkeypatch.setattr(
        "scripts.development.compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0),
    )
    worker = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
        source_preparer=_source_preparer(source),
    )

    result = worker.execute(envelope)

    assert result.status is SaladJobStatus.SUCCEEDED
    assert set(transport.uploads) == {
        "https://objects.invalid/artifacts",
        "https://objects.invalid/claim",
        "https://objects.invalid/result",
    }
    assert not tuple((tmp_path / "work").iterdir())


def test_salad_worker_duplicate_joins_claim_owner_without_writing_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({}, conflict_claim=True)
    envelope, _ = _envelope(tmp_path, transport)
    now = datetime.now(tz=UTC)
    owner_result = SaladJobResult(
        request_id=envelope.request.request_id,
        status=SaladJobStatus.SUCCEEDED,
        exit_code=0,
        started_at=now,
        finished_at=now,
        salad_instance_id="claim-owner-instance",
        salad_machine_id="claim-owner-machine",
        cpu_model="Claim Owner CPU",
        cpu_features=("avx2",),
    )
    transport.downloads[envelope.result_read.download_url] = (
        owner_result.model_dump_json().encode()
    )

    def unexpected(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("duplicate claim executed")

    monkeypatch.setattr(
        "scripts.development.compute.salad_worker.subprocess.run", unexpected
    )
    result = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
        source_preparer=unexpected,
    ).execute(envelope)

    assert result == owner_result
    assert transport.uploads == {}


def test_salad_worker_claims_overlapping_delivery_before_serialized_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope, source = _envelope(tmp_path, transport)
    monkeypatch.setattr(
        "scripts.development.compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0),
    )
    worker = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
        source_preparer=_source_preparer(source),
    )
    results: list[SaladJobResult] = []
    worker._lock.acquire()
    thread = threading.Thread(target=lambda: results.append(worker.execute(envelope)))
    try:
        thread.start()
        assert transport.claim_uploaded.wait(timeout=1)
        assert thread.is_alive()
    finally:
        worker._lock.release()
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert len(results) == 1
    assert results[0].status is SaladJobStatus.SUCCEEDED


def test_salad_worker_returns_command_failure_as_terminal_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope, source = _envelope(tmp_path, transport)
    monkeypatch.setattr(
        "scripts.development.compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 7),
    )

    result = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
        source_preparer=_source_preparer(source),
    ).execute(envelope)

    assert result.status is SaladJobStatus.FAILED
    assert result.exit_code == 7
    assert result.failure_code == "SALAD_COMMAND_FAILED"
    assert "https://objects.invalid/artifacts" in transport.uploads


def test_salad_worker_owns_missing_git_credential_failure_after_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope, _ = _envelope(tmp_path, transport)
    monkeypatch.delenv("SALAD_GITHUB_SOURCE_TOKEN", raising=False)

    result = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
    ).execute(envelope)

    assert result.status is SaladJobStatus.FAILED
    assert result.failure_code == "SALAD_WORKER_ATTEMPT_FAILED"
    assert "https://objects.invalid/claim" in transport.uploads
    published = SaladJobResult.model_validate_json(
        transport.uploads["https://objects.invalid/result"]
    )
    assert published == result


def test_salad_worker_bounds_git_operations(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(*args: object, **kwargs: object) -> object:
        assert kwargs["timeout"] == 120
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(
        "scripts.development.compute.salad_worker.subprocess.run", timeout
    )

    with pytest.raises(RuntimeError, match="SALAD_GIT_FETCH_TIMEOUT"):
        SaladWorker._git(("fetch", "origin", "main"), env={})


def test_salad_worker_fetches_exact_revision_into_warm_bare_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope, source = _envelope(tmp_path / "source", transport)
    request = envelope.request.model_copy(
        update={
            "source_digest": source_tree_digest(source, envelope.request.base_revision)
        }
    )
    envelope = envelope.model_copy(update={"request": request})
    monkeypatch.setenv("SALAD_GITHUB_SOURCE_TOKEN", "repository-read-token")
    askpass_paths: list[Path] = []
    source_tokens: list[str] = []

    def local_git(
        arguments: tuple[str, ...], *, env: dict[str, str], check: bool = True
    ) -> subprocess.CompletedProcess[bytes]:
        askpass_paths.append(Path(env["GIT_ASKPASS"]))
        source_tokens.append(env["SALAD_GITHUB_SOURCE_TOKEN"])
        assert env["GIT_ASKPASS_REQUIRE"] == "force"
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        values = list(arguments)
        if "remote" in values and "add" in values:
            values[-1] = str(source)
        return subprocess.run(
            ("git", *values), check=check, capture_output=True, env=env
        )

    worker = SaladWorker(
        work_root=tmp_path / "work",
        cache_root=tmp_path / "cache",
        opener=transport,
    )
    monkeypatch.setattr(worker, "_git", local_git)
    directory = tmp_path / "work/salad-job-test"
    directory.mkdir(parents=True)

    checkout = worker._prepare_git_source(envelope, directory)

    assert (
        subprocess.run(
            ("git", "rev-parse", "HEAD"),
            cwd=checkout,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        == request.base_revision
    )
    assert (tmp_path / "cache/git/robot-cleaner.git").is_dir()
    assert askpass_paths
    assert all(path == directory / "github-askpass" for path in askpass_paths)
    assert all(not path.exists() for path in askpass_paths)
    assert source_tokens == ["repository-read-token"] * len(source_tokens)
    assert request.source_repository == "https://github.com/MRiabov/robot_cleaner.git"


@pytest.mark.parametrize(
    ("stderr", "suffix"),
    (
        (
            b"fatal: unable to access URL: Could not resolve host: github.com",
            "DNS_FAILED",
        ),
        (
            b"fatal: unable to access URL: Failed to connect to github.com",
            "NETWORK_FAILED",
        ),
        (b"fatal: Authentication failed for https://github.com/repo", "AUTH_FAILED"),
        (b"fatal: couldn't find remote ref refs/pull/189/merge", "REF_FAILED"),
        (b"fatal: unexpected provider response", "FAILED"),
    ),
)
def test_salad_worker_classifies_git_failures_without_exposing_stderr(
    stderr: bytes, suffix: str
) -> None:
    assert _git_failure_suffix(stderr) == suffix
