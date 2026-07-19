"""Static contracts keeping main-health reporting independent of the worker pool."""

from pathlib import Path

CI = Path(".github/workflows/ci.yml")
HEALTH = Path(".github/workflows/main-health.yml")
WATCHDOG = Path(".github/workflows/main-health-watchdog.yml")
DEVELOPMENT = Path(".github/workflows/development-job.yml")


def test_main_health_is_twice_daily_dst_aware_and_never_cancelled() -> None:
    workflow = HEALTH.read_text(encoding="utf-8")

    assert 'cron: "17 4,16 * * *"' in workflow
    assert 'timezone: "Europe/Dublin"' in workflow
    assert "cancel-in-progress: false" in workflow
    assert "authoritative_full: true" in workflow


def test_reporter_is_github_hosted_and_always_preserves_machine_result() -> None:
    workflow = HEALTH.read_text(encoding="utf-8")

    reporter = workflow[workflow.index("  reporter:") :]
    assert "if: always()" in reporter
    assert "runs-on: ubuntu-24.04" in reporter
    assert "GITHUB_TOKEN: ${{ github.token }}" in reporter
    assert "issues: write" in workflow
    assert "main-health-result.json" in reporter
    assert "if: always()" in reporter


def test_watchdog_runs_one_hour_later_outside_self_hosted_pool() -> None:
    workflow = WATCHDOG.read_text(encoding="utf-8")

    assert 'cron: "17 5,17 * * *"' in workflow
    assert 'timezone: "Europe/Dublin"' in workflow
    assert "runs-on: ubuntu-24.04" in workflow
    assert "self-hosted" not in workflow
    assert "main_health watchdog" in workflow


def test_reusable_ci_full_run_cannot_be_skipped_by_same_sha_marker() -> None:
    workflow = CI.read_text(encoding="utf-8")

    assert "workflow_call:" in workflow
    assert "inputs.authoritative_full" in workflow
    assert "daily-marker" not in workflow
    assert "robot-compute" in workflow
    assert "vars.DEVELOPER_COMPUTE_ENABLED == 'true'" in workflow
    assert "--junitxml=" in workflow


def test_development_workflow_validates_request_before_shared_pool_execution() -> None:
    workflow = DEVELOPMENT.read_text(encoding="utf-8")

    assert "RemoteJobRequest.model_validate_json" in workflow
    assert "runs-on: ubuntu-24.04" in workflow
    assert "robot-compute" in workflow
    assert "${{ needs.parse.outputs.profile }}" in workflow
    assert "CLOUDFLARE_SECRET_ACCESS_KEY: ${{ secrets." in workflow
    assert '--request "$REMOTE_JOB_REQUEST"' in workflow
