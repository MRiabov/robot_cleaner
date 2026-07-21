"""Fail-closed lifecycle for persistent GitHub runners on Salad."""

from __future__ import annotations

import hmac
import json
import os
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass, fields
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from scripts.development.compute.github_api import GitHubClient
from scripts.development.compute.github_app import GitHubAppTokenProvider
from scripts.development.compute.salad_api import SaladApiError, SaladClient

SLOTS, ROLES = "ab", ("core", "burst")


@dataclass(frozen=True)
class PoolSettings:
    organization: str
    project: str
    github_app_id: int
    github_installation_id: int
    worker_image: str = ""
    repository: str = "MRiabov/robot_cleaner"
    broker_url: str = "https://salad-runner-broker.invalid"
    registry_username: str | None = None
    salad_credential_path: Path = Path("/run/credentials/salad-pool/api-key")
    registry_credential_path: Path | None = None
    bootstrap_credential_path: Path = Path(
        "/run/credentials/salad-pool/bootstrap-token"
    )
    control_credential_path: Path = Path("/run/credentials/salad-pool/control-token")
    github_private_key_path: Path = Path("/run/credentials/salad-pool/github-app.pem")
    state_path: Path = Path("/var/lib/robot-ci/salad-pool.sqlite3")
    api_url: str = "https://api.salad.com/api/public"
    bind: str = "127.0.0.1"
    port: int = 8082

    def __post_init__(self) -> None:
        if self.repository.count("/") != 1 or not self.broker_url.startswith(
            "https://"
        ):
            raise ValueError("SALAD_POOL_CONFIGURATION_INVALID")

    @classmethod
    def environment(cls) -> PoolSettings:
        values: dict[str, object] = {}
        paths = {field.name for field in fields(cls) if "path" in field.name}
        integers = {"github_app_id", "github_installation_id", "port"}
        for field in fields(cls):
            raw = os.getenv(f"SALAD_POOL_{field.name.upper()}")
            if raw is not None:
                values[field.name] = (
                    Path(raw)
                    if field.name in paths
                    else int(raw)
                    if field.name in integers
                    else raw
                )
        return cls(**values)  # type: ignore[arg-type]

    def group(self, slot: str, role: str) -> str:
        _identity(slot, role)
        return f"robot-ci-salad-{slot}-{role}"

    def label(self, slot: str) -> str:
        _identity(slot, "core")
        return f"salad-ci-{slot}"


@dataclass(frozen=True)
class Route:
    generation: int
    active_slot: str
    previous_slot: str | None
    active_image: str
    previous_image: str | None
    activated_at: float
    last_activity_at: float


@dataclass(frozen=True)
class Preparation:
    slot: str
    label: str
    generation: int
    image: str
    rollout: bool


class RouteStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _db(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS route (id INTEGER PRIMARY KEY,value TEXT)"
        )
        return db

    def load(self, now: object = None) -> Route:
        stamp = _epoch(now)
        with self._db() as db:
            initial = _encode(Route(0, "a", None, "", None, stamp, stamp))
            db.execute("INSERT OR IGNORE INTO route VALUES (1,?)", (initial,))
            row = db.execute("SELECT value FROM route WHERE id=1").fetchone()
        if row is None:
            raise RuntimeError("SALAD_POOL_ROUTE_MISSING")
        return Route(**json.loads(row[0]))

    def activate(
        self, expected: int, slot: str, image: str, now: object = None
    ) -> Route:
        _identity(slot, "core")
        current, stamp = self.load(now), _epoch(now)
        changed = slot != current.active_slot
        route = Route(
            expected + 1,
            slot,
            current.active_slot if changed else current.previous_slot,
            image,
            (current.active_image or None) if changed else current.previous_image,
            stamp,
            stamp,
        )
        with self._db() as db:
            count = db.execute(
                "UPDATE route SET value=? WHERE id=1 AND json_extract(value,'$.generation')=?",
                (_encode(route), expected),
            ).rowcount
        if current.generation != expected or count != 1:
            raise RuntimeError("SALAD_POOL_ROUTE_GENERATION_CONFLICT")
        return route

    def touch(self, now: object) -> None:
        route = self.load(now)
        route = Route(
            route.generation,
            route.active_slot,
            route.previous_slot,
            route.active_image,
            route.previous_image,
            route.activated_at,
            _epoch(now),
        )
        with self._db() as db:
            db.execute("UPDATE route SET value=? WHERE id=1", (_encode(route),))


class PoolController:
    def __init__(
        self,
        settings: PoolSettings,
        *,
        salad: object,
        github: object,
        store: RouteStore,
    ) -> None:
        self.s, self.salad, self.github, self.store = settings, salad, github, store

    def route(self) -> Preparation:
        route = self.store.load()
        return Preparation(
            route.active_slot,
            self.s.label(route.active_slot),
            route.generation,
            route.active_image,
            False,
        )

    def prepare(self, image: str, timeout_seconds: int = 2700) -> Preparation:
        digest = image.rpartition("@sha256:")[2]
        if (
            not image.startswith("ghcr.io/")
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ValueError("SALAD_POOL_IMAGE_NOT_IMMUTABLE")
        route = self.store.load()
        if route.active_image == image and self._ready(route.active_slot, "core"):
            self._scale(route.active_slot, "core", 2)
            return self.route()
        slot = (
            route.active_slot if not route.active_image else _other(route.active_slot)
        )
        deadline = time.monotonic() + timeout_seconds
        while self._work(slot):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_POOL_INACTIVE_SLOT_BUSY")
            time.sleep(5)
        self._drain(slot, "burst")
        self._deploy(slot, "core", image)
        while not self._ready(slot, "core"):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_POOL_RUNNER_READY_TIMEOUT")
            time.sleep(5)
        return Preparation(slot, self.s.label(slot), route.generation, image, True)

    def activate(self, expected: int, slot: str, image: str) -> Route:
        current = self.store.load()
        if current.generation != expected:
            if current.active_slot == slot and current.active_image == image:
                return current
            raise RuntimeError("SALAD_POOL_ROUTE_GENERATION_CONFLICT")
        group = self._group(slot, "core")
        if not self._ready(slot, "core"):
            raise RuntimeError("SALAD_POOL_CANDIDATE_NOT_READY")
        if group is None or group.image != image:
            raise RuntimeError("SALAD_POOL_CANDIDATE_IMAGE_MISMATCH")
        return self.store.activate(expected, slot, image)

    def reconcile(self, now: object = None) -> Route:
        route, stamp = self.store.load(now), _epoch(now)
        jobs, runners = (
            self.github.active_jobs_for_label(self.s.label(route.active_slot)),
            self._runners(route.active_slot),
        )
        if jobs or any(r.busy for r in runners):
            self.store.touch(now)
            self._scale(route.active_slot, "core", 2)
            if len(jobs) > sum(r.status == "online" and not r.busy for r in runners):
                self._scale(route.active_slot, "burst", 2)
            return self.store.load(now)
        idle = stamp - route.last_activity_at
        if idle >= 600:
            self._drain(route.active_slot, "burst")
            for role in ROLES if route.previous_slot else ():
                self._drain(route.previous_slot, role)
        if idle >= 1500:
            self._drain(route.active_slot, "core")
        self._stale()
        return self.store.load(now)

    def _deploy(self, slot: str, role: str, image: str) -> None:
        group, name = self._group(slot, role), self.s.group(slot, role)
        container = self._container(slot, role, image)
        total = sum(
            item.replicas
            for candidate_slot in SLOTS
            for candidate_role in ROLES
            if (item := self._group(candidate_slot, candidate_role))
        )
        if total - (group.replicas if group else 0) + 2 > 6:
            return
        if group is None:
            self.salad.create_container_group(self._payload(slot, role, container))
            self.salad.update_replicas(name, 2)
        elif group.image != image:
            if group.replicas:
                self._drain(slot, role)
            self.salad.update_container_group(name, container=container, replicas=2)
        else:
            self._scale(slot, role, 2)
        self.salad.start_container_group(name)

    def _scale(self, slot: str, role: str, replicas: int) -> None:
        group = self._group(slot, role)
        if group is None:
            image = self.store.load().active_image
            if replicas and image:
                self._deploy(slot, role, image)
            return
        if group.replicas == replicas:
            return
        total = sum(
            g.replicas for s in SLOTS for r in ROLES if (g := self._group(s, r))
        )
        if total - group.replicas + replicas <= 6:
            self.salad.update_replicas(self.s.group(slot, role), replicas)
            if replicas:
                self.salad.start_container_group(self.s.group(slot, role))

    def _drain(self, slot: str, role: str) -> None:
        group, label = self._group(slot, role), self.s.label(slot)
        if (
            group is None
            or not group.replicas
            or self.github.active_jobs_for_label(label)
        ):
            return
        targets, live = self._role(slot, role), self._instances(slot, role)
        prefix = f"salad-{slot}-{role}-"
        if (
            len(targets) != group.replicas
            or {r.name.removeprefix(prefix) for r in targets} != live
            or any(r.busy or r.status != "online" for r in targets)
        ):
            return
        for runner in targets:
            self.github.remove_runner_label(runner.runner_id, label)
        observed = {r.runner_id: r for r in self.github.repository_runners()}
        race = self.github.active_jobs_for_label(label) or any(
            r.runner_id not in observed
            or observed[r.runner_id].busy
            or label in observed[r.runner_id].labels
            for r in targets
        )
        if race:
            for runner in targets:
                self.github.add_runner_label(runner.runner_id, label)
            raise RuntimeError("SALAD_POOL_DRAIN_RACE")
        self.salad.stop_container_group(self.s.group(slot, role))
        self.salad.update_replicas(self.s.group(slot, role), 0)

    def _stale(self) -> None:
        live = {
            item
            for slot in SLOTS
            for role in ROLES
            for item in self._instances(slot, role)
        }
        for runner in self.github.repository_runners():
            identities = [
                runner.name.removeprefix(f"salad-{s}-{r}-")
                for s in SLOTS
                for r in ROLES
                if runner.name.startswith(f"salad-{s}-{r}-")
            ]
            if (
                identities
                and runner.status == "offline"
                and not runner.busy
                and identities[0] not in live
            ):
                self.github.delete_repository_runner(runner.runner_id)

    def _instances(self, slot: str, role: str) -> set[str]:
        if self._group(slot, role) is None:
            return set()
        return {
            str(getattr(i, "instance_id", ""))
            for i in self.salad.instances(self.s.group(slot, role))
        }

    def _work(self, slot: str) -> bool:
        return bool(self.github.active_jobs_for_label(self.s.label(slot))) or any(
            r.busy for r in self._runners(slot)
        )

    def _ready(self, slot: str, role: str) -> bool:
        group = self._group(slot, role)
        prefix = f"salad-{slot}-{role}-"
        runners = self._role(slot, role)
        return bool(
            group
            and group.replicas == group.ready_replicas == 2
            and len(runners) == 2
            and all(r.status == "online" and not r.busy for r in runners)
            and {r.name.removeprefix(prefix) for r in runners}
            == self._instances(slot, role)
        )

    def _runners(self, slot: str) -> tuple[object, ...]:
        return tuple(
            r
            for r in self.github.repository_runners()
            if self.s.label(slot) in r.labels
        )

    def _role(self, slot: str, role: str) -> tuple[object, ...]:
        return tuple(
            r for r in self._runners(slot) if r.name.startswith(f"salad-{slot}-{role}-")
        )

    def _group(self, slot: str, role: str) -> object | None:
        try:
            return self.salad.get_container_group(self.s.group(slot, role))
        except SaladApiError as error:
            if error.code == "SALAD_RESOURCE_NOT_FOUND":
                return None
            raise

    def _container(self, slot: str, role: str, image: str) -> dict[str, object]:
        bootstrap, registry = (
            _secret(self.s.bootstrap_credential_path),
            _secret(self.s.registry_credential_path),
        )
        if not bootstrap or (
            image.startswith("ghcr.io/")
            and (not registry or not self.s.registry_username)
        ):
            raise RuntimeError("SALAD_POOL_CREDENTIAL_MISSING")
        result = {
            "image": image,
            "priority": "batch",
            "image_caching": True,
            "resources": {"cpu": 8, "memory": 16384, "storage_amount": 25 * 1024**3},
            "environment_variables": {
                "GITHUB_REPOSITORY": self.s.repository,
                "SALAD_RUNNER_SLOT": slot,
                "SALAD_RUNNER_ROLE": role,
                "SALAD_RUNNER_BROKER_URL": self.s.broker_url,
                "SALAD_RUNNER_BOOTSTRAP_TOKEN": bootstrap,
            },
        }
        if image.startswith("ghcr.io/"):
            result["registry_authentication"] = {
                "basic": {"username": self.s.registry_username, "password": registry}
            }
        return result

    def _payload(
        self, slot: str, role: str, container: dict[str, object]
    ) -> dict[str, object]:
        probe = {
            "exec": {"command": ["curl", "-fsS", "http://127.0.0.1:8080/ready"]},
            "period_seconds": 10,
            "timeout_seconds": 3,
            "failure_threshold": 20,
        }
        return {
            "name": self.s.group(slot, role),
            "display_name": f"Robot CI {slot.upper()} {role}",
            "autostart_policy": False,
            "restart_policy": "always",
            "replicas": 0,
            "container": container,
            "startup_probe": probe,
            "readiness_probe": probe,
        }


def runtime() -> tuple[PoolController, PoolSettings]:
    settings = PoolSettings.environment()
    auth = GitHubAppTokenProvider(
        app_id=settings.github_app_id,
        installation_id=settings.github_installation_id,
        private_key_path=settings.github_private_key_path,
    )
    github = GitHubClient(repository=settings.repository, token_provider=auth)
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
    control, lock = _secret(settings.control_credential_path), threading.Lock()
    if not control:
        raise RuntimeError("SALAD_POOL_CONTROL_CREDENTIAL_MISSING")

    def reconcile() -> None:
        failures = 0
        while True:
            try:
                with lock:
                    controller.reconcile()
                failures = 0
                delay = 25
            except Exception as error:
                failures += 1
                print(
                    json.dumps(
                        {
                            "event": "salad_pool_reconcile_failed",
                            "error": type(error).__name__,
                        }
                    ),
                    flush=True,
                )
                delay = 300
                if failures == 3:
                    title = "Salad runner pool needs attention"
                    body = f"The fail-closed reconciler failed repeatedly: `{type(error).__name__}`. Registered workers were left untouched."
                    issues = [
                        item
                        for item in controller.github.open_issues("")
                        if item.get("title") == title
                    ]
                    if issues:
                        controller.github.update_issue(
                            int(issues[0]["number"]), body=body
                        )
                    else:
                        controller.github.create_issue(
                            title=title, body=body, labels=(), assignees=()
                        )
            time.sleep(delay)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self._run()

        def do_POST(self) -> None:  # noqa: N802
            self._run()

        def _run(self) -> None:
            if not hmac.compare_digest(
                self.headers.get("Authorization", "").removeprefix("Bearer "), control
            ):
                return self._reply(HTTPStatus.UNAUTHORIZED, {"error": "rejected"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 16384:
                    raise ValueError
                data = json.loads(self.rfile.read(length)) if length else {}
                actions = {
                    ("GET", "/v1/route"): lambda: controller.route(),
                    ("POST", "/v1/prepare"): lambda: controller.prepare(
                        str(data["image"])
                    ),
                    ("POST", "/v1/activate"): lambda: controller.activate(
                        int(data["generation"]), str(data["slot"]), str(data["image"])
                    ),
                    ("POST", "/v1/reconcile"): lambda: controller.reconcile(),
                }
                action = actions.get((self.command, self.path))
                if action is None:
                    return self._reply(HTTPStatus.NOT_FOUND, {"error": "not-found"})
                with lock:
                    result = action()
            except (KeyError, TypeError, ValueError):
                return self._reply(HTTPStatus.BAD_REQUEST, {"error": "invalid"})
            except Exception as error:
                print(
                    json.dumps(
                        {
                            "event": "salad_pool_request_failed",
                            "error": type(error).__name__,
                        }
                    ),
                    flush=True,
                )
                return self._reply(
                    HTTPStatus.SERVICE_UNAVAILABLE, {"error": "unavailable"}
                )
            self._reply(HTTPStatus.OK, asdict(result))

        def _reply(self, status: HTTPStatus, value: dict[str, object]) -> None:
            body = json.dumps(value, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            return

    threading.Thread(target=reconcile, daemon=True).start()
    ThreadingHTTPServer((settings.bind, settings.port), Handler).serve_forever()


def _epoch(value: object = None) -> float:
    return value.timestamp() if hasattr(value, "timestamp") else time.time()


def _encode(route: Route) -> str:
    return json.dumps(asdict(route), separators=(",", ":"))


def _identity(slot: str, role: str) -> None:
    if slot not in SLOTS or role not in ROLES:
        raise ValueError("SALAD_POOL_IDENTITY_INVALID")


def _secret(path: Path | None) -> str:
    try:
        return path.read_text().strip() if path else ""
    except OSError:
        return ""


def _other(slot: str) -> str:
    return "b" if slot == "a" else "a"


if __name__ == "__main__":
    serve(*runtime())
