from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from scripts.developer_compute.contracts import (
    CacheManifest,
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.developer_compute.salad_contracts import (
    SaladCacheInput,
    SaladJobEnvelope,
    SaladJobStatus,
    SaladObjectDownload,
    SaladObjectUpload,
)
from scripts.developer_compute.salad_source import create_salad_source_archive
from scripts.developer_compute.salad_worker import SaladWorker
from scripts.developer_compute.salad_worker_server import parse_job_envelope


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

    def __call__(self, request: Request, *, timeout: int) -> _Response:
        assert timeout == 120
        if request.method == "GET":
            return _Response(self.downloads[request.full_url])
        if self.conflict_claim and "/claim" in request.full_url:
            raise HTTPError(request.full_url, 412, "exists", {}, None)
        self.uploads[request.full_url] = request.data
        return _Response()


def _source(tmp_path: Path) -> tuple[Path, str, int, str]:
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
    archive = create_salad_source_archive(root, tmp_path / "source.tar.gz")
    return (
        archive.path,
        archive.sha256,
        archive.size_bytes,
        archive.manifest.base_revision,
    )


def _envelope(
    tmp_path: Path,
    transport: _ObjectTransport,
    *,
    command: tuple[str, ...] = ("just", "check"),
    cache_inputs: tuple[SaladCacheInput, ...] = (),
) -> SaladJobEnvelope:
    path, digest, size, revision = _source(tmp_path)
    transport.downloads["https://objects.invalid/source"] = path.read_bytes()
    created = datetime.now(tz=UTC)
    request = RemoteJobRequest(
        request_id="salad-job-0001",
        origin=JobOrigin.DEVELOPMENT,
        base_revision=revision,
        source_digest="a" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=command,
        artifact_prefix="salad/results/salad-job-0001",
        artifact_paths=("result.txt",),
        created_at=created,
    )
    return SaladJobEnvelope(
        request=request,
        source=SaladObjectDownload(
            object_key="developer-compute/source/archive",
            sha256=digest,
            size_bytes=size,
            download_url="https://objects.invalid/source",
        ),
        claim=_upload("claim", immutable=True),
        result=_upload("result"),
        artifacts=_upload("artifacts", media_type="application/gzip"),
        cache_inputs=cache_inputs,
        expires_at=created + timedelta(hours=8),
    )


def _upload(
    name: str, *, immutable: bool = False, media_type: str = "application/json"
) -> SaladObjectUpload:
    return SaladObjectUpload(
        object_key=f"developer-compute/{name}/object",
        upload_url=f"https://objects.invalid/{name}",
        media_type=media_type,
        if_none_match=immutable,
    )


def test_salad_worker_server_accepts_queue_json_wrapper(tmp_path: Path) -> None:
    envelope = _envelope(tmp_path, _ObjectTransport({}))
    body = json.dumps({"input": envelope.model_dump(mode="json")}).encode()

    parsed = parse_job_envelope(body)

    assert parsed == envelope


def test_salad_worker_never_syncs_into_baked_environment(tmp_path: Path) -> None:
    worker = SaladWorker(work_root=tmp_path / "work", cache_root=tmp_path / "cache")

    environment = worker._environment(tmp_path)

    assert environment["UV_NO_SYNC"] == "1"


def test_salad_worker_publishes_claim_result_and_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope = _envelope(tmp_path, transport)
    monkeypatch.setattr(
        "scripts.developer_compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0),
    )
    worker = SaladWorker(
        work_root=tmp_path / "work", cache_root=tmp_path / "cache", opener=transport
    )

    result = worker.execute(envelope)

    assert result.status is SaladJobStatus.SUCCEEDED
    assert set(transport.uploads) == {
        "https://objects.invalid/artifacts",
        "https://objects.invalid/claim",
        "https://objects.invalid/result",
    }
    assert not tuple((tmp_path / "work").iterdir())


def test_salad_worker_never_reexecutes_an_existing_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({}, conflict_claim=True)
    envelope = _envelope(tmp_path, transport)

    def unexpected(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("duplicate claim executed")

    monkeypatch.setattr(
        "scripts.developer_compute.salad_worker.subprocess.run", unexpected
    )
    result = SaladWorker(
        work_root=tmp_path / "work", cache_root=tmp_path / "cache", opener=transport
    ).execute(envelope)

    assert result.status is SaladJobStatus.INTERRUPTED
    assert result.failure_code == "SALAD_WORKER_INTERRUPTED"
    assert "https://objects.invalid/result" in transport.uploads


def test_salad_worker_returns_command_failure_as_terminal_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    envelope = _envelope(tmp_path, transport)
    monkeypatch.setattr(
        "scripts.developer_compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 7),
    )

    result = SaladWorker(
        work_root=tmp_path / "work", cache_root=tmp_path / "cache", opener=transport
    ).execute(envelope)

    assert result.status is SaladJobStatus.FAILED
    assert result.exit_code == 7
    assert result.failure_code == "SALAD_COMMAND_FAILED"


def test_salad_worker_rejects_corrupt_source_before_claim(tmp_path: Path) -> None:
    transport = _ObjectTransport({})
    envelope = _envelope(tmp_path, transport)
    transport.downloads["https://objects.invalid/source"] = b"corrupt"

    with pytest.raises(ValueError, match="SALAD_SOURCE_DOWNLOAD_MISMATCH"):
        SaladWorker(
            work_root=tmp_path / "work",
            cache_root=tmp_path / "cache",
            opener=transport,
        ).execute(envelope)

    assert "https://objects.invalid/claim" not in transport.uploads


def test_salad_worker_rejects_native_cache_for_other_cpu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = _ObjectTransport({})
    path, _, _, _ = _source(tmp_path / "cache-source")
    transport.downloads["https://objects.invalid/cache"] = path.read_bytes()
    lock_digest = __import__("hashlib").sha256(b"lock\n").hexdigest()
    manifest = CacheManifest(
        namespace="genesis",
        object_key="developer-compute/cache/genesis",
        sha256="b" * 64,
        size_bytes=path.stat().st_size,
        image_digest="image",
        operating_system="ubuntu-24.04",
        architecture="x86_64",
        python_revision="3.12",
        lock_digest=lock_digest,
        compiler_revision="gcc",
        genesis_revision="1.2.2",
        quadrants_revision="1.0.2",
        numba_revision="0.61.2",
        cpu_features=("impossible-feature",),
        source_digest="a" * 64,
        scene_format_digest="c" * 64,
        producer_revision="d" * 40,
        created_at=datetime.now(tz=UTC),
    )
    cache = SaladCacheInput(
        manifest=manifest,
        archive=SaladObjectDownload(
            object_key=manifest.object_key,
            sha256=__import__("hashlib").sha256(path.read_bytes()).hexdigest(),
            size_bytes=path.stat().st_size,
            download_url="https://objects.invalid/cache",
        ),
        destination="genesis/test",
        native=True,
    )
    envelope = _envelope(tmp_path / "job", transport, cache_inputs=(cache,))
    monkeypatch.setattr(
        "scripts.developer_compute.salad_worker.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0),
    )

    result = SaladWorker(
        work_root=tmp_path / "work", cache_root=tmp_path / "cache", opener=transport
    ).execute(envelope)

    assert result.caches[0].outcome == "rejected"
    assert result.caches[0].reason == "CACHE_CPU_FEATURES_MISMATCH"
