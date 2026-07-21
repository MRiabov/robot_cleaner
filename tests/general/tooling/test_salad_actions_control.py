from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.development.compute.github_api import GitHubRunner
from scripts.development.compute.salad_actions_control import (
    SaladActionsController,
    SaladActionsSettings,
    SaladActionsStateStore,
)
from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladContainerGroup,
    SaladInstance,
)


class _Salad:
    def __init__(self) -> None:
        self.groups: dict[str, SaladContainerGroup] = {}
        self.lifecycle: list[tuple[str, str | int]] = []
        self.rate_limit = SimpleNamespace(poll_seconds=0.0)

    def get_container_group(self, name: str) -> SaladContainerGroup:
        try:
            return self.groups[name]
        except KeyError:
            raise SaladApiError("SALAD_RESOURCE_NOT_FOUND", status=404) from None

    def create_container_group(self, payload: dict[str, object]) -> SaladContainerGroup:
        container = payload["container"]
        assert isinstance(container, dict)
        name = str(payload["name"])
        group = SaladContainerGroup(
            name, "stopped", 0, 0, False, version=1, image=str(container["image"])
        )
        self.groups[name] = group
        self.lifecycle.append(("create", name))
        return group

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        previous = self.groups[name]
        group = SaladContainerGroup(
            name,
            "deploying",
            replicas,
            replicas,
            False,
            version=previous.version + 1,
            image=str(container["image"]),
        )
        self.groups[name] = group
        self.lifecycle.append(("image", name))
        return group

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        previous = self.groups[name]
        group = SaladContainerGroup(
            name,
            "running" if replicas else "stopped",
            replicas,
            replicas,
            False,
            version=previous.version,
            image=previous.image,
        )
        self.groups[name] = group
        self.lifecycle.append(("replicas", replicas))
        return group

    def start_container_group(self, name: str) -> None:
        previous = self.groups[name]
        self.groups[name] = SaladContainerGroup(
            name,
            "running",
            previous.replicas,
            previous.replicas,
            False,
            version=previous.version,
            image=previous.image,
        )
        self.lifecycle.append(("start", name))

    def stop_container_group(self, name: str) -> None:
        self.lifecycle.append(("stop", name))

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


class _GitHub:
    def __init__(self) -> None:
        self.runners: list[GitHubRunner] = []
        self.active: dict[str, tuple[dict[str, object], ...]] = {}
        self.deleted: list[int] = []

    def repository_runners(self) -> tuple[GitHubRunner, ...]:
        return tuple(self.runners)

    def active_jobs_for_label(self, label: str) -> tuple[dict[str, object], ...]:
        return self.active.get(label, ())

    def delete_repository_runner(self, runner_id: int) -> None:
        self.deleted.append(runner_id)


def _settings(
    tmp_path: Path, *, image: str = "example.invalid/actions@sha256:new"
) -> SaladActionsSettings:
    admin = tmp_path / "admin"
    admin.write_text("admin-token\n", encoding="utf-8")
    return SaladActionsSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image=image,
        state_path=tmp_path / "state.sqlite3",
        runner_admin_credential_path=admin,
    )


def _runner(slot: str, index: int, *, busy: bool = False) -> GitHubRunner:
    return GitHubRunner(
        runner_id=index,
        name=f"salad-{slot}-{index}",
        status="online",
        busy=busy,
        labels=("self-hosted", "salad-ci", f"salad-ci-{slot}"),
    )


def _controller(
    tmp_path: Path, salad: _Salad, github: _GitHub
) -> SaladActionsController:
    settings = _settings(tmp_path)
    return SaladActionsController(
        settings,
        salad=salad,  # type: ignore[arg-type]
        github=github,
        store=SaladActionsStateStore(settings.state_path),
    )


def test_sqlite_route_activation_is_generation_checked(tmp_path: Path) -> None:
    store = SaladActionsStateStore(tmp_path / "route.sqlite3")
    initial = store.load(datetime(2026, 7, 21, 8, tzinfo=UTC))

    activated = store.activate(
        expected_generation=0,
        target_slot="b",
        image="image-b",
        now=datetime(2026, 7, 21, 8, 1, tzinfo=UTC),
    )

    assert initial.active_slot == "a"
    assert activated.generation == 1
    assert activated.active_slot == "b"
    assert activated.previous_slot == "a"
    with pytest.raises(RuntimeError, match="SALAD_ACTIONS_ROUTE_GENERATION_CONFLICT"):
        store.activate(
            expected_generation=0,
            target_slot="a",
            image="stale-image",
        )


def test_prepare_reuses_two_online_active_runners(tmp_path: Path) -> None:
    salad = _Salad()
    github = _GitHub()
    settings = _settings(tmp_path)
    store = SaladActionsStateStore(settings.state_path)
    store.load()
    store.activate(
        expected_generation=0,
        target_slot="b",
        image=settings.worker_image,
    )
    salad.groups[settings.group_name_b] = SaladContainerGroup(
        settings.group_name_b,
        "running",
        2,
        2,
        False,
        version=4,
        image=settings.worker_image,
    )
    github.runners = [_runner("b", 1), _runner("b", 2)]
    controller = SaladActionsController(
        settings,
        salad=salad,  # type: ignore[arg-type]
        github=github,
        store=store,
    )

    result = controller.prepare(timeout_seconds=0)

    assert result.slot == "b"
    assert result.rollout is False
    assert salad.lifecycle == []


def test_prepare_deploys_only_two_inactive_runners_with_four_old_runners(
    tmp_path: Path,
) -> None:
    salad = _Salad()
    github = _GitHub()
    settings = _settings(tmp_path)
    salad.groups[settings.group_name_a] = SaladContainerGroup(
        settings.group_name_a,
        "running",
        4,
        4,
        False,
        version=7,
        image="old-image",
    )
    github.runners = [_runner("b", 1), _runner("b", 2)]
    controller = _controller(tmp_path, salad, github)

    result = controller.prepare(timeout_seconds=0)

    assert result.slot == "b"
    assert result.rollout is True
    assert salad.groups[settings.group_name_a].replicas == 4
    assert salad.groups[settings.group_name_b].replicas == 2
    assert sum(group.replicas for group in salad.groups.values()) == 6


def test_prepare_never_replaces_busy_inactive_slot(tmp_path: Path) -> None:
    salad = _Salad()
    github = _GitHub()
    github.active["salad-ci-b"] = ({"id": 42, "status": "queued"},)
    controller = _controller(tmp_path, salad, github)

    with pytest.raises(TimeoutError, match="SALAD_ACTIONS_INACTIVE_SLOT_DRAIN_TIMEOUT"):
        controller.prepare(timeout_seconds=0)

    assert salad.lifecycle == []


def test_reconcile_retains_then_stops_previous_and_downscales_active(
    tmp_path: Path,
) -> None:
    salad = _Salad()
    github = _GitHub()
    settings = _settings(tmp_path)
    base = datetime(2026, 7, 21, 8, tzinfo=UTC)
    store = SaladActionsStateStore(settings.state_path)
    store.load(base)
    store.activate(expected_generation=0, target_slot="b", image="new", now=base)
    salad.groups[settings.group_name_a] = SaladContainerGroup(
        settings.group_name_a, "running", 2, 2, False, image="old"
    )
    salad.groups[settings.group_name_b] = SaladContainerGroup(
        settings.group_name_b, "running", 4, 4, False, image="new"
    )
    controller = SaladActionsController(
        settings,
        salad=salad,  # type: ignore[arg-type]
        github=github,
        store=store,
    )

    controller.reconcile(base + timedelta(minutes=11))

    assert salad.groups[settings.group_name_a].replicas == 0
    assert salad.groups[settings.group_name_b].replicas == 2


def test_reconcile_never_scales_a_busy_runner(tmp_path: Path) -> None:
    salad = _Salad()
    github = _GitHub()
    settings = _settings(tmp_path)
    salad.groups[settings.group_name_a] = SaladContainerGroup(
        settings.group_name_a, "running", 4, 4, False, image=settings.worker_image
    )
    github.runners = [_runner("a", 1, busy=True)]
    controller = _controller(tmp_path, salad, github)

    controller.reconcile(datetime.now(tz=UTC) + timedelta(minutes=30))

    assert salad.groups[settings.group_name_a].replicas == 4
    assert salad.lifecycle == []
