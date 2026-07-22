from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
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
        self.created_scale_failures = 0
        self.start_failures = 0
        self.unavailable: set[str] = set()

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
        if self.created_scale_failures:
            self.created_scale_failures -= 1
            raise SaladApiError("SALAD_API_FAILED", status=400)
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
        if self.start_failures:
            self.start_failures -= 1
            raise SaladApiError("SALAD_API_FAILED", status=400)
        self.unavailable.discard(name)
        self.events.append(("start", name))

    def stop_container_group(self, name: str) -> None:
        self.events.append(("stop", name))

    def instances(self, name: str) -> tuple[SaladInstance, ...]:
        group = self.groups[name]
        if name in self.unavailable:
            return ()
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
        self.job_race = False
        self.fail_jobs = False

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
        if self.fail_jobs:
            raise RuntimeError("github unavailable")
        if self.job_race and self.removed:
            return ({"id": 99, "status": "queued"},)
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
    admin = tmp_path / "admin"
    registry = tmp_path / "registry"
    admin.write_text("repo-admin", encoding="utf-8")
    registry.write_text("read-package", encoding="utf-8")
    return PoolSettings(
        organization="org",
        project="project",
        worker_image="ghcr.io/example/runner@sha256:" + "a" * 64,
        github_credential_path=admin,
        registry_username="robot",
        registry_credential_path=registry,
        state_path=tmp_path / "pool.sqlite3",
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


def test_concurrent_route_activation_has_one_cas_winner(tmp_path: Path) -> None:
    store = RouteStore(tmp_path / "route.sqlite3")
    store.load()

    def activate(slot: str) -> bool:
        try:
            store.activate(0, slot, f"image-{slot}")
        except RuntimeError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(activate, ("a", "b")))

    assert sorted(results) == [False, True]
    assert store.load().generation == 1


def test_prepare_deploys_only_candidate_core_with_six_replica_peak(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    old = "ghcr.io/example/runner@sha256:" + "b" * 64
    RouteStore(configured.state_path).activate(0, "a", old)
    set_group(salad, configured, "a", "core", old, 2)
    set_group(salad, configured, "a", "burst", old, 2)
    github.runners = [runner("b", "core", 0), runner("b", "core", 1)]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=0)

    assert prepared.slot == "b"
    assert prepared.rollout is True
    assert sum(group.replicas for group in salad.groups.values()) == 6
    assert configured.group("b", "burst") not in salad.groups


def test_prepare_retries_new_group_provider_consistency_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    salad.created_scale_failures = 1
    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]
    monkeypatch.setattr(
        "scripts.development.compute.salad_pool.time.sleep", lambda _: None
    )

    prepared = pool.prepare(configured.worker_image, timeout_seconds=1)

    assert prepared.slot == "a"
    assert salad.created_scale_failures == 0
    assert ("replicas", configured.group("a", "core"), 2) in salad.events


def test_prepare_starts_existing_compatible_group_exactly_once(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 0)
    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]

    pool.prepare(configured.worker_image, timeout_seconds=1)

    assert salad.events.count(("start", configured.group("a", "core"))) == 1


def test_prepare_restores_same_image_active_slot_after_provider_loss(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    old = datetime(2026, 7, 21, tzinfo=UTC)
    store = RouteStore(configured.state_path)
    store.load(old)
    store.activate(0, "a", configured.worker_image, old)
    name = configured.group("a", "core")
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    salad.unavailable.add(name)
    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=1)

    assert prepared.slot == "a"
    assert prepared.rollout is False
    assert salad.events == [("start", name)]
    assert configured.group("b", "core") not in salad.groups
    refreshed = store.load()
    assert refreshed.last_activity_at > old.timestamp()

    pool.reconcile(
        datetime.fromtimestamp(refreshed.last_activity_at, UTC) + timedelta(seconds=1)
    )

    assert not any(event[0] in {"stop", "replicas"} for event in salad.events)


def test_prepare_accepts_already_running_group_after_start_conflict(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 0)
    salad.start_failures = 1
    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=0)

    assert prepared.slot == "a"
    assert salad.groups[configured.group("a", "core")].replicas == 2


def test_start_conflict_fails_closed_without_proven_desired_state(
    tmp_path: Path,
) -> None:
    pool, salad, _, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 0)
    salad.start_failures = 1

    with pytest.raises(SaladApiError, match="SALAD_API_FAILED"):
        pool._start(configured.group("a", "core"), 2)


def test_prepare_uses_instance_readiness_when_group_summary_omits_it(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    name = configured.group("a", "core")
    salad.groups[name] = SaladContainerGroup(
        name, "running", 2, 0, False, 1, configured.worker_image
    )
    github.runners = [runner("a", "core", 0), runner("a", "core", 1)]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=0)

    assert prepared.slot == "a"
    assert prepared.rollout is True


def test_prepare_ignores_stale_offline_runner_records(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.runners = [
        runner("a", "core", 0),
        runner("a", "core", 1),
        GitHubRunner(
            99,
            "salad-a-core-retired-instance",
            "offline",
            False,
            ("self-hosted", "salad-ci", "salad-ci-a"),
        ),
    ]

    prepared = pool.prepare(configured.worker_image, timeout_seconds=0)

    assert prepared.slot == "a"


def test_image_replacement_aborts_when_live_runner_mapping_is_incomplete(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    old = "ghcr.io/example/runner@sha256:" + "b" * 64
    set_group(salad, configured, "a", "core", old, 2)
    github.runners = [runner("a", "core", 0)]

    with pytest.raises(RuntimeError, match="GROUP_DRAIN_BLOCKED"):
        pool.prepare(configured.worker_image, timeout_seconds=0)

    assert not any(event[0] in {"image", "stop"} for event in salad.events)


def test_drain_recovers_stale_inactive_group_after_two_empty_observations(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    RouteStore(configured.state_path).activate(0, "b", configured.worker_image)
    name = configured.group("a", "core")
    set_group(salad, configured, "a", "core", "old-image", 2)
    salad.unavailable.add(name)
    github.runners = [runner("a", "core", 0, status="offline")]

    drained = pool._drain("a", "core")

    assert drained is True
    assert ("stop", name) in salad.events
    assert ("replicas", name, 0) in salad.events
    assert salad.groups[name].replicas == 0


def test_empty_provider_recheck_blocks_new_instance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pool, salad, _, configured = controller(tmp_path)
    name = configured.group("a", "core")
    set_group(salad, configured, "a", "core", "old-image", 2)
    instances = salad.instances(name)
    observations = iter(((), instances))
    monkeypatch.setattr(salad, "instances", lambda _: next(observations))

    assert pool._drain("a", "core") is False

    assert not any(event[0] in {"image", "stop"} for event in salad.events)


def test_prepare_never_mutates_busy_candidate(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    RouteStore(configured.state_path).activate(0, "a", "old")
    github.jobs[configured.label("b")] = ({"id": 7, "status": "queued"},)

    with pytest.raises(TimeoutError, match="INACTIVE_SLOT_BUSY"):
        pool.prepare(configured.worker_image, timeout_seconds=0)

    assert salad.events == []


@pytest.mark.parametrize(
    "image",
    (
        "ubuntu:latest",
        "ghcr.io/owner/image@sha256:bad",
        "ghcr.io/owner/image@sha256:" + "G" * 64,
    ),
)
def test_prepare_rejects_nonimmutable_image_coordinates(
    tmp_path: Path, image: str
) -> None:
    pool, salad, _, _ = controller(tmp_path)
    with pytest.raises(ValueError, match="IMAGE_NOT_IMMUTABLE"):
        pool.prepare(image)
    assert salad.events == []


def test_activate_requires_two_exact_online_candidate_runners(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.runners = [runner("a", "core", 1)]

    with pytest.raises(RuntimeError, match="CANDIDATE_NOT_READY"):
        pool.activate(0, "a", configured.worker_image)

    github.runners = [runner("a", "core", 7), runner("a", "core", 8)]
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


def test_new_job_during_drain_restores_labels_and_capacity(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    RouteStore(configured.state_path).load(base)
    set_group(salad, configured, "a", "burst", configured.worker_image, 2)
    github.runners = [runner("a", "burst", 0), runner("a", "burst", 1)]
    github.job_race = True

    with pytest.raises(RuntimeError, match="DRAIN_RACE"):
        pool.reconcile(base + timedelta(minutes=11))

    assert salad.groups[configured.group("a", "burst")].replicas == 2
    assert all(configured.label("a") in item.labels for item in github.runners)


def test_incomplete_github_state_never_mutates_salad(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    RouteStore(configured.state_path).activate(0, "a", configured.worker_image)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.fail_jobs = True

    with pytest.raises(RuntimeError, match="github unavailable"):
        pool.reconcile()

    assert salad.events == []


def test_mismatched_runner_instance_mapping_never_stops_group(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    RouteStore(configured.state_path).load(base)
    set_group(salad, configured, "a", "core", configured.worker_image, 2)
    github.runners = [runner("a", "core", 0), runner("a", "core", 9)]

    pool.reconcile(base + timedelta(minutes=30))

    assert salad.groups[configured.group("a", "core")].replicas == 2
    assert github.removed == []


def test_new_burst_group_cannot_exceed_six_replica_rollout_ceiling(
    tmp_path: Path,
) -> None:
    pool, salad, github, configured = controller(tmp_path)
    old = "ghcr.io/example/runner@sha256:" + "b" * 64
    RouteStore(configured.state_path).activate(0, "b", configured.worker_image)
    set_group(salad, configured, "a", "core", old, 2)
    set_group(salad, configured, "a", "burst", old, 2)
    set_group(salad, configured, "b", "core", configured.worker_image, 2)
    github.jobs[configured.label("b")] = tuple(
        {"id": index, "status": "queued"} for index in range(4)
    )

    pool.reconcile()

    assert sum(item.replicas for item in salad.groups.values()) == 6
    assert configured.group("b", "burst") not in salad.groups


def test_idle_clock_restarts_after_real_activity(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    store = RouteStore(configured.state_path)
    store.activate(0, "a", configured.worker_image, base)
    set_group(salad, configured, "a", "burst", configured.worker_image, 2)
    github.runners = [runner("a", "burst", 0), runner("a", "burst", 1)]
    github.jobs[configured.label("a")] = ({"id": 1, "status": "queued"},)
    pool.reconcile(base + timedelta(minutes=9))
    github.jobs.clear()

    pool.reconcile(base + timedelta(minutes=18))
    assert salad.groups[configured.group("a", "burst")].replicas == 2
    pool.reconcile(base + timedelta(minutes=19))
    assert salad.groups[configured.group("a", "burst")].replicas == 0


def test_route_flip_can_roll_back_with_generation_cas(tmp_path: Path) -> None:
    store = RouteStore(tmp_path / "route.sqlite3")
    first = store.activate(0, "a", "old")
    second = store.activate(first.generation, "b", "new")
    rolled_back = store.activate(second.generation, "a", "old")

    assert rolled_back.generation == 3
    assert rolled_back.active_slot == "a"
    assert rolled_back.previous_slot == "b"
    assert rolled_back.previous_image == "new"


def test_concurrent_identical_activation_is_idempotent(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "b", "core", configured.worker_image, 2)
    github.runners = [runner("b", "core", 0), runner("b", "core", 1)]

    first = pool.activate(0, "b", configured.worker_image)
    second = pool.activate(0, "b", configured.worker_image)

    assert first == second
    assert second.generation == 1


def test_stale_activation_for_different_candidate_is_rejected(tmp_path: Path) -> None:
    pool, salad, github, configured = controller(tmp_path)
    set_group(salad, configured, "b", "core", configured.worker_image, 2)
    github.runners = [runner("b", "core", 0), runner("b", "core", 1)]
    pool.activate(0, "b", configured.worker_image)

    with pytest.raises(RuntimeError, match="GENERATION_CONFLICT"):
        pool.activate(0, "a", "ghcr.io/example/runner@sha256:" + "c" * 64)


def test_container_receives_documented_startup_pat_regression(tmp_path: Path) -> None:
    pool, _, _, configured = controller(tmp_path)
    container = pool._container("a", "core", configured.worker_image)
    environment = container["environment_variables"]

    assert environment == {
        "GITHUB_REPOSITORY": configured.repository,
        "GITHUB_RUNNER_ADMIN_TOKEN": "repo-admin",
        "SALAD_RUNNER_SLOT": "a",
        "SALAD_RUNNER_ROLE": "core",
    }
    assert configured.registry_credential_path is not None
    expected_registry = {
        "username": configured.registry_username,
        "password": configured.registry_credential_path.read_text(encoding="utf-8"),
    }
    assert container["registry_authentication"] == {"basic": expected_registry}
    assert container["image_caching"] is True


def test_salad_probes_keep_busy_but_live_runners_alive(tmp_path: Path) -> None:
    pool, _, _, configured = controller(tmp_path)
    payload = pool._payload(
        "a", "core", pool._container("a", "core", configured.worker_image)
    )

    assert payload["startup_probe"]["exec"]["command"][-1].endswith("/live")
    assert payload["liveness_probe"]["exec"]["command"][-1].endswith("/live")
    assert payload["readiness_probe"]["exec"]["command"][-1].endswith("/ready")
