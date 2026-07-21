from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.development.compute.salad_api import SaladContainerGroup
from scripts.development.compute.salad_blue_green import SaladBlueGreenManager
from scripts.development.compute.salad_contracts import (
    SaladJobResult,
    SaladJobStatus,
    SaladRouteState,
    SaladSessionState,
    SaladSlot,
)
from scripts.development.compute.salad_routing import VersionedSaladRoute
from scripts.development.compute.salad_session import SaladSettings


class _Routes:
    def __init__(self, active: SaladSlot = SaladSlot.A) -> None:
        self.value = VersionedSaladRoute(
            SaladRouteState(
                active_slot=active,
                updated_at=datetime(2026, 7, 21, 8, tzinfo=UTC),
            ),
            "etag-0",
        )
        self.activations: list[SaladSlot] = []

    def load(self, _now: datetime | None = None) -> VersionedSaladRoute:
        return self.value

    def activate(
        self, current: VersionedSaladRoute, target: SaladSlot
    ) -> VersionedSaladRoute:
        self.activations.append(target)
        self.value = VersionedSaladRoute(
            SaladRouteState(
                generation=current.state.generation + 1,
                active_slot=target,
                previous_slot=current.state.active_slot,
                updated_at=datetime(2026, 7, 21, 8, 1, tzinfo=UTC),
            ),
            "etag-1",
        )
        return self.value


class _Client:
    def __init__(self, replicas: dict[str, int]) -> None:
        self.replicas = replicas
        self.updates: list[tuple[str, int]] = []
        self.rate_limit = SimpleNamespace(poll_seconds=5.0)

    def get_container_group(self, name: str) -> SaladContainerGroup:
        replicas = self.replicas.get(name, 0)
        return SaladContainerGroup(name, "running", replicas, replicas, False)

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        self.replicas[name] = replicas
        self.updates.append((name, replicas))
        return self.get_container_group(name)


class _Manager:
    def __init__(
        self,
        group_name: str,
        state: SaladSessionState,
    ) -> None:
        self.settings = SimpleNamespace(group_name=group_name)
        self.state = state
        self.rollouts: list[tuple[bool, int]] = []
        self.starts = 0
        self.waits: list[int] = []
        self.stops = 0

    def rollout_image(
        self,
        *,
        timeout_seconds: int,
        force: bool,
        minimum_ready: int,
    ) -> None:
        assert timeout_seconds > 0
        self.rollouts.append((force, minimum_ready))

    def status(self, _now: datetime | None = None) -> SaladSessionState:
        return self.state

    def start(self) -> SaladSessionState:
        self.starts += 1
        return self.state

    def wait_ready(self, *, minimum_ready: int) -> SaladSessionState:
        self.waits.append(minimum_ready)
        return self.state

    def stop(
        self,
        *,
        reason: str,
        now: datetime | None = None,
        force: bool = False,
    ) -> SaladSessionState:
        del reason, now, force
        self.stops += 1
        return self.state


def _state(
    *,
    desired: int,
    active: int = 0,
    last_activity: datetime | None = None,
) -> SaladSessionState:
    now = datetime(2026, 7, 21, 8, tzinfo=UTC)
    return SaladSessionState(
        billing_month="2026-07",
        desired_replicas=desired,
        ready_replicas=desired,
        active_jobs=active,
        last_activity_at=last_activity or now,
    )


def _result(exit_code: int = 0) -> SaladJobResult:
    now = datetime(2026, 7, 21, 8, tzinfo=UTC)
    return SaladJobResult(
        request_id="salad-canary-0001",
        status=(SaladJobStatus.SUCCEEDED if exit_code == 0 else SaladJobStatus.FAILED),
        exit_code=exit_code,
        failure_code=None if exit_code == 0 else "SALAD_COMMAND_FAILED",
        started_at=now,
        finished_at=now,
        salad_instance_id="instance-b",
        salad_machine_id="machine-b",
        cpu_model="CPU",
        cpu_features=("avx2",),
    )


def _settings(tmp_path: Path) -> SaladSettings:
    return SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="example.invalid/worker@sha256:" + "a" * 64,
        state_path=tmp_path / "state.json",
    )


def test_rollout_warms_two_inactive_workers_then_flips_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.A)
    client = _Client({settings.group_name: 4, settings.group_name_b: 0})
    slot_b = _Manager(settings.group_name_b, _state(desired=0))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda slot: _result() if slot is SaladSlot.B else _result(1),
    )
    monkeypatch.setattr(manager, "_manager", lambda *_args, **_kwargs: slot_b)

    result = manager.rollout()

    assert slot_b.rollouts == [(False, 2)]
    assert routes.activations == [SaladSlot.B]
    assert result.previous_slot is SaladSlot.A
    assert result.active_slot is SaladSlot.B


def test_rollout_waits_for_only_the_inactive_slot_to_drain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.B)
    client = _Client({settings.group_name: 4, settings.group_name_b: 2})
    target = _Manager(settings.group_name, _state(desired=4, active=2))
    observations = iter(
        (
            _state(desired=4, active=2),
            _state(desired=4, active=0),
        )
    )
    monkeypatch.setattr(target, "status", lambda: next(observations))
    monkeypatch.setattr(
        "scripts.development.compute.salad_blue_green.time.sleep", lambda _: None
    )
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(),
    )
    monkeypatch.setattr(manager, "_manager", lambda *_args, **_kwargs: target)

    result = manager.rollout()

    assert target.rollouts == [(False, 2)]
    assert routes.activations == [SaladSlot.A]
    assert result.active_slot is SaladSlot.A


def test_rollout_times_out_without_replacing_a_busy_inactive_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.B)
    client = _Client({settings.group_name: 4, settings.group_name_b: 2})
    target = _Manager(settings.group_name, _state(desired=4, active=1))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(),
    )
    monkeypatch.setattr(manager, "_manager", lambda *_args, **_kwargs: target)

    with pytest.raises(TimeoutError, match="SALAD_INACTIVE_SLOT_DRAIN_TIMEOUT"):
        manager.rollout(timeout_seconds=0)

    assert target.rollouts == []
    assert routes.activations == []


def test_failed_canary_leaves_existing_route_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.A)
    client = _Client({settings.group_name: 2, settings.group_name_b: 0})
    target = _Manager(settings.group_name_b, _state(desired=0))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(2),
    )
    monkeypatch.setattr(manager, "_manager", lambda *_args, **_kwargs: target)

    with pytest.raises(RuntimeError, match="SALAD_ROLLOUT_CANARY_FAILED"):
        manager.rollout()

    assert routes.activations == []
    assert routes.value.state.active_slot is SaladSlot.A


def test_rollback_starts_and_canaries_previous_slot_before_flip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.B)
    routes.value = VersionedSaladRoute(
        routes.value.state.model_copy(update={"previous_slot": SaladSlot.A}),
        routes.value.etag,
    )
    client = _Client({settings.group_name: 0, settings.group_name_b: 2})
    previous = _Manager(settings.group_name, _state(desired=0))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda slot: _result() if slot is SaladSlot.A else _result(1),
    )
    monkeypatch.setattr(manager, "_manager", lambda *_args, **_kwargs: previous)

    result = manager.rollback()

    assert previous.starts == 1
    assert previous.waits == [2]
    assert routes.activations == [SaladSlot.A]
    assert result.active_slot is SaladSlot.A


@pytest.mark.parametrize(
    "peer_active",
    (0, 1),
)
def test_capacity_never_exceeds_six_or_immediately_scales_down_peer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    peer_active: int,
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.B)
    client = _Client({settings.group_name: 4, settings.group_name_b: 2})
    peer = _Manager(settings.group_name, _state(desired=4, active=peer_active))
    active = _Manager(settings.group_name_b, _state(desired=2))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(),
    )
    monkeypatch.setattr(
        manager,
        "_manager",
        lambda slot, **_kwargs: active if slot is SaladSlot.B else peer,
    )

    capacity = manager.request_capacity(4)

    assert capacity == 2
    assert active.starts == 0
    assert client.updates == []


def test_reconcile_preserves_active_work_and_stops_each_idle_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.A)
    client = _Client({settings.group_name: 4, settings.group_name_b: 2})
    now = datetime(2026, 7, 21, 9, tzinfo=UTC)
    active = _Manager(settings.group_name, _state(desired=4, active=1))
    idle = _Manager(
        settings.group_name_b,
        _state(desired=2, last_activity=now - timedelta(minutes=25)),
    )
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(),
    )
    monkeypatch.setattr(
        manager,
        "_manager",
        lambda slot, **_kwargs: active if slot is SaladSlot.A else idle,
    )

    manager.reconcile(now)

    assert active.stops == 0
    assert idle.stops == 1
    assert client.updates == []


def test_reconcile_returns_four_to_two_only_after_ten_idle_minutes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    routes = _Routes(SaladSlot.A)
    client = _Client({settings.group_name: 4, settings.group_name_b: 0})
    now = datetime(2026, 7, 21, 9, tzinfo=UTC)
    slot_a = _Manager(
        settings.group_name,
        _state(
            desired=4,
            last_activity=now - timedelta(minutes=9, seconds=59),
        ),
    )
    slot_b = _Manager(settings.group_name_b, _state(desired=0))
    manager = SaladBlueGreenManager(
        settings,
        client=client,  # type: ignore[arg-type]
        routes=routes,  # type: ignore[arg-type]
        canary=lambda _slot: _result(),
    )
    monkeypatch.setattr(
        manager,
        "_manager",
        lambda slot, **_kwargs: slot_a if slot is SaladSlot.A else slot_b,
    )

    manager.reconcile(now)

    assert client.updates == []

    slot_a.state = _state(
        desired=4,
        last_activity=now - timedelta(minutes=10),
    )
    manager.reconcile(now)

    assert client.updates == [(settings.group_name, 2)]
