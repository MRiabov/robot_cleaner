"""Salad worker image contracts independent of any persistent controller host."""

from __future__ import annotations

import shlex
from pathlib import Path


def test_worker_image_is_digest_pinned_and_unprivileged() -> None:
    dockerfile = Path("deploy/developer-compute-salad/Dockerfile").read_text(
        encoding="utf-8"
    )

    assert "FROM ubuntu:24.04@sha256:" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert "UV_NO_SYNC=1" in dockerfile
    assert "UV_CACHE_DIR=/opt/uv-cache uv sync" in dockerfile
    assert "openssh-client" not in dockerfile
    assert "github_known_hosts" not in dockerfile
    assert "ENTRYPOINT" in dockerfile
    assert "COPY ." not in dockerfile


def test_worker_image_copy_sources_exist() -> None:
    dockerfile = Path("deploy/developer-compute-salad/Dockerfile").read_text(
        encoding="utf-8"
    )

    for instruction in dockerfile.splitlines():
        if instruction.startswith("COPY "):
            sources = shlex.split(instruction)[1:-1]
            assert sources
            assert all(Path(source).exists() for source in sources)


def test_legacy_provider_provisioner_remains_absent() -> None:
    assert not Path("scripts/provision_developer_compute_salad.sh").exists()
    assert not Path(
        "deploy/developer-compute-salad/developer-compute-salad-reconcile.service"
    ).exists()


def test_native_queue_entrypoint_supervises_both_worker_processes() -> None:
    entrypoint = Path("deploy/developer-compute-salad/start-worker").read_text(
        encoding="utf-8"
    )

    assert "server_pid=$!" in entrypoint
    assert "queue_pid=$!" in entrypoint
    assert 'kill -0 "$server_pid"' in entrypoint
    assert 'kill -0 "$queue_pid"' in entrypoint
    assert "exec salad-http-job-queue-worker" not in entrypoint
    assert "http://127.0.0.1:8080/live" in entrypoint
    assert not Path(
        "deploy/developer-compute-salad/developer-compute-salad-reconcile.timer"
    ).exists()


def test_actions_runner_image_is_immutable_and_contains_no_durable_secret() -> None:
    dockerfile = Path("deploy/ci-salad-runner/Dockerfile").read_text(encoding="utf-8")
    runner = Path("scripts/development/compute/salad_runner.py").read_text(
        encoding="utf-8"
    )

    assert "FROM ubuntu:24.04@sha256:" in dockerfile
    assert "RUNNER_SHA256=" in dockerfile
    assert "JUST_SHA256=" in dockerfile
    assert "HOME=/opt/actions-runner" in dockerfile
    assert " ca-certificates curl gh git " in dockerfile
    assert "--disableupdate" in runner
    assert "--ephemeral" not in runner
    assert "user=10001" in runner and "group=10001" in runner
    assert "GITHUB_APP" not in dockerfile
    assert "SALAD_API" not in dockerfile
    assert "CLOUDFLARE" not in dockerfile
    assert "COPY ." not in dockerfile


def test_runner_cleanup_is_bounded_and_quarantines_failure() -> None:
    bounded = Path("deploy/ci-salad-runner/bounded-clean.sh").read_text(
        encoding="utf-8"
    )
    cleanup = Path("deploy/ci-salad-runner/clean").read_text(encoding="utf-8")
    dockerfile = Path("deploy/ci-salad-runner/Dockerfile").read_text(encoding="utf-8")
    cloud_ignore = Path(".gcloudignore").read_text(encoding="utf-8")

    assert "timeout --signal=KILL 55" in bounded
    assert "/opt/actions-runner/.salad-state/unhealthy" in bounded
    assert "/opt/actions-runner/.salad-state/busy" in bounded
    assert "/opt/actions-runner/.salad-state" in dockerfile
    assert 'kill -TERM "$pid" 2>/dev/null || true' in cleanup
    assert 'kill -KILL "$pid" 2>/dev/null || true' in cleanup
    assert "!deploy/ci-salad-runner/bounded-clean.sh" in cloud_ignore
    assert "!deploy/ci-salad-runner/mark-busy.sh" in cloud_ignore
    assert "pgrep -u 10001" in cleanup
    assert "/opt/actions-runner/_work" in cleanup
    assert "/cache" not in cleanup


def test_control_plane_uses_bounded_workflow_credentials() -> None:
    workflows = "\n".join(
        Path(path).read_text(encoding="utf-8")
        for path in (
            ".github/workflows/ci.yml",
            ".github/workflows/salad-manual.yml",
            ".github/workflows/salad-reconcile.yml",
        )
    )

    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" in workflows
    assert "/tmp/salad-pool-${{ github.run_id }}-admin" in workflows
    assert "rm -f /tmp/salad-pool-${{ github.run_id }}-*" in workflows
    assert "github-app.pem" not in workflows
