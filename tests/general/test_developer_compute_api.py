from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from scripts.developer_compute.github_api import GitHubApiError, GitHubClient
from scripts.developer_compute.hetzner_api import HetznerApiError, HetznerClient


class Response:
    def __init__(
        self,
        payload: object,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.payload = payload
        self.status = status
        self.headers = headers or {}

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        del exc_info


def write_token(tmp_path: Path, value: str = "test-token-private") -> Path:
    path = tmp_path / "credential"
    path.write_text(value, encoding="utf-8")
    return path


def test_github_client_uses_bearer_token_etag_and_degrades_polling(
    tmp_path: Path,
) -> None:
    requests: list[Request] = []

    def opener(request: Request, *, timeout: int) -> Response:
        assert timeout == 30
        requests.append(request)
        if len(requests) == 1:
            return Response(
                {"total_count": 0, "runners": []},
                headers={
                    "ETag": '"version-1"',
                    "X-RateLimit-Limit": "5000",
                    "X-RateLimit-Remaining": "999",
                    "X-RateLimit-Used": "4001",
                    "X-RateLimit-Reset": "1234",
                },
            )
        return Response({}, status=304)

    client = GitHubClient(
        repository="owner/repository",
        token_path=write_token(tmp_path),
        opener=opener,
    )

    assert client.repository_runners() == ()
    assert client.repository_runners() == ()
    assert requests[0].get_header("Authorization") == "Bearer test-token-private"
    assert requests[1].get_header("If-none-match") == '"version-1"'
    assert client.rate_limit.poll_seconds == 15.0


def test_github_queue_includes_jobs_unblocked_inside_in_progress_runs(
    tmp_path: Path,
) -> None:
    responses = iter(
        (
            Response(
                {
                    "workflow_runs": [
                        {"id": 1, "status": "completed", "event": "push"},
                        {
                            "id": 2,
                            "status": "in_progress",
                            "event": "pull_request",
                            "created_at": "2026-07-19T12:00:00Z",
                        },
                    ]
                }
            ),
            Response(
                {
                    "jobs": [
                        {
                            "id": 22,
                            "name": "General",
                            "labels": ["self-hosted", "robot-compute"],
                            "status": "queued",
                            "started_at": None,
                        }
                    ]
                }
            ),
        )
    )

    def opener(request: Request, *, timeout: int) -> Response:
        del request, timeout
        return next(responses)

    client = GitHubClient(
        repository="owner/repository",
        token_path=write_token(tmp_path),
        opener=opener,
    )

    jobs = client.queued_jobs("robot-compute")

    assert tuple(job.job_id for job in jobs) == (22,)
    assert jobs[0].event == "pull_request"


@pytest.mark.parametrize(
    ("status", "headers", "code"),
    [
        (401, {}, "GITHUB_AUTH_REJECTED"),
        (
            403,
            {"X-RateLimit-Limit": "5000", "X-RateLimit-Remaining": "0"},
            "GITHUB_RATE_LIMITED",
        ),
        (429, {"Retry-After": "30"}, "GITHUB_RATE_LIMITED"),
    ],
)
def test_github_failures_expose_codes_without_leaking_token(
    tmp_path: Path,
    status: int,
    headers: Mapping[str, str],
    code: str,
) -> None:
    def opener(request: Request, *, timeout: int) -> Response:
        del request, timeout
        raise HTTPError(
            "https://api.github.com/redacted", status, "failure", headers, None
        )

    client = GitHubClient(
        repository="owner/repository",
        token_path=write_token(tmp_path),
        opener=opener,
    )

    with pytest.raises(GitHubApiError, match=code) as caught:
        client.repository_runners()
    assert "test-token-private" not in str(caught.value)


def test_hetzner_creation_has_bounded_exact_configuration(tmp_path: Path) -> None:
    captured: dict[str, object] = {}

    def opener(request: Request, *, timeout: int) -> Response:
        assert timeout == 30
        captured.update(json.loads(request.data or b"{}"))
        return Response(
            {
                "server": {
                    "id": 17,
                    "name": "robot-ci-17",
                    "status": "initializing",
                    "created": "2026-07-19T12:00:00Z",
                    "labels": {"owner": "robot-cleaner"},
                    "public_net": {"ipv4": {"ip": "192.0.2.17"}},
                }
            }
        )

    client = HetznerClient(
        token_path=write_token(tmp_path, "hcloud-private"), opener=opener
    )
    server = client.create_worker(
        name="robot-ci-17",
        image="snapshot-id",
        location="nbg1",
        server_type="cx33",
        user_data="#cloud-config",
        ssh_key_ids=(1,),
        firewall_ids=(2,),
        placement_group_id=3,
        labels={"owner": "robot-cleaner"},
    )

    assert server.server_id == 17
    assert captured["server_type"] == "cx33"
    assert captured["public_net"] == {"enable_ipv4": True, "enable_ipv6": True}


def test_hetzner_error_does_not_leak_credential(tmp_path: Path) -> None:
    def opener(request: Request, *, timeout: int) -> Response:
        del request, timeout
        raise HTTPError("https://api.hetzner.cloud/redacted", 401, "failure", {}, None)

    client = HetznerClient(
        token_path=write_token(tmp_path, "hcloud-private"), opener=opener
    )
    with pytest.raises(HetznerApiError, match="HETZNER_AUTH_REJECTED") as caught:
        client.list_workers("owner=robot-cleaner")
    assert "hcloud-private" not in str(caught.value)
