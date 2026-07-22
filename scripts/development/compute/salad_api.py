"""Small, rate-aware REST boundary for SaladCloud developer compute."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


class HttpResponse(Protocol):
    headers: Mapping[str, str]
    status: int

    def read(self) -> bytes: ...

    def __enter__(self) -> HttpResponse: ...

    def __exit__(self, *exc_info: object) -> None: ...


OpenUrl = Callable[..., HttpResponse]
SALAD_CREDENTIAL_KEYS = ("SALAD_CLOUD_API_KEY", "SALAD_API_KEY")


@dataclass(frozen=True)
class SaladRateLimit:
    """Best-effort rate-limit facts from one response."""

    remaining: int | None = None
    reset_epoch: int | None = None
    retry_after: int | None = None

    @property
    def poll_seconds(self) -> float:
        if self.retry_after is not None:
            return float(max(1, self.retry_after))
        if self.remaining is not None and self.remaining < 20:
            return 15.0
        return 5.0


@dataclass(frozen=True)
class SaladInstance:
    instance_id: str
    machine_id: str
    state: str
    ready: bool
    update_time: str
    create_time: str = ""
    version: int = 0


@dataclass(frozen=True)
class SaladContainerGroup:
    name: str
    status: str
    replicas: int
    ready_replicas: int
    pending_change: bool
    version: int = 0
    image: str = ""


@dataclass(frozen=True)
class SaladQueueJob:
    job_id: str
    status: str
    create_time: str
    update_time: str
    output: object | None = None
    expires_at: str = ""


@dataclass(frozen=True)
class SaladCpuAvailability:
    """Current provider estimate for one exact CPU resource profile."""

    batch_nodes: int
    on_call_nodes: int


class SaladApiError(RuntimeError):
    """Stable provider fault without request credentials or response bodies."""

    def __init__(
        self,
        code: str,
        *,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        message = f"{code} (HTTP {status})" if status is not None else code
        super().__init__(message)
        self.code = code
        self.status = status
        self.retry_after = retry_after


class SaladClient:
    """Authenticated Salad API client scoped to one organization and project."""

    def __init__(
        self,
        *,
        organization: str,
        project: str,
        credential_path: Path,
        credential_key: str = "SALAD_CLOUD_API_KEY",
        api_url: str = "https://api.salad.com/api/public",
        opener: OpenUrl = urlopen,
    ) -> None:
        if not organization or not project:
            raise ValueError("SALAD_COORDINATES_INVALID")
        self.organization = organization
        self.project = project
        self.credential_path = credential_path
        self.credential_key = credential_key
        self.api_url = api_url.rstrip("/")
        self._opener = opener
        self.rate_limit = SaladRateLimit()

    def get_container_group(self, name: str) -> SaladContainerGroup:
        payload = self._request_json("GET", self._container_path(name))
        return _container_group(cast(dict[str, object], payload))

    def cpu_availability(
        self, *, cpu: int, memory_mb: int, storage_bytes: int
    ) -> SaladCpuAvailability:
        """Read the provider's non-binding availability estimate."""
        organization = quote(self.organization, safe="")
        payload = self._request_json(
            "POST",
            f"/organizations/{organization}/availability/sce-cpu-availability",
            {
                "cpu": cpu,
                "memory": memory_mb,
                "storage_amount": storage_bytes,
                "country_codes": [],
            },
        )
        if not isinstance(payload, dict):
            raise SaladApiError("SALAD_RESPONSE_INVALID")
        try:
            return SaladCpuAvailability(
                batch_nodes=int(payload["available_cpu_batch"]),
                on_call_nodes=int(payload["on_call_cpu"]),
            )
        except (KeyError, TypeError, ValueError):
            raise SaladApiError("SALAD_RESPONSE_INVALID") from None

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        if not 0 <= replicas <= 4:
            raise ValueError("SALAD_REPLICA_LIMIT_INVALID")
        payload = self._request_json(
            "PATCH",
            self._container_path(name),
            {"replicas": replicas},
            content_type="application/merge-patch+json",
        )
        return _container_group(cast(dict[str, object], payload))

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        """Create a new image version without dropping nested registry auth."""
        if not 1 <= replicas <= 4:
            raise ValueError("SALAD_REPLICA_LIMIT_INVALID")
        payload = self._request_json(
            "PATCH",
            self._container_path(name),
            {"container": container, "replicas": replicas},
            content_type="application/merge-patch+json",
        )
        return _container_group(cast(dict[str, object], payload))

    def start_container_group(self, name: str) -> None:
        self._request_json("POST", f"{self._container_path(name)}/start")

    def stop_container_group(self, name: str) -> None:
        self._request_json("POST", f"{self._container_path(name)}/stop")

    def create_container_group(self, payload: dict[str, object]) -> SaladContainerGroup:
        response = self._request_json("POST", self._containers_path(), payload)
        return _container_group(cast(dict[str, object], response))

    def instances(self, name: str) -> tuple[SaladInstance, ...]:
        payload = self._request_json("GET", f"{self._container_path(name)}/instances")
        return tuple(_instance(item) for item in _items(payload, "instances"))

    def create_queue(self, name: str, display_name: str) -> dict[str, object]:
        return cast(
            dict[str, object],
            self._request_json(
                "POST",
                self._queues_path(),
                {"name": name, "display_name": display_name},
            ),
        )

    def get_queue(self, name: str) -> dict[str, object]:
        """Read one queue without exposing its connection details."""
        return cast(
            dict[str, object], self._request_json("GET", self._queue_path(name))
        )

    def submit_job(
        self, queue: str, payload: object, *, metadata: dict[str, object]
    ) -> SaladQueueJob:
        response = self._request_json(
            "POST",
            f"{self._queue_path(queue)}/jobs",
            {"input": payload, "metadata": metadata},
        )
        return _queue_job(cast(dict[str, object], response))

    def queue_job(self, queue: str, job_id: str) -> SaladQueueJob:
        payload = self._request_json(
            "GET", f"{self._queue_path(queue)}/jobs/{quote(job_id, safe='')}"
        )
        return _queue_job(cast(dict[str, object], payload))

    def queue_jobs(
        self, queue: str, *, page_size: int = 25
    ) -> tuple[SaladQueueJob, ...]:
        if not 1 <= page_size <= 25:
            raise ValueError("SALAD_QUEUE_PAGE_SIZE_INVALID")
        jobs: list[SaladQueueJob] = []
        seen: set[str] = set()
        page = 1
        while True:
            query = urlencode({"page": page, "page_size": page_size})
            payload = self._request_json(
                "GET", f"{self._queue_path(queue)}/jobs?{query}"
            )
            items = _items(payload, "items", "jobs")
            current = tuple(_queue_job(item) for item in items)
            if any(not job.job_id or job.job_id in seen for job in current):
                raise SaladApiError("SALAD_RESPONSE_INVALID")
            jobs.extend(current)
            seen.update(job.job_id for job in current)
            if len(current) < page_size:
                return tuple(jobs)
            page += 1

    def cancel_job(self, queue: str, job_id: str) -> SaladQueueJob:
        self._request_json(
            "DELETE",
            f"{self._queue_path(queue)}/jobs/{quote(job_id, safe='')}",
        )
        return self.queue_job(queue, job_id)

    def _containers_path(self) -> str:
        return f"{self._project_path()}/containers"

    def _container_path(self, name: str) -> str:
        return f"{self._containers_path()}/{quote(name, safe='')}"

    def _queues_path(self) -> str:
        return f"{self._project_path()}/queues"

    def _queue_path(self, name: str) -> str:
        return f"{self._queues_path()}/{quote(name, safe='')}"

    def _project_path(self) -> str:
        organization = quote(self.organization, safe="")
        project = quote(self.project, safe="")
        return f"/organizations/{organization}/projects/{project}"

    def _request_json(
        self,
        method: str,
        path: str,
        payload: object | None = None,
        *,
        content_type: str = "application/json",
    ) -> object:
        token = read_salad_credential(
            resolve_salad_credential_path(
                self.credential_path, credential_key=self.credential_key
            ),
            credential_key=self.credential_key,
        )
        if not token:
            raise SaladApiError("SALAD_AUTH_REJECTED")
        headers = {
            "Accept": "application/json",
            "Salad-Api-Key": token,
            "User-Agent": "robot-cleaner-developer-compute/1",
        }
        data = None
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = content_type
        request = Request(
            f"{self.api_url}{path}", data=data, headers=headers, method=method
        )
        try:
            with self._opener(request, timeout=30) as response:
                self._capture_rate_limit(response.headers)
                body = response.read()
                try:
                    return json.loads(body) if body else {}
                except json.JSONDecodeError:
                    raise SaladApiError(
                        "SALAD_RESPONSE_INVALID", status=response.status
                    ) from None
        except HTTPError as error:
            self._capture_rate_limit(error.headers)
            retry_after = _optional_int(error.headers.get("Retry-After"))
            if error.code in {401, 403}:
                raise SaladApiError("SALAD_AUTH_REJECTED", status=error.code) from None
            if error.code == 429:
                raise SaladApiError(
                    "SALAD_RATE_LIMITED",
                    status=error.code,
                    retry_after=retry_after,
                ) from None
            if error.code == 404:
                raise SaladApiError("SALAD_RESOURCE_NOT_FOUND", status=404) from None
            raise SaladApiError("SALAD_API_FAILED", status=error.code) from None
        except URLError as error:
            raise SaladApiError("SALAD_API_UNREACHABLE") from error

    def _capture_rate_limit(self, headers: Mapping[str, str]) -> None:
        retry_after = _optional_int(headers.get("Retry-After"))
        remaining = _optional_int(headers.get("X-RateLimit-Remaining"))
        reset = _optional_int(headers.get("X-RateLimit-Reset"))
        if retry_after is None and remaining == 0 and reset is not None:
            retry_after = max(1, reset - int(time.time()))
        self.rate_limit = SaladRateLimit(remaining, reset, retry_after)


def _items(payload: object, *keys: str) -> tuple[dict[str, object], ...]:
    if isinstance(payload, list):
        return tuple(cast(list[dict[str, object]], payload))
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return tuple(cast(list[dict[str, object]], value))
    raise SaladApiError("SALAD_RESPONSE_INVALID")


def _container_group(payload: dict[str, object]) -> SaladContainerGroup:
    replicas = int(payload.get("replicas", 0))
    current_state = payload.get("current_state")
    nested_status = (
        current_state.get("status", "unknown")
        if isinstance(current_state, dict)
        else "unknown"
    )
    ready = payload.get("ready_replicas")
    if ready is None:
        ready = payload.get("current_replicas", 0)
    container = payload.get("container")
    image = container.get("image", "") if isinstance(container, dict) else ""
    return SaladContainerGroup(
        name=str(payload["name"]),
        status=str(payload.get("status", payload.get("state", nested_status))),
        replicas=replicas,
        ready_replicas=int(ready),
        pending_change=bool(payload.get("pending_change", False)),
        version=int(payload.get("version", 0)),
        image=str(image),
    )


def _instance(payload: dict[str, object]) -> SaladInstance:
    return SaladInstance(
        instance_id=str(payload.get("id", payload.get("instance_id", ""))),
        machine_id=str(payload.get("machine_id", "unknown")),
        state=str(payload.get("state", payload.get("status", "unknown"))),
        ready=bool(payload.get("ready", payload.get("readiness", False))),
        update_time=str(payload.get("update_time", payload.get("create_time", ""))),
        create_time=str(payload.get("create_time", "")),
        version=int(payload.get("version", 0)),
    )


def _queue_job(payload: dict[str, object]) -> SaladQueueJob:
    envelope = payload.get("input")
    if isinstance(envelope, str):
        try:
            decoded = json.loads(envelope)
        except json.JSONDecodeError:
            decoded = None
        envelope = decoded
    expires_at = envelope.get("expires_at", "") if isinstance(envelope, dict) else ""
    return SaladQueueJob(
        job_id=str(payload.get("id", "")),
        status=str(payload.get("status", "unknown")),
        create_time=str(payload.get("create_time", "")),
        update_time=str(payload.get("update_time", payload.get("create_time", ""))),
        output=payload.get("output"),
        expires_at=str(expires_at),
    )


def _optional_int(value: str | None) -> int | None:
    return int(value) if value and value.isdigit() else None


def resolve_salad_credential_path(
    configured: Path,
    *,
    start: Path | None = None,
    credential_key: str = "SALAD_CLOUD_API_KEY",
) -> Path:
    """Prefer the configured raw credential, then an ignored checkout dotenv."""
    if configured.is_file():
        return configured
    root = (start or Path.cwd()).resolve()
    candidates = [root / ".env"]
    result = subprocess.run(
        ("git", "rev-parse", "--path-format=absolute", "--git-common-dir"),
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        candidates.append(Path(result.stdout.strip()).resolve().parent / ".env")
    for candidate in dict.fromkeys(candidates):
        if candidate.is_file() and _dotenv_value(candidate, credential_key):
            return candidate
    return configured


def read_salad_credential(
    path: Path, *, credential_key: str = "SALAD_CLOUD_API_KEY"
) -> str:
    """Read either one raw systemd credential or one named dotenv value."""
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as error:
        raise SaladApiError("SALAD_AUTH_REJECTED") from error
    if not any("=" in line for line in content.splitlines()):
        token = content.strip()
    else:
        token = _dotenv_value(path, credential_key) or ""
    if not token:
        raise SaladApiError("SALAD_AUTH_REJECTED")
    return token


def _dotenv_value(path: Path, credential_key: str) -> str | None:
    keys = tuple(dict.fromkeys((credential_key, *SALAD_CREDENTIAL_KEYS)))
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").lstrip()
        key, separator, value = line.partition("=")
        if separator and key.strip() in keys:
            checked = value.strip()
            if len(checked) >= 2 and checked[0] == checked[-1] and checked[0] in "'\"":
                checked = checked[1:-1]
            return checked or None
    return None
