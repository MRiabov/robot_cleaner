"""Static contracts for Lightning-backed ordinary GitHub Actions runners."""

import subprocess
from pathlib import Path

PROVISIONER = Path("scripts/provision_lightning_github_runners.sh")
WORKFLOW = Path(".github/workflows/ci.yml")


def test_lightning_runner_provisioner_is_valid_and_bounds_three_ordinary_agents() -> (
    None
):
    subprocess.run(["bash", "-n", str(PROVISIONER)], check=True)
    content = PROVISIONER.read_text(encoding="utf-8")

    assert "DEFAULT_RUNNER_COUNT=3" in content
    assert "MAX_RUNNER_COUNT=3" in content
    assert "robot-ci,robot-ci-ordinary,robot-ci-lightning" in content
    assert "robot-ci-genesis" not in content
    assert ".lightning_studio/on_start.sh" in content
    assert "flock --nonblock" in content


def test_lightning_runner_provisioner_rejects_a_fourth_listener() -> None:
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
            "--runner-count",
            "4",
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "must not exceed 3" in result.stderr


def test_ci_workflow_keeps_genesis_on_ovh_and_bounds_lightning_xdist() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "runs-on: [self-hosted, Linux, X64, robot-ci, robot-ci-genesis]" in workflow
    assert 'if [[ "$RUNNER_NAME" == lightning-ci-* ]]' in workflow
    assert 'echo "PYTEST_XDIST_AUTO_NUM_WORKERS=1" >> "$GITHUB_ENV"' in workflow
    assert workflow.count("Select Lightning edge dependency environment") == 2
    assert workflow.count('if: startsWith(runner.name, \'lightning-ci-\')') == 2
    assert workflow.count('echo "UV_CACHE_DIR=$RUNNER_TOOL_CACHE/uv-cache"') == 2
    assert (
        workflow.count(
            'echo "UV_PROJECT_ENVIRONMENT=$RUNNER_TOOL_CACHE/robot-cleaner-venv"'
        )
        == 2
    )
    assert (
        workflow.count(
            "enable-cache: ${{ !startsWith(runner.name, 'lightning-ci-') }}"
        )
        == 2
    )
    assert "cache-local-path:" not in workflow
    assert "cache-suffix:" not in workflow
