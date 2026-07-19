"""Static contracts for operator-gated Salad workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

IMAGE = Path(".github/workflows/salad-worker-image.yml")
PILOT = Path(".github/workflows/salad-pilot.yml")


def _workflow(path: Path) -> dict[object, object]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_salad_pilot_is_manual_and_does_not_modify_authoritative_ci() -> None:
    workflow = _workflow(PILOT)

    assert workflow[True] == {"workflow_dispatch": workflow[True]["workflow_dispatch"]}
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["jobs"]["pilot"]["environment"] == "salad-pilot"
    text = PILOT.read_text(encoding="utf-8")
    assert "just salad-session-start" in text
    assert "--provider salad" in text
    assert "SALAD_API_KEY" not in workflow["jobs"]["pilot"]["env"]


def test_worker_image_is_private_ghcr_ready_and_digest_reported() -> None:
    workflow = _workflow(IMAGE)

    assert workflow[True] == {
        "workflow_dispatch": None,
        "pull_request": {"types": ["labeled"]},
    }
    assert workflow["permissions"] == {"contents": "read", "packages": "write"}
    assert "salad-pilot-image" in workflow["jobs"]["build"]["if"]
    assert "head.repo.full_name == github.repository" in workflow["jobs"]["build"]["if"]
    assert workflow["jobs"]["build"]["runs-on"] == [
        "self-hosted",
        "Linux",
        "X64",
        "robot-ci",
    ]
    text = IMAGE.read_text(encoding="utf-8")
    assert "ghcr.io/" in text
    assert "steps.build.outputs.digest" in text
    assert "@10e90e3645eae34f1e60eeb005ba3a3d33f178e8" in text
