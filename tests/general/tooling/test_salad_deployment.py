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
    assert "--disableupdate" in runner
    assert "--ephemeral" not in runner
    assert "user=10001" in runner and "group=10001" in runner
    assert "GITHUB_APP" not in dockerfile
    assert "SALAD_API" not in dockerfile
    assert "CLOUDFLARE" not in dockerfile
    assert "COPY ." not in dockerfile


def test_runner_cleanup_is_bounded_and_quarantines_failure() -> None:
    bounded = Path("deploy/ci-salad-runner/bounded-clean").read_text(encoding="utf-8")
    cleanup = Path("deploy/ci-salad-runner/clean").read_text(encoding="utf-8")

    assert "timeout --signal=KILL 55" in bounded
    assert "/run/salad-runner-unhealthy" in bounded
    assert "pgrep -u 10001" in cleanup
    assert "/opt/actions-runner/_work" in cleanup
    assert "/cache" not in cleanup


def test_ovh_services_restart_and_mount_only_their_credentials() -> None:
    pool = Path("deploy/ci-salad-control/salad-pool.service").read_text(
        encoding="utf-8"
    )
    broker = Path("deploy/ci-salad-control/salad-broker.service").read_text(
        encoding="utf-8"
    )
    caddy = Path("deploy/ci-salad-control/Caddyfile").read_text(encoding="utf-8")

    assert "Restart=always" in pool and "Restart=always" in broker
    assert "LoadCredential=github-app.pem:" in pool
    assert "LoadCredential=github-app.pem:" in broker
    assert "LoadCredential=r2.env:" not in pool
    assert "SALAD_POOL_CONTROL_CREDENTIAL_PATH=%d/control-token" in pool
    assert "reverse_proxy 127.0.0.1:8081" in caddy
    assert "max_size 16KB" in caddy
