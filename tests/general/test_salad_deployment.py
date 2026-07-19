"""Deployment-boundary tests for the isolated Salad experiment."""

from __future__ import annotations

import subprocess
from pathlib import Path

from scripts.developer_compute.salad_session import SaladSessionManager, SaladSettings

DEPLOY = Path("deploy/developer-compute-salad")
PROVISION = Path("scripts/provision_developer_compute_salad.sh")


def test_salad_provisioning_is_valid_and_keeps_secrets_in_systemd_credentials() -> None:
    subprocess.run(("bash", "-n", str(PROVISION)), check=True)
    subprocess.run(("sh", "-n", str(DEPLOY / "start-worker")), check=True)
    service = (DEPLOY / "developer-compute-salad-reconcile.service").read_text()
    provision = PROVISION.read_text()
    configuration = (DEPLOY / "salad.conf.example").read_text()

    assert "User=developer-compute" in service
    assert service.count("LoadCredentialEncrypted=") == 2
    assert "SALAD_CREDENTIAL_PATH=%d/salad-api-key" in service
    assert "SALAD_REGISTRY_CREDENTIAL_PATH=%d/ghcr-token" in service
    assert 'dd of="$temporary" status=none' in provision
    assert "systemd-creds encrypt" in provision
    assert "--api-key" not in provision
    assert (
        "SALAD_STATE_PATH=/var/lib/developer-compute-salad/state.json" in configuration
    )


def test_salad_image_pins_base_and_downloaded_binaries() -> None:
    dockerfile = (DEPLOY / "Dockerfile").read_text()

    assert dockerfile.startswith(
        "# syntax=docker/dockerfile:1.7\nFROM ubuntu:24.04@sha256:"
    )
    assert "JUST_SHA256=" in dockerfile
    assert "QUEUE_WORKER_SHA256=" in dockerfile
    assert dockerfile.count("sha256sum --check --strict") == 2
    assert "USER 10001:10001" in dockerfile
    assert "UV_NO_SYNC=1" in dockerfile
    assert "SALAD_API" not in dockerfile
    assert "GHCR" not in dockerfile


def test_private_ghcr_auth_is_used_only_in_group_creation(tmp_path: Path) -> None:
    token = tmp_path / "ghcr"
    token.write_text("read-only-package-token\n")
    settings = SaladSettings(
        organization="org",
        project="project",
        worker_image="ghcr.io/org/image@sha256:abc",
        registry_username="robot-reader",
        registry_credential_path=token,
    )
    payload = SaladSessionManager(settings, client=object())._group_payload()  # type: ignore[arg-type]
    container = payload["container"]

    assert isinstance(container, dict)
    assert container["registry_authentication"] == {
        "basic": {
            "username": "robot-reader",
            "password": "read-only-package-token",
        }
    }
    assert "environment_variables" not in container
    assert container["image_caching"] is True
    assert payload["autostart_policy"] is False
    assert payload["priority"] == "batch"
    assert "queue_autoscaler" not in payload

    startup = payload["startup_probe"]
    readiness = payload["readiness_probe"]
    assert isinstance(startup, dict)
    assert isinstance(readiness, dict)
    assert startup["failure_threshold"] == 20
    assert startup["period_seconds"] == 90
    assert (
        startup["exec"]
        == readiness["exec"]
        == {
            "command": [
                "curl",
                "--fail",
                "--silent",
                "http://127.0.0.1:8080/ready",
            ]
        }
    )
