"""Static contracts for Lightning-backed ordinary GitHub Actions runners."""

import subprocess
from pathlib import Path

PROVISIONER = Path("scripts/provision_lightning_github_runners.sh")
WORKFLOW = Path(".github/workflows/ci.yml")


def test_lightning_runner_provisioner_is_valid_and_installs_one_named_agent() -> None:
    subprocess.run(["bash", "-n", str(PROVISIONER)], check=True)
    content = PROVISIONER.read_text(encoding="utf-8")

    assert "robot-ci,robot-ci-ordinary,robot-ci-lightning" in content
    assert "robot-ci-genesis" not in content
    assert "--runner-name" in content
    assert "^lightning-ci-[123]$" in content
    assert "--runner-count" not in content
    assert ".lightning_studio/on_start.sh" in content
    assert "flock --nonblock" in content


def test_lightning_runner_provisioner_rejects_an_invalid_listener_name() -> None:
    result = subprocess.run(
        [
            "bash",
            str(PROVISIONER),
            "--repository-url",
            "https://github.com/MRiabov/robot_cleaner",
            "--runner-version",
            "2.327.1",
            "--runner-sha256",
            "a" * 64,
            "--runner-name",
            "lightning-ci-4",
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "must be lightning-ci-1" in result.stderr


def test_ci_workflow_keeps_genesis_on_ovh_and_uses_machine_local_cache() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "runs-on: [self-hosted, Linux, X64, robot-ci, robot-ci-genesis]" in workflow
    assert 'PYTEST_XDIST_AUTO_NUM_WORKERS: "2"' in workflow
    assert "Use every Lightning vCPU for general tests" not in workflow
    assert 'echo "PYTEST_XDIST_AUTO_NUM_WORKERS=4" >> "$GITHUB_ENV"' not in workflow
    assert workflow.count("Select Lightning edge dependency environment") == 2
    assert workflow.count("if: startsWith(runner.name, 'lightning-ci-')") == 2
    assert workflow.count('echo "UV_CACHE_DIR=$RUNNER_TOOL_CACHE/uv-cache"') == 2
    assert workflow.count("lock_digest=\"$(sha256sum uv.lock | cut -d' ' -f1)\"") == 2
    assert (
        workflow.count(
            'echo "UV_PROJECT_ENVIRONMENT=$RUNNER_TOOL_CACHE/robot-cleaner-venv-$lock_digest"'
        )
        == 2
    )
    assert (
        workflow.count("enable-cache: ${{ !startsWith(runner.name, 'lightning-ci-') }}")
        == 2
    )
    assert "cache-local-path:" not in workflow
    assert "cache-suffix:" not in workflow
