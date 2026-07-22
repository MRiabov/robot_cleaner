import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.development.compute.salad_api import (
    SaladApiError,
    SaladContainerGroup,
    SaladCpuAvailability,
    SaladInstance,
    SaladQueueJob,
    SaladRateLimit,
)
from scripts.development.compute.salad_contracts import (
    SaladJobResult,
    SaladJobStatus,
    SaladSessionState,
)
from scripts.development.compute.salad_session import (
    SaladSessionManager,
    SaladSettings,
    SaladStateStore,
    _default_state_path,
    load_salad_settings,
)


class _Client:
    def __init__(self) -> None:
        self.replicas = 0
        self.instances_value: tuple[SaladInstance, ...] = ()
        self.jobs_value: tuple[SaladQueueJob, ...] = ()
        self.updates: list[int] = []
        self.lifecycle: list[str] = []
        self.image = "ghcr.io/robot/worker@sha256:old"
        self.version = 1
        self.container_updates: list[dict[str, object]] = []
        self.cancelled_jobs: list[str] = []

    def cpu_availability(
        self, *, cpu: int, memory_mb: int, storage_bytes: int
    ) -> SaladCpuAvailability:
        assert (cpu, memory_mb, storage_bytes) == (8, 16_384, 25 * 1024**3)
        return SaladCpuAvailability(batch_nodes=7, on_call_nodes=11)

    def get_queue(self, _name: str) -> dict[str, object]:
        return {"name": "queue"}

    def get_container_group(self, name: str) -> SaladContainerGroup:
        status = "running" if self.replicas else "stopped"
        return SaladContainerGroup(
            name, status, self.replicas, 0, False, self.version, self.image
        )

    def instances(self, _name: str) -> tuple[SaladInstance, ...]:
        return self.instances_value

    def queue_jobs(self, _name: str) -> tuple[SaladQueueJob, ...]:
        return self.jobs_value

    def queue_job(self, _name: str, job_id: str) -> SaladQueueJob:
        return next(job for job in self.jobs_value if job.job_id == job_id)

    def cancel_job(self, _name: str, job_id: str) -> SaladQueueJob:
        self.cancelled_jobs.append(job_id)
        current = self.queue_job(_name, job_id)
        cancelled = SaladQueueJob(
            current.job_id,
            "cancelled",
            current.create_time,
            current.update_time,
            current.output,
            current.expires_at,
        )
        self.jobs_value = tuple(
            cancelled if job.job_id == job_id else job for job in self.jobs_value
        )
        return cancelled

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        self.replicas = replicas
        self.updates.append(replicas)
        return SaladContainerGroup(name, "running", replicas, 0, False)

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        self.container_updates.append(container)
        self.replicas = replicas
        self.image = str(container["image"])
        self.version += 1
        self.instances_value = (
            SaladInstance(
                "instance-new",
                "machine-new",
                "running",
                True,
                "",
                version=self.version,
            ),
        )
        return self.get_container_group(name)

    def start_container_group(self, _name: str) -> None:
        self.lifecycle.append("start")

    def stop_container_group(self, _name: str) -> None:
        self.lifecycle.append("stop")


class _AbsentClient(_Client):
    def get_container_group(self, _name: str) -> SaladContainerGroup:
        raise SaladApiError("SALAD_RESOURCE_NOT_FOUND", status=404)

    def queue_jobs(self, _name: str) -> tuple[SaladQueueJob, ...]:
        raise AssertionError("absent group must not query an absent queue")


class _StartFailureClient(_Client):
    def start_container_group(self, _name: str) -> None:
        raise SaladApiError("SALAD_API_FAILED", status=500)


class _RollingClient(_Client):
    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        group = super().update_container_group(
            name, container=container, replicas=replicas
        )
        self.instances_value += (
            SaladInstance(
                "instance-obsolete",
                "machine-obsolete",
                "running",
                True,
                "",
                version=group.version - 1,
            ),
        )
        return group


class _WarmClient(_Client):
    def __init__(self) -> None:
        super().__init__()
        self.replicas = 4
        self.instances_value = (
            SaladInstance(
                "instance-obsolete",
                "machine-obsolete",
                "running",
                True,
                "",
                version=self.version,
            ),
        )
        self.events: list[str] = []

    def stop_container_group(self, name: str) -> None:
        self.events.append("stop")
        super().stop_container_group(name)

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        if replicas == 0:
            self.events.append("drain")
            self.instances_value = ()
        return super().update_replicas(name, replicas)

    def update_container_group(
        self, name: str, *, container: dict[str, object], replicas: int
    ) -> SaladContainerGroup:
        self.events.append("configure")
        return super().update_container_group(
            name, container=container, replicas=replicas
        )

    def start_container_group(self, name: str) -> None:
        self.events.append("start")
        super().start_container_group(name)


class _CreateRaceClient(_Client):
    def __init__(self) -> None:
        super().__init__()
        self.exists = False
        self.scale_attempts = 0
        self.rate_limit = SaladRateLimit()

    def get_container_group(self, name: str) -> SaladContainerGroup:
        if not self.exists:
            raise SaladApiError("SALAD_RESOURCE_NOT_FOUND", status=404)
        return super().get_container_group(name)

    def create_container_group(self, payload: dict[str, object]) -> SaladContainerGroup:
        self.exists = True
        return super().get_container_group(str(payload["name"]))

    def update_replicas(self, name: str, replicas: int) -> SaladContainerGroup:
        self.scale_attempts += 1
        if self.scale_attempts == 1:
            raise SaladApiError("SALAD_API_FAILED", status=400)
        return super().update_replicas(name, replicas)


def _manager(tmp_path: Path, client: _Client) -> SaladSessionManager:
    settings = SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="ghcr.io/robot/worker@sha256:" + "a" * 64,
        credential_path=tmp_path / "credential",
        state_path=tmp_path / "state.json",
    )
    return SaladSessionManager(
        settings,
        client=client,  # type: ignore[arg-type]
        store=SaladStateStore(settings.state_path),
    )


def _rollout_manager(tmp_path: Path, client: _Client) -> SaladSessionManager:
    source_credential = tmp_path / "github-source-token"
    source_credential.write_text("repository-read-token\n", encoding="utf-8")
    settings = SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="example.invalid/robot/worker@sha256:" + "a" * 64,
        source_credential_path=source_credential,
        credential_path=tmp_path / "credential",
        state_path=tmp_path / "state.json",
    )
    return SaladSessionManager(
        settings,
        client=client,  # type: ignore[arg-type]
        store=SaladStateStore(settings.state_path),
    )


def test_settings_load_from_primary_checkout_dotenv(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    subprocess.run(("git", "init", "-q"), cwd=repository, check=True)
    (repository / ".env").write_text(
        "SALAD_ORGANIZATION=robot-cleaner\n"
        "SALAD_PROJECT=default\n"
        "SALAD_REGISTRY_USERNAME=reader\n"
        "GITHUB_API_KEY_PACKAGES_READ_ONLY=package-reader\n"
        "SALAD_WORKER_IMAGE=ghcr.io/robot/worker@sha256:" + "a" * 64 + "\n",
        encoding="utf-8",
    )

    settings = load_salad_settings(repository)

    assert settings.organization == "robot-cleaner"
    assert settings.project == "default"
    assert settings.group_name == "robot-compute-cpu-v3"
    assert settings.queue_name == "robot-compute-cpu"
    assert settings.registry_credential_path == repository / ".env"


def test_salad_session_only_scales_up_on_explicit_start(tmp_path: Path) -> None:
    client = _Client()
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 10, tzinfo=UTC)

    status = manager.status(now)
    started = manager.start(now)

    assert status.desired_replicas == 0
    assert status.available_batch_nodes == 7
    assert started.desired_replicas == 4
    assert client.updates == [4]
    assert client.lifecycle == ["start"]


def test_salad_session_retries_scale_during_new_group_consistency_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _CreateRaceClient()
    manager = _manager(tmp_path, client)
    source_credential = tmp_path / "github-source-token"
    source_credential.write_text("repository-read-token\n", encoding="utf-8")
    manager.settings = manager.settings.model_copy(
        update={
            "source_credential_path": source_credential,
            "worker_image": "example.invalid/robot/worker@sha256:" + "a" * 64,
        }
    )
    monkeypatch.setattr(
        "scripts.development.compute.salad_session.time.sleep", lambda _: None
    )

    state = manager.start(datetime(2026, 7, 19, 10, tzinfo=UTC))

    assert state.desired_replicas == 4
    assert client.scale_attempts == 2
    assert client.lifecycle == ["start"]


def test_salad_session_rolls_back_replicas_when_start_action_fails(
    tmp_path: Path,
) -> None:
    client = _StartFailureClient()
    manager = _manager(tmp_path, client)

    with pytest.raises(SaladApiError, match="SALAD_API_FAILED"):
        manager.start(datetime(2026, 7, 19, 10, tzinfo=UTC))

    assert client.replicas == 0
    assert client.updates == [4, 0]


def test_salad_session_reuses_running_group_without_restarting_it(
    tmp_path: Path,
) -> None:
    client = _Client()
    client.replicas = 3
    manager = _manager(tmp_path, client)

    state = manager.start(datetime(2026, 7, 19, 10, tzinfo=UTC))

    assert state.desired_replicas == 4
    assert client.updates == [4]
    assert client.lifecycle == []


def test_salad_session_rolls_out_image_with_registry_authentication(
    tmp_path: Path,
) -> None:
    credential = tmp_path / "ghcr-read-token"
    credential.write_text("read-token\n", encoding="utf-8")
    source_credential = tmp_path / "github-source-token"
    source_credential.write_text("repository-read-token\n", encoding="utf-8")
    settings = SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="ghcr.io/robot/worker@sha256:" + "b" * 64,
        registry_username="robot-reader",
        registry_credential_path=credential,
        source_credential_path=source_credential,
        credential_path=tmp_path / "credential",
        state_path=tmp_path / "state.json",
    )
    client = _Client()
    manager = SaladSessionManager(
        settings,
        client=client,  # type: ignore[arg-type]
        store=SaladStateStore(settings.state_path),
    )

    state = manager.rollout_image(timeout_seconds=0)

    assert state.desired_replicas == 4
    assert client.container_updates[0]["registry_authentication"] == {
        "basic": {"username": "robot-reader", "password": "read-token"}
    }
    assert client.container_updates[0]["environment_variables"] == {
        "SALAD_GITHUB_SOURCE_REPOSITORY": "https://github.com/MRiabov/robot_cleaner.git",
        "SALAD_GITHUB_SOURCE_TOKEN": "repository-read-token",
    }


def test_salad_rollout_reuses_matching_ready_image_without_lifecycle_mutation(
    tmp_path: Path,
) -> None:
    client = _Client()
    manager = _rollout_manager(tmp_path, client)
    client.replicas = manager.settings.replicas
    client.image = manager.settings.worker_image
    client.instances_value = (
        SaladInstance(
            "instance-current",
            "machine-current",
            "running",
            True,
            "",
            version=client.version,
        ),
    )
    client.jobs_value = (SaladQueueJob("job-running", "running", "", ""),)

    state = manager.rollout_image(timeout_seconds=0)

    assert state.ready_replicas == 1
    assert state.active_jobs == 1
    assert client.container_updates == []
    assert client.lifecycle == []
    assert client.updates == []


def test_salad_rollout_does_not_release_queue_to_obsolete_ready_worker(
    tmp_path: Path,
) -> None:
    client = _RollingClient()
    manager = _rollout_manager(tmp_path, client)

    with pytest.raises(TimeoutError, match="SALAD_IMAGE_ROLLOUT_TIMEOUT"):
        manager.rollout_image(timeout_seconds=0)


def test_salad_rollout_drains_obsolete_consumers_before_configuring_and_starting(
    tmp_path: Path,
) -> None:
    client = _WarmClient()
    manager = _rollout_manager(tmp_path, client)

    state = manager.rollout_image(timeout_seconds=0)

    assert state.desired_replicas == 4
    assert client.events == ["stop", "drain", "configure", "start"]


def test_salad_forced_rollout_refreshes_matching_image_credentials(
    tmp_path: Path,
) -> None:
    client = _WarmClient()
    manager = _rollout_manager(tmp_path, client)
    client.image = manager.settings.worker_image

    state = manager.rollout_image(timeout_seconds=0, force=True)

    assert state.desired_replicas == 4
    assert client.events == ["stop", "drain", "configure", "start"]


def test_salad_group_creation_places_batch_priority_on_container(
    tmp_path: Path,
) -> None:
    source_credential = tmp_path / "github-source-token"
    source_credential.write_text("repository-read-token\n", encoding="utf-8")
    settings = SaladSettings(
        organization="robot-cleaner",
        project="ci",
        worker_image="example.invalid/robot/worker@sha256:" + "b" * 64,
        source_credential_path=source_credential,
        credential_path=tmp_path / "credential",
        state_path=tmp_path / "state.json",
    )
    manager = SaladSessionManager(
        settings,
        client=_Client(),  # type: ignore[arg-type]
        store=SaladStateStore(settings.state_path),
    )

    payload = manager._group_payload()
    container = payload["container"]

    assert "priority" not in payload
    assert isinstance(container, dict)
    assert container["priority"] == "batch"

    assert payload["startup_probe"]["exec"]["command"][-1].endswith("/live")
    assert payload["liveness_probe"]["exec"]["command"][-1].endswith("/live")
    assert payload["readiness_probe"]["exec"]["command"][-1].endswith("/ready")


def test_salad_session_releases_work_when_first_worker_is_ready(
    tmp_path: Path,
) -> None:
    client = _Client()
    client.replicas = 4
    client.instances_value = (
        SaladInstance("instance-1", "machine-1", "running", True, ""),
    )
    manager = _manager(tmp_path, client)

    state = manager.wait_ready(timeout_seconds=0)

    assert state.desired_replicas == 4
    assert state.ready_replicas == 1


def test_salad_session_status_reports_zero_when_not_provisioned(tmp_path: Path) -> None:
    manager = _manager(tmp_path, _AbsentClient())
    now = datetime(2026, 7, 19, 10, tzinfo=UTC)

    status = manager.status(now)

    assert status.desired_replicas == 0
    assert status.ready_replicas == 0
    assert status.active_jobs == 0
    assert status.last_activity_at == now


def test_salad_local_state_is_shared_outside_the_worktree(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))

    assert _default_state_path() == tmp_path / "robot-cleaner" / "salad-session.json"


def test_salad_session_refuses_stop_with_active_job(tmp_path: Path) -> None:
    client = _Client()
    client.replicas = 4
    client.jobs_value = (
        SaladQueueJob(
            "job-1",
            "running",
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:01:00Z",
        ),
    )
    manager = _manager(tmp_path, client)

    with pytest.raises(RuntimeError, match="SALAD_SESSION_HAS_ACTIVE_JOBS"):
        manager.stop()

    assert client.updates == []
    assert client.lifecycle == []


def test_salad_session_stops_after_twenty_five_idle_minutes(tmp_path: Path) -> None:
    client = _Client()
    client.replicas = 4
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 12, tzinfo=UTC)
    manager.store.save(
        SaladSessionState(
            billing_month="2026-07",
            desired_replicas=4,
            last_activity_at=now - timedelta(minutes=25),
        )
    )

    state = manager.reconcile(now)

    assert state.desired_replicas == 0
    assert state.stopped_reason == "idle-timeout"
    assert client.updates == [0]
    assert client.lifecycle == ["stop"]


def test_salad_session_remains_running_before_idle_timeout(tmp_path: Path) -> None:
    client = _Client()
    client.replicas = 4
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 12, tzinfo=UTC)
    manager.store.save(
        SaladSessionState(
            billing_month="2026-07",
            desired_replicas=4,
            last_activity_at=now - timedelta(minutes=24, seconds=59),
        )
    )

    state = manager.reconcile(now)

    assert state.desired_replicas == 4
    assert client.updates == []
    assert client.lifecycle == []


@pytest.mark.parametrize("job_status", ["pending", "running"])
def test_salad_session_idle_timeout_never_stops_outstanding_job(
    tmp_path: Path, job_status: str
) -> None:
    client = _Client()
    client.replicas = 4
    client.jobs_value = (
        SaladQueueJob(
            "job-1",
            job_status,
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:01:00Z",
        ),
    )
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 12, tzinfo=UTC)
    manager.store.save(
        SaladSessionState(
            billing_month="2026-07",
            desired_replicas=4,
            last_activity_at=now - timedelta(hours=1),
        )
    )

    state = manager.reconcile(now)

    assert state.desired_replicas == 4
    assert state.active_jobs == 1
    assert state.last_activity_at == now
    assert client.updates == []
    assert client.lifecycle == []


def test_salad_session_reconciler_terminalizes_only_expired_active_jobs(
    tmp_path: Path,
) -> None:
    client = _Client()
    client.replicas = 4
    client.jobs_value = (
        SaladQueueJob(
            "expired-running",
            "running",
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:01:00Z",
            expires_at="2026-07-19T11:59:59Z",
        ),
        SaladQueueJob(
            "valid-running",
            "running",
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:01:00Z",
            expires_at="2026-07-19T12:00:01Z",
        ),
        SaladQueueJob(
            "missing-expiry",
            "pending",
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:01:00Z",
        ),
    )
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 12, tzinfo=UTC)

    state = manager.reconcile(now)

    assert client.cancelled_jobs == ["expired-running"]
    assert state.active_jobs == 2
    assert client.updates == []
    assert client.lifecycle == []


def test_salad_session_accounts_instance_and_compute_seconds_once(
    tmp_path: Path,
) -> None:
    client = _Client()
    client.replicas = 4
    manager = _manager(tmp_path, client)
    started = datetime(2026, 7, 19, 10, tzinfo=UTC)
    client.instances_value = (
        SaladInstance("instance-1", "machine-1", "running", True, ""),
    )
    manager.status(started)
    result = SaladJobResult(
        request_id="salad-job-0001",
        status=SaladJobStatus.SUCCEEDED,
        exit_code=0,
        started_at=started,
        finished_at=started + timedelta(seconds=30),
        salad_instance_id="instance-1",
        salad_machine_id="machine-1",
        cpu_model="CPU",
        cpu_features=("avx2",),
    )
    client.instances_value = ()
    client.jobs_value = (
        SaladQueueJob(
            "job-1",
            "succeeded",
            started.isoformat(),
            (started + timedelta(seconds=30)).isoformat(),
            result.model_dump(mode="json"),
        ),
    )

    state = manager.status(started + timedelta(hours=1))
    repeated = manager.status(started + timedelta(hours=2))

    assert state.running_instance_seconds == 3600
    assert state.compute_seconds == 30
    assert repeated.compute_seconds == 30
    assert manager.estimated_cost(state, started + timedelta(hours=1)) == 0.048


def test_salad_session_enforces_monthly_stop_before_scale_up(tmp_path: Path) -> None:
    client = _Client()
    manager = _manager(tmp_path, client)
    now = datetime(2026, 7, 19, 10, tzinfo=UTC)
    manager.store.save(
        SaladSessionState(
            billing_month="2026-07",
            running_instance_seconds=60 / 0.048 * 3600,
            last_activity_at=now,
        )
    )

    with pytest.raises(RuntimeError, match="SALAD_MONTHLY_SPEND_STOP"):
        manager.start(now)

    assert client.updates == []
    assert client.lifecycle == []
