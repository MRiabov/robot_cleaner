"""Bounded blue/green lifecycle for Salad-hosted GitHub Actions runners."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, Sequence

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.development.compute.github_api import GitHubClient, GitHubRunner
from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladClient,
    SaladContainerGroup,
)

_SLOTS = ("a", "b")


class SaladActionsSettings(BaseSettings):
    """Credentials, fixed identities, and bounded runner-capacity policy."""

    model_config = SettingsConfigDict(
        env_prefix="SALAD_ACTIONS_", extra="ignore", frozen=True
    )

    organization: str
    project: str
    worker_image: str = ""
    repository: str = "MRiabov/robot_cleaner"
    credential_path: Path = Path("/run/credentials/salad-actions/salad-api-key")
    runner_admin_credential_path: Path = Path(
        "/run/credentials/salad-actions/github-runner-admin-token"
    )
    actions_read_credential_path: Path = Path(
        "/run/credentials/salad-actions/github-actions-read-token"
    )
    registry_username: str | None = None
    registry_credential_path: Path | None = None
    api_url: str = "https://api.salad.com/api/public"
    group_name_a: str = "robot-ci-salad-a"
    group_name_b: str = "robot-ci-salad-b"
    state_path: Path = Path("/var/lib/robot-ci/salad-actions.sqlite3")
    warm_replicas: int = Field(default=2, ge=1, le=2)
    maximum_replicas: int = Field(default=4, ge=2, le=4)
    total_replica_budget: int = Field(default=6, ge=4, le=6)
    retain_minutes: int = Field(default=10, ge=10, le=30)
    idle_minutes: int = Field(default=25, ge=15, le=120)
    cpu: int = Field(default=8, ge=1, le=16)
    memory_mb: int = Field(default=16_384, ge=1024, le=61_440)
    storage_bytes: int = Field(default=25 * 1024**3, ge=1024**3)

    @model_validator(mode="after")
    def validate_policy(self) -> SaladActionsSettings:
        if self.retain_minutes >= self.idle_minutes:
            raise ValueError("SALAD_ACTIONS_RETENTION_INVALID")
        if self.repository.count("/") != 1:
            raise ValueError("SALAD_ACTIONS_REPOSITORY_INVALID")
        return self

    def group_name(self, slot: str) -> str:
        _validate_slot(slot)
        return self.group_name_a if slot == "a" else self.group_name_b

    def label(self, slot: str) -> str:
        _validate_slot(slot)
        return f"salad-ci-{slot}"


@dataclass(frozen=True)
class SaladActionsRoute:
    generation: int
    active_slot: str
    previous_slot: str | None
    active_image: str
    previous_image: str | None
    activated_at: datetime
    last_activity_at: datetime


@dataclass(frozen=True)
class SaladActionsPreparation:
    slot: str
    label: str
    generation: int
    rollout: bool
    image: str


class SaladActionsStateStore:
    """Small local transactional route store; no credentials or job state."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, now: datetime | None = None) -> SaladActionsRoute:
        timestamp = now or datetime.now(tz=UTC)
        self._ensure_schema()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT generation, active_slot, previous_slot, active_image, "
                "previous_image, activated_at, last_activity_at "
                "FROM salad_actions_route WHERE singleton = 1"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO salad_actions_route VALUES (1, 0, 'a', NULL, '', "
                    "NULL, ?, ?)",
                    (_timestamp(timestamp), _timestamp(timestamp)),
                )
                connection.commit()
                return SaladActionsRoute(0, "a", None, "", None, timestamp, timestamp)
        return _route(row)

    def activate(
        self,
        *,
        expected_generation: int,
        target_slot: str,
        image: str,
        now: datetime | None = None,
    ) -> SaladActionsRoute:
        _validate_slot(target_slot)
        timestamp = now or datetime.now(tz=UTC)
        self._ensure_schema()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_row = connection.execute(
                "SELECT generation, active_slot, previous_slot, active_image, "
                "previous_image, activated_at, last_activity_at "
                "FROM salad_actions_route WHERE singleton = 1"
            ).fetchone()
            if current_row is None:
                raise RuntimeError("SALAD_ACTIONS_ROUTE_MISSING")
            current = _route(current_row)
            if current.generation != expected_generation:
                raise RuntimeError("SALAD_ACTIONS_ROUTE_GENERATION_CONFLICT")
            generation = current.generation + 1
            connection.execute(
                "UPDATE salad_actions_route SET generation = ?, active_slot = ?, "
                "previous_slot = ?, active_image = ?, previous_image = ?, "
                "activated_at = ?, last_activity_at = ? WHERE singleton = 1",
                (
                    generation,
                    target_slot,
                    current.active_slot,
                    image,
                    current.active_image or None,
                    _timestamp(timestamp),
                    _timestamp(timestamp),
                ),
            )
            connection.commit()
        return self.load(timestamp)

    def touch(self, now: datetime | None = None) -> None:
        timestamp = now or datetime.now(tz=UTC)
        self._ensure_schema()
        with self._connect() as connection:
            connection.execute(
                "UPDATE salad_actions_route SET last_activity_at = ? "
                "WHERE singleton = 1",
                (_timestamp(timestamp),),
            )
            connection.commit()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    def _ensure_schema(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS salad_actions_route ("
                "singleton INTEGER PRIMARY KEY CHECK (singleton = 1), "
                "generation INTEGER NOT NULL, active_slot TEXT NOT NULL, "
                "previous_slot TEXT, active_image TEXT NOT NULL, "
                "previous_image TEXT, activated_at TEXT NOT NULL, "
                "last_activity_at TEXT NOT NULL)"
            )
            connection.commit()


class GitHubRunnerBoundary(Protocol):
    def repository_runners(self) -> tuple[GitHubRunner, ...]: ...

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]: ...

    def delete_repository_runner(self, runner_id: int) -> None: ...


class SaladActionsGitHub:
    """Use least-privilege credentials for runner admin and Actions reads."""

    def __init__(self, *, runners: GitHubClient, actions: GitHubClient) -> None:
        self.runners = runners
        self.actions = actions

    def repository_runners(self) -> tuple[GitHubRunner, ...]:
        return self.runners.repository_runners()

    def delete_repository_runner(self, runner_id: int) -> None:
        self.runners.delete_repository_runner(runner_id)

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]:
        return self.actions.active_jobs_for_label(label)


class SaladActionsController:
    """Canary an inactive runner slot and atomically activate its label."""

    def __init__(
        self,
        settings: SaladActionsSettings,
        *,
        salad: SaladClient,
        github: GitHubRunnerBoundary,
        store: SaladActionsStateStore,
    ) -> None:
        self.settings = settings
        self.salad = salad
        self.github = github
        self.store = store

    def prepare(self, *, timeout_seconds: int = 1800) -> SaladActionsPreparation:
        """Reuse the active image or warm the inactive slot for an Actions canary."""
        if not self.settings.worker_image:
            raise RuntimeError("SALAD_ACTIONS_RUNNER_IMAGE_REQUIRED")
        route = self.store.load()
        active = self._group(route.active_slot)
        if active is not None and (
            active.image == self.settings.worker_image
            and route.active_image == self.settings.worker_image
        ):
            if active.replicas < self.settings.warm_replicas:
                self.salad.update_replicas(
                    self.settings.group_name(route.active_slot),
                    self.settings.warm_replicas,
                )
                self.salad.start_container_group(
                    self.settings.group_name(route.active_slot)
                )
            self._wait_ready(
                route.active_slot,
                time.monotonic() + min(timeout_seconds, 180),
            )
            self.store.touch()
            return SaladActionsPreparation(
                route.active_slot,
                self.settings.label(route.active_slot),
                route.generation,
                False,
                self.settings.worker_image,
            )
        target = "b" if route.active_slot == "a" else "a"
        self._wait_slot_idle(target, timeout_seconds=timeout_seconds)
        self._deploy(target, timeout_seconds=timeout_seconds)
        return SaladActionsPreparation(
            target,
            self.settings.label(target),
            route.generation,
            True,
            self.settings.worker_image,
        )

    def activate(self, *, expected_generation: int, slot: str) -> SaladActionsRoute:
        """Flip only after the workflow's real job canary succeeds."""
        if self._online_count(slot) < self.settings.warm_replicas:
            raise RuntimeError("SALAD_ACTIONS_CANARY_CAPACITY_LOST")
        try:
            return self.store.activate(
                expected_generation=expected_generation,
                target_slot=slot,
                image=self.settings.worker_image,
            )
        except RuntimeError as error:
            current = self.store.load()
            if (
                str(error) == "SALAD_ACTIONS_ROUTE_GENERATION_CONFLICT"
                and current.active_slot == slot
                and current.active_image == self.settings.worker_image
            ):
                return current
            raise

    def request_capacity(self, requested: int) -> int:
        """Burst the active slot without exceeding the A+B six-instance ceiling."""
        if (
            not self.settings.warm_replicas
            <= requested
            <= self.settings.maximum_replicas
        ):
            raise ValueError("SALAD_ACTIONS_CAPACITY_INVALID")
        route = self.store.load()
        peer = "b" if route.active_slot == "a" else "a"
        peer_replicas = self._replicas(peer)
        target = min(requested, self.settings.total_replica_budget - peer_replicas)
        if target < self.settings.warm_replicas:
            raise RuntimeError("SALAD_ACTIONS_REPLICA_BUDGET_EXHAUSTED")
        if self._replicas(route.active_slot) < target:
            self.salad.update_replicas(
                self.settings.group_name(route.active_slot), target
            )
            self.salad.start_container_group(
                self.settings.group_name(route.active_slot)
            )
        self.store.touch()
        return target

    def reconcile(self, now: datetime | None = None) -> None:
        """Retain rollback capacity, downscale warm excess, then stop after idle."""
        timestamp = now or datetime.now(tz=UTC)
        route = self.store.load(timestamp)
        active_work = self._slot_has_work(route.active_slot)
        previous_work = bool(
            route.previous_slot and self._slot_has_work(route.previous_slot)
        )
        if active_work or previous_work:
            self.store.touch(timestamp)
            return
        since_activation = timestamp - route.activated_at
        since_activity = timestamp - route.last_activity_at
        if route.previous_slot and since_activation >= timedelta(
            minutes=self.settings.retain_minutes
        ):
            self._stop_idle_slot(route.previous_slot)
        if since_activity >= timedelta(minutes=self.settings.idle_minutes):
            self._stop_idle_slot(route.active_slot)
            return
        if (
            since_activity >= timedelta(minutes=self.settings.retain_minutes)
            and self._replicas(route.active_slot) > self.settings.warm_replicas
        ):
            self.salad.update_replicas(
                self.settings.group_name(route.active_slot),
                self.settings.warm_replicas,
            )

    def status(self) -> dict[str, object]:
        route = self.store.load()
        return {
            "route": asdict(route),
            "slots": {
                slot: {
                    "group": asdict(group) if (group := self._group(slot)) else None,
                    "online_runners": self._online_count(slot),
                    "busy_runners": sum(runner.busy for runner in self._runners(slot)),
                    "active_jobs": len(
                        self.github.active_jobs_for_label(self.settings.label(slot))
                    ),
                }
                for slot in _SLOTS
            },
        }

    def _deploy(self, slot: str, *, timeout_seconds: int) -> None:
        deadline = time.monotonic() + timeout_seconds
        active_slot = self.store.load().active_slot
        allowed = self.settings.total_replica_budget - self._replicas(active_slot)
        if allowed < self.settings.warm_replicas:
            raise RuntimeError("SALAD_ACTIONS_REPLICA_BUDGET_EXHAUSTED")
        group = self._group(slot)
        if group is None:
            self.salad.create_container_group(self._group_payload(slot))
            group = self._group(slot)
        if group is None:
            raise RuntimeError("SALAD_ACTIONS_GROUP_CREATE_INVISIBLE")
        if group.image != self.settings.worker_image:
            if group.replicas or self.salad.instances(self.settings.group_name(slot)):
                self._stop_idle_slot(slot)
                self._wait_instances_gone(slot, deadline)
                self._delete_offline_runners(slot)
            self.salad.update_container_group(
                self.settings.group_name(slot),
                container=self._container(slot),
                replicas=self.settings.warm_replicas,
            )
        elif group.replicas != self.settings.warm_replicas:
            self.salad.update_replicas(
                self.settings.group_name(slot), self.settings.warm_replicas
            )
        self.salad.start_container_group(self.settings.group_name(slot))
        self._wait_ready(slot, deadline)

    def _wait_ready(self, slot: str, deadline: float) -> None:
        while True:
            group = self._group(slot)
            exact_ready = 0
            if group is not None and group.image == self.settings.worker_image:
                exact_ready = sum(
                    instance.ready and instance.version == group.version
                    for instance in self.salad.instances(self.settings.group_name(slot))
                )
            online = self._online_count(slot)
            if (
                group is not None
                and not group.pending_change
                and exact_ready >= self.settings.warm_replicas
                and online >= self.settings.warm_replicas
            ):
                return
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_ACTIONS_RUNNER_READY_TIMEOUT")
            time.sleep(max(1.0, self.salad.rate_limit.poll_seconds))

    def _wait_slot_idle(self, slot: str, *, timeout_seconds: int) -> None:
        deadline = time.monotonic() + timeout_seconds
        while self._slot_has_work(slot):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_ACTIONS_INACTIVE_SLOT_DRAIN_TIMEOUT")
            time.sleep(5.0)

    def _wait_instances_gone(self, slot: str, deadline: float) -> None:
        while self.salad.instances(self.settings.group_name(slot)):
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_ACTIONS_SLOT_STOP_TIMEOUT")
            time.sleep(max(1.0, self.salad.rate_limit.poll_seconds))

    def _stop_idle_slot(self, slot: str) -> None:
        if self._slot_has_work(slot):
            raise RuntimeError("SALAD_ACTIONS_SLOT_HAS_ACTIVE_JOBS")
        group = self._group(slot)
        if group is not None and group.replicas:
            self.salad.stop_container_group(self.settings.group_name(slot))
            self.salad.update_replicas(self.settings.group_name(slot), 0)
        for runner in self._runners(slot):
            if runner.busy:
                raise RuntimeError("SALAD_ACTIONS_RUNNER_BECAME_BUSY")
            if runner.status.casefold() == "offline":
                self.github.delete_repository_runner(runner.runner_id)

    def _delete_offline_runners(self, slot: str) -> None:
        for runner in self._runners(slot):
            if runner.status.casefold() == "offline" and not runner.busy:
                self.github.delete_repository_runner(runner.runner_id)

    def _slot_has_work(self, slot: str) -> bool:
        return any(runner.busy for runner in self._runners(slot)) or bool(
            self.github.active_jobs_for_label(self.settings.label(slot))
        )

    def _runners(self, slot: str) -> tuple[GitHubRunner, ...]:
        label = self.settings.label(slot)
        return tuple(
            runner
            for runner in self.github.repository_runners()
            if label in runner.labels
        )

    def _online_count(self, slot: str) -> int:
        return sum(
            runner.status.casefold() == "online" for runner in self._runners(slot)
        )

    def _replicas(self, slot: str) -> int:
        group = self._group(slot)
        return group.replicas if group is not None else 0

    def _group(self, slot: str) -> SaladContainerGroup | None:
        try:
            return self.salad.get_container_group(self.settings.group_name(slot))
        except SaladApiError as error:
            if error.code == "SALAD_RESOURCE_NOT_FOUND":
                return None
            raise

    def _container(self, slot: str) -> dict[str, object]:
        admin_token = _credential(self.settings.runner_admin_credential_path)
        if not admin_token:
            raise RuntimeError("SALAD_ACTIONS_RUNNER_ADMIN_TOKEN_EMPTY")
        container: dict[str, object] = {
            "image": self.settings.worker_image,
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
                "SALAD_GITHUB_RUNNER_ADMIN_TOKEN": admin_token,
            },
        }
        if self.settings.worker_image.startswith("ghcr.io/"):
            if (
                not self.settings.registry_username
                or not self.settings.registry_credential_path
            ):
                raise RuntimeError("SALAD_ACTIONS_REGISTRY_CREDENTIAL_REQUIRED")
            registry_token = _credential(self.settings.registry_credential_path)
            if not registry_token:
                raise RuntimeError("SALAD_ACTIONS_REGISTRY_CREDENTIAL_EMPTY")
            container["registry_authentication"] = {
                "basic": {
                    "username": self.settings.registry_username,
                    "password": registry_token,
                }
            }
        return container

    def _group_payload(self, slot: str) -> dict[str, object]:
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
            "name": self.settings.group_name(slot),
            "display_name": f"Robot cleaner GitHub Actions runners ({slot})",
            "autostart_policy": False,
            "restart_policy": "always",
            "replicas": 0,
            "container": self._container(slot),
            "startup_probe": probe,
            "readiness_probe": probe,
        }


def _runtime() -> SaladActionsController:
    settings = SaladActionsSettings()
    salad = SaladClient(
        organization=settings.organization,
        project=settings.project,
        credential_path=settings.credential_path,
        api_url=settings.api_url,
    )
    runner_admin = GitHubClient(
        repository=settings.repository,
        token_path=settings.runner_admin_credential_path,
    )
    actions_read = GitHubClient(
        repository=settings.repository,
        token_path=settings.actions_read_credential_path,
    )
    return SaladActionsController(
        settings,
        salad=salad,
        github=SaladActionsGitHub(runners=runner_admin, actions=actions_read),
        store=SaladActionsStateStore(settings.state_path),
    )


def _write_output(values: dict[str, object]) -> None:
    print(json.dumps(values, default=str, sort_keys=True))


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--timeout", type=int, default=1800)
    activate = subparsers.add_parser("activate")
    activate.add_argument("--generation", required=True, type=int)
    activate.add_argument("--slot", required=True, choices=_SLOTS)
    capacity = subparsers.add_parser("capacity")
    capacity.add_argument("--replicas", required=True, type=int)
    subparsers.add_parser("reconcile")
    subparsers.add_parser("status")
    args = parser.parse_args(argv)
    controller = _runtime()
    if args.command == "prepare":
        _write_output(asdict(controller.prepare(timeout_seconds=args.timeout)))
    elif args.command == "activate":
        _write_output(
            asdict(
                controller.activate(
                    expected_generation=args.generation,
                    slot=args.slot,
                )
            )
        )
    elif args.command == "capacity":
        _write_output({"replicas": controller.request_capacity(args.replicas)})
    elif args.command == "reconcile":
        controller.reconcile()
        _write_output(controller.status())
    else:
        _write_output(controller.status())


def _route(row: tuple[object, ...]) -> SaladActionsRoute:
    return SaladActionsRoute(
        generation=int(row[0]),
        active_slot=str(row[1]),
        previous_slot=str(row[2]) if row[2] is not None else None,
        active_image=str(row[3]),
        previous_image=str(row[4]) if row[4] is not None else None,
        activated_at=datetime.fromisoformat(str(row[5])),
        last_activity_at=datetime.fromisoformat(str(row[6])),
    )


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _validate_slot(slot: str) -> None:
    if slot not in _SLOTS:
        raise ValueError("SALAD_ACTIONS_SLOT_INVALID")


def _credential(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


if __name__ == "__main__":
    main()
