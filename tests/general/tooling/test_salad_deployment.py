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


def test_worker_image_pins_the_render_dispatch_just_version() -> None:
    dockerfile = Path("deploy/developer-compute-salad/Dockerfile").read_text(
        encoding="utf-8"
    )

    assert "ARG JUST_VERSION=1.56.0" in dockerfile
    assert (
        "ARG JUST_SHA256="
        "fa2a8ec1015d9df5330941ade12437488fc40d33f9c9f8cd4eb70a26de11b639" in dockerfile
    )


def test_no_persistent_controller_or_provider_provisioner_remains() -> None:
    assert not Path("scripts/provision_developer_compute_salad.sh").exists()
    assert not Path(
        "deploy/developer-compute-salad/developer-compute-salad-reconcile.service"
    ).exists()
    assert not Path(
        "deploy/developer-compute-salad/developer-compute-salad-reconcile.timer"
    ).exists()
