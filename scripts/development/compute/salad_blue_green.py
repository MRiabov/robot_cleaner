"""Blue/green lifecycle for two fixed Salad queues and worker groups."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.contracts import JobOrigin
from scripts.development.compute.object_store import r2_bucket
from scripts.development.compute.salad_api import SaladApiError, SaladClient
from scripts.development.compute.salad_contracts import SaladJobResult, SaladSlot
from scripts.development.compute.salad_dispatch import submit_salad_job
from scripts.development.compute.salad_routing import (
    SaladRouteStore,
)
from scripts.development.compute.salad_session import (
    SaladSessionManager,
    SaladSettings,
    SaladStateStore,
    load_salad_settings,
)


@dataclass(frozen=True)
class SaladRolloutResult:
    """Observable successful route transition."""

    previous_slot: SaladSlot
    active_slot: SaladSlot
    generation: int
    canary: SaladJobResult


class SaladBlueGreenManager:
    """Deploy only the inactive slot, prove it, then atomically route new work."""

    def __init__(
        self,
        settings: SaladSettings,
        *,
        client: SaladClient,
        routes: SaladRouteStore,
        canary: Callable[[SaladSlot], SaladJobResult],
    ) -> None:
        self.settings = settings
        self.client = client
        self.routes = routes
        self.canary = canary

    def rollout(
        self,
        *,
        force: bool = False,
        timeout_seconds: int = 2700,
    ) -> SaladRolloutResult:
        """Drain and warm the inactive slot without disturbing active work."""
        route = self.routes.load()
        active_slot = route.state.active_slot
        target_slot = active_slot.other
        active_replicas = self._replicas(active_slot)
        allowed = self.settings.rollout_replica_budget - active_replicas
        if allowed < self.settings.warm_replicas:
            raise RuntimeError("SALAD_ROLLOUT_REPLICA_BUDGET_EXHAUSTED")
        target_replicas = min(self.settings.warm_replicas, allowed)
        target = self._manager(target_slot, replicas=target_replicas)
        deadline = time.monotonic() + timeout_seconds
        while True:
            self._wait_for_inactive_slot(target, target_slot, deadline)
            remaining = max(1, int(deadline - time.monotonic()))
            try:
                target.rollout_image(
                    timeout_seconds=remaining,
                    force=force,
                    minimum_ready=target_replicas,
                )
            except RuntimeError as error:
                if str(error) != "SALAD_SESSION_HAS_ACTIVE_JOBS":
                    raise
                continue
            break
        result = self.canary(target_slot)
        if result.exit_code != 0:
            raise RuntimeError("SALAD_ROLLOUT_CANARY_FAILED")
        activated = self.routes.activate(route, target_slot)
        return SaladRolloutResult(
            previous_slot=active_slot,
            active_slot=target_slot,
            generation=activated.state.generation,
            canary=result,
        )

    def _wait_for_inactive_slot(
        self,
        target: SaladSessionManager,
        slot: SaladSlot,
        deadline: float,
    ) -> None:
        """Wait for only the replacement target to finish its retained work."""
        while True:
            state = target.status()
            if not state.active_jobs:
                return
            print(
                f"Waiting for inactive Salad slot {slot.value} to drain: "
                f"active_jobs={state.active_jobs}",
                flush=True,
            )
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_INACTIVE_SLOT_DRAIN_TIMEOUT")
            time.sleep(self.client.rate_limit.poll_seconds)

    def request_capacity(self, requested: int) -> int:
        """Scale the active slot within the six-replica cross-slot ceiling."""
        if not 1 <= requested <= self.settings.replicas:
            raise ValueError("SALAD_CAPACITY_REQUEST_INVALID")
        route = self.routes.load()
        active_slot = route.state.active_slot
        peer = self._manager(active_slot.other, replicas=self.settings.warm_replicas)
        peer_state = peer.status()
        peer_replicas = peer_state.desired_replicas
        target = min(
            max(self.settings.warm_replicas, requested),
            self.settings.rollout_replica_budget - peer_replicas,
        )
        if target < self.settings.warm_replicas:
            raise RuntimeError("SALAD_ROLLOUT_REPLICA_BUDGET_EXHAUSTED")
        manager = self._manager(active_slot, replicas=target)
        state = manager.status()
        if state.desired_replicas < target:
            manager.start()
        return target

    def rollback(self) -> SaladRolloutResult:
        """Prove the recorded prior slot before atomically routing back to it."""
        route = self.routes.load()
        target_slot = route.state.previous_slot
        if target_slot is None or target_slot is route.state.active_slot:
            raise RuntimeError("SALAD_ROLLBACK_SLOT_UNAVAILABLE")
        active_replicas = self._replicas(route.state.active_slot)
        if (
            self.settings.rollout_replica_budget - active_replicas
            < self.settings.warm_replicas
        ):
            raise RuntimeError("SALAD_ROLLOUT_REPLICA_BUDGET_EXHAUSTED")
        target = self._manager(target_slot, replicas=self.settings.warm_replicas)
        state = target.status()
        if state.active_jobs:
            raise RuntimeError("SALAD_SESSION_HAS_ACTIVE_JOBS")
        if (
            state.desired_replicas < self.settings.warm_replicas
            or state.ready_replicas < self.settings.warm_replicas
        ):
            target.start()
            target.wait_ready(minimum_ready=self.settings.warm_replicas)
        result = self.canary(target_slot)
        if result.exit_code != 0:
            raise RuntimeError("SALAD_ROLLBACK_CANARY_FAILED")
        activated = self.routes.activate(route, target_slot)
        return SaladRolloutResult(
            previous_slot=route.state.active_slot,
            active_slot=target_slot,
            generation=activated.state.generation,
            canary=result,
        )

    def status(self) -> dict[str, object]:
        """Return the active route and both independently observed slot states."""
        route = self.routes.load()
        return {
            "route": route.state.model_dump(mode="json"),
            "slots": {
                slot.value: self._manager(slot, replicas=self.settings.warm_replicas)
                .status()
                .model_dump(mode="json")
                for slot in SaladSlot
            },
        }

    def stop_all(self, *, force: bool = False) -> None:
        """Explicitly stop both slots without hiding active queue work."""
        managers = tuple(
            self._manager(slot, replicas=self.settings.warm_replicas)
            for slot in SaladSlot
        )
        states = tuple(manager.status() for manager in managers)
        if not force and any(state.active_jobs for state in states):
            raise RuntimeError("SALAD_SESSION_HAS_ACTIVE_JOBS")
        for manager, state in zip(managers, states, strict=True):
            if state.desired_replicas:
                manager.stop(reason="operator", force=force)

    def reconcile(self, now: datetime | None = None) -> None:
        """Return idle capacity to two, then stop each idle slot after 25 minutes."""
        timestamp = now or datetime.now(tz=UTC)
        for slot in SaladSlot:
            manager = self._manager(slot, replicas=self.settings.warm_replicas)
            state = manager.status(timestamp)
            if state.active_jobs:
                continue
            idle = timestamp - state.last_activity_at
            if idle >= timedelta(minutes=self.settings.idle_minutes):
                if state.desired_replicas:
                    manager.stop(reason="idle-timeout", now=timestamp)
                continue
            if (
                idle >= timedelta(minutes=self.settings.warm_downscale_minutes)
                and state.desired_replicas > self.settings.warm_replicas
            ):
                self.client.update_replicas(
                    manager.settings.group_name,
                    self.settings.warm_replicas,
                )

    def _manager(self, slot: SaladSlot, *, replicas: int) -> SaladSessionManager:
        settings = self.settings.for_slot(slot, replicas=replicas)
        return SaladSessionManager(
            settings,
            client=self.client,
            store=SaladStateStore(settings.state_path),
        )

    def _replicas(self, slot: SaladSlot) -> int:
        settings = self.settings.for_slot(slot)
        try:
            return self.client.get_container_group(settings.group_name).replicas
        except SaladApiError as error:
            if error.code == "SALAD_RESOURCE_NOT_FOUND":
                return 0
            raise


def _runtime(root: Path) -> tuple[SaladBlueGreenManager, SaladRouteStore]:
    settings = load_salad_settings(root)
    client = SaladClient(
        organization=settings.organization,
        project=settings.project,
        credential_path=settings.credential_path,
        api_url=settings.api_url,
    )
    credentials = R2Credentials(_env_file=credential_files(root))
    object_client = make_r2_client(credentials)
    routes = SaladRouteStore(object_client, r2_bucket(root))

    def canary(slot: SaladSlot) -> SaladJobResult:
        revision = subprocess.run(
            ("git", "rev-parse", "HEAD"),
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        _request, _job_id, result = submit_salad_job(
            root=root,
            command=("just", "check"),
            source_revision=revision,
            source_dirty=False,
            source_digest=None,
            source_ref=os.environ.get("CI_SOURCE_REF"),
            origin=JobOrigin(os.environ.get("CI_ORIGIN", JobOrigin.DEVELOPMENT)),
            slot=slot,
        )
        return result

    return (
        SaladBlueGreenManager(
            settings,
            client=client,
            routes=routes,
            canary=canary,
        ),
        routes,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "rollout",
            "rollback",
            "capacity",
            "reconcile",
            "status",
            "stop",
        ),
    )
    parser.add_argument("value", nargs="?", type=int)
    parser.add_argument("--force", action="store_true")
    arguments = parser.parse_args(argv)
    manager, routes = _runtime(Path.cwd().resolve())
    if arguments.command == "rollout":
        result = manager.rollout(force=arguments.force)
        print(
            f"Salad route generation {result.generation}: "
            f"{result.previous_slot} -> {result.active_slot}"
        )
    elif arguments.command == "rollback":
        result = manager.rollback()
        print(
            f"Salad rollback generation {result.generation}: "
            f"{result.previous_slot} -> {result.active_slot}"
        )
    elif arguments.command == "capacity":
        if arguments.value is None:
            parser.error("capacity requires a replica count")
        print(
            f"Salad active capacity requested: {manager.request_capacity(arguments.value)}"
        )
    elif arguments.command == "reconcile":
        manager.reconcile()
        route = routes.load()
        print(
            f"Salad route generation {route.state.generation}: "
            f"active={route.state.active_slot}"
        )
    elif arguments.command == "status":
        print(json.dumps(manager.status(), indent=2, default=str))
    else:
        manager.stop_all(force=arguments.force)
        print("Both Salad slots stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
