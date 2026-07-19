"""Five-second OVH controller for one fixed and four burst CI workers."""

from __future__ import annotations

import json
import os
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.developer_compute.contracts import WorkerRecord, WorkerState
from scripts.developer_compute.github_api import GitHubApiError, GitHubClient, QueuedJob
from scripts.developer_compute.hetzner_api import HetznerClient, HetznerServer
from scripts.developer_compute.scheduler import (
    capacity_decision,
    estimate_worker_cost_eur,
)

Emit = Callable[[str, dict[str, object]], None]


class ControllerSettings(BaseSettings):
    """Explicit deployment settings; secrets remain systemd credential files."""

    model_config = SettingsConfigDict(
        env_prefix="DEVELOPER_COMPUTE_",
        extra="ignore",
        frozen=True,
    )

    repository: str
    credential_directory: Path = Path("/run/credentials/developer-compute-controller")
    state_path: Path = Path("/var/lib/developer-compute-controller/state.json")
    github_credential_name: str = "github-token"
    hetzner_credential_name: str = "hetzner-token"
    ssh_credential_name: str = "ovh-ssh-key"
    ssh_known_hosts_path: Path = Path(
        "/var/lib/developer-compute-controller/known_hosts"
    )
    pool_label: str = "robot-compute"
    fixed_runner_label: str = "robot-compute-fixed"
    worker_name_prefix: str = "robot-compute"
    worker_snapshot: str
    worker_location: str = "nbg1"
    worker_type: str = "cx33"
    worker_ssh_user: str = "robot-worker"
    ssh_key_ids: tuple[int, ...]
    firewall_ids: tuple[int, ...]
    placement_group_id: int | None = None
    maximum_burst_workers: int = Field(default=4, ge=0, le=4)
    hourly_rate_eur: float = Field(default=0.017712, gt=0.0)
    monthly_warning_eur: float = Field(default=15.0, gt=0.0)
    monthly_stop_eur: float = Field(default=25.0, gt=0.0)
    dry_run: bool = False

    @property
    def github_token_path(self) -> Path:
        return self.credential_directory / self.github_credential_name

    @property
    def hetzner_token_path(self) -> Path:
        return self.credential_directory / self.hetzner_credential_name

    @property
    def ssh_private_key_path(self) -> Path:
        return self.credential_directory / self.ssh_credential_name


class ControllerState(BaseModel):
    """Crash-safe lifecycle and realized-cost state."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = Field(
        default="controller-state-v1", pattern=r"^controller-state-v1$"
    )
    billing_month: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}$")
    realized_cost_eur: float = Field(default=0.0, ge=0.0)
    workers: tuple[WorkerRecord, ...] = ()


class StateStore:
    """Atomic root-readable state store with no embedded credentials."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, now: datetime) -> ControllerState:
        month = now.strftime("%Y-%m")
        if not self.path.exists():
            return ControllerState(billing_month=month)
        state = ControllerState.model_validate_json(
            self.path.read_text(encoding="utf-8")
        )
        if state.billing_month != month:
            return ControllerState(billing_month=month, workers=state.workers)
        return state

    def save(self, state: ControllerState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=self.path.parent,
            prefix=f".{self.path.name}.",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(state.model_dump_json(indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o600)
        temporary.replace(self.path)


class WorkerExecutor:
    """Private-network SSH boundary for per-job JIT assignment and cleanup."""

    def __init__(
        self,
        *,
        ssh_user: str,
        identity_path: Path,
        known_hosts_path: Path,
    ) -> None:
        self.ssh_user = ssh_user
        self.identity_path = identity_path
        self.known_hosts_path = known_hosts_path

    def assign(self, address: str, encoded_jit_config: str) -> None:
        """Send short-lived JIT material on stdin, never argv or environment."""
        subprocess.run(
            self._command(address, "assign"),
            input=encoded_jit_config,
            text=True,
            check=True,
            capture_output=True,
            timeout=30,
        )

    def heartbeat(self, address: str) -> bool:
        result = subprocess.run(
            self._command(address, "heartbeat"),
            check=False,
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0

    def _command(self, address: str, operation: str) -> tuple[str, ...]:
        return (
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            f"UserKnownHostsFile={self.known_hosts_path}",
            "-i",
            str(self.identity_path),
            f"{self.ssh_user}@{address}",
            "sudo",
            "/usr/local/lib/robot-compute/worker-control",
            operation,
        )


class ComputeController:
    """Reconcile GitHub queue demand with fixed and bounded burst capacity."""

    def __init__(
        self,
        settings: ControllerSettings,
        *,
        github: GitHubClient | None = None,
        hetzner: HetznerClient | None = None,
        executor: WorkerExecutor | None = None,
        store: StateStore | None = None,
        emit: Emit | None = None,
    ) -> None:
        self.settings = settings
        self.github = github or GitHubClient(
            repository=settings.repository,
            token_path=settings.github_token_path,
        )
        self.hetzner = hetzner or HetznerClient(token_path=settings.hetzner_token_path)
        self.executor = executor or WorkerExecutor(
            ssh_user=settings.worker_ssh_user,
            identity_path=settings.ssh_private_key_path,
            known_hosts_path=settings.ssh_known_hosts_path,
        )
        self.store = store or StateStore(settings.state_path)
        self.emit = emit or _emit_json

    def reconcile_once(self, now: datetime | None = None) -> ControllerState:
        """Perform one idempotent observation/assignment/capacity transaction."""
        timestamp = now or datetime.now(tz=UTC)
        state = self.store.load(timestamp)
        jobs = self.github.queued_jobs(self.settings.pool_label)
        runners = self.github.repository_runners()
        servers = self.hetzner.list_workers("owner=robot-cleaner")
        workers = self._synchronize(state.workers, servers, timestamp)
        workers = self._release_completed(workers, timestamp)
        workers = self._refresh_heartbeats(workers, timestamp)
        workers, jobs = self._assign_idle(workers, jobs, timestamp)
        fixed_available = any(
            self.settings.fixed_runner_label in runner.labels
            and runner.status == "online"
            and not runner.busy
            for runner in runners
        )
        busy_burst = sum(worker.state is WorkerState.BUSY for worker in workers)
        decision = capacity_decision(
            queued_jobs=busy_burst + len(jobs),
            fixed_worker_available=fixed_available,
            workers=workers,
            now=timestamp,
            max_burst_workers=self.settings.maximum_burst_workers,
            hourly_rate_eur=self.settings.hourly_rate_eur,
            spent_this_month_eur=state.realized_cost_eur,
            monthly_stop_eur=self.settings.monthly_stop_eur,
        )
        self.emit(
            "capacity_decision",
            {
                "queued_jobs": len(jobs),
                "fixed_available": fixed_available,
                "desired_burst": decision.desired_burst,
                "create_count": decision.create_count,
                "delete_count": len(decision.delete_provider_ids),
                "estimated_monthly_cost_eur": decision.estimated_monthly_cost_eur,
                "reason": decision.reason,
                "dry_run": self.settings.dry_run,
            },
        )
        realized = state.realized_cost_eur
        if not self.settings.dry_run:
            workers, realized = self._delete_workers(
                workers,
                decision.delete_provider_ids,
                realized,
                timestamp,
            )
            workers = self._create_workers(workers, decision.create_count, timestamp)
        if decision.estimated_monthly_cost_eur >= self.settings.monthly_warning_eur:
            self.emit(
                "monthly_spend_warning",
                {"estimated_monthly_cost_eur": decision.estimated_monthly_cost_eur},
            )
        updated = ControllerState(
            billing_month=timestamp.strftime("%Y-%m"),
            realized_cost_eur=round(realized, 6),
            workers=tuple(sorted(workers, key=lambda item: item.provider_id)),
        )
        if not self.settings.dry_run:
            self.store.save(updated)
        return updated

    def _synchronize(
        self,
        records: tuple[WorkerRecord, ...],
        servers: tuple[HetznerServer, ...],
        now: datetime,
    ) -> tuple[WorkerRecord, ...]:
        previous = {record.provider_id: record for record in records}
        synchronized: list[WorkerRecord] = []
        for server in servers:
            if server.labels.get("owner") != "robot-cleaner":
                continue
            record = previous.get(server.server_id)
            if record is None:
                created = _parse_time(server.created_at)
                synchronized.append(
                    WorkerRecord(
                        provider_id=server.server_id,
                        name=server.name,
                        profile=server.labels.get("profile", self.settings.worker_type),
                        state=WorkerState.PROVISIONING,
                        created_at=created,
                        billing_epoch=created,
                        last_heartbeat=created,
                        public_ipv4=server.public_ipv4,
                    )
                )
                continue
            state = record.state
            failure_code = record.failure_code
            if server.status == "running" and state is WorkerState.PROVISIONING:
                state = WorkerState.IDLE
            elif server.status not in {"running", "initializing", "starting"}:
                state = WorkerState.FAILED
                failure_code = "HETZNER_SERVER_UNHEALTHY"
            if (
                state is WorkerState.PROVISIONING
                and now - record.created_at > timedelta(minutes=5)
            ):
                state = WorkerState.FAILED
                failure_code = "WORKER_BOOTSTRAP_TIMEOUT"
            synchronized.append(
                record.model_copy(
                    update={
                        "state": state,
                        "failure_code": failure_code,
                        "public_ipv4": server.public_ipv4,
                    }
                )
            )
        return tuple(synchronized)

    def _release_completed(
        self, workers: tuple[WorkerRecord, ...], now: datetime
    ) -> tuple[WorkerRecord, ...]:
        released: list[WorkerRecord] = []
        for worker in workers:
            if (
                worker.state is not WorkerState.BUSY
                or worker.current_request_id is None
            ):
                released.append(worker)
                continue
            status = self.github.job_status(int(worker.current_request_id))
            if status.status != "completed":
                released.append(worker)
                continue
            released.append(
                worker.model_copy(
                    update={
                        "state": WorkerState.IDLE,
                        "current_request_id": None,
                        "completed_jobs": worker.completed_jobs + 1,
                        "last_heartbeat": now,
                    }
                )
            )
            self.emit(
                "worker_job_completed",
                {
                    "provider_id": worker.provider_id,
                    "job_id": status.job_id,
                    "conclusion": status.conclusion,
                },
            )
        return tuple(released)

    def _refresh_heartbeats(
        self, workers: tuple[WorkerRecord, ...], now: datetime
    ) -> tuple[WorkerRecord, ...]:
        refreshed: list[WorkerRecord] = []
        for worker in workers:
            if (
                worker.state
                in {WorkerState.PROVISIONING, WorkerState.DELETING, WorkerState.FAILED}
                or worker.public_ipv4 is None
                or now - worker.last_heartbeat < timedelta(minutes=1)
            ):
                refreshed.append(worker)
                continue
            if self.settings.dry_run or self.executor.heartbeat(worker.public_ipv4):
                refreshed.append(worker.model_copy(update={"last_heartbeat": now}))
            elif now - worker.last_heartbeat >= timedelta(minutes=3):
                refreshed.append(
                    worker.model_copy(
                        update={
                            "state": WorkerState.FAILED,
                            "failure_code": "WORKER_HEARTBEAT_STALE",
                        }
                    )
                )
            else:
                refreshed.append(worker)
        return tuple(refreshed)

    def _assign_idle(
        self,
        workers: tuple[WorkerRecord, ...],
        jobs: tuple[QueuedJob, ...],
        now: datetime,
    ) -> tuple[tuple[WorkerRecord, ...], tuple[QueuedJob, ...]]:
        assigned_ids = {
            int(worker.current_request_id)
            for worker in workers
            if worker.current_request_id is not None
        }
        remaining = [job for job in jobs if job.job_id not in assigned_ids]
        updated: list[WorkerRecord] = []
        for worker in workers:
            if (
                worker.state is not WorkerState.IDLE
                or worker.public_ipv4 is None
                or not remaining
            ):
                updated.append(worker)
                continue
            job = remaining.pop(0)
            if not self.settings.dry_run:
                jit_config = self.github.generate_jit_config(
                    name=f"{worker.name}-job-{job.job_id}",
                    labels=tuple(sorted(set(job.labels) | {self.settings.pool_label})),
                )
                self.executor.assign(worker.public_ipv4, jit_config)
            updated.append(
                worker.model_copy(
                    update={
                        "state": WorkerState.BUSY,
                        "current_request_id": str(job.job_id),
                        "last_heartbeat": now,
                    }
                )
            )
            self.emit(
                "worker_job_assigned",
                {"provider_id": worker.provider_id, "job_id": job.job_id},
            )
        return tuple(updated), tuple(remaining)

    def _delete_workers(
        self,
        workers: tuple[WorkerRecord, ...],
        provider_ids: tuple[int, ...],
        realized_cost: float,
        now: datetime,
    ) -> tuple[tuple[WorkerRecord, ...], float]:
        selected = set(provider_ids)
        retained: list[WorkerRecord] = []
        for worker in workers:
            if worker.provider_id not in selected:
                retained.append(worker)
                continue
            self.hetzner.delete_worker(worker.provider_id)
            realized_cost += estimate_worker_cost_eur(
                worker, now, self.settings.hourly_rate_eur
            )
            self.emit("worker_deleted", {"provider_id": worker.provider_id})
        return tuple(retained), realized_cost

    def _create_workers(
        self,
        workers: tuple[WorkerRecord, ...],
        create_count: int,
        now: datetime,
    ) -> tuple[WorkerRecord, ...]:
        created = list(workers)
        for _ in range(create_count):
            name = (
                f"{self.settings.worker_name_prefix}-{now:%y%m%d%H%M}-{uuid4().hex[:6]}"
            )
            server = self.hetzner.create_worker(
                name=name,
                image=self.settings.worker_snapshot,
                location=self.settings.worker_location,
                server_type=self.settings.worker_type,
                user_data=_cloud_init(),
                ssh_key_ids=self.settings.ssh_key_ids,
                firewall_ids=self.settings.firewall_ids,
                placement_group_id=self.settings.placement_group_id,
                labels={
                    "owner": "robot-cleaner",
                    "profile": self.settings.worker_type,
                    "controller": "ovh",
                },
            )
            created.append(
                WorkerRecord(
                    provider_id=server.server_id,
                    name=server.name,
                    profile=self.settings.worker_type,
                    state=WorkerState.PROVISIONING,
                    created_at=now,
                    billing_epoch=now,
                    last_heartbeat=now,
                    public_ipv4=server.public_ipv4,
                )
            )
            self.emit("worker_created", {"provider_id": server.server_id})
        return tuple(created)


def run_controller(settings: ControllerSettings) -> None:
    """Run forever, honoring GitHub rate limits and retry instructions."""
    controller = ComputeController(settings)
    while True:
        wait_seconds = 5.0
        try:
            controller.reconcile_once()
            wait_seconds = controller.github.rate_limit.poll_seconds
        except GitHubApiError as error:
            controller.emit(
                "github_reconciliation_failed",
                {"code": error.code, "status": error.status},
            )
            if error.code == "GITHUB_AUTH_REJECTED":
                raise
            wait_seconds = float(error.retry_after or 60)
        time.sleep(wait_seconds)


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _cloud_init() -> str:
    return """#cloud-config
package_update: false
runcmd:
  - [systemctl, enable, --now, robot-compute-worker.service]
"""


def _emit_json(event: str, fields: dict[str, object]) -> None:
    print(json.dumps({"event": event, **fields}, sort_keys=True), flush=True)
