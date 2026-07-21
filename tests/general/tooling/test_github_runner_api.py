from __future__ import annotations

import json
from pathlib import Path
from urllib.request import Request

from scripts.development.compute.github_api import GitHubClient


class _Response:
    def __init__(self, payload: object, *, status: int = 200) -> None:
        self.payload = json.dumps(payload).encode()
        self.status = status
        self.headers: dict[str, str] = {}

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


def _client(tmp_path: Path, opener: object) -> GitHubClient:
    token = tmp_path / "token"
    token.write_text("credential\n", encoding="utf-8")
    return GitHubClient(
        repository="MRiabov/robot_cleaner",
        token_path=token,
        opener=opener,  # type: ignore[arg-type]
    )


def test_repository_runner_listing_preserves_slot_labels(tmp_path: Path) -> None:
    def opener(request: Request, *, timeout: int) -> _Response:
        assert timeout == 30
        assert request.headers["Authorization"] == "Bearer credential"
        return _Response(
            {
                "total_count": 1,
                "runners": [
                    {
                        "id": 41,
                        "name": "salad-a-instance",
                        "status": "online",
                        "busy": True,
                        "labels": [
                            {"name": "self-hosted"},
                            {"name": "salad-ci-a"},
                        ],
                    }
                ],
            }
        )

    runners = _client(tmp_path, opener).repository_runners()

    assert runners[0].runner_id == 41
    assert runners[0].busy is True
    assert runners[0].labels == ("self-hosted", "salad-ci-a")


def test_active_job_scan_filters_by_exact_slot_label(tmp_path: Path) -> None:
    def opener(request: Request, *, timeout: int) -> _Response:
        assert timeout == 30
        if "/actions/runs?" in request.full_url:
            if "status=queued" in request.full_url:
                return _Response({"workflow_runs": [{"id": 72}]})
            return _Response({"workflow_runs": []})
        if "/actions/runs/72/jobs" in request.full_url:
            return _Response(
                {
                    "jobs": [
                        {
                            "id": 73,
                            "status": "queued",
                            "labels": ["self-hosted", "salad-ci-b"],
                        },
                        {
                            "id": 74,
                            "status": "queued",
                            "labels": ["self-hosted", "salad-ci-a"],
                        },
                    ]
                }
            )
        raise AssertionError(request.full_url)

    jobs = _client(tmp_path, opener).active_jobs_for_label("salad-ci-b")

    assert [job["id"] for job in jobs] == [73]


def test_stale_runner_cleanup_uses_exact_delete_endpoint(tmp_path: Path) -> None:
    requests: list[Request] = []

    def opener(request: Request, *, timeout: int) -> _Response:
        assert timeout == 30
        requests.append(request)
        return _Response({}, status=204)

    _client(tmp_path, opener).delete_repository_runner(91)

    assert requests[0].method == "DELETE"
    assert requests[0].full_url.endswith("/actions/runners/91")
