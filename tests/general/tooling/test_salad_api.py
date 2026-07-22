import io
import json
import subprocess
from collections.abc import Mapping
from pathlib import Path
from urllib.error import HTTPError

import pytest

from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladClient,
    read_salad_credential,
    resolve_salad_credential_path,
)


class _Response:
    def __init__(
        self,
        payload: object = None,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        raw: bytes | None = None,
    ) -> None:
        self.status = status
        self.headers = headers or {}
        self._body = raw if raw is not None else json.dumps(payload or {}).encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


def _client(tmp_path: Path, opener: object) -> SaladClient:
    credential = tmp_path / "salad-token"
    credential.write_text("salad-secret\n", encoding="utf-8")
    return SaladClient(
        organization="robot-cleaner",
        project="ci",
        credential_path=credential,
        api_url="https://salad.invalid",
        opener=opener,  # type: ignore[arg-type]
    )


def test_salad_client_reads_credential_at_request_time(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(
            {
                "name": "robot-compute",
                "status": "running",
                "replicas": 4,
                "ready_replicas": 3,
            },
            headers={"X-RateLimit-Remaining": "19"},
        )

    client = _client(tmp_path, opener)
    group = client.get_container_group("robot-compute")

    request, timeout = requests[0]
    assert request.headers["Salad-api-key"] == "salad-secret"
    assert timeout == 30
    assert group.ready_replicas == 3
    assert client.rate_limit.poll_seconds == 15.0


def test_salad_client_uses_merge_patch_for_replica_updates(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(
            {
                "name": "robot-compute",
                "status": "running",
                "replicas": 1,
                "ready_replicas": 0,
            }
        )

    client = _client(tmp_path, opener)
    client.update_replicas("robot-compute", 1)

    request, _timeout = requests[0]
    assert request.headers["Content-type"] == "application/merge-patch+json"
    assert json.loads(request.data) == {"replicas": 1}


def test_salad_client_checks_exact_cpu_profile_availability(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response({"available_cpu_batch": 19, "on_call_cpu": 31})

    availability = _client(tmp_path, opener).cpu_availability(
        cpu=8, memory_mb=16_384, storage_bytes=25 * 1024**3
    )

    request, _timeout = requests[0]
    assert request.full_url.endswith("/availability/sce-cpu-availability")
    assert json.loads(request.data) == {
        "cpu": 8,
        "memory": 16_384,
        "storage_amount": 25 * 1024**3,
        "country_codes": [],
    }
    assert availability.batch_nodes == 19


def test_salad_client_preserves_full_container_during_image_update(
    tmp_path: Path,
) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(
            {
                "name": "robot-compute",
                "replicas": 4,
                "container": {"image": "ghcr.io/robot/worker@sha256:new"},
            }
        )

    container = {
        "image": "ghcr.io/robot/worker@sha256:new",
        "registry_authentication": {
            "basic": {"username": "reader", "password": "read-token"}
        },
    }
    client = _client(tmp_path, opener)

    client.update_container_group("robot-compute", container=container, replicas=4)

    request, _timeout = requests[0]
    assert request.headers["Content-type"] == "application/merge-patch+json"
    assert json.loads(request.data) == {"container": container, "replicas": 4}


def test_salad_client_uses_explicit_container_group_lifecycle_actions(
    tmp_path: Path,
) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(status=202, raw=b"")

    client = _client(tmp_path, opener)
    client.start_container_group("robot-compute")
    client.stop_container_group("robot-compute")

    assert [request.method for request, _timeout in requests] == ["POST", "POST"]
    assert [request.full_url.rsplit("/", 1)[-1] for request, _timeout in requests] == [
        "start",
        "stop",
    ]


def test_salad_client_reads_nested_container_group_state(tmp_path: Path) -> None:
    client = _client(
        tmp_path,
        lambda *_args, **_kwargs: _Response(
            {
                "name": "robot-compute",
                "replicas": 1,
                "current_state": {"status": "stopped"},
            }
        ),
    )

    assert client.get_container_group("robot-compute").status == "stopped"


def test_salad_client_rejects_non_json_response(tmp_path: Path) -> None:
    client = _client(tmp_path, lambda *_args, **_kwargs: _Response(raw=b"<html>"))

    with pytest.raises(SaladApiError, match="SALAD_RESPONSE_INVALID"):
        client.get_container_group("robot-compute")


def test_salad_client_maps_rate_limit_without_leaking_body(tmp_path: Path) -> None:
    def opener(*_args: object, **_kwargs: object) -> _Response:
        raise HTTPError(
            "https://salad.invalid",
            429,
            "contains-secret",
            {"Retry-After": "9"},
            io.BytesIO(b"token=secret"),
        )

    client = _client(tmp_path, opener)
    with pytest.raises(SaladApiError) as caught:
        client.get_container_group("robot-compute")

    assert caught.value.code == "SALAD_RATE_LIMITED"
    assert caught.value.retry_after == 9
    assert "HTTP 429" in str(caught.value)
    assert "secret" not in str(caught.value)


def test_salad_client_parses_queue_jobs_from_collection(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(
            {
                "items": [
                    {
                        "id": "job-1",
                        "status": "running",
                        "create_time": "2026-07-19T10:00:00Z",
                        "update_time": "2026-07-19T10:01:00Z",
                        "input": {
                            "expires_at": "2026-07-19T18:00:00Z",
                            "result": {"upload_url": "https://secret.invalid"},
                        },
                    }
                ]
            }
        )

    client = _client(
        tmp_path,
        opener,
    )

    jobs = client.queue_jobs("robot-compute")

    request, _timeout = requests[0]
    assert request.full_url.endswith("/queues/robot-compute/jobs?page=1&page_size=25")
    assert jobs[0].job_id == "job-1"
    assert jobs[0].status == "running"
    assert jobs[0].expires_at == "2026-07-19T18:00:00Z"
    assert "secret" not in repr(jobs[0])


def test_salad_client_reads_known_queue_job_directly(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        return _Response(
            {
                "id": "job-1",
                "status": "running",
                "create_time": "2026-07-19T10:00:00Z",
                "update_time": "2026-07-19T10:01:00Z",
            }
        )

    job = _client(tmp_path, opener).queue_job("robot-compute", "job-1")

    request, _timeout = requests[0]
    assert request.full_url.endswith("/queues/robot-compute/jobs/job-1")
    assert "?" not in request.full_url
    assert job.job_id == "job-1"
    assert job.status == "running"


def test_salad_client_paginates_queue_history_before_reporting_active_jobs(
    tmp_path: Path,
) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        page = 2 if "page=2" in request.full_url else 1
        count = 1 if page == 2 else 25
        return _Response(
            {
                "items": [
                    {
                        "id": f"job-{page}-{index}",
                        "status": "running" if page == 2 else "succeeded",
                        "create_time": "2026-07-20T06:42:07Z",
                        "update_time": "2026-07-20T06:42:18Z",
                    }
                    for index in range(count)
                ]
            }
        )

    jobs = _client(tmp_path, opener).queue_jobs("robot-compute")

    assert len(jobs) == 26
    assert jobs[-1].status == "running"
    assert [request.full_url.rsplit("?", 1)[-1] for request, _ in requests] == [
        "page=1&page_size=25",
        "page=2&page_size=25",
    ]


def test_salad_client_cancels_pending_job_with_delete(tmp_path: Path) -> None:
    requests = []

    def opener(request: object, *, timeout: int) -> _Response:
        requests.append((request, timeout))
        if request.method == "DELETE":
            return _Response(status=202, raw=b"")
        return _Response(
            {
                "id": "job-1",
                "status": "cancelled",
                "create_time": "2026-07-19T10:00:00Z",
                "update_time": "2026-07-19T10:01:00Z",
            }
        )

    job = _client(tmp_path, opener).cancel_job("robot-compute", "job-1")

    assert [request.method for request, _timeout in requests] == ["DELETE", "GET"]
    assert requests[0][0].data is None
    assert job.status == "cancelled"


def test_salad_client_reads_existing_named_dotenv_key_without_exporting_it(
    tmp_path: Path,
) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    subprocess.run(("git", "init", "-q"), cwd=repository, check=True)
    dotenv = repository / ".env"
    dotenv.write_text(
        "UNRELATED=value\nSALAD_CLOUD_API_KEY='existing-salad-secret'\n",
        encoding="utf-8",
    )

    selected = resolve_salad_credential_path(
        tmp_path / "missing-systemd-credential", start=repository
    )

    assert selected == dotenv
    assert read_salad_credential(selected) == "existing-salad-secret"


def test_salad_client_does_not_treat_an_entire_dotenv_as_a_token(
    tmp_path: Path,
) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("OTHER_SECRET=not-the-salad-key\n", encoding="utf-8")

    with pytest.raises(SaladApiError, match="SALAD_AUTH_REJECTED"):
        read_salad_credential(dotenv)
