from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.development.compute.github_api import GitHubRunner
from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladContainerGroup,
    SaladInstance,
)
from scripts.development.compute.salad_pool import (
    PoolController,
    PoolSettings,
    RouteStore,
)


class FakeSalad:
    def __init__(self) -> None:
        self.groups: dict[str, SaladContainerGroup] = {}
        self.events: list[tuple[object, ...]] = []

    def get_container_group(self, name: str) -> SaladContainerGroup:
        try:
            return self.groups[name]
        except KeyError:
            raise SaladApiError("SALAD_RESOURCE_NOT_FOUND", status=404) from None

    def create_container_group(self, payload: dict[str, object]) -> SaladContainerGroup:
        container = payload["container"]
        assert isinstance(container, dict)
        group = SaladContainerGroup(
            str(payload["name"]), "stopped", 0, 0, False, 1, str(container["image"])
        )
        self.groups[group.name] = group
        self.events.append(("create", group.name))
        return group

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        old = self.groups[name]
        group = SaladContainerGroup(
            name,
            "running",
            replicas,
            replicas,
            False,
            old.version + 1,
            str(container["image"]),
        )
        self.groups[name] = group
        self.events.append(("image", name, replicas))
        return group

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        old = self.groups[name]
        group = SaladContainerGroup(
            name,
            "running" if replicas else "stopped",
            replicas,
            replicas,
            False,
            old.version,
            old.image,
        )
        self.groups[name] = group
        self.events.append(("replicas", name, replicas))
        return group

    def start_container_group(self, name: str) -> None:
        self.events.append(("start", name))

    def stop_container_group(self, name: str) -> None:
        self.events.append(("stop", name))

    def instances(self, name: str) -> tuple[SaladInstance, ...]:
        group = self.groups[name]
        return tuple(
            SaladInstance(
                f"{name}-{index}",
                f"machine-{index}",
                "running",
                True,
                "",
                version=group.version,
            )
            for index in range(group.replicas)
        )


class FakeGitHub:
    def __init__(self) -> None:
        self.runners: list[GitHubRunner] = []
        self.jobs: dict[str, tuple[dict[str, object], ...]] = {}
        self.removed: list[tuple[int, str]] = []
        self.deleted: list[int] = []
        self.race = False

    def repository_runners(self) -> tuple[GitHubRunner, ...]:
        if self.race and self.removed:
            runner = self.runners[0]
            return (
                GitHubRunner(
                    runner.runner_id, runner.name, runner.status, True, runner.labels
                ),
            )
        return tuple(self.runners)

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]:
        return self.jobs.get(label, ())

    def remove_runner_label(self, runner_id: int, label: str) -> None:
        self.removed.append((runner_id, label))
        self.runners = [
            GitHubRunner(
                runner.runner_id,
                runner.name,
                runner.status,
                runner.busy,
                tuple(item for item in runner.labels if item != label),
            )
            if runner.runner_id == runner_id
            else runner
            for runner in self.runners
        ]

    def delete_repository_runner(self, runner_id: int) -> None:
        self.deleted.append(runner_id)

    def add_runner_label(self, runner_id: int, label: str) -> None:
        self.runners = [
            GitHubRunner(
                runner.runner_id,
                runner.name,
                runner.status,
                runner.busy,
                (*runner.labels, label),
            )
            if runner.runner_id == runner_id and label not in runner.labels
            else runner
            for runner in self.runners
        ]


def settings(tmp_path: Path) -> PoolSettings:
    bootstrap = tmp_path / "bootstrap"
    registry = tmp_path / "registry"
    bootstrap.write_text("narrow-bootstrap", encoding="utf-8")
    registry.write_text("read-package", encoding="utf-8")
    return PoolSettings(
        organization="org",
        project="project",
        worker_image="ghcr.io/example/runner@sha256:" + "a" * 64,
        github_app_id=1,
        github_installation_id=2,
        bootstrap_credential_path=bootstrap,
        registry_username="robot",
        registry_credential_path=registry,
        state_path=tmp_path / "pool.sqlite3",
        broker_url="https://broker.example.test",
    )


def runner(
    slot: str, role: str, index: int, *, busy: bool = False, status: str = "online"
) -> GitHubRunner:
    instance = f"robot-ci-salad-{slot}-{role}-{index}"
    return GitHubRunner(
        index,
        f"salad-{slot}-{role}-{instance}",
        status,
        busy,
        ("self-hosted", "salad-ci", f"salad-ci-{slot}"),
    )


def controller(
    tmp_path: Path,
) -> tuple[PoolController, FakeSalad, FakeGitHub, PoolSettings]:
    configured = settings(tmp_path)
    salad = FakeSalad()
    github = FakeGitHub()
    return (
        PoolController(
            configured,
            salad=salad,
            github=github,
            store=RouteStore(configured.state_path),
        ),
        salad,
        github,
        configured,
    )


def set_group(
    salad: FakeSalad,
    configured: PoolSettings,
    slot: str,
    role: str,
    image: str,
    replicas: int,
) -> None:
    salad.groups[configured.group(slot, role)] = SaladContainerGroup(
        configured.group(slot, role), "running", replicas, replicas, False, 3, image
    )


def test_route_activation_is_generation_checked(tmp_path: Path) -> None:
    store = RouteStore(tmp_path / "route.sqlite3")
    initial = store.load(datetime(2026, 7, 21, tzinfo=UTC))
    updated = store.activate(0, "b", "image-b")

    assert initial.active_slot == "a"
    assert updated.generation == 1
    assert updated.active_slot == "b"
    with pytest.raises(RuntimeError, match="GENERATION_CONFLICT"):
        store.activate(0, "a", "stale")


def test_prepare_deploys_only_candidate_core_with_six_replica_peak(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    old = "ghcr.io/example/runner@sha256:" + "b" * 64
    RouteStore(configured.state_path).activate(0, "a", old)
    set_group(salad, configured, "a", "core", old, 2)
    set_group(salad, configured, "a", "burst", old, 2)
    github.runners = [runner("b", "core", 1), runner("b", "core", 2)]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=0)

    assert prepared.slot == "b"
    assert prepared.rollout is True
    assert sum(group.replicas for group in salad.groups.values()) == 6
    assert configured.group("b", "burst") not in salad.groups


def test_prepare_never_mutates_busy_candidate(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    RouteStore(configured.state_path).activate(0, "a", "old")
    github.jobs[configured.label("b")] = ({"id": 7, "status": "queued"},)

    with pytest.raises(TimeoutError, match="INACTIVE_SLOT_BUSY"):
        pool.prepare(configured.worker_image, timeout_seconds=0)

    assert salad.events == []


def test_activate_requires_two_exact_online_candidate_runners(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.runners = [runner("a", "core", 1)]

    with pytest.raises(RuntimeError, match="CANDIDATE_NOT_READY"):
        pool.activate(0, "a", configured.worker_image)


def test_backlog_starts_core_and_burst_with_shared_label(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    RouteStore(configured.state_path).activate(0, "a", configured.worker_image)
    set_group(salad, configured, "a", "core", configured.worker_image, 0)
    github.jobs[configured.label("a")] = tuple(
        {"id": index, "status": "queued"} for index in range(3)
    )

    pool.reconcile(datetime(2026, 7, 21, 8, tzinfo=UTC))

    assert salad.groups[configured.group("a", "core")].replicas == 2
    assert salad.groups[configured.group("a", "burst")].replicas == 2


def test_ten_and_twenty_five_minute_idle_policy(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    store = RouteStore(configured.state_path)
    store.load(base)
    store.activate(0, "a", configured.worker_image, base)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    set_group(salad, configured, "a", "burst", configured.worker_image, 2)
    github.runners = [runner("a", "burst", 0), runner("a", "burst", 1)]

    pool.reconcile(base + timedelta(minutes=10))
    assert salad.groups[configured.group("a", "burst")].replicas == 0
    assert salad.groups[configured.group("a", "core")].replicas == 2

    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]
    pool.reconcile(base + timedelta(minutes=25))
    assert salad.groups[configured.group("a", "core")].replicas == 0


def test_busy_runner_is_never_drained(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    RouteStore(configured.state_path).load(base)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.runners = [runner("a", "core", 1, busy=True)]

    pool.reconcile(base + timedelta(minutes=30))

    assert salad.groups[configured.group("a", "core")].replicas == 2
    assert github.removed == []


def test_assignment_race_aborts_after_label_drain(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    RouteStore(configured.state_path).load(base)
    set_group(salad, configured, "a", "burst", configured.worker_image, 2)
    github.runners = [runner("a", "burst", 0), runner("a", "burst", 1)]
    github.race = True

    with pytest.raises(RuntimeError, match="DRAIN_RACE"):
        pool.reconcile(base + timedelta(minutes=11))

    assert salad.groups[configured.group("a", "burst")].replicas == 2


def test_container_has_only_narrow_bootstrap_authority(tmp_path: Path) -> None:
    pool, _, _, configured = controller(tmp_path)
    container = pool._container("a", "core", configured.worker_image)
    environment = container["environment_variables"]

    assert isinstance(environment, dict)
    assert environment["SALAD_RUNNER_BOOTSTRAP_TOKEN"] == "narrow-bootstrap"
    assert all("APP" not in key and "R2" not in key for key in environment)
    assert container["image_caching"] is True
