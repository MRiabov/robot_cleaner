"""Explicit warm-session lifecycle and measured Salad spend accounting."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Sequence

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladClient,
    SaladContainerGroup,
    SaladCpuAvailability,
    SaladInstance,
    SaladQueueJob,
)
from scripts.development.compute.salad_contracts import (
    SaladInstanceEpoch,
    SaladJobResult,
    SaladSessionState,
    SaladSlot,
)

_ACTIVE_JOB_STATES = {"pending", "running"}
_RUNNING_INSTANCE_STATES = {"running", "ready"}


def _default_state_path() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    return root / "robot-cleaner" / "salad-session.json"


class SaladDispatchSettings(BaseSettings):
    """Provider coordinates required to submit work to an existing session."""

    model_config = SettingsConfigDict(env_prefix="SALAD_", extra="ignore", frozen=True)

    organization: str
    project: str
    credential_path: Path = Path(
        "/run/credentials/developer-compute-salad/salad-api-key"
    )
    api_url: str = "https://api.salad.com/api/public"
    # Salad retains deleted group names, so do not reuse the original group or
    # either zero-replica contract probe.
    group_name: str = "robot-compute-cpu-v3"
    queue_name: str = "robot-compute-cpu"
    group_name_b: str = "robot-compute-cpu-v3-b"
    queue_name_b: str = "robot-compute-cpu-b"

    def for_slot(self, slot: SaladSlot) -> SaladDispatchSettings:
        """Select one fixed slot without changing shared provider coordinates."""
        if slot is SaladSlot.A:
            return self
        return self.model_copy(
            update={
                "group_name": self.group_name_b,
                "queue_name": self.queue_name_b,
            }
        )


class SaladSettings(SaladDispatchSettings):
    """Provider coordinates and bounded worker-lifecycle policy."""

    worker_image: str
    registry_username: str | None = None
    registry_credential_path: Path | None = None
    source_credential_path: Path | None = None
    source_repository: str = "https://github.com/MRiabov/robot_cleaner.git"
    state_path: Path = Field(default_factory=_default_state_path)
    replicas: int = Field(default=4, ge=1, le=4)
    warm_replicas: int = Field(default=2, ge=1, le=2)
    rollout_replica_budget: int = Field(default=6, ge=4, le=8)
    warm_downscale_minutes: int = Field(default=10, ge=1, le=20)
    cpu: int = Field(default=8, ge=1, le=16)
    memory_mb: int = Field(default=16_384, ge=1024, le=61_440)
    storage_bytes: int = Field(default=25 * 1024**3, ge=1024**3)
    hourly_instance_usd: float = Field(default=0.048, gt=0.0)
    warning_usd: float = Field(default=40.0, gt=0.0)
    stop_usd: float = Field(default=60.0, gt=0.0)
    idle_minutes: int = Field(default=25, ge=15, le=720)

    @model_validator(mode="after")
    def validate_capacity_timing(self) -> SaladSettings:
        """Keep warm downscale strictly earlier than the stop deadline."""
        if self.warm_downscale_minutes >= self.idle_minutes:
            raise ValueError("SALAD_WARM_DOWNSCALE_WINDOW_INVALID")
        return self

    def for_slot(
        self, slot: SaladSlot, *, replicas: int | None = None
    ) -> SaladSettings:
        """Select one slot and its independent accounting ledger."""
        selected = super().for_slot(slot)
        state_path = self.state_path
        if slot is SaladSlot.B:
            state_path = state_path.with_name(f"{state_path.stem}-b{state_path.suffix}")
        return self.model_copy(
            update={
                "group_name": selected.group_name,
                "queue_name": selected.queue_name,
                "state_path": state_path,
                "replicas": replicas if replicas is not None else self.replicas,
            }
        )


def _salad_env_file(start: Path | None = None) -> Path | None:
    """Find ignored provider configuration in this or the primary checkout."""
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
    return next((path for path in dict.fromkeys(candidates) if path.is_file()), None)


def load_salad_dispatch_settings(
    start: Path | None = None,
) -> SaladDispatchSettings:
    """Load only the coordinates needed to enqueue and observe provider work."""
    return SaladDispatchSettings(_env_file=_salad_env_file(start))


def load_salad_settings(start: Path | None = None) -> SaladSettings:
    """Load the complete worker-lifecycle configuration."""
    env_file = _salad_env_file(start)
    settings = SaladSettings(_env_file=env_file)
    if settings.registry_credential_path is None and env_file is not None:
        if _registry_credential(env_file):
            settings = settings.model_copy(
                update={"registry_credential_path": env_file}
            )
    return settings


class SaladStateStore:
    """Atomic credential-free persistence for session accounting."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, now: datetime) -> SaladSessionState:
        if not self.path.exists():
            return _empty_state(now)
        state = SaladSessionState.model_validate_json(
            self.path.read_text(encoding="utf-8")
        )
        if state.billing_month != now.strftime("%Y-%m"):
            return _empty_state(now)
        return state

    def save(self, state: SaladSessionState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(
            prefix=".salad-state-", dir=self.path.parent
        )
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(state.model_dump_json(indent=2) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            temporary.chmod(0o600)
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)


class SaladSessionManager:
    """Provision, observe, and stop the bounded shared worker session."""

    def __init__(
        self,
        settings: SaladSettings,
        *,
        client: SaladClient | None = None,
        store: SaladStateStore | None = None,
    ) -> None:
        self.settings = settings
        self.client = client or SaladClient(
            organization=settings.organization,
            project=settings.project,
            credential_path=settings.credential_path,
            api_url=settings.api_url,
        )
        self.store = store or SaladStateStore(settings.state_path)

    def ensure(self) -> bool:
        """Idempotently create the queue and zero-replica container group."""
        created = False
        try:
            self.client.get_queue(self.settings.queue_name)
        except SaladApiError as error:
            if error.code != "SALAD_RESOURCE_NOT_FOUND":
                raise
            self.client.create_queue(
                self.settings.queue_name, "Robot cleaner CPU development jobs"
            )
        try:
            self.client.get_container_group(self.settings.group_name)
        except SaladApiError as error:
            if error.code != "SALAD_RESOURCE_NOT_FOUND":
                raise
            self.client.create_container_group(self._group_payload())
            created = True
        return created

    def start(
        self,
        now: datetime | None = None,
        *,
        created: bool | None = None,
    ) -> SaladSessionState:
        """Explicitly request all four workers after enforcing the spend stop."""
        timestamp = now or datetime.now(tz=UTC)
        created_now = self.ensure()
        created = created_now if created is None else created or created_now
        group = self.client.get_container_group(self.settings.group_name)
        state = self.status(timestamp)
        if self.estimated_cost(state, timestamp) >= self.settings.stop_usd:
            raise RuntimeError("SALAD_MONTHLY_SPEND_STOP")
        self._update_replicas_after_create(created=created)
        if group.status not in {"deploying", "running"}:
            try:
                self.client.start_container_group(self.settings.group_name)
            except Exception:
                self.client.update_replicas(self.settings.group_name, 0)
                raise
        updated = state.model_copy(
            update={
                "desired_replicas": self.settings.replicas,
                "last_activity_at": timestamp,
                "start_requested_at": timestamp,
                "allocation_seconds": {},
                "stopped_reason": None,
            }
        )
        self.store.save(updated)
        return updated

    def _update_replicas_after_create(self, *, created: bool) -> None:
        """Retry the brief provider consistency window after group creation."""
        deadline = time.monotonic() + 60.0
        while True:
            try:
                self.client.update_replicas(
                    self.settings.group_name, self.settings.replicas
                )
                return
            except SaladApiError as error:
                if not created or error.status != 400 or time.monotonic() >= deadline:
                    raise
                time.sleep(self.client.rate_limit.poll_seconds)

    def rollout_image(
        self,
        timeout_seconds: int = 2700,
        *,
        force: bool = False,
        minimum_ready: int = 1,
    ) -> SaladSessionState:
        """Reuse the requested image or replace stale queue consumers safely."""
        created = self.ensure()
        deadline = time.monotonic() + timeout_seconds
        group = self.client.get_container_group(self.settings.group_name)
        state = self.status()
        if self.estimated_cost(state) >= self.settings.stop_usd:
            raise RuntimeError("SALAD_MONTHLY_SPEND_STOP")
        instances = self.client.instances(self.settings.group_name)
        obsolete = tuple(
            instance for instance in instances if instance.version != group.version
        )
        if not force and group.image == self.settings.worker_image and not obsolete:
            if group.replicas != self.settings.replicas or group.status not in {
                "deploying",
                "running",
            }:
                if state.active_jobs:
                    raise RuntimeError("SALAD_SESSION_HAS_ACTIVE_JOBS")
                self.start(created=created)
            print(
                f"Reusing Salad worker image at version {group.version}.",
                flush=True,
            )
            return self.wait_ready(timeout_seconds=timeout_seconds)
        if state.active_jobs:
            raise RuntimeError("SALAD_SESSION_HAS_ACTIVE_JOBS")
        if group.replicas or instances:
            self.stop(reason="credential-refresh")
            while True:
                group = self.client.get_container_group(self.settings.group_name)
                instances = self.client.instances(self.settings.group_name)
                if not group.replicas and not instances and not group.pending_change:
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("SALAD_IMAGE_DRAIN_TIMEOUT")
                time.sleep(self.client.rate_limit.poll_seconds)
        payload = self._group_payload()
        container = payload["container"]
        if not isinstance(container, dict):
            raise AssertionError("SALAD_CONTAINER_PAYLOAD_INVALID")
        previous_version = group.version
        self.client.update_container_group(
            self.settings.group_name,
            container=container,
            replicas=self.settings.replicas,
        )
        while True:
            group = self.client.get_container_group(self.settings.group_name)
            if (
                group.version > previous_version
                and group.image == self.settings.worker_image
                and not group.pending_change
            ):
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_IMAGE_CONFIGURATION_TIMEOUT")
            time.sleep(self.client.rate_limit.poll_seconds)
        try:
            self.client.start_container_group(self.settings.group_name)
        except Exception:
            self.client.update_replicas(self.settings.group_name, 0)
            raise
        timestamp = datetime.now(tz=UTC)
        self.store.save(
            state.model_copy(
                update={
                    "desired_replicas": self.settings.replicas,
                    "last_activity_at": timestamp,
                    "start_requested_at": timestamp,
                    "allocation_seconds": {},
                    "stopped_reason": None,
                }
            )
        )
        while True:
            group = self.client.get_container_group(self.settings.group_name)
            instances = self.client.instances(self.settings.group_name)
            matching = tuple(
                instance
                for instance in instances
                if instance.ready
                and instance.version == group.version
                and group.image == self.settings.worker_image
            )
            obsolete = tuple(
                instance for instance in instances if instance.version != group.version
            )
            print(
                "Salad rollout ready: "
                f"{len(matching)} matching worker(s), "
                f"{len(obsolete)} obsolete worker(s), version {group.version}",
                flush=True,
            )
            if (
                len(matching) >= minimum_ready
                and not obsolete
                and not group.pending_change
            ):
                return self.status()
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_IMAGE_ROLLOUT_TIMEOUT")
            time.sleep(self.client.rate_limit.poll_seconds)

    def wait_ready(
        self, timeout_seconds: int = 2700, *, minimum_ready: int = 1
    ) -> SaladSessionState:
        """Wait for usable capacity while remaining replicas warm asynchronously."""
        if minimum_ready < 1:
            raise ValueError("SALAD_MINIMUM_READY_INVALID")
        deadline = time.monotonic() + timeout_seconds
        while True:
            state = self.status()
            print(
                f"Salad workers ready: {state.ready_replicas}/"
                f"{state.desired_replicas} (minimum {minimum_ready})",
                flush=True,
            )
            if state.desired_replicas > 0 and state.ready_replicas >= minimum_ready:
                return state
            if time.monotonic() >= deadline:
                raise TimeoutError("SALAD_SESSION_READY_TIMEOUT")
            time.sleep(self.client.rate_limit.poll_seconds)

    def status(self, now: datetime | None = None) -> SaladSessionState:
        """Refresh ready capacity and account only observed worker/job seconds."""
        timestamp = now or datetime.now(tz=UTC)
        first_observation = not self.store.path.exists()
        previous = self.store.load(timestamp)
        try:
            availability = self.client.cpu_availability(
                cpu=self.settings.cpu,
                memory_mb=self.settings.memory_mb,
                storage_bytes=self.settings.storage_bytes,
            )
        except SaladApiError as error:
            if error.code == "SALAD_AUTH_REJECTED":
                raise
            availability = None
        try:
            group = self.client.get_container_group(self.settings.group_name)
        except SaladApiError as error:
            if error.code != "SALAD_RESOURCE_NOT_FOUND":
                raise
            group = SaladContainerGroup(
                self.settings.group_name, "not-provisioned", 0, 0, False
            )
            instances = ()
            jobs = ()
        else:
            instances = self.client.instances(self.settings.group_name)
            jobs = self.client.queue_jobs(self.settings.queue_name)
        state = self._observed_state(
            previous,
            group,
            instances,
            jobs,
            timestamp,
            first_observation=first_observation,
            availability=availability,
        )
        self.store.save(state)
        return state

    def stop(
        self,
        *,
        force: bool = False,
        reason: str = "operator",
        now: datetime | None = None,
    ) -> SaladSessionState:
        """Scale to zero without silently terminating active jobs."""
        timestamp = now or datetime.now(tz=UTC)
        state = self.status(timestamp)
        if state.active_jobs and not force:
            raise RuntimeError("SALAD_SESSION_HAS_ACTIVE_JOBS")
        self.client.stop_container_group(self.settings.group_name)
        self.client.update_replicas(self.settings.group_name, 0)
        stopped = state.model_copy(
            update={"desired_replicas": 0, "stopped_reason": reason}
        )
        self.store.save(stopped)
        return stopped

    def reconcile(self, now: datetime | None = None) -> SaladSessionState:
        """Stop an idle shared session; never scale up from queue demand."""
        timestamp = now or datetime.now(tz=UTC)
        state = self.status(timestamp)
        idle = timestamp - state.last_activity_at
        if (
            state.desired_replicas > 0
            and state.active_jobs == 0
            and idle >= timedelta(minutes=self.settings.idle_minutes)
        ):
            return self.stop(reason="idle-timeout", now=timestamp)
        return state

    def estimated_cost(
        self, state: SaladSessionState, now: datetime | None = None
    ) -> float:
        timestamp = now or datetime.now(tz=UTC)
        active = sum(
            max(0.0, (timestamp - epoch.running_since).total_seconds())
            for epoch in state.epochs
        )
        hours = (state.running_instance_seconds + active) / 3600.0
        return round(hours * self.settings.hourly_instance_usd, 6)

    def _observed_state(
        self,
        previous: SaladSessionState,
        group: SaladContainerGroup,
        instances: tuple[SaladInstance, ...],
        jobs: tuple[SaladQueueJob, ...],
        now: datetime,
        *,
        first_observation: bool = False,
        availability: SaladCpuAvailability | None = None,
    ) -> SaladSessionState:
        old_epochs = {item.instance_id: item for item in previous.epochs}
        running_ids = {
            item.instance_id
            for item in instances
            if item.state.casefold() in _RUNNING_INSTANCE_STATES
        }
        instances_by_id = {item.instance_id: item for item in instances}
        elapsed = previous.running_instance_seconds + sum(
            max(0.0, (now - epoch.running_since).total_seconds())
            for instance_id, epoch in old_epochs.items()
            if instance_id not in running_ids
        )
        epochs = tuple(
            _observed_epoch(
                old_epochs.get(instance_id), instances_by_id[instance_id], now
            )
            for instance_id in sorted(running_ids)
        )
        allocation_seconds = dict(previous.allocation_seconds)
        if previous.start_requested_at is not None:
            for epoch in epochs:
                if (
                    epoch.ready_at is not None
                    and epoch.instance_id not in allocation_seconds
                ):
                    allocation_seconds[epoch.instance_id] = round(
                        max(
                            0.0,
                            (
                                epoch.ready_at - previous.start_requested_at
                            ).total_seconds(),
                        ),
                        6,
                    )
        active = sum(job.status.casefold() in _ACTIVE_JOB_STATES for job in jobs)
        accounted = set(previous.accounted_job_ids)
        compute_seconds = previous.compute_seconds
        completed_jobs = previous.completed_jobs
        observed_activity = tuple(
            timestamp
            for timestamp in (
                *(_provider_time(item.update_time) for item in instances),
                *(_provider_time(item.create_time) for item in jobs),
            )
            if timestamp is not None
        )
        last_activity = (
            max(observed_activity, default=now)
            if first_observation
            else previous.last_activity_at
        )
        for job in jobs:
            if job.status.casefold() in _ACTIVE_JOB_STATES:
                last_activity = now
            if job.job_id in accounted or job.status.casefold() not in {
                "succeeded",
                "failed",
                "cancelled",
            }:
                continue
            accounted.add(job.job_id)
            completed_jobs += 1
            result = _job_result(job)
            if result is not None:
                compute_seconds += max(
                    0.0, (result.finished_at - result.started_at).total_seconds()
                )
                last_activity = max(last_activity, result.finished_at)
        return SaladSessionState(
            billing_month=now.strftime("%Y-%m"),
            desired_replicas=group.replicas,
            ready_replicas=min(4, sum(instance.ready for instance in instances)),
            active_jobs=active,
            completed_jobs=completed_jobs,
            running_instance_seconds=elapsed,
            compute_seconds=compute_seconds,
            last_activity_at=last_activity,
            epochs=epochs,
            accounted_job_ids=tuple(sorted(accounted))[-1000:],
            start_requested_at=previous.start_requested_at,
            allocation_seconds=allocation_seconds,
            stopped_reason=previous.stopped_reason,
            available_batch_nodes=(availability.batch_nodes if availability else None),
            available_on_call_nodes=(
                availability.on_call_nodes if availability else None
            ),
        )

    def _group_payload(self) -> dict[str, object]:
        container: dict[str, object] = {
            "image": self.settings.worker_image,
            "priority": "batch",
            "resources": {
                "cpu": self.settings.cpu,
                "memory": self.settings.memory_mb,
                "storage_amount": self.settings.storage_bytes,
            },
            "image_caching": True,
        }
        if self.settings.source_credential_path is None:
            raise RuntimeError("SALAD_GITHUB_SOURCE_CREDENTIAL_REQUIRED")
        source_token = _raw_credential(self.settings.source_credential_path)
        if not source_token:
            raise RuntimeError("SALAD_GITHUB_SOURCE_CREDENTIAL_EMPTY")
        container["environment_variables"] = {
            "SALAD_GITHUB_SOURCE_REPOSITORY": self.settings.source_repository,
            "SALAD_GITHUB_SOURCE_TOKEN": source_token,
        }
        if self.settings.worker_image.startswith("ghcr.io/"):
            if (
                self.settings.registry_username is None
                or self.settings.registry_credential_path is None
            ):
                raise RuntimeError("SALAD_REGISTRY_CREDENTIAL_REQUIRED")
            registry_token = _registry_credential(
                self.settings.registry_credential_path
            )
            if not registry_token:
                raise RuntimeError("SALAD_REGISTRY_CREDENTIAL_EMPTY")
            container["registry_authentication"] = {
                "basic": {
                    "username": self.settings.registry_username,
                    "password": registry_token,
                }
            }
        return {
            "name": self.settings.group_name,
            "display_name": "Robot cleaner CPU development workers",
            "autostart_policy": False,
            "restart_policy": "always",
            "replicas": 0,
            "container": container,
            "queue_connection": {
                "queue_name": self.settings.queue_name,
                "path": "/execute",
                "port": 8080,
            },
            "startup_probe": {
                "exec": {
                    "command": [
                        "curl",
                        "--fail",
                        "--silent",
                        "http://127.0.0.1:8080/ready",
                    ]
                },
                "initial_delay_seconds": 0,
                "period_seconds": 90,
                "timeout_seconds": 3,
                "failure_threshold": 20,
                "success_threshold": 1,
            },
            "readiness_probe": {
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
                "failure_threshold": 3,
                "success_threshold": 1,
            },
        }


def _job_result(job: SaladQueueJob) -> SaladJobResult | None:
    try:
        if isinstance(job.output, str):
            return SaladJobResult.model_validate_json(job.output)
        if isinstance(job.output, dict):
            return SaladJobResult.model_validate_json(json.dumps(job.output))
    except ValueError:
        return None
    return None


def _registry_credential(path: Path) -> str:
    """Read one raw credential or a supported key from an ignored dotenv file."""
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    if not any("=" in line for line in content.splitlines()):
        return content.strip()
    keys = {"SALAD_GHCR_READ_TOKEN", "GITHUB_API_KEY_PACKAGES_READ_ONLY"}
    for raw_line in content.splitlines():
        line = raw_line.strip().removeprefix("export ").lstrip()
        key, separator, value = line.partition("=")
        if not separator or key.strip() not in keys:
            continue
        checked = value.strip()
        if len(checked) >= 2 and checked[0] == checked[-1] and checked[0] in "'\"":
            checked = checked[1:-1]
        return checked
    return ""


def _raw_credential(path: Path) -> str:
    """Read a dedicated raw credential file without accepting dotenv ambiguity."""
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _empty_state(now: datetime) -> SaladSessionState:
    return SaladSessionState(billing_month=now.strftime("%Y-%m"), last_activity_at=now)


def _provider_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _observed_epoch(
    previous: SaladInstanceEpoch | None, instance: SaladInstance, now: datetime
) -> SaladInstanceEpoch:
    ready_at = _provider_time(instance.update_time) if instance.ready else None
    if previous is None:
        return SaladInstanceEpoch(
            instance_id=instance.instance_id,
            machine_id=instance.machine_id,
            running_since=_provider_time(instance.create_time) or now,
            ready_at=ready_at,
        )
    if previous.ready_at is None and ready_at is not None:
        return previous.model_copy(update={"ready_at": ready_at})
    return previous


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "ensure",
            "rollout-image",
            "start",
            "wait-ready",
            "status",
            "stop",
            "reconcile",
        ),
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-wait", action="store_true")
    arguments = parser.parse_args(argv)
    manager = SaladSessionManager(load_salad_settings())
    if arguments.command == "ensure":
        manager.ensure()
        return 0
    if arguments.command == "rollout-image":
        state = manager.rollout_image(force=arguments.force)
    elif arguments.command == "start":
        state = manager.start()
        if not arguments.no_wait:
            state = manager.wait_ready()
    elif arguments.command == "wait-ready":
        state = manager.wait_ready()
    elif arguments.command == "status":
        state = manager.status()
    elif arguments.command == "stop":
        state = manager.stop(force=arguments.force)
    else:
        state = manager.reconcile()
    payload = state.model_dump(mode="json")
    payload["estimated_cost_usd"] = manager.estimated_cost(state)
    payload["warning"] = payload["estimated_cost_usd"] >= manager.settings.warning_usd
    print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
