"""Fail-closed lifecycle for persistent GitHub runners on native Salad groups."""

from __future__ import annotations

import argparse
import fcntl
import hmac
import json
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Protocol, Sequence

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.development.compute.github_api import GitHubClient, GitHubRunner
from scripts.development.compute.github_app import GitHubAppTokenProvider
from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladClient,
    SaladContainerGroup,
)

_SLOTS = ("a", "b")
_ROLES = ("core", "burst")


class PoolSettings(BaseSettings):
    """Fixed topology, credentials, and conservative lifecycle timings."""

    model_config = SettingsConfigDict(
        env_prefix="SALAD_POOL_", extra="ignore", frozen=True
    )

    organization: str
    project: str
    worker_image: str = ""
    repository: str = "MRiabov/robot_cleaner"
    salad_credential_path: Path = Path("/run/credentials/salad-pool/api-key")
    registry_username: str | None = None
    registry_credential_path: Path | None = None
    bootstrap_credential_path: Path = Path(
        "/run/credentials/salad-pool/bootstrap-token"
    )
    control_credential_path: Path = Path("/run/credentials/salad-pool/control-token")
    broker_url: str = "https://salad-runner-broker.invalid"
    github_app_id: int = Field(gt=0)
    github_installation_id: int = Field(gt=0)
    github_private_key_path: Path = Path("/run/credentials/salad-pool/github-app.pem")
    state_path: Path = Path("/var/lib/robot-ci/salad-pool.sqlite3")
    lock_path: Path = Path("/run/robot-ci/salad-pool.lock")
    bind: str = "127.0.0.1"
    port: int = Field(default=8082, ge=1024, le=65535)
    api_url: str = "https://api.salad.com/api/public"
    core_replicas: int = Field(default=2, ge=2, le=2)
    burst_replicas: int = Field(default=2, ge=2, le=2)
    total_limit: int = Field(default=6, ge=6, le=6)
    downscale_minutes: int = Field(default=10, ge=10, le=10)
    idle_minutes: int = Field(default=25, ge=25, le=25)
    cpu: int = Field(default=8, ge=1, le=16)
    memory_mb: int = Field(default=16_384, ge=1024, le=61_440)
    storage_bytes: int = Field(default=25 * 1024**3, ge=1024**3)

    @model_validator(mode="after")
    def validate_boundaries(self) -> PoolSettings:
        if self.repository.count("/") != 1 or not self.broker_url.startswith(
            "https://"
        ):
            raise ValueError("SALAD_POOL_CONFIGURATION_INVALID")
        return self

    def group(self, slot: str, role: str) -> str:
        _validate(slot, role)
        return f"robot-ci-salad-{slot}-{role}"

    def label(self, slot: str) -> str:
        _validate(slot, "core")
        return f"salad-ci-{slot}"


@dataclass(frozen=True)
class Route:
    generation: int
    active_slot: str
    previous_slot: str | None
    active_image: str
    previous_image: str | None
    activated_at: datetime
    last_activity_at: datetime


@dataclass(frozen=True)
class Preparation:
    slot: str
    label: str
    generation: int
    image: str
    rollout: bool


class RouteStore:
    """Transactional local route state; GitHub remains authoritative for jobs."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, now: datetime | None = None) -> Route:
        stamp = now or datetime.now(tz=UTC)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS route (singleton INTEGER PRIMARY KEY "
                "CHECK(singleton=1), generation INTEGER NOT NULL, active_slot TEXT "
                "NOT NULL, previous_slot TEXT, active_image TEXT NOT NULL, "
                "previous_image TEXT, activated_at TEXT NOT NULL, "
                "last_activity_at TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT OR IGNORE INTO route VALUES (1,0,'a',NULL,'',NULL,?,?)",
                (_stamp(stamp), _stamp(stamp)),
            )
            row = connection.execute(
                "SELECT generation,active_slot,previous_slot,active_image,"
                "previous_image,activated_at,last_activity_at FROM route WHERE singleton=1"
            ).fetchone()
        if row is None:
            raise RuntimeError("SALAD_POOL_ROUTE_MISSING")
        return _route(row)

    def activate(
        self, expected: int, slot: str, image: str, now: datetime | None = None
    ) -> Route:
        _validate(slot, "core")
        stamp = now or datetime.now(tz=UTC)
        current = self.load(stamp)
        if current.generation != expected:
            raise RuntimeError("SALAD_POOL_ROUTE_GENERATION_CONFLICT")
        previous_slot = (
            current.active_slot
            if slot != current.active_slot
            else current.previous_slot
        )
        previous_image = (
            current.active_image or None if previous_slot else current.previous_image
        )
        with self._connect() as connection:
            changed = connection.execute(
                "UPDATE route SET generation=?,active_slot=?,previous_slot=?,"
                "active_image=?,previous_image=?,activated_at=?,last_activity_at=? "
                "WHERE singleton=1 AND generation=?",
                (
                    expected + 1,
                    slot,
                    previous_slot,
                    image,
                    previous_image,
                    _stamp(stamp),
                    _stamp(stamp),
                    expected,
                ),
            ).rowcount
            if changed != 1:
                raise RuntimeError("SALAD_POOL_ROUTE_GENERATION_CONFLICT")
        return self.load(stamp)

    def touch(self, now: datetime) -> None:
        self.load(now)
        with self._connect() as connection:
            connection.execute(
                "UPDATE route SET last_activity_at=? WHERE singleton=1", (_stamp(now),)
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection


class GitHubBoundary(Protocol):
    def repository_runners(self) -> tuple[GitHubRunner, ...]: ...

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]: ...

    def remove_runner_label(self, runner_id: int, label: str) -> None: ...

    def delete_repository_runner(self, runner_id: int) -> None: ...


class SaladBoundary(Protocol):
    def get_container_group(self, name: str) -> SaladContainerGroup: ...

    def create_container_group(
        self, payload: dict[str, object]
    ) -> SaladContainerGroup: ...

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup: ...

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup: ...

    def start_container_group(self, name: str) -> None: ...

    def stop_container_group(self, name: str) -> None: ...

    def instances(self, name: str) -> tuple[object, ...]: ...


class PoolController:
    """Idempotently reconcile four groups without owning job execution state."""

    def __init__(
        self,
        settings: PoolSettings,
        *,
        salad: SaladBoundary,
        github: GitHubBoundary,
        store: RouteStore,
    ) -> None:
        self.settings = settings
        self.salad = salad
        self.github = github
        self.store = store

    def route(self) -> Preparation:
        route = self.store.load()
        return Preparation(
            route.active_slot,
            self.settings.label(route.active_slot),
            route.generation,
            route.active_image,
            False,
        )

    def prepare(self, image: str, timeout_seconds: int = 2700) -> Preparation:
        if not image.startswith("ghcr.io/") or "@sha256:" not in image:
            raise ValueError("SALAD_POOL_IMAGE_NOT_IMMUTABLE")
        route = self.store.load()
        if route.active_image == image and self._exact_ready(route.active_slot, "core"):
            self._scale(route.active_slot, "core", 2)
            return self.route()
        target = (
            route.active_slot if not route.active_image else _other(route.active_slot)
        )
        deadline = time.monotonic() + timeout_seconds
        while self._slot_has_work(target):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_POOL_INACTIVE_SLOT_BUSY")
            time.sleep(5)
        self._drain_stop(target, "burst")
        self._deploy(target, "core", image)
        while not self._exact_ready(target, "core"):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_POOL_RUNNER_READY_TIMEOUT")
            time.sleep(5)
        return Preparation(
            target, self.settings.label(target), route.generation, image, True
        )

    def activate(self, expected: int, slot: str, image: str) -> Route:
        if not self._exact_ready(slot, "core"):
            raise RuntimeError("SALAD_POOL_CANDIDATE_NOT_READY")
        group = self._group(slot, "core")
        if group is None or group.image != image:
            raise RuntimeError("SALAD_POOL_CANDIDATE_IMAGE_MISMATCH")
        return self.store.activate(expected, slot, image)

    def reconcile(self, now: datetime | None = None) -> Route:
        stamp = now or datetime.now(tz=UTC)
        route = self.store.load(stamp)
        jobs = self.github.active_jobs_for_label(self.settings.label(route.active_slot))
        active_runners = self._runners(route.active_slot)
        busy = any(runner.busy for runner in active_runners)
        if jobs or busy:
            self.store.touch(stamp)
            self._scale(route.active_slot, "core", 2)
            idle_online = sum(
                runner.status.casefold() == "online" and not runner.busy
                for runner in active_runners
            )
            if len(jobs) > idle_online:
                self._scale(route.active_slot, "burst", 2)
            return self.store.load(stamp)
        idle = stamp - route.last_activity_at
        if idle >= timedelta(minutes=self.settings.downscale_minutes):
            self._drain_stop(route.active_slot, "burst")
            if route.previous_slot is not None:
                self._drain_stop(route.previous_slot, "burst")
                self._drain_stop(route.previous_slot, "core")
        if idle >= timedelta(minutes=self.settings.idle_minutes):
            self._drain_stop(route.active_slot, "core")
        self._delete_stale()
        return self.store.load(stamp)

    def _deploy(self, slot: str, role: str, image: str) -> None:
        group = self._group(slot, role)
        container = self._container(slot, role, image)
        if group is None:
            self.salad.create_container_group(
                self._group_payload(slot, role, container)
            )
            self.salad.update_replicas(self.settings.group(slot, role), 2)
        elif group.image != image:
            if group.replicas or self._role_runners(slot, role):
                self._drain_stop(slot, role)
            self.salad.update_container_group(
                self.settings.group(slot, role), container=container, replicas=2
            )
        else:
            self._scale(slot, role, 2)
        self.salad.start_container_group(self.settings.group(slot, role))

    def _scale(self, slot: str, role: str, replicas: int) -> None:
        group = self._group(slot, role)
        if group is None:
            if replicas:
                image = self.store.load().active_image
                if not image:
                    return
                self._deploy(slot, role, image)
            return
        if group.replicas == replicas:
            return
        total = sum(
            candidate.replicas
            for candidate in (self._group(s, r) for s in _SLOTS for r in _ROLES)
            if candidate is not None
        )
        if total - group.replicas + replicas > self.settings.total_limit:
            return
        self.salad.update_replicas(self.settings.group(slot, role), replicas)
        if replicas:
            self.salad.start_container_group(self.settings.group(slot, role))

    def _drain_stop(self, slot: str, role: str) -> None:
        group = self._group(slot, role)
        if group is None or not group.replicas:
            return
        label = self.settings.label(slot)
        if self.github.active_jobs_for_label(label):
            return
        targets = self._role_runners(slot, role)
        if any(runner.busy for runner in targets):
            return
        for runner in targets:
            self.github.remove_runner_label(runner.runner_id, label)
        observed = {
            runner.runner_id: runner for runner in self.github.repository_runners()
        }
        if self.github.active_jobs_for_label(label) or any(
            observed.get(runner.runner_id, runner).busy for runner in targets
        ):
            raise RuntimeError("SALAD_POOL_DRAIN_RACE")
        self.salad.stop_container_group(self.settings.group(slot, role))
        self.salad.update_replicas(self.settings.group(slot, role), 0)

    def _delete_stale(self) -> None:
        live = {
            str(getattr(instance, "instance_id", ""))
            for slot in _SLOTS
            for role in _ROLES
            if self._group(slot, role) is not None
            for instance in self.salad.instances(self.settings.group(slot, role))
        }
        for runner in self.github.repository_runners():
            if not runner.name.startswith("salad-") or runner.busy:
                continue
            instance = next(
                (
                    runner.name.removeprefix(f"salad-{slot}-{role}-")
                    for slot in _SLOTS
                    for role in _ROLES
                    if runner.name.startswith(f"salad-{slot}-{role}-")
                ),
                "",
            )
            if runner.status.casefold() == "offline" and instance not in live:
                self.github.delete_repository_runner(runner.runner_id)

    def _slot_has_work(self, slot: str) -> bool:
        return bool(
            self.github.active_jobs_for_label(self.settings.label(slot))
        ) or any(runner.busy for runner in self._runners(slot))

    def _exact_ready(self, slot: str, role: str) -> bool:
        group = self._group(slot, role)
        if group is None or group.replicas != 2 or group.ready_replicas < 2:
            return False
        return (
            sum(
                runner.status.casefold() == "online"
                for runner in self._role_runners(slot, role)
            )
            >= 2
        )

    def _runners(self, slot: str) -> tuple[GitHubRunner, ...]:
        label = self.settings.label(slot)
        return tuple(
            runner
            for runner in self.github.repository_runners()
            if label in runner.labels
        )

    def _role_runners(self, slot: str, role: str) -> tuple[GitHubRunner, ...]:
        prefix = f"salad-{slot}-{role}-"
        return tuple(
            runner for runner in self._runners(slot) if runner.name.startswith(prefix)
        )

    def _group(self, slot: str, role: str) -> SaladContainerGroup | None:
        try:
            return self.salad.get_container_group(self.settings.group(slot, role))
        except SaladApiError as error:
            if error.code == "SALAD_RESOURCE_NOT_FOUND":
                return None
            raise

    def _container(self, slot: str, role: str, image: str) -> dict[str, object]:
        bootstrap = _credential(self.settings.bootstrap_credential_path)
        if not bootstrap:
            raise RuntimeError("SALAD_POOL_BOOTSTRAP_CREDENTIAL_MISSING")
        container: dict[str, object] = {
            "image": image,
            "priority": "batch",
            "resources": {
                "cpu": self.settings.cpu,
                "memory": self.settings.memory_mb,
                "storage_amount": self.settings.storage_bytes,
            },
            "image_caching": True,
            "environment_variables": {
                "GITHUB_REPOSITORY": self.settings.repository,
                "SALAD_RUNNER_SLOT": slot,
                "SALAD_RUNNER_ROLE": role,
                "SALAD_RUNNER_BROKER_URL": self.settings.broker_url,
                "SALAD_RUNNER_BOOTSTRAP_TOKEN": bootstrap,
            },
        }
        if image.startswith("ghcr.io/"):
            if not self.settings.registry_username:
                raise RuntimeError("SALAD_POOL_REGISTRY_CREDENTIAL_MISSING")
            token = _credential(self.settings.registry_credential_path)
            if not token:
                raise RuntimeError("SALAD_POOL_REGISTRY_CREDENTIAL_MISSING")
            container["registry_authentication"] = {
                "basic": {
                    "username": self.settings.registry_username,
                    "password": token,
                }
            }
        return container

    def _group_payload(
        self, slot: str, role: str, container: dict[str, object]
    ) -> dict[str, object]:
        probe = {
            "exec": {
                "command": [
                    "curl",
                    "--fail",
                    "--silent",
                    "http://127.0.0.1:8080/ready",
                ]
            },
            "initial_delay_seconds": 0,
            "period_seconds": 10,
            "timeout_seconds": 3,
            "failure_threshold": 20,
            "success_threshold": 1,
        }
        return {
            "name": self.settings.group(slot, role),
            "display_name": f"Robot CI {slot.upper()} {role}",
            "autostart_policy": False,
            "restart_policy": "always",
            "replicas": 0,
            "container": container,
            "startup_probe": probe,
            "readiness_probe": probe,
        }


def runtime() -> tuple[PoolController, PoolSettings]:
    settings = PoolSettings()
    provider = GitHubAppTokenProvider(
        app_id=settings.github_app_id,
        installation_id=settings.github_installation_id,
        private_key_path=settings.github_private_key_path,
    )
    github = GitHubClient(repository=settings.repository, token_provider=provider)
    salad = SaladClient(
        organization=settings.organization,
        project=settings.project,
        credential_path=settings.salad_credential_path,
        api_url=settings.api_url,
    )
    return PoolController(
        settings, salad=salad, github=github, store=RouteStore(settings.state_path)
    ), settings


def serve(controller: PoolController, settings: PoolSettings) -> None:
    """Expose only route transitions on loopback; credentials stay in this service."""
    control = _credential(settings.control_credential_path)
    if not control:
        raise RuntimeError("SALAD_POOL_CONTROL_CREDENTIAL_MISSING")
    lifecycle = threading.Lock()

    def reconcile_loop() -> None:
        delay = 25
        while True:
            try:
                with lifecycle:
                    controller.reconcile()
                delay = 25
            except Exception as error:
                print(
                    json.dumps(
                        {
                            "event": "salad_pool_reconcile_failed",
                            "error": type(error).__name__,
                        }
                    ),
                    flush=True,
                )
                delay = min(300, delay * 2)
            time.sleep(delay)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self._handle()

        def do_POST(self) -> None:  # noqa: N802
            self._handle()

        def _handle(self) -> None:
            supplied = self.headers.get("Authorization", "").removeprefix("Bearer ")
            if not hmac.compare_digest(supplied, control):
                self._reply(HTTPStatus.UNAUTHORIZED, {"error": "rejected"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length)) if length else {}
                with lifecycle:
                    if self.path == "/v1/route" and self.command == "GET":
                        result: object = controller.route()
                    elif self.path == "/v1/prepare" and self.command == "POST":
                        result = controller.prepare(str(payload["image"]))
                    elif self.path == "/v1/activate" and self.command == "POST":
                        result = controller.activate(
                            int(payload["generation"]),
                            str(payload["slot"]),
                            str(payload["image"]),
                        )
                    elif self.path == "/v1/reconcile" and self.command == "POST":
                        result = controller.reconcile()
                    else:
                        self._reply(HTTPStatus.NOT_FOUND, {"error": "not-found"})
                        return
            except (KeyError, TypeError, ValueError):
                self._reply(HTTPStatus.BAD_REQUEST, {"error": "invalid"})
                return
            self._reply(HTTPStatus.OK, asdict(result))

        def _reply(self, status: HTTPStatus, payload: dict[str, object]) -> None:
            body = json.dumps(payload, default=str, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *args: object) -> None:
            return

    threading.Thread(target=reconcile_loop, daemon=True).start()
    ThreadingHTTPServer((settings.bind, settings.port), Handler).serve_forever()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--image", required=True)
    prepare.add_argument("--timeout", type=int, default=2700)
    activate = commands.add_parser("activate")
    activate.add_argument("--generation", type=int, required=True)
    activate.add_argument("--slot", choices=_SLOTS, required=True)
    activate.add_argument("--image", required=True)
    commands.add_parser("route")
    commands.add_parser("reconcile")
    commands.add_parser("serve")
    loop = commands.add_parser("reconcile-loop")
    loop.add_argument("--interval", type=int, default=25)
    arguments = parser.parse_args(argv)
    controller, settings = runtime()
    settings.lock_path.parent.mkdir(parents=True, exist_ok=True)
    with settings.lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if arguments.command == "prepare":
            result: object = controller.prepare(arguments.image, arguments.timeout)
        elif arguments.command == "activate":
            result = controller.activate(
                arguments.generation, arguments.slot, arguments.image
            )
        elif arguments.command == "route":
            result = controller.route()
        elif arguments.command == "reconcile":
            result = controller.reconcile()
        elif arguments.command == "reconcile-loop":
            while True:
                try:
                    controller.reconcile()
                    delay = arguments.interval
                except Exception as error:
                    print(
                        json.dumps(
                            {
                                "event": "salad_pool_reconcile_failed",
                                "error": type(error).__name__,
                            }
                        ),
                        flush=True,
                    )
                    delay = min(300, max(arguments.interval, 60))
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
                time.sleep(delay)
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        else:
            serve(controller, settings)
            return 0
    print(json.dumps(asdict(result), default=str, sort_keys=True))
    return 0


def _route(row: tuple[object, ...]) -> Route:
    return Route(
        int(row[0]),
        str(row[1]),
        str(row[2]) if row[2] is not None else None,
        str(row[3]),
        str(row[4]) if row[4] is not None else None,
        datetime.fromisoformat(str(row[5])),
        datetime.fromisoformat(str(row[6])),
    )


def _stamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _other(slot: str) -> str:
    return "b" if slot == "a" else "a"


def _validate(slot: str, role: str) -> None:
    if slot not in _SLOTS or role not in _ROLES:
        raise ValueError("SALAD_POOL_IDENTITY_INVALID")


def _credential(path: Path | None) -> str:
    try:
        return path.read_text(encoding="utf-8").strip() if path else ""
    except OSError:
        return ""


if __name__ == "__main__":
    raise SystemExit(main())
