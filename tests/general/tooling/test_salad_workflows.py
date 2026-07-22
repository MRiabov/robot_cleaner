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
RUNNER_CLOUD_BUILD = Path("deploy/ci-salad-runner/cloudbuild.publish.yaml")
RUNNER_IMAGE_INPUTS = Path("deploy/ci-salad-runner/image-inputs.txt")
OVH_COORDINATOR = ["self-hosted", "Linux", "X64", "robot-ci-control"]
QUEUE_COORDINATOR = [
    "self-hosted",
    "Linux",
    "X64",
    "robot-ci-queue-coordinator",
]


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_authoritative_ci_pins_every_compute_job_to_one_salad_slot() -> None:
    workflow = _workflow(CI)
    text = CI.read_text(encoding="utf-8")

    assert workflow[True]["pull_request"] is None
    assert workflow[True]["push"] == {"branches": ["main"]}
    assert "concurrency" not in workflow
    assert "head.repo.full_name == github.repository" in workflow["jobs"]["plan"]["if"]
    assert set(workflow["jobs"]) == {
        "plan",
        "image",
        "prepare",
        "canary",
        "activate",
        "quality",
        "general",
        "environment-generation",
        "scale",
        "simulation",
        "health-evidence",
    }
    for name in ("plan", "image", "prepare", "activate", "health-evidence"):
        assert workflow["jobs"][name]["runs-on"] == OVH_COORDINATOR
    for name in (
        "canary",
        "quality",
        "general",
        "environment-generation",
        "simulation",
    ):
        assert "needs." in workflow["jobs"][name]["runs-on"]
        assert "self-hosted" in workflow["jobs"][name]["runs-on"]
    assert workflow["jobs"]["general"]["needs"] == ["plan", "activate", "quality"]
    assert "strategy" not in workflow["jobs"]["general"]
    assert "shards" not in workflow["jobs"]["plan"]["outputs"]
    assert workflow["jobs"]["environment-generation"]["needs"] == [
        "plan",
        "activate",
        "quality",
        "general",
    ]
    assert workflow["jobs"]["scale"]["needs"] == ["plan", "activate", "quality"]
    assert (
        workflow["jobs"]["scale"]["uses"] == "./.github/workflows/salad-reconcile.yml"
    )
    simulation = workflow["jobs"]["simulation"]
    assert simulation["needs"] == ["plan", "activate", "general"]
    assert simulation["strategy"]["fail-fast"] is False
    assert "simulation_lanes" in simulation["strategy"]["matrix"]["tier"]
    assert workflow["jobs"]["canary"]["strategy"]["matrix"]["copy"] == [0, 1]
    assert workflow["jobs"]["canary"]["if"] == "needs.prepare.outputs.rollout == 'true'"
    assert workflow["env"]["PYTHONPATH"].endswith("/src:${{ github.workspace }}")
    general_checkout = workflow["jobs"]["general"]["steps"][0]
    assert general_checkout["with"]["fetch-depth"] == 0
    assert "needs.canary.result == 'success'" in workflow["jobs"]["activate"]["if"]
    assert "needs.canary.result == 'failure'" not in workflow["jobs"]["activate"]["if"]
    assert workflow["jobs"]["quality"]["if"] == (
        "always() && needs.activate.result == 'success'"
    )
    assert "needs.quality.result == 'success'" in workflow["jobs"]["general"]["if"]
    assert workflow["jobs"]["scale"]["if"] == (
        "always() && needs.plan.result == 'success' && "
        "needs.activate.result == 'success' && needs.quality.result == 'success'"
    )
    assert "needs.general.result == 'success'" in simulation["if"]
    assert (
        "needs.general.result == 'success'"
        in workflow["jobs"]["environment-generation"]["if"]
    )
    assert "needs.environment-generation" not in simulation["if"]
    assert workflow["jobs"]["health-evidence"]["if"] == (
        "always() && needs.plan.outputs.full == 'true'"
    )
    health_uses = [
        step.get("uses", "") for step in workflow["jobs"]["health-evidence"]["steps"]
    ]
    assert any(use.startswith("astral-sh/setup-uv@") for use in health_uses)
    assert "ubuntu-" not in text
    assert "SALAD_GITHUB_SOURCE_TOKEN" not in text
    assert "salad-ci-general-full" in text
    assert "matrix.shard" not in text
    assert "outputs.shards" not in text
    assert "salad-ci-environment-generation" in text
    assert 'just "salad-ci-${TIER}-full"' in text
    justfile = Path("Justfile").read_text(encoding="utf-8")
    assert "salad-ci-genesis-full:" in justfile
    assert "salad-ci-robotics-full:" in justfile
    assert "actions/cache/restore@" in text and "actions/cache/save@" in text
    assert 'restore-keys: "genesis-cpu-v5-${{ runner.os }}-${{ hashFiles' in text
    assert "\\ngenesis-cpu-v5-${{ runner.os }}-" in text
    assert "/cache/genesis" in text and "/cache/quadrants" in text
    assert "salad_pool prepare" in text and "salad_pool activate" in text
    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" in text
    assert "inputs-${DIGEST}" in text
    assert "gh run rerun" not in text
    assert "salad-job-v" not in text
    assert "SALAD_WORKER_INTERRUPTED" not in text
    assert "environment-generation-junit.xml" in justfile
    assert "robotics-junit.xml" in justfile


def test_manual_workflow_routes_then_executes_on_the_shared_slot() -> None:
    workflow = _workflow(MANUAL)
    route = workflow["jobs"]["route"]
    execute = workflow["jobs"]["execute"]

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert workflow["permissions"] == {"contents": "read", "actions": "read"}
    assert route["runs-on"] == OVH_COORDINATOR
    assert route["environment"] == "salad"
    assert "needs.route.outputs.label" in execute["runs-on"]
    assert workflow["jobs"]["scale"]["needs"] == "route"
    assert (
        workflow["jobs"]["scale"]["uses"] == "./.github/workflows/salad-reconcile.yml"
    )
    text = MANUAL.read_text(encoding="utf-8")
    assert execute["timeout-minutes"] == 90
    assert workflow["env"]["PYTHONPATH"].endswith("/src:${{ github.workspace }}")
    assert execute["steps"][0]["with"]["fetch-depth"] == 0
    assert "ubuntu-" not in text
    assert "scripts.development.compute.github_job" in text
    assert "SALAD_GITHUB_SOURCE_TOKEN" not in text
    assert "salad_pool route" in text
    assert "/v1/capability" not in text
    assert "::add-mask::$URL" in text
    assert "overlay_key" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "overlay_url" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "artifact_key" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "artifact_url" in workflow[True]["workflow_dispatch"]["inputs"]
    assert "needs.route.outputs.label" in execute["runs-on"]
    assert "--upload-file" in text


def test_runner_pool_reconciles_every_five_minutes() -> None:
    workflow = _workflow(RECONCILE)
    job = workflow["jobs"]["reconcile"]
    text = RECONCILE.read_text(encoding="utf-8")

    assert workflow[True]["schedule"] == [{"cron": "*/5 * * * *"}]
    assert workflow[True]["workflow_call"] is None
    assert job["runs-on"] == OVH_COORDINATOR
    assert job["environment"] == "salad"
    assert "salad_pool reconcile" in text
    assert "SALAD_GHCR_READ_TOKEN" in text
    assert "SALAD_POOL_REGISTRY_CREDENTIAL_PATH" in text
    assert "SALAD_POOL_GHCR_TOKEN_MISSING" in text
    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" in text
    assert "SALAD_POOL_GITHUB_ADMIN_MISSING" in text


def test_main_health_and_watchdog_run_twice_daily_on_ovh() -> None:
    health_workflow = _workflow(HEALTH)
    health = HEALTH.read_text(encoding="utf-8")
    watchdog = WATCHDOG.read_text(encoding="utf-8")

    assert health_workflow["permissions"] == {
        "contents": "read",
        "actions": "read",
        "issues": "write",
        "id-token": "write",
    }
    assert health_workflow["jobs"]["full-ci"]["secrets"] == "inherit"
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


def test_cloud_build_context_contains_only_declared_image_inputs() -> None:
    patterns = Path(".gcloudignore").read_text(encoding="utf-8").splitlines()
    image_inputs = {
        *IMAGE_INPUTS.read_text(encoding="utf-8").splitlines(),
        *RUNNER_IMAGE_INPUTS.read_text(encoding="utf-8").splitlines(),
    }

    assert patterns[0].startswith("#")
    assert "**" in patterns
    assert "!uv.lock" in patterns
    assert "!deploy/developer-compute-salad/Dockerfile" in patterns
    assert "!deploy/developer-compute-salad/image-inputs.txt" in patterns
    assert "!deploy/ci-salad-runner/Dockerfile" in patterns
    assert "!deploy/ci-salad-runner/image-inputs.txt" in patterns
    assert "!deploy/developer-compute-salad/github_known_hosts" not in patterns
    assert "!scripts/development/" in patterns
    assert "!scripts/development/compute/" in patterns
    assert "!scripts/development/compute/salad_worker.py" in patterns
    assert "!scripts/developer_compute/" not in patterns
    assert all(Path(path).is_file() for path in image_inputs)
    assert image_inputs - {".gcloudignore"} == {
        pattern.removeprefix("!")
        for pattern in patterns
        if pattern.startswith("!") and Path(pattern.removeprefix("!")).is_file()
    }


def test_salad_entrypoints_use_the_nested_development_package() -> None:
    workflow = CI.read_text(encoding="utf-8")
    worker = Path("deploy/developer-compute-salad/start-worker").read_text(
        encoding="utf-8"
    )

    assert "scripts.development.compute.github_job" in MANUAL.read_text(
        encoding="utf-8"
    )
    assert "scripts.development.compute.salad_pool" in workflow
    assert "scripts.development.compute.salad_worker_server" in worker
    assert "scripts.developer_compute" not in workflow
    assert "scripts.developer_compute" not in worker
