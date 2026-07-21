"""Static contracts for Salad-backed GitHub workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

CI = Path(".github/workflows/ci.yml")
MANUAL = Path(".github/workflows/salad-manual.yml")
RECONCILE = Path(".github/workflows/salad-reconcile.yml")
HEALTH = Path(".github/workflows/main-health.yml")
WATCHDOG = Path(".github/workflows/main-health-watchdog.yml")
QUALIFICATION = Path(".github/workflows/qualification-evidence.yml")
CLOUD_BUILD = Path("deploy/developer-compute-salad/cloudbuild.publish.yaml")
IMAGE_INPUTS = Path("deploy/developer-compute-salad/image-inputs.txt")
OVH_COORDINATOR = ["self-hosted", "Linux", "X64", "robot-ci-control"]
QUEUE_COORDINATOR = [
    "self-hosted",
    "Linux",
    "X64",
    "robot-ci-queue-coordinator",
]


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_authoritative_ci_serializes_only_salad_worker_lifecycle() -> None:
    workflow = _workflow(CI)
    text = CI.read_text(encoding="utf-8")

    assert workflow[True]["pull_request"] is None
    assert workflow[True]["push"] == {"branches": ["main"]}
    assert "concurrency" not in workflow
    assert set(workflow["jobs"]) == {
        "changes",
        "worker-image",
        "salad-lifecycle",
        "salad-ci",
    }
    assert workflow["jobs"]["changes"]["runs-on"] == QUEUE_COORDINATOR
    assert workflow["jobs"]["worker-image"]["runs-on"] == QUEUE_COORDINATOR
    assert (
        workflow["jobs"]["worker-image"]["if"]
        == "needs.changes.outputs.python_changed == 'true'"
    )
    assert workflow["jobs"]["salad-ci"]["runs-on"] == QUEUE_COORDINATOR
    lifecycle = workflow["jobs"]["salad-lifecycle"]
    assert lifecycle["runs-on"] == OVH_COORDINATOR
    assert lifecycle["concurrency"] == {
        "group": "salad-worker-lifecycle",
        "cancel-in-progress": False,
    }
    assert lifecycle["outputs"]["current"] == "${{ steps.current.outputs.value }}"
    assert workflow["jobs"]["salad-ci"]["environment"] == "salad"
    assert "scripts.development.compute.salad_ci" in text
    assert "salad-ci-general-shard" not in text
    assert "worker_image_changed" in text
    assert "worker_image_input_digest" in text
    assert "Resolve existing content-addressed image" in text
    assert "SALAD_WORKER_IMAGE: ${{ needs.worker-image.outputs.coordinate }}" in text
    assert (
        "needs.worker-image.outputs.coordinate || vars.SALAD_WORKER_IMAGE" not in text
    )
    assert "if: steps.cached.outputs.hit != 'true'" in text
    assert "salad-worker:inputs-${INPUT_DIGEST}" in text
    assert "scripts/development/compute/salad_api.py" in text
    assert "scripts/development/compute/salad_session.py" in text
    assert ".github/workflows/*.yml" in text
    assert ".gcloudignore | .github/workflows/ci.yml" in text
    assert "Justfile | pyproject.toml | uv.lock | .github/workflows/ci.yml" not in text
    assert "Prove and activate inactive Salad slot" in text
    assert "Reject superseded source head before provider access" in text
    assert "needs.salad-lifecycle.outputs.current == 'true'" in text
    assert "salad_blue_green rollout" in text
    assert 'SALAD_WARM_REPLICAS: "2"' in text
    assert 'SALAD_ROLLOUT_REPLICA_BUDGET: "6"' in text
    assert "start --no-wait" not in text
    assert "wait-ready" not in text
    assert "SALAD_GITHUB_SOURCE_TOKEN: ${{ secrets.SALAD_GITHUB_SOURCE_TOKEN }}" in text
    assert (
        text.count(
            "SALAD_GITHUB_SOURCE_TOKEN: ${{ secrets.SALAD_GITHUB_SOURCE_TOKEN }}"
        )
        == 1
    )
    assert "SALAD_GITHUB_SOURCE_SSH_KEY" not in text
    assert "SALAD_FORK_SOURCE_CREDENTIAL_ROUTE_REJECTED" in text


def test_manual_workflow_uses_the_ovh_coordinator() -> None:
    workflow = _workflow(MANUAL)
    manual = workflow["jobs"]["manual"]

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert workflow["permissions"] == {"contents": "read"}
    assert manual["runs-on"] == OVH_COORDINATOR
    assert manual["environment"] == "salad"
    text = MANUAL.read_text(encoding="utf-8")
    assert "--only-group developer-compute" in text
    assert "--provider salad" in text
    assert "scripts.development.compute.salad_blue_green" in text
    assert "start --no-wait" not in text
    assert "SALAD_GITHUB_SOURCE_TOKEN: ${{ secrets.SALAD_GITHUB_SOURCE_TOKEN }}" in text
    assert "wait-ready" not in text
    assert manual["timeout-minutes"] == 90
    assert manual["env"]["RENDER_DISPATCH_REMOTE_SLOTS"] == "4"
    assert "dqa-render-acceptance" in text
    assert "rollout --force" in text
    assert 'capacity "$SALAD_REPLICAS"' in text
    assert "for shard in 0 1 2 3" in text
    assert "uv tool run --from rust-just==1.56.0 just" in text
    assert "render-dispatch render-dqa-source-batch" in text
    assert "validate_dqa_render_acceptance.py" in text
    assert "salad_blue_green stop" in text
    assert "salad_blue_green stop --force" not in text


def test_idle_reconciler_uses_ovh_and_never_contains_registry_secret() -> None:
    workflow = _workflow(RECONCILE)
    job = workflow["jobs"]["reconcile"]
    text = RECONCILE.read_text(encoding="utf-8")

    assert workflow[True]["schedule"] == [{"cron": "*/5 * * * *"}]
    assert job["runs-on"] == OVH_COORDINATOR
    assert job["environment"] == "salad"
    assert "salad_blue_green reconcile" in text
    assert "SALAD_GHCR_READ_TOKEN" not in text
    assert "salad_state pull" in text
    assert "salad_state push" in text


def test_main_health_and_watchdog_run_twice_daily_on_ovh() -> None:
    health = HEALTH.read_text(encoding="utf-8")
    watchdog = WATCHDOG.read_text(encoding="utf-8")

    assert 'cron: "17 4,16 * * *"' in health
    assert 'timezone: "Europe/Dublin"' in health
    assert "cancel-in-progress: false" in health
    assert "authoritative_full: true" in health
    assert "runs-on: [self-hosted, Linux, X64, robot-ci-control]" in health
    assert "if: always()" in health
    assert 'cron: "17 5,17 * * *"' in watchdog
    assert "runs-on: [self-hosted, Linux, X64, robot-ci-control]" in watchdog


def test_qualification_evidence_uses_the_existing_ovh_runner() -> None:
    workflow = _workflow(QUALIFICATION)

    assert workflow["jobs"]["m8-checked-in-evidence"]["runs-on"] == OVH_COORDINATOR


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
    assert (
        cloud_build["artifacts"]["objects"]["location"]
        == "gs://${PROJECT_ID}_cloudbuild/salad-image-results/by-input/"
        "${_INPUT_DIGEST}/"
    )


def test_cloud_build_context_contains_only_worker_inputs() -> None:
    patterns = Path(".gcloudignore").read_text(encoding="utf-8").splitlines()
    image_inputs = IMAGE_INPUTS.read_text(encoding="utf-8").splitlines()

    assert patterns[0].startswith("#")
    assert "**" in patterns
    assert "!uv.lock" in patterns
    assert "!deploy/developer-compute-salad/Dockerfile" in patterns
    assert "!deploy/developer-compute-salad/image-inputs.txt" in patterns
    assert "!deploy/developer-compute-salad/github_known_hosts" not in patterns
    assert "!scripts/development/" in patterns
    assert "!scripts/development/compute/" in patterns
    assert "!scripts/development/compute/salad_worker.py" in patterns
    assert "!scripts/developer_compute/" not in patterns
    assert len(image_inputs) == len(set(image_inputs))
    assert all(Path(path).is_file() for path in image_inputs)
    assert set(image_inputs) - {".gcloudignore"} == {
        pattern.removeprefix("!")
        for pattern in patterns
        if pattern.startswith("!") and Path(pattern.removeprefix("!")).is_file()
    }


def test_salad_entrypoints_use_the_nested_development_package() -> None:
    workflow = CI.read_text(encoding="utf-8")
    worker = Path("deploy/developer-compute-salad/start-worker").read_text(
        encoding="utf-8"
    )

    assert "scripts.development.compute.salad_state" in workflow
    assert "scripts.development.compute.salad_blue_green" in workflow
    assert "scripts.development.compute.salad_worker_server" in worker
    assert "scripts.developer_compute" not in workflow
    assert "scripts.developer_compute" not in worker
