"""Static and shell contracts for OVH/controller and Hetzner worker hardening."""

from __future__ import annotations

import subprocess
from pathlib import Path

CONTROLLER = Path("scripts/provision_developer_compute_controller.sh")
WORKER = Path("scripts/provision_hetzner_worker_image.sh")
FIXED = Path("scripts/provision_github_actions_host.sh")
SERVICE = Path("deploy/developer-compute/developer-compute-controller.service")
WORKER_CONTROL = Path("deploy/developer-compute/worker-control")


def test_provisioning_shell_is_syntactically_valid() -> None:
    for path in (
        CONTROLLER,
        WORKER,
        FIXED,
        WORKER_CONTROL,
        Path("deploy/developer-compute/run-ephemeral"),
    ):
        subprocess.run(("bash", "-n", str(path)), check=True)


def test_controller_uses_encrypted_systemd_credentials_and_unprivileged_user() -> None:
    service = SERVICE.read_text(encoding="utf-8")
    provisioner = CONTROLLER.read_text(encoding="utf-8")

    assert "User=developer-compute" in service
    assert service.count("LoadCredentialEncrypted=") == 3
    assert "github-token:" in service
    assert "hetzner-token:" in service
    assert "ovh-ssh-key:" in service
    assert "systemd-creds encrypt" in provisioner
    assert 'dd of="$temporary" status=none' in provisioner
    assert "--token" not in provisioner
    assert "EnvironmentFile=/etc/developer-compute/controller.conf" in service


def test_worker_accepts_only_jit_config_on_stdin_and_wipes_each_job() -> None:
    control = WORKER_CONTROL.read_text(encoding="utf-8")
    runner = Path("deploy/developer-compute/run-ephemeral").read_text(encoding="utf-8")

    assert "IFS= read -r jit_config" in control
    assert "systemd-run" in control
    assert "--jitconfig" in runner
    assert "_work" in runner
    assert "github-token" not in control + runner
    assert "hetzner-token" not in control + runner


def test_fixed_ovh_host_is_exactly_one_shared_execution_slot() -> None:
    provisioner = FIXED.read_text(encoding="utf-8")

    assert "readonly DEFAULT_RUNNER_COUNT=1" in provisioner
    assert "OVH is exactly one execution slot" in provisioner
    assert "robot-compute-fixed" in provisioner
    assert "general-tests,genesis,render,ml-cpu" in provisioner
