from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts.development import development_dispatch
from scripts.development.compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.development.compute.object_store import StoredObject
from scripts.development.compute.salad_api import (
    SaladContainerGroup,
    SaladInstance,
    SaladQueueJob,
    SaladRateLimit,
)
from scripts.development.compute.salad_contracts import (
    SaladJobResult,
    SaladJobStatus,
)
from scripts.development.compute.salad_dispatch import SaladDispatcher
from scripts.development.compute.salad_session import (
    SaladDispatchSettings,
    load_salad_dispatch_settings,
    load_salad_settings,
)
from scripts.development.development_dispatch import (
    DispatchMode,
    RemoteProvider,
    ValidationDispatchSettings,
    dispatch_validation,
)


class _Presigner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object], int]] = []

    def generate_presigned_url(
        self,
        client_method: str,
        *,
        Params: dict[str, object],
        ExpiresIn: int,
    ) -> str:
        self.calls.append((client_method, Params, ExpiresIn))
        return f"https://objects.invalid/{client_method}?signature=secret"


class _Store:
    bucket = "bucket"
    prefix = "developer-compute/v1"

    def __init__(self) -> None:
        self.published = 0

    def publish_file(
        self, path: Path, *, namespace: str, media_type: str
    ) -> StoredObject:
        self.published += 1
        assert namespace == "salad-overlay"
        assert media_type == "application/gzip"
        return StoredObject(
            object_key="developer-compute/v1/salad-overlay/object",
            sha256=__import__("hashlib").sha256(path.read_bytes()).hexdigest(),
            size_bytes=path.stat().st_size,
            media_type=media_type,
        )


class _Salad:
    rate_limit = SaladRateLimit()

    def __init__(self, result: SaladJobResult, *, ready: int = 4) -> None:
        self.result = result
        self.ready = ready
        self.submitted: object | None = None

    def get_container_group(self, name: str) -> SaladContainerGroup:
        return SaladContainerGroup(name, "running", 4, self.ready, False)

    def instances(self, _name: str) -> tuple[SaladInstance, ...]:
        return tuple(
            SaladInstance(
                f"instance-{index}",
                f"machine-{index}",
                "running",
                True,
                "",
            )
            for index in range(self.ready)
        )

    def submit_job(
        self, queue: str, payload: object, *, metadata: dict[str, object]
    ) -> SaladQueueJob:
        del queue, metadata
        self.submitted = payload
        return SaladQueueJob("queue-job-1", "pending", "", "")

    def queue_job(self, queue: str, job_id: str) -> SaladQueueJob:
        del queue, job_id
        result = self.result
        if isinstance(self.submitted, dict):
            request = self.submitted.get("request")
            if isinstance(request, dict):
                result = result.model_copy(update={"request_id": request["request_id"]})
        return SaladQueueJob(
            "queue-job-1", "succeeded", "", "", result.model_dump(mode="json")
        )


class _OrphanedSalad(_Salad):
    def __init__(self) -> None:
        super().__init__(_result())
        self.instance_observations = 0
        self.cancelled: list[str] = []

    def instances(self, _name: str) -> tuple[SaladInstance, ...]:
        self.instance_observations += 1
        return (
            SaladInstance("replacement-worker", "machine-new", "running", True, ""),
        )

    def queue_job(self, queue: str, job_id: str) -> SaladQueueJob:
        del queue
        return SaladQueueJob(job_id, "running", "", "")

    def cancel_job(self, queue: str, job_id: str) -> SaladQueueJob:
        del queue
        self.cancelled.append(job_id)
        return SaladQueueJob(job_id, "cancelled", "", "")


def _repository(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repository"
    root.mkdir()
    subprocess.run(("git", "init", "-q"), cwd=root, check=True)
    subprocess.run(
        ("git", "config", "user.email", "test@example.com"), cwd=root, check=True
    )
    subprocess.run(("git", "config", "user.name", "Test"), cwd=root, check=True)
    (root / "file.py").write_text("value = 1\n", encoding="utf-8")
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


def _result() -> SaladJobResult:
    now = datetime.now(tz=UTC)
    return SaladJobResult(
        request_id="salad-placeholder",
        status=SaladJobStatus.SUCCEEDED,
        exit_code=0,
        started_at=now,
        finished_at=now,
        salad_instance_id="instance-1",
        salad_machine_id="machine-1",
        cpu_model="CPU",
        cpu_features=("avx2",),
    )


def _settings(tmp_path: Path) -> SaladDispatchSettings:
    return SaladDispatchSettings(
        organization="robot-cleaner",
        project="ci",
        credential_path=tmp_path / "credential",
    )


def test_salad_dispatch_settings_do_not_require_worker_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    subprocess.run(("git", "init", "-q"), cwd=repository, check=True)
    (repository / ".env").write_text(
        "SALAD_ORGANIZATION=robot-cleaner\nSALAD_PROJECT=ci\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("SALAD_WORKER_IMAGE", raising=False)

    settings = load_salad_dispatch_settings(repository)

    assert settings.organization == "robot-cleaner"
    assert settings.project == "ci"
    assert not hasattr(settings, "worker_image")
    with pytest.raises(ValidationError, match="worker_image"):
        load_salad_settings(repository)


def test_salad_dispatch_cancels_claim_after_worker_uuid_is_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    salad = _OrphanedSalad()
    dispatcher = SaladDispatcher(
        salad=salad,  # type: ignore[arg-type]
        settings=_settings(tmp_path),
        store=_Store(),  # type: ignore[arg-type]
        presigner=_Presigner(),
        claim_reader=lambda _key: "original-worker",
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_dispatch.time.sleep", lambda _: None
    )

    with pytest.raises(RuntimeError, match="SALAD_WORKER_INSTANCE_LOST"):
        dispatcher._wait(
            "queue-job-1",
            "salad-job-0001",
            60,
            claim_object_key="developer-compute/v1/salad-claims/job.json",
            submitted_at=datetime.now(tz=UTC),
        )

    assert salad.instance_observations == 2
    assert salad.cancelled == ["queue-job-1"]


def test_salad_dispatch_keeps_polling_when_claim_identity_is_unavailable(
    tmp_path: Path,
) -> None:
    def unavailable(_key: str) -> str | None:
        raise RuntimeError("R2_UNAVAILABLE")

    dispatcher = SaladDispatcher(
        salad=_OrphanedSalad(),  # type: ignore[arg-type]
        settings=_settings(tmp_path),
        store=_Store(),  # type: ignore[arg-type]
        presigner=_Presigner(),
        claim_reader=unavailable,
    )

    assert not dispatcher._claimed_instance_disappeared("claim-key")


def test_salad_dispatch_builds_expiring_object_capabilities(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    presigner = _Presigner()
    dispatcher = SaladDispatcher(
        salad=_Salad(_result()),  # type: ignore[arg-type]
        settings=settings,
        store=_Store(),  # type: ignore[arg-type]
        presigner=presigner,
    )
    created = datetime.now(tz=UTC)
    request = RemoteJobRequest(
        request_id="salad-job-0001",
        origin=JobOrigin.DEVELOPMENT,
        base_revision="a" * 40,
        source_digest="b" * 64,
        profile=ExecutionProfile.GENERAL_TESTS,
        command=("just", "test-general"),
        created_at=created,
    )
    envelope = dispatcher.build_envelope(request, None)

    assert envelope.claim.if_none_match is True
    assert envelope.source is None
    assert envelope.redacted_summary()["request_id"] == request.request_id
    assert all(expires == 28_800 for _, _, expires in presigner.calls)
    claim = next(
        params for method, params, _ in presigner.calls if params.get("IfNoneMatch")
    )
    assert claim["IfNoneMatch"] == "*"


def test_salad_dispatch_refuses_to_allocate_or_submit_without_ready_session(
    tmp_path: Path,
) -> None:
    root, revision = _repository(tmp_path)
    salad = _Salad(_result(), ready=0)
    dispatcher = SaladDispatcher(
        salad=salad,  # type: ignore[arg-type]
        settings=_settings(tmp_path),
        store=_Store(),  # type: ignore[arg-type]
        presigner=_Presigner(),
    )

    try:
        dispatcher.submit(
            root=root,
            command=("just", "check"),
            source_revision=revision,
            source_dirty=False,
            source_digest="d" * 64,
        )
    except RuntimeError as error:
        assert str(error) == "SALAD_SESSION_NOT_READY"
    else:
        raise AssertionError("unready Salad session accepted work")
    assert salad.submitted is None


def test_salad_dispatch_submits_when_any_requested_worker_is_ready(
    tmp_path: Path,
) -> None:
    root, revision = _repository(tmp_path)
    salad = _Salad(_result(), ready=1)
    store = _Store()
    dispatcher = SaladDispatcher(
        salad=salad,  # type: ignore[arg-type]
        settings=_settings(tmp_path),
        store=store,  # type: ignore[arg-type]
        presigner=_Presigner(),
    )

    _request, job_id, result = dispatcher.submit(
        root=root,
        command=("just", "check"),
        source_revision=revision,
        source_dirty=False,
        source_digest=None,
    )

    assert job_id == "queue-job-1"
    assert result.status is SaladJobStatus.SUCCEEDED
    assert salad.submitted is not None
    assert store.published == 0


def test_development_dispatch_routes_only_explicit_salad_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        development_dispatch,
        "source_state",
        lambda root: ("a" * 40, False, "b" * 64),
    )

    def fake_submit(**values: object) -> int:
        calls.append(tuple(values["command"]))  # type: ignore[arg-type]
        return 123

    import scripts.development.compute.github_dispatch as github_dispatch

    monkeypatch.setattr(github_dispatch, "dispatch", fake_submit)
    settings = ValidationDispatchSettings(
        mode=DispatchMode.REMOTE,
        provider=RemoteProvider.SALAD,
        lock_dir=tmp_path / "locks",
        record_dir=tmp_path / "records",
    )

    record = dispatch_validation(tmp_path, ("just", "check"), settings)

    assert record.remote_provider is RemoteProvider.SALAD
    assert record.remote_job_id == "123"
    assert calls == [("just", "check")]
