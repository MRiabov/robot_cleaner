from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.developer_compute.contracts import WorkerRecord, WorkerState
from scripts.developer_compute.controller import (
    ComputeController,
    ControllerSettings,
    ControllerState,
    StateStore,
)
from scripts.developer_compute.github_api import JobStatus, QueuedJob, RepositoryRunner
from scripts.developer_compute.hetzner_api import HetznerServer

NOW = datetime(2026, 7, 19, 12, tzinfo=UTC)


class FakeGitHub:
    def __init__(self, queued: int, *, fixed_available: bool = False) -> None:
        self.jobs = tuple(
            QueuedJob(
                job_id=index,
                run_id=1,
                name=f"job-{index}",
                labels=("robot-compute", "general-tests"),
                status="queued",
                created_at=f"2026-07-19T12:00:{index:02d}Z",
            )
            for index in range(1, queued + 1)
        )
        self.fixed_available = fixed_available
        self.generated: list[int] = []
        self.completed: set[int] = set()

    def queued_jobs(self, required_label: str) -> tuple[QueuedJob, ...]:
        assert required_label == "robot-compute"
        return tuple(job for job in self.jobs if job.job_id not in self.completed)

    def repository_runners(self) -> tuple[RepositoryRunner, ...]:
        if not self.fixed_available:
            return ()
        return (
            RepositoryRunner(
                runner_id=1,
                name="ovh",
                status="online",
                busy=False,
                labels=("robot-compute-fixed",),
            ),
        )

    def generate_jit_config(self, *, name: str, labels: tuple[str, ...]) -> str:
        job_id = int(name.rsplit("-", 1)[1])
        self.generated.append(job_id)
        assert "robot-compute" in labels
        return f"jit-{job_id}"

    def job_status(self, job_id: int) -> JobStatus:
        return JobStatus(
            job_id=job_id,
            status="completed" if job_id in self.completed else "in_progress",
            conclusion="success" if job_id in self.completed else None,
        )


class FakeHetzner:
    def __init__(self, servers: tuple[HetznerServer, ...] = ()) -> None:
        self.servers = list(servers)
        self.created = 0
        self.deleted: list[int] = []

    def list_workers(self, label_selector: str) -> tuple[HetznerServer, ...]:
        assert label_selector == "owner=robot-cleaner"
        return tuple(self.servers)

    def create_worker(self, **fields: object) -> HetznerServer:
        self.created += 1
        server_id = 100 + self.created
        server = HetznerServer(
            server_id=server_id,
            name=str(fields["name"]),
            status="initializing",
            public_ipv4=f"192.0.2.{server_id}",
            created_at="2026-07-19T12:00:00Z",
            labels=dict(fields["labels"]),  # type: ignore[arg-type]
        )
        self.servers.append(server)
        return server

    def delete_worker(self, server_id: int) -> None:
        self.deleted.append(server_id)
        self.servers = [item for item in self.servers if item.server_id != server_id]


class FakeExecutor:
    def __init__(self) -> None:
        self.assignments: list[tuple[str, str]] = []

    def assign(self, address: str, encoded_jit_config: str) -> None:
        self.assignments.append((address, encoded_jit_config))

    def heartbeat(self, address: str) -> bool:
        del address
        return True


def settings(tmp_path: Path, *, dry_run: bool = False) -> ControllerSettings:
    return ControllerSettings(
        repository="owner/repository",
        state_path=tmp_path / "state.json",
        worker_snapshot="snapshot-1",
        ssh_key_ids=(1,),
        firewall_ids=(2,),
        dry_run=dry_run,
        _env_file=None,
    )


def server(server_id: int) -> HetznerServer:
    return HetznerServer(
        server_id=server_id,
        name=f"robot-compute-{server_id}",
        status="running",
        public_ipv4=f"192.0.2.{server_id}",
        created_at="2026-07-19T11:30:00Z",
        labels={"owner": "robot-cleaner", "profile": "cx33"},
    )


def record(server_id: int, state: WorkerState = WorkerState.IDLE) -> WorkerRecord:
    return WorkerRecord(
        provider_id=server_id,
        name=f"robot-compute-{server_id}",
        profile="cx33",
        state=state,
        created_at=NOW - timedelta(minutes=30),
        billing_epoch=NOW - timedelta(minutes=30),
        last_heartbeat=NOW,
        public_ipv4=f"192.0.2.{server_id}",
    )


def test_controller_enforces_one_fixed_plus_four_burst_slots(tmp_path: Path) -> None:
    github = FakeGitHub(queued=20, fixed_available=True)
    hetzner = FakeHetzner()
    controller = ComputeController(
        settings(tmp_path),
        github=github,  # type: ignore[arg-type]
        hetzner=hetzner,  # type: ignore[arg-type]
        executor=FakeExecutor(),  # type: ignore[arg-type]
    )

    state = controller.reconcile_once(NOW)

    assert hetzner.created == 4
    assert len(state.workers) == 4


def test_controller_assigns_each_job_once_and_reuses_completed_worker(
    tmp_path: Path,
) -> None:
    github = FakeGitHub(queued=2)
    hetzner = FakeHetzner((server(10), server(11)))
    executor = FakeExecutor()
    store = StateStore(tmp_path / "state.json")
    store.save(
        ControllerState(
            billing_month="2026-07",
            workers=(record(10), record(11)),
        )
    )
    controller = ComputeController(
        settings(tmp_path),
        github=github,  # type: ignore[arg-type]
        hetzner=hetzner,  # type: ignore[arg-type]
        executor=executor,  # type: ignore[arg-type]
        store=store,
    )

    first = controller.reconcile_once(NOW)
    second = controller.reconcile_once(NOW + timedelta(seconds=5))

    assert github.generated == [1, 2]
    assert executor.assignments == [("192.0.2.10", "jit-1"), ("192.0.2.11", "jit-2")]
    assert {item.current_request_id for item in first.workers} == {"1", "2"}
    assert {item.current_request_id for item in second.workers} == {"1", "2"}

    github.completed.add(1)
    third = controller.reconcile_once(NOW + timedelta(seconds=10))
    reused = next(item for item in third.workers if item.provider_id == 10)
    assert reused.completed_jobs == 1


def test_dry_run_observes_without_creating_or_persisting(tmp_path: Path) -> None:
    github = FakeGitHub(queued=4)
    hetzner = FakeHetzner()
    controller = ComputeController(
        settings(tmp_path, dry_run=True),
        github=github,  # type: ignore[arg-type]
        hetzner=hetzner,  # type: ignore[arg-type]
        executor=FakeExecutor(),  # type: ignore[arg-type]
    )

    state = controller.reconcile_once(NOW)

    assert state.workers == ()
    assert hetzner.created == 0
    assert not (tmp_path / "state.json").exists()
