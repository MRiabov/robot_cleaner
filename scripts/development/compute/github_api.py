"""Authenticated GitHub REST boundary for main-health reporting."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast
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
TokenProvider = Callable[[], str]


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
class GitHubRunner:
    """Repository runner facts used for fail-closed lifecycle decisions."""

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
        token_provider: TokenProvider | None = None,
        api_url: str = "https://api.github.com",
        opener: OpenUrl = urlopen,
    ) -> None:
        if repository.count("/") != 1:
            raise ValueError("GITHUB_REPOSITORY_INVALID")
        if (
            sum(
                source is not None
                for source in (token_path, token_environment, token_provider)
            )
            != 1
        ):
            raise ValueError("GITHUB_CREDENTIAL_SOURCE_INVALID")
        self.repository = repository
        self.token_path = token_path
        self.token_environment = token_environment
        self.token_provider = token_provider
        self.api_url = api_url.rstrip("/")
        self._opener = opener
        self._etag_payloads: dict[str, tuple[str, object]] = {}
        self.rate_limit = GitHubRateLimit()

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
        """Read every job for one run; lifecycle code must never truncate."""
        jobs: list[dict[str, object]] = []
        page = 1
        while True:
            payload = cast(
                dict[str, object],
                self._get_json(
                    f"/repos/{self.repository}/actions/runs/{run_id}/jobs?"
                    f"filter=latest&per_page=100&page={page}"
                ),
            )
            current = _page(payload, "jobs", len(jobs))
            jobs.extend(current)
            if len(current) < 100:
                return tuple(jobs)
            page += 1

    def repository_runners(self) -> tuple[GitHubRunner, ...]:
        """List every repository runner for capacity and drain decisions."""
        runners: list[GitHubRunner] = []
        page = 1
        while True:
            payload = cast(
                dict[str, object],
                self._get_json(
                    f"/repos/{self.repository}/actions/runners?per_page=100&page={page}"
                ),
            )
            current = _page(payload, "runners", len(runners))
            runners.extend(_runner(item) for item in current)
            if len(current) < 100:
                return tuple(runners)
            page += 1

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]:
        """Exhaustively find queued or running jobs pinned to one slot label."""
        matches: list[dict[str, object]] = []
        seen_runs: set[int] = set()
        for status in ("queued", "in_progress"):
            page = 1
            observed = 0
            while True:
                query = urlencode({"status": status, "per_page": 100, "page": page})
                payload = cast(
                    dict[str, object],
                    self._get_json(f"/repos/{self.repository}/actions/runs?{query}"),
                )
                runs = _page(payload, "workflow_runs", observed)
                observed += len(runs)
                for run in runs:
                    run_id = run.get("id")
                    if not isinstance(run_id, int) or run_id in seen_runs:
                        continue
                    seen_runs.add(run_id)
                    for job in self.workflow_jobs(run_id):
                        if label in cast(list[str], job.get("labels", [])) and str(
                            job.get("status", "")
                        ).casefold() in {"queued", "in_progress", "waiting", "pending"}:
                            matches.append(job)
                if len(runs) < 100:
                    break
                page += 1
        return tuple(matches)

    def remove_runner_label(self, runner_id: int, label: str) -> None:
        """Drain one idle runner before reducing provider capacity."""
        self._request_json(
            "DELETE",
            f"/repos/{self.repository}/actions/runners/{runner_id}/labels/{label}",
            None,
            conditional=False,
        )

    def add_runner_label(self, runner_id: int, label: str) -> None:
        """Restore capacity when a drain observation races new work."""
        self._request_json(
            "POST",
            f"/repos/{self.repository}/actions/runners/{runner_id}/labels",
            {"labels": [label]},
            conditional=False,
        )

    def delete_repository_runner(self, runner_id: int) -> None:
        """Delete an exact stale registration after its instance is absent."""
        self._request_json(
            "DELETE",
            f"/repos/{self.repository}/actions/runners/{runner_id}",
            None,
            conditional=False,
        )

    def registration_token(self) -> str:
        """Mint GitHub's short-lived repository runner registration token."""
        payload = cast(
            dict[str, object],
            self._request_json(
                "POST",
                f"/repos/{self.repository}/actions/runners/registration-token",
                {},
                conditional=False,
            ),
        )
        token = payload.get("token")
        if not isinstance(token, str) or not token:
            raise GitHubApiError("GITHUB_REGISTRATION_TOKEN_INVALID")
        return token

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
        if self.token_path is not None:
            token = self.token_path.read_text(encoding="utf-8").strip()
        elif self.token_provider is not None:
            token = self.token_provider().strip()
        else:
            token = os.environ.get(self.token_environment or "", "").strip()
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
            if error.code == 304 and conditional and cached is not None:
                return cached[1]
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


def _runner(payload: dict[str, object]) -> GitHubRunner:
    labels = cast(list[dict[str, object]], payload.get("labels", []))
    return GitHubRunner(
        runner_id=int(payload["id"]),
        name=str(payload["name"]),
        status=str(payload.get("status", "unknown")),
        busy=bool(payload.get("busy", False)),
        labels=tuple(str(item.get("name", "")) for item in labels),
    )


def _page(
    payload: dict[str, object], key: str, observed: int
) -> list[dict[str, object]]:
    values = payload.get(key)
    total = payload.get("total_count")
    if (
        not isinstance(values, list)
        or not isinstance(total, int)
        or total < observed + len(values)
        or (len(values) < 100 and total != observed + len(values))
        or any(not isinstance(item, dict) for item in values)
    ):
        raise GitHubApiError("GITHUB_API_INCOMPLETE")
    return cast(list[dict[str, object]], values)
