"""Static contracts for Salad-backed GitHub workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

CI = Path(".github/workflows/ci.yml")
PILOT = Path(".github/workflows/salad-pilot.yml")
RECONCILE = Path(".github/workflows/salad-reconcile.yml")
HEALTH = Path(".github/workflows/main-health.yml")
WATCHDOG = Path(".github/workflows/main-health-watchdog.yml")
QUALIFICATION = Path(".github/workflows/qualification-evidence.yml")
CLOUD_BUILD = Path("deploy/developer-compute-salad/cloudbuild.publish.yaml")


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_authoritative_ci_uses_salad_without_self_hosted_runners() -> None:
    workflow = _workflow(CI)
    text = CI.read_text(encoding="utf-8")

    assert workflow[True]["pull_request"] is None
    assert workflow[True]["push"] == {"branches": ["main"]}
    assert set(workflow["jobs"]) == {"changes", "worker-image", "salad-ci"}
    assert workflow["jobs"]["salad-ci"]["runs-on"] == "ubuntu-24.04"
    assert workflow["jobs"]["salad-ci"]["environment"] == "salad-pilot"
    assert "self-hosted" not in text
    assert "robot-ci" not in text
    assert "scripts.developer_compute.salad_ci" in text
    assert "salad-ci-general-shard" not in text
    assert "worker_image_changed" in text
    assert "rollout-image" in text
    assert "start --no-wait" in text
    assert "wait-ready" in text
    assert "SALAD_GITHUB_SOURCE_SSH_KEY" in text
    assert "SALAD_FORK_SOURCE_CREDENTIAL_ROUTE_REJECTED" in text


def test_pilot_is_manual_and_uses_a_lightweight_hosted_coordinator() -> None:
    workflow = _workflow(PILOT)
    pilot = workflow["jobs"]["pilot"]

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert workflow["permissions"] == {"contents": "read"}
    assert pilot["runs-on"] == "ubuntu-24.04"
    assert pilot["environment"] == "salad-pilot"
    text = PILOT.read_text(encoding="utf-8")
    assert "--only-group developer-compute" in text
    assert "--provider salad" in text
    assert "scripts.developer_compute.salad_session" in text
    assert "start --no-wait" in text


def test_idle_reconciler_is_hosted_and_never_contains_registry_secret() -> None:
    workflow = _workflow(RECONCILE)
    job = workflow["jobs"]["reconcile"]
    text = RECONCILE.read_text(encoding="utf-8")

    assert workflow[True]["schedule"] == [{"cron": "*/5 * * * *"}]
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["environment"] == "salad-pilot"
    assert "salad_session reconcile" in text
    assert "SALAD_GHCR_READ_TOKEN" not in text
    assert "salad_state pull" in text
    assert "salad_state push" in text


def test_main_health_is_twice_daily_and_has_an_independent_watchdog() -> None:
    health = HEALTH.read_text(encoding="utf-8")
    watchdog = WATCHDOG.read_text(encoding="utf-8")

    assert 'cron: "17 4,16 * * *"' in health
    assert 'timezone: "Europe/Dublin"' in health
    assert "cancel-in-progress: false" in health
    assert "authoritative_full: true" in health
    assert "runs-on: ubuntu-24.04" in health
    assert "if: always()" in health
    assert 'cron: "17 5,17 * * *"' in watchdog
    assert "runs-on: ubuntu-24.04" in watchdog
    assert "self-hosted" not in watchdog


def test_qualification_evidence_has_no_self_hosted_runner_dependency() -> None:
    workflow = _workflow(QUALIFICATION)

    assert workflow["jobs"]["m8-checked-in-evidence"]["runs-on"] == "ubuntu-24.04"


def test_cloud_build_publishes_an_immutable_private_image() -> None:
    cloud_build = _workflow(CLOUD_BUILD)
    text = CLOUD_BUILD.read_text(encoding="utf-8")

    assert cloud_build["availableSecrets"]["secretManager"][0]["env"] == "GHCR_TOKEN"
    assert cloud_build["artifacts"]["objects"]["paths"] == [
        "salad-image-coordinate.txt"
    ]
    assert "docker login ghcr.io" in text
    assert "docker push" in text
    assert "salad-image-coordinate.txt" in text


def test_cloud_build_context_contains_only_worker_inputs() -> None:
    patterns = Path(".gcloudignore").read_text(encoding="utf-8").splitlines()

    assert patterns[0].startswith("#")
    assert "**" in patterns
    assert "!uv.lock" in patterns
    assert "!deploy/developer-compute-salad/Dockerfile" in patterns
    assert "!deploy/developer-compute-salad/github_known_hosts" in patterns
    assert "!scripts/developer_compute/salad_worker.py" in patterns
