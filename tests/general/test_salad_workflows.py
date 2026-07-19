"""Static contracts for operator-gated Salad workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

IMAGE = Path(".github/workflows/salad-worker-image.yml")
PILOT = Path(".github/workflows/salad-pilot.yml")
CLOUD_BUILD = Path("deploy/developer-compute-salad/cloudbuild.publish.yaml")
DOCKER_IGNORE = Path(".dockerignore")
GCLOUD_IGNORE = Path(".gcloudignore")


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_salad_pilot_is_manual_and_does_not_modify_authoritative_ci() -> None:
    workflow = _workflow(PILOT)

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["jobs"]["pilot"]["environment"] == "salad-pilot"
    assert workflow["jobs"]["pilot"]["runs-on"] == [
        "self-hosted",
        "Linux",
        "X64",
        "robot-ci",
    ]
    assert workflow[True]["workflow_dispatch"]["inputs"]["replicas"] == {
        "description": "Explicit worker count for this pilot",
        "required": True,
        "default": "1",
        "type": "choice",
        "options": ["1", "4"],
    }
    assert workflow[True]["workflow_dispatch"]["inputs"]["rollout_image"] == {
        "description": (
            "Apply the configured image with protected registry authentication"
        ),
        "required": True,
        "default": False,
        "type": "boolean",
    }
    text = PILOT.read_text(encoding="utf-8")
    assert "scripts.developer_compute.salad_session start" in text
    assert "scripts.developer_compute.salad_session rollout-image" in text
    assert "scripts.development_dispatch" in text
    assert "--provider salad" in text
    assert "just salad-session-start" not in text
    assert "SALAD_API_KEY" not in workflow["jobs"]["pilot"]["env"]
    assert (
        workflow["jobs"]["pilot"]["env"]["SALAD_REPLICAS"] == "${{ inputs.replicas }}"
    )
    assert "runner.temp" not in text
    assert "/tmp/robot-cleaner-salad-${{ github.run_id }}-api-key" in text


def test_worker_image_is_private_ghcr_ready_and_digest_reported() -> None:
    workflow = _workflow(IMAGE)

    assert workflow[True] == {
        "workflow_dispatch": None,
        "pull_request": {"types": ["labeled"]},
    }
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert "salad-pilot-image" in workflow["jobs"]["build"]["if"]
    assert "head.repo.full_name == github.repository" in workflow["jobs"]["build"]["if"]
    assert workflow["jobs"]["build"]["runs-on"] == [
        "self-hosted",
        "Linux",
        "X64",
        "robot-ci",
    ]
    assert workflow["jobs"]["build"]["environment"] == "salad-pilot"
    text = IMAGE.read_text(encoding="utf-8")
    assert "ghcr.io/" in text
    assert "google-github-actions/auth@7c6bc770dae815cd3e89ee6cdf493a5fab2cc093" in text
    assert (
        "google-github-actions/setup-gcloud@aa5489c8933f4cc7a4f7d45035b3b1440c9c10db"
        in text
    )
    assert "cloudbuild.publish.yaml" in text
    assert "docker/build-push-action" not in text

    cloud_build = _workflow(CLOUD_BUILD)
    assert "machineType" not in cloud_build["options"]
    assert cloud_build["availableSecrets"]["secretManager"] == [
        {
            "versionName": (
                "projects/$PROJECT_ID/secrets/"
                "robot-cleaner-ghcr-packages-write/versions/latest"
            ),
            "env": "GHCR_TOKEN",
        }
    ]
    assert cloud_build["artifacts"]["objects"]["paths"] == [
        "salad-image-coordinate.txt"
    ]
    cloud_build_text = CLOUD_BUILD.read_text(encoding="utf-8")
    assert 'cache_seed="${_CACHE_IMAGE}"' in cloud_build_text
    assert 'cache_image="$${repository}:build-cache"' in cloud_build_text
    assert (
        'docker pull "$${cache_image}" || docker pull "$${cache_seed}" || true'
        in cloud_build_text
    )
    assert '--cache-from "$${cache_image}"' in cloud_build_text
    assert '--cache-from "$${cache_seed}"' in cloud_build_text
    assert "BUILDKIT_INLINE_CACHE=1" in cloud_build_text
    assert "tee /workspace/salad-image-push.log" in cloud_build_text
    assert "_CACHE_IMAGE=${CACHE_IMAGE}" in text

    for ignore_file in (DOCKER_IGNORE, GCLOUD_IGNORE):
        patterns = ignore_file.read_text(encoding="utf-8").splitlines()
        assert "gha-creds-*.json" in patterns
        assert ".env" in patterns
        assert ".env.*" in patterns
