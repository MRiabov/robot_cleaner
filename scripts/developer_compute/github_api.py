"""Authenticated, rate-aware GitHub REST boundary for the compute controller."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class HttpResponse(Protocol):
    """Subset of urllib responses consumed by this boundary."""

    headers: Mapping[str, str]
    status: int

    def read(self) -> bytes: ...

    def __enter__(self) -> HttpResponse: ...

    def __exit__(self, *exc_info: object) -> None: ...


OpenUrl = Callable[..., HttpResponse]


@dataclass(frozen=True)
class GitHubRateLimit:
    """Rate-limit facts captured from one authenticated response."""

    limit: int = 0
    remaining: int = 0
    used: int = 0
    reset_epoch: int = 0

    @property
    def poll_seconds(self) -> float:
        """Degrade reconciliation before exhausting the controller credential."""
        if self.limit == 0:
            return 5.0
        if self.remaining < 250:
            return 60.0
        if self.remaining < 1000:
            return 15.0
        return 5.0


@dataclass(frozen=True)
class QueuedJob:
    """GitHub job fields required for label-aware capacity calculation."""

    job_id: int
    run_id: int
    name: str
    labels: tuple[str, ...]
    status: str
    created_at: str
    event: str = ""


@dataclass(frozen=True)
class JobStatus:
    """Current GitHub status for one controller-owned job assignment."""

    job_id: int
    status: str
    conclusion: str | None


@dataclass(frozen=True)
class RepositoryRunner:
    """Repository runner state used to detect the fixed OVH slot."""

    runner_id: int
    name: str
    status: str
    busy: bool
    labels: tuple[str, ...]


class GitHubApiError(RuntimeError):
    """Stable controller fault without credential-bearing request details."""

    def __init__(
        self,
        code: str,
        *,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.retry_after = retry_after


class GitHubClient:
    """Minimal repository-scoped API client with conditional GET support."""

    def __init__(
        self,
        *,
        repository: str,
        token_path: Path | None = None,
        token_environment: str | None = None,
        api_url: str = "https://api.github.com",
        opener: OpenUrl = urlopen,
    ) -> None:
        if repository.count("/") != 1:
            raise ValueError("GITHUB_REPOSITORY_INVALID")
        if (token_path is None) == (token_environment is None):
            raise ValueError("GITHUB_CREDENTIAL_SOURCE_INVALID")
        self.repository = repository
        self.token_path = token_path
        self.token_environment = token_environment
        self.api_url = api_url.rstrip("/")
        self._opener = opener
        self._etag_payloads: dict[str, tuple[str, object]] = {}
        self.rate_limit = GitHubRateLimit()

    def queued_jobs(self, required_label: str) -> tuple[QueuedJob, ...]:
        """Return queued jobs carrying the autoscaled-pool label."""
        runs = cast(
            dict[str, object],
            self._get_json(f"/repos/{self.repository}/actions/runs?per_page=100"),
        )
        jobs: list[QueuedJob] = []
        for run in cast(list[dict[str, Any]], runs["workflow_runs"]):
            if run.get("status") not in {"queued", "in_progress"}:
                continue
            run_id = int(run["id"])
            response = self._get_json(
                f"/repos/{self.repository}/actions/runs/{run_id}/jobs?filter=latest&per_page=100"
            )
            for job in cast(
                list[dict[str, Any]], cast(dict[str, object], response)["jobs"]
            ):
                labels = tuple(str(label) for label in job.get("labels", ()))
                if job.get("status") != "queued" or required_label not in labels:
                    continue
                jobs.append(
                    QueuedJob(
                        job_id=int(job["id"]),
                        run_id=run_id,
                        name=str(job["name"]),
                        labels=labels,
                        status=str(job["status"]),
                        created_at=str(
                            job.get("started_at") or run.get("created_at", "")
                        ),
                        event=str(run.get("event", "")),
                    )
                )
        return tuple(
            sorted(
                jobs,
                key=lambda item: (
                    item.event == "schedule",
                    item.created_at,
                    item.job_id,
                ),
            )
        )

    def repository_runners(self) -> tuple[RepositoryRunner, ...]:
        """List current repository runners without exposing registration data."""
        payload = cast(
            dict[str, object],
            self._get_json(f"/repos/{self.repository}/actions/runners?per_page=100"),
        )
        runners: list[RepositoryRunner] = []
        for item in cast(list[dict[str, Any]], payload["runners"]):
            runners.append(
                RepositoryRunner(
                    runner_id=int(item["id"]),
                    name=str(item["name"]),
                    status=str(item["status"]),
                    busy=bool(item["busy"]),
                    labels=tuple(
                        str(label["name"])
                        for label in cast(list[dict[str, object]], item["labels"])
                    ),
                )
            )
        return tuple(runners)

    def job_status(self, job_id: int) -> JobStatus:
        """Read one job to release or fail its ephemeral worker assignment."""
        payload = cast(
            dict[str, object],
            self._get_json(f"/repos/{self.repository}/actions/jobs/{job_id}"),
        )
        conclusion = payload.get("conclusion")
        return JobStatus(
            job_id=int(payload["id"]),
            status=str(payload["status"]),
            conclusion=str(conclusion) if conclusion is not None else None,
        )

    def generate_jit_config(
        self,
        *,
        name: str,
        labels: tuple[str, ...],
        runner_group_id: int = 1,
    ) -> str:
        """Generate one short-lived ephemeral runner configuration."""
        payload = self._request_json(
            "POST",
            f"/repos/{self.repository}/actions/runners/generate-jitconfig",
            {
                "name": name,
                "runner_group_id": runner_group_id,
                "labels": list(labels),
                "work_folder": "_work",
            },
            conditional=False,
        )
        encoded = cast(dict[str, object], payload).get("encoded_jit_config")
        if not isinstance(encoded, str) or not encoded:
            raise GitHubApiError("GITHUB_JIT_CONFIG_MISSING")
        return encoded

    def workflow_runs(
        self,
        workflow: str,
        *,
        branch: str = "main",
        event: str = "schedule",
        per_page: int = 20,
    ) -> tuple[dict[str, object], ...]:
        """Return recent workflow runs for watchdog evaluation."""
        query = urlencode({"branch": branch, "event": event, "per_page": per_page})
        payload = cast(
            dict[str, object],
            self._get_json(
                f"/repos/{self.repository}/actions/workflows/{workflow}/runs?{query}"
            ),
        )
        return tuple(cast(list[dict[str, object]], payload["workflow_runs"]))

    def workflow_run(self, run_id: int) -> dict[str, object]:
        """Read one workflow run for watchdog and main-SHA evidence."""
        return cast(
            dict[str, object],
            self._get_json(f"/repos/{self.repository}/actions/runs/{run_id}"),
        )

    def workflow_jobs(self, run_id: int) -> tuple[dict[str, object], ...]:
        """Read all jobs for a health run; health workflows remain below 100 jobs."""
        payload = cast(
            dict[str, object],
            self._get_json(
                f"/repos/{self.repository}/actions/runs/{run_id}/jobs?filter=latest&per_page=100"
            ),
        )
        return tuple(cast(list[dict[str, object]], payload["jobs"]))

    def open_issues(self, label: str) -> tuple[dict[str, object], ...]:
        """Find currently open CI-health incidents."""
        query = urlencode({"state": "open", "labels": label, "per_page": 100})
        payload = self._get_json(f"/repos/{self.repository}/issues?{query}")
        return tuple(cast(list[dict[str, object]], payload))

    def create_issue(
        self,
        *,
        title: str,
        body: str,
        labels: tuple[str, ...],
        assignees: tuple[str, ...],
    ) -> dict[str, object]:
        """Create one repository-scoped health incident."""
        return cast(
            dict[str, object],
            self._request_json(
                "POST",
                f"/repos/{self.repository}/issues",
                {
                    "title": title,
                    "body": body,
                    "labels": list(labels),
                    "assignees": list(assignees),
                },
                conditional=False,
            ),
        )

    def ensure_label(self, name: str, color: str, description: str) -> None:
        """Idempotently create the health label before assigning it to an issue."""
        try:
            self._request_json(
                "POST",
                f"/repos/{self.repository}/labels",
                {"name": name, "color": color, "description": description},
                conditional=False,
            )
        except GitHubApiError as error:
            if error.status != 422:
                raise

    def update_issue(
        self, issue_number: int, *, body: str | None = None, state: str | None = None
    ) -> dict[str, object]:
        """Update or close one health incident."""
        fields = {
            key: value
            for key, value in {"body": body, "state": state}.items()
            if value is not None
        }
        return cast(
            dict[str, object],
            self._request_json(
                "PATCH",
                f"/repos/{self.repository}/issues/{issue_number}",
                fields,
                conditional=False,
            ),
        )

    def comment_issue(self, issue_number: int, body: str) -> dict[str, object]:
        """Append one failure-change, reminder, or recovery event."""
        return cast(
            dict[str, object],
            self._request_json(
                "POST",
                f"/repos/{self.repository}/issues/{issue_number}/comments",
                {"body": body},
                conditional=False,
            ),
        )

    def _get_json(self, path: str) -> object:
        return self._request_json("GET", path, None, conditional=True)

    def _request_json(
        self,
        method: str,
        path: str,
        payload: object | None,
        *,
        conditional: bool,
    ) -> object:
        token = (
            self.token_path.read_text(encoding="utf-8").strip()
            if self.token_path is not None
            else os.environ.get(self.token_environment or "", "").strip()
        )
        if not token:
            raise GitHubApiError("GITHUB_AUTH_REJECTED")
        url = f"{self.api_url}{path}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "robot-cleaner-developer-compute/1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        cached = self._etag_payloads.get(url)
        if conditional and cached is not None:
            headers["If-None-Match"] = cached[0]
        data = None
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener(request, timeout=30) as response:
                self._capture_rate_limit(response.headers)
                if response.status == 304 and cached is not None:
                    return cached[1]
                body = response.read()
                decoded: object = json.loads(body) if body else {}
                etag = response.headers.get("ETag")
                if conditional and etag:
                    self._etag_payloads[url] = (etag, decoded)
                return decoded
        except HTTPError as error:
            self._capture_rate_limit(error.headers)
            retry_after = _optional_int(error.headers.get("Retry-After"))
            if error.code == 401:
                raise GitHubApiError(
                    "GITHUB_AUTH_REJECTED", status=error.code
                ) from None
            rate_exhausted = (
                self.rate_limit.limit > 0 and self.rate_limit.remaining == 0
            )
            if (
                retry_after is None
                and rate_exhausted
                and self.rate_limit.reset_epoch > 0
            ):
                retry_after = max(
                    1,
                    self.rate_limit.reset_epoch - int(time.time()),
                )
            if error.code == 429 or (
                error.code == 403 and (retry_after or rate_exhausted)
            ):
                raise GitHubApiError(
                    "GITHUB_RATE_LIMITED",
                    status=error.code,
                    retry_after=retry_after,
                ) from None
            if error.code == 403:
                raise GitHubApiError(
                    "GITHUB_AUTH_REJECTED", status=error.code
                ) from None
            raise GitHubApiError("GITHUB_API_FAILED", status=error.code) from None
        except URLError as error:
            raise GitHubApiError("GITHUB_API_UNREACHABLE") from error

    def _capture_rate_limit(self, headers: Mapping[str, str]) -> None:
        if not any(
            name in headers
            for name in (
                "X-RateLimit-Limit",
                "X-RateLimit-Remaining",
                "X-RateLimit-Used",
                "X-RateLimit-Reset",
            )
        ):
            return
        self.rate_limit = GitHubRateLimit(
            limit=_optional_int(headers.get("X-RateLimit-Limit")) or 0,
            remaining=_optional_int(headers.get("X-RateLimit-Remaining")) or 0,
            used=_optional_int(headers.get("X-RateLimit-Used")) or 0,
            reset_epoch=_optional_int(headers.get("X-RateLimit-Reset")) or 0,
        )


def _optional_int(value: str | None) -> int | None:
    return int(value) if value and value.isdigit() else None
