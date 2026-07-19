"""Static contracts for Lightning-backed GitHub Actions runners."""

import subprocess
from pathlib import Path

PROVISIONER = Path("scripts/provision_lightning_github_runners.sh")
WORKFLOW = Path(".github/workflows/ci.yml")


def test_lightning_runner_provisioner_is_valid_and_installs_one_named_agent() -> None:
    subprocess.run(["bash", "-n", str(PROVISIONER)], check=True)
    content = PROVISIONER.read_text(encoding="utf-8")

    assert "robot-ci,robot-ci-ordinary,robot-ci-genesis,robot-ci-lightning" in content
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


def test_ci_workflow_uses_machine_local_lightning_environments_and_caches() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "- robot-ci-genesis" in workflow
    assert "'robot-compute' || 'robot-ci-genesis'" in workflow
    assert "'genesis' || 'robot-ci-genesis'" in workflow
    assert 'PYTEST_XDIST_AUTO_NUM_WORKERS: "2"' in workflow
    assert "Use every Lightning vCPU for general tests" in workflow
    assert 'echo "PYTEST_XDIST_AUTO_NUM_WORKERS=4" >> "$GITHUB_ENV"' in workflow
    assert "Select Lightning edge Genesis environment" in workflow
    assert workflow.count("if: startsWith(runner.name, 'lightning-ci-')") == 4
    assert workflow.count('echo "UV_CACHE_DIR=$RUNNER_TOOL_CACHE/uv-cache"') == 3
    assert workflow.count("lock_digest=\"$(sha256sum uv.lock | cut -d' ' -f1)\"") == 3
    assert (
        workflow.count(
            'echo "UV_PROJECT_ENVIRONMENT=$RUNNER_TOOL_CACHE/robot-cleaner-venv-$lock_digest"'
        )
        == 3
    )
    assert (
        workflow.count("enable-cache: ${{ !startsWith(runner.name, 'lightning-ci-') }}")
        == 3
    )
    assert 'echo "GS_CACHE_FILE_PATH=$RUNNER_TOOL_CACHE/genesis-cpu-cache"' in workflow
    assert (
        'echo "QD_OFFLINE_CACHE_FILE_PATH=$RUNNER_TOOL_CACHE/quadrants-cpu-cache"'
        in workflow
    )
    assert workflow.count("!startsWith(runner.name, 'lightning-ci-')") == 5
    assert "cache-local-path:" not in workflow
    assert "cache-suffix:" not in workflow
