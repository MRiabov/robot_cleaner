from __future__ import annotations

import json
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request

import pytest

from scripts.development.compute.github_api import GitHubApiError, GitHubClient


class Response:
    status = 200
    headers: dict[str, str] = {}

    def __init__(self, payload: object) -> None:
        self.payload = payload

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()


def test_runner_and_job_visibility_is_exhaustively_paginated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_GITHUB_TOKEN", "token")
    requested: list[str] = []

    def open_request(request: Request, timeout: int) -> Response:
        assert timeout == 30
        requested.append(request.full_url)
        parsed = urlparse(request.full_url)
        query = parse_qs(parsed.query)
        page = int(query.get("page", ["1"])[0])
        if parsed.path.endswith("/actions/runners"):
            start, count = (0, 100) if page == 1 else (100, 1)
            runners = [
                {
                    "id": index,
                    "name": f"runner-{index}",
                    "status": "online",
                    "busy": False,
                    "labels": [{"name": "salad-ci-a"}],
                }
                for index in range(start, start + count)
            ]
            return Response({"total_count": 101, "runners": runners})
        if parsed.path.endswith("/actions/runs"):
            status = query["status"][0]
            if status == "queued":
                start, count = (1, 100) if page == 1 else (101, 1)
                runs = [{"id": index} for index in range(start, start + count)]
                return Response({"total_count": 101, "workflow_runs": runs})
            return Response({"total_count": 0, "workflow_runs": []})
        run_id = int(parsed.path.split("/")[-2])
        jobs = (
            [{"id": 501, "status": "queued", "labels": ["salad-ci-a"]}]
            if run_id == 101
            else []
        )
        return Response({"total_count": len(jobs), "jobs": jobs})

    client = GitHubClient(
        repository="owner/repository",
        token_environment="TEST_GITHUB_TOKEN",
        opener=open_request,
    )

    assert len(client.repository_runners()) == 101
    assert [job["id"] for job in client.active_jobs_for_label("salad-ci-a")] == [501]
    assert any("actions/runners?per_page=100&page=2" in url for url in requested)
    assert any("status=queued&per_page=100&page=2" in url for url in requested)


def test_incomplete_github_page_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_GITHUB_TOKEN", "token")
    client = GitHubClient(
        repository="owner/repository",
        token_environment="TEST_GITHUB_TOKEN",
        opener=lambda *args, **kwargs: Response({"total_count": 1}),
    )

    with pytest.raises(GitHubApiError, match="GITHUB_API_INCOMPLETE"):
        client.repository_runners()


def test_conditional_runner_read_reuses_cached_304_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_GITHUB_TOKEN", "token")
    calls = 0

    def open_request(request: Request, timeout: int) -> Response:
        nonlocal calls
        calls += 1
        if calls == 2:
            assert request.get_header("If-none-match") == '"runner-state"'
            raise HTTPError(request.full_url, 304, "Not Modified", {}, None)
        response = Response({"total_count": 0, "runners": []})
        response.headers = {"ETag": '"runner-state"'}
        return response

    client = GitHubClient(
        repository="owner/repository",
        token_environment="TEST_GITHUB_TOKEN",
        opener=open_request,
    )

    assert client.repository_runners() == ()
    assert client.repository_runners() == ()
    assert calls == 2
