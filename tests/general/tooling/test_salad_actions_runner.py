from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from urllib.request import Request

import pytest

from scripts.development.compute.salad_actions_runner import SaladActionsRunner


class _Response:
    def __init__(self, payload: object) -> None:
        self.payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


def test_runner_registration_never_exposes_admin_pat_to_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner_root = tmp_path / "runner"
    runner_root.mkdir()
    (runner_root / "config.sh").touch()
    (runner_root / "run.sh").touch()
    requests: list[Request] = []
    commands: list[tuple[tuple[str, ...], dict[str, str]]] = []

    def opener(request: Request, *, timeout: int) -> _Response:
        assert timeout == 30
        requests.append(request)
        return _Response({"token": "short-lived-registration-token"})

    def run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        environment = kwargs["env"]
        assert isinstance(environment, dict)
        commands.append((command, environment))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setenv("SALAD_GITHUB_RUNNER_ADMIN_TOKEN", "repo-admin-pat")
    worker = SaladActionsRunner(
        repository="MRiabov/robot_cleaner",
        slot="a",
        instance_id="instance-1",
        admin_token="repo-admin-pat",
        runner_root=runner_root,
        opener=opener,
        run_command=run,
    )

    assert worker.run_once() == 0

    assert requests[0].headers["Authorization"] == "Bearer repo-admin-pat"
    assert "repo-admin-pat" not in " ".join(commands[0][0])
    assert "short-lived-registration-token" in commands[0][0]
    assert all(
        "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" not in environment
        for _command, environment in commands
    )
    assert "--ephemeral" in commands[0][0]
    assert "--disableupdate" in commands[0][0]
    assert any("salad-ci-a" in argument for argument in commands[0][0])


def test_runner_consumes_admin_pat_from_supervisor_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_REPOSITORY", "MRiabov/robot_cleaner")
    monkeypatch.setenv("SALAD_RUNNER_SLOT", "b")
    monkeypatch.setenv("SALAD_INSTANCE_ID", "instance-2")
    monkeypatch.setenv("SALAD_GITHUB_RUNNER_ADMIN_TOKEN", "repo-admin-pat")

    runner = SaladActionsRunner.from_environment()

    assert runner.slot == "b"
    assert runner.instance_id == "instance-2"
    assert "SALAD_GITHUB_RUNNER_ADMIN_TOKEN" not in os.environ


def test_runner_cleans_credentials_and_workspace_but_preserves_cache(
    tmp_path: Path,
) -> None:
    runner_root = tmp_path / "runner"
    work = runner_root / "_work"
    checkout = work / "repository"
    checkout.mkdir(parents=True)
    (checkout / "source.py").write_text("dirty\n", encoding="utf-8")
    for name in (".credentials", ".credentials_rsaparams", ".runner"):
        (runner_root / name).write_text("credential\n", encoding="utf-8")
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "warm").write_text("retained\n", encoding="utf-8")
    runner = SaladActionsRunner(
        repository="MRiabov/robot_cleaner",
        slot="a",
        instance_id="instance-1",
        admin_token="repo-admin-pat",
        runner_root=runner_root,
    )

    runner._clean_runner_state()

    assert not checkout.exists()
    assert not any(
        (runner_root / name).exists()
        for name in (".credentials", ".credentials_rsaparams", ".runner")
    )
    assert (cache / "warm").read_text(encoding="utf-8") == "retained\n"


@pytest.mark.parametrize("slot", ("", "c"))
def test_runner_rejects_unknown_slot(slot: str) -> None:
    with pytest.raises(ValueError, match="SALAD_ACTIONS_SLOT_INVALID"):
        SaladActionsRunner(
            repository="MRiabov/robot_cleaner",
            slot=slot,
            instance_id="instance",
            admin_token="token",
        )
