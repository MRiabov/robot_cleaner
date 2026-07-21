"""Static contracts for Salad-backed GitHub workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

CI = Path(".github/workflows/ci.yml")
MANUAL = Path(".github/workflows/salad-manual.yml")
RECONCILE = Path(".github/workflows/salad-reconcile.yml")
ACTIONS_RECONCILE = Path(".github/workflows/salad-actions-reconcile.yml")
ACTIONS_PILOT = Path(".github/workflows/salad-actions-pilot.yml")
HEALTH = Path(".github/workflows/main-health.yml")
WATCHDOG = Path(".github/workflows/main-health-watchdog.yml")
QUALIFICATION = Path(".github/workflows/qualification-evidence.yml")
CLOUD_BUILD = Path("deploy/developer-compute-salad/cloudbuild.publish.yaml")
IMAGE_INPUTS = Path("deploy/developer-compute-salad/image-inputs.txt")
ACTIONS_CLOUD_BUILD = Path("deploy/ci-salad-runner/cloudbuild.publish.yaml")
ACTIONS_IMAGE_INPUTS = Path("deploy/ci-salad-runner/image-inputs.txt")
OVH_COORDINATOR = ["self-hosted", "Linux", "X64", "robot-ci-control"]
QUEUE_COORDINATOR = [
    "self-hosted",
    "Linux",
    "X64",
    "robot-ci-queue-coordinator",
]


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_authoritative_ci_runs_compute_as_standard_salad_actions_jobs() -> None:
    workflow = _workflow(CI)
    text = CI.read_text(encoding="utf-8")

    assert workflow[True]["pull_request"] is None
    assert workflow[True]["push"] == {"branches": ["main"]}
    assert "concurrency" not in workflow
    assert set(workflow["jobs"]) == {
        "changes",
        "runner-image",
        "runner-prepare",
        "runner-canary",
        "runner-route",
        "runner-capacity",
        "quality",
        "general",
        "genesis",
        "authoritative-results",
    }
    assert workflow["jobs"]["changes"]["runs-on"] == QUEUE_COORDINATOR
    assert workflow["jobs"]["runner-image"]["runs-on"] == QUEUE_COORDINATOR
    lifecycle = workflow["jobs"]["runner-prepare"]
    assert lifecycle["runs-on"] == OVH_COORDINATOR
    assert lifecycle["concurrency"] == {
        "group": "salad-actions-runner-lifecycle",
        "cancel-in-progress": False,
    }
    assert "scripts.development.compute.salad_ci" not in text
    assert "just salad-ci-general-shard" in text
    assert "runner_image_input_digest" in text
    assert "Resolve existing content-addressed runner image" in text
    assert "SALAD_ACTIONS_WORKER_IMAGE" in text
    assert "if: steps.cached.outputs.hit != 'true'" in text
    assert "salad-actions-runner:inputs-${INPUT_DIGEST}" in text
    assert "scripts/development/compute/salad_actions_control.py" in text
    assert "scripts/development/compute/github_api.py" in text
    assert ".github/workflows/*.yml" in text
    assert "Reject superseded source head before lifecycle access" in text
    assert "salad_actions_control prepare" in text
    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" in text
    assert "SALAD_UNTRUSTED_FORK_RUNNER_ROUTE_REJECTED" in text
    assert "ubuntu-" not in text
    for job_name in ("quality", "general", "genesis"):
        assert (
            "needs.runner-route.outputs.label" in workflow["jobs"][job_name]["runs-on"]
        )
        assert "environment" not in workflow["jobs"][job_name]


def test_salad_actions_pilot_and_reconciler_use_lifecycle_lock() -> None:
    pilot = _workflow(ACTIONS_PILOT)
    reconcile = _workflow(ACTIONS_RECONCILE)
    pilot_text = ACTIONS_PILOT.read_text(encoding="utf-8")
    reconcile_text = ACTIONS_RECONCILE.read_text(encoding="utf-8")

    assert pilot[True]["workflow_dispatch"]["inputs"]["runner_image"]["required"]
    assert pilot["jobs"]["prepare"]["runs-on"] == OVH_COORDINATOR
    assert pilot["jobs"]["canary"]["strategy"]["matrix"]["copy"] == [0, 1]
    assert "just check" in pilot_text
    assert "actions/upload-artifact" in pilot_text
    assert reconcile[True]["schedule"] == [{"cron": "*/5 * * * *"}]
    assert reconcile["jobs"]["reconcile"]["runs-on"] == OVH_COORDINATOR
    assert "salad_actions_control reconcile" in reconcile_text
    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" in reconcile_text


def test_manual_native_queue_workflow_remains_for_development_and_renders() -> None:
    workflow = _workflow(MANUAL)
    manual = workflow["jobs"]["manual"]
    text = MANUAL.read_text(encoding="utf-8")

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert manual["runs-on"] == OVH_COORDINATOR
    assert manual["environment"] == "salad"
    assert "--provider salad" in text
    assert "scripts.development.compute.salad_blue_green" in text
    assert "SALAD_GITHUB_SOURCE_TOKEN" in text
    assert "dqa-render-acceptance" in text
    assert "render-dispatch render-dqa-source-batch" in text


def test_native_queue_and_actions_reconcilers_are_independent() -> None:
    workflow = _workflow(RECONCILE)
    job = workflow["jobs"]["reconcile"]
    text = RECONCILE.read_text(encoding="utf-8")

    assert workflow[True]["schedule"] == [{"cron": "*/5 * * * *"}]
    assert job["runs-on"] == OVH_COORDINATOR
    assert "salad_blue_green reconcile" in text
    assert "salad_actions_control" not in text


def test_main_health_and_watchdog_remain_lightweight_ovh_jobs() -> None:
    health = HEALTH.read_text(encoding="utf-8")
    watchdog = WATCHDOG.read_text(encoding="utf-8")

    assert 'cron: "17 4,16 * * *"' in health
    assert "authoritative_full: true" in health
    assert "runs-on: [self-hosted, Linux, X64, robot-ci-control]" in health
    assert "if: always()" in health
    assert 'cron: "17 5,17 * * *"' in watchdog


def test_qualification_evidence_uses_the_existing_ovh_runner() -> None:
    workflow = _workflow(QUALIFICATION)

    assert workflow["jobs"]["m8-checked-in-evidence"]["runs-on"] == OVH_COORDINATOR


def test_native_cloud_build_remains_available_for_development_workers() -> None:
    cloud_build = _workflow(CLOUD_BUILD)
    text = CLOUD_BUILD.read_text(encoding="utf-8")

    assert cloud_build["availableSecrets"]["secretManager"][0]["env"] == "GHCR_TOKEN"
    assert cloud_build["artifacts"]["objects"]["paths"] == [
        "salad-image-coordinate.txt"
    ]
    assert "docker login ghcr.io" in text
    assert "salad-image-coordinate.txt" in text


def test_cloud_build_context_contains_both_explicit_image_input_sets() -> None:
    patterns = Path(".gcloudignore").read_text(encoding="utf-8").splitlines()
    native_inputs = IMAGE_INPUTS.read_text(encoding="utf-8").splitlines()
    actions_inputs = ACTIONS_IMAGE_INPUTS.read_text(encoding="utf-8").splitlines()
    included = {
        pattern.removeprefix("!")
        for pattern in patterns
        if pattern.startswith("!") and Path(pattern.removeprefix("!")).is_file()
    }

    assert patterns[0].startswith("#")
    assert "**" in patterns
    assert set(native_inputs) - {".gcloudignore"} <= included
    assert set(actions_inputs) - {".gcloudignore"} <= included
    assert all(Path(path).is_file() for path in (*native_inputs, *actions_inputs))


def test_actions_runner_cloud_build_is_pinned_and_content_addressed() -> None:
    cloud_build = _workflow(ACTIONS_CLOUD_BUILD)
    text = ACTIONS_CLOUD_BUILD.read_text(encoding="utf-8")
    image_inputs = ACTIONS_IMAGE_INPUTS.read_text(encoding="utf-8").splitlines()

    assert cloud_build["artifacts"]["objects"]["paths"] == [
        "salad-ci-runner-coordinate.txt"
    ]
    assert "deploy/ci-salad-runner/Dockerfile" in text
    assert "salad-ci-runner-results/by-input" in text
    assert "scripts/development/compute/salad_actions_runner.py" in image_inputs
    assert len(image_inputs) == len(set(image_inputs))


def test_salad_entrypoints_use_the_nested_development_package() -> None:
    workflow = CI.read_text(encoding="utf-8")
    worker = Path("deploy/developer-compute-salad/start-worker").read_text(
        encoding="utf-8"
    )

    assert "scripts.development.compute.salad_actions_control" in workflow
    assert "scripts.development.compute.salad_worker_server" in worker
    assert "scripts.developer_compute" not in workflow
    assert "scripts.developer_compute" not in worker
