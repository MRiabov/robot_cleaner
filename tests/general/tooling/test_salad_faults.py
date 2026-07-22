"""Additional provider, cache, timeout, and allocation fault coverage."""

from __future__ import annotations

import io
import os
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladClient,
    SaladInstance,
    SaladQueueJob,
    SaladRateLimit,
)
from scripts.development.compute.salad_contracts import SaladSessionState
from scripts.development.compute.salad_dispatch import SaladDispatcher
from scripts.development.compute.salad_session import SaladSessionManager, SaladSettings
from scripts.development.compute.salad_worker import SaladWorker


class _Response:
    def __init__(self, payload: bytes = b"") -> None:
        self.payload = payload
        self.headers: dict[str, str] = {}
        self.status = 200

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


def _settings(tmp_path: Path) -> SaladSettings:
    return SaladSettings(
        organization="org",
        project="project",
        worker_image="public.invalid/worker@sha256:abc",
        credential_path=tmp_path / "salad-key",
        state_path=tmp_path / "state.json",
    )


def test_salad_auth_failure_is_redacted_for_missing_and_rejected_keys(
    tmp_path: Path,
) -> None:
    credential = tmp_path / "salad-key"
    credential.write_text("")
    client = SaladClient(
        organization="org",
        project="project",
        credential_path=credential,
        opener=lambda *_args, **_kwargs: _Response(),
    )
    with pytest.raises(SaladApiError, match="SALAD_AUTH_REJECTED"):
        client.get_queue("queue")

    credential.write_text("secret-value")

    def rejected(*_args: object, **_kwargs: object) -> _Response:
        raise HTTPError("https://salad.invalid", 403, "secret-value", {}, io.BytesIO())

    client._opener = rejected  # type: ignore[assignment]
    with pytest.raises(SaladApiError) as caught:
        client.get_queue("queue")
    assert str(caught.value) == "SALAD_AUTH_REJECTED (HTTP 403)"
    assert "secret-value" not in repr(caught.value)


def test_queue_timeout_cancels_job_without_retrying_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Queue:
        rate_limit = SaladRateLimit()

        def __init__(self) -> None:
            self.cancelled: list[str] = []

        def queue_job(self, _queue: str, job_id: str) -> SaladQueueJob:
            return SaladQueueJob(job_id, "running", "", "")

        def cancel_job(self, _queue: str, job_id: str) -> SaladQueueJob:
            self.cancelled.append(job_id)
            return SaladQueueJob(job_id, "cancelled", "", "")

    queue = Queue()
    dispatcher = SaladDispatcher(
        salad=queue,  # type: ignore[arg-type]
        settings=_settings(tmp_path),
        store=SimpleNamespace(),  # type: ignore[arg-type]
        presigner=SimpleNamespace(),  # type: ignore[arg-type]
    )
    ticks = iter((0.0, 2.0))
    monkeypatch.setattr(
        "scripts.development.compute.salad_dispatch.time.monotonic", lambda: next(ticks)
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_dispatch.time.sleep", lambda _value: None
    )

    with pytest.raises(TimeoutError, match="SALAD_QUEUE_JOB_TIMEOUT"):
        dispatcher._wait(
            "job-1",
            "salad-job-0001",
            1,
            claim_object_key="developer-compute/v1/salad-claims/job.json",
            submitted_at=datetime.now(tz=UTC),
        )
    assert queue.cancelled == ["job-1"]


def test_l1_eviction_removes_oldest_entry_below_five_gb(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    old = cache / "old"
    new = cache / "new"
    old.mkdir(parents=True)
    new.mkdir()
    (old / "data").write_text("old")
    (new / "data").write_text("new")
    now = datetime.now(tz=UTC).timestamp()
    os.utime(old, (now - 10, now - 10))
    os.utime(new, (now, now))
    usages = iter(
        (
            shutil._ntuple_diskusage(10, 9, 1),
            shutil._ntuple_diskusage(10, 1, 9 * 1024**3),
        )
    )
    monkeypatch.setattr(shutil, "disk_usage", lambda _path: next(usages))

    SaladWorker(work_root=tmp_path / "work", cache_root=cache)._evict_l1()

    assert not old.exists()
    assert new.exists()


def test_session_records_each_ready_instance_allocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requested = datetime(2026, 7, 19, 10, tzinfo=UTC)
    client = SimpleNamespace(rate_limit=SimpleNamespace(poll_seconds=0.0))
    manager = SaladSessionManager(_settings(tmp_path), client=client)  # type: ignore[arg-type]
    instances = tuple(
        SaladInstance(
            f"instance-{index}",
            f"machine-{index}",
            "running",
            True,
            (requested + timedelta(seconds=20 + index)).isoformat(),
            requested.isoformat(),
        )
        for index in range(4)
    )
    previous = SaladSessionState(
        billing_month="2026-07",
        desired_replicas=4,
        start_requested_at=requested,
        last_activity_at=requested,
    )
    state = manager._observed_state(
        previous,
        SimpleNamespace(replicas=4),  # type: ignore[arg-type]
        instances,
        (),
        requested + timedelta(seconds=30),
    )

    assert state.allocation_seconds == {
        f"instance-{index}": float(20 + index) for index in range(4)
    }
