from __future__ import annotations

import json
import subprocess
from pathlib import Path
from urllib.request import Request

import pytest

from scripts.development.compute import salad_runner


class Response:
    def __enter__(self) -> Response:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps({"token": "short-registration"}).encode()


class Process:
    def __init__(self, polls: list[int | None]) -> None:
        self.polls = iter(polls)
        self.returncode = 0
        self.terminated = False

    def poll(self) -> int | None:
        return next(self.polls, 0)

    def terminate(self) -> None:
        self.terminated = True
        self.returncode = 143

    def wait(self, timeout: int) -> int:
        del timeout
        return self.returncode

    def kill(self) -> None:
        self.returncode = 137

    def send_signal(self, signal_number: int) -> None:
        del signal_number
        self.terminate()


def configure_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {
        "GITHUB_REPOSITORY": "owner/repository",
        "SALAD_RUNNER_SLOT": "a",
        "SALAD_RUNNER_ROLE": "core",
        "SALAD_INSTANCE_ID": "instance-123",
        "GITHUB_RUNNER_ADMIN_TOKEN": "repo-admin",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(salad_runner.Supervisor, "_preflight", lambda _: 0)


def test_runner_consumes_admin_pat_before_starting_job_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure_environment(monkeypatch)
    root = tmp_path / "runner"
    root.mkdir()
    monkeypatch.setattr(salad_runner, "_ROOT", root)
    monkeypatch.setattr(salad_runner, "_UNHEALTHY", tmp_path / "unhealthy")
    requests: list[Request] = []
    commands: list[tuple[str, ...]] = []
    process_options: dict[str, object] = {}

    def open_request(request: Request, timeout: int) -> Response:
        assert timeout == 30
        requests.append(request)
        return Response()

    def run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        del kwargs
        commands.append(command)
        (root / ".runner").write_text("configured", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    process = Process([0])
    monkeypatch.setattr(salad_runner, "urlopen", open_request)
    monkeypatch.setattr(salad_runner.subprocess, "run", run)

    def popen(*args: object, **kwargs: object) -> Process:
        del args
        process_options.update(kwargs)
        return process

    monkeypatch.setattr(salad_runner.subprocess, "Popen", popen)

    supervisor = salad_runner.Supervisor()
    assert supervisor.run() == 0

    assert len(requests) == 1
    assert requests[0].full_url.endswith(
        "/repos/owner/repository/actions/runners/registration-token"
    )
    assert requests[0].get_header("Authorization") == "Bearer repo-admin"
    assert json.loads(requests[0].data or b"{}") == {}
    config = commands[0]
    assert "--disableupdate" in config
    assert "--ephemeral" not in config
    assert "short-registration" in config
    assert "GITHUB_RUNNER_ADMIN_TOKEN" not in salad_runner.os.environ
    environment = process_options["env"]
    assert isinstance(environment, dict)
    assert "GITHUB_RUNNER_ADMIN_TOKEN" not in environment
    assert environment["ACTIONS_RUNNER_HOOK_JOB_STARTED"].endswith("mark-busy.sh")
    assert environment["ACTIONS_RUNNER_HOOK_JOB_COMPLETED"].endswith("bounded-clean.sh")
    assert environment["QD_OFFLINE_CACHE"] == "1"
    assert environment["QD_OFFLINE_CACHE_CLEANING_POLICY"] == "never"
    assert environment["HOME"] == str(root)
    assert process_options["user"] == 10001
    assert process_options["group"] == 10001


def test_existing_registration_runs_without_calling_github(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure_environment(monkeypatch)
    root = tmp_path / "runner"
    root.mkdir()
    (root / ".runner").write_text("persistent", encoding="utf-8")
    monkeypatch.setattr(salad_runner, "_ROOT", root)
    monkeypatch.setattr(salad_runner, "_UNHEALTHY", tmp_path / "unhealthy")
    monkeypatch.setattr(
        salad_runner,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("GitHub called")),
    )
    process = Process([0])
    monkeypatch.setattr(
        salad_runner.subprocess, "Popen", lambda *args, **kwargs: process
    )

    assert salad_runner.Supervisor().run() == 0


def test_preflight_cleanup_failure_prevents_runner_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure_environment(monkeypatch)
    root = tmp_path / "runner"
    root.mkdir()
    (root / ".runner").write_text("persistent", encoding="utf-8")
    monkeypatch.setattr(salad_runner, "_ROOT", root)
    monkeypatch.setattr(salad_runner.Supervisor, "_preflight", lambda _: 1)
    monkeypatch.setattr(salad_runner, "_UNHEALTHY", tmp_path / "unhealthy")
    monkeypatch.setattr(
        salad_runner.subprocess,
        "Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("runner started")),
    )

    with pytest.raises(RuntimeError, match="CLEANUP_FAILED"):
        salad_runner.Supervisor().run()


def test_cleanup_failure_quarantines_and_terminates_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure_environment(monkeypatch)
    root = tmp_path / "runner"
    root.mkdir()
    (root / ".runner").write_text("persistent", encoding="utf-8")
    unhealthy = tmp_path / "unhealthy"
    unhealthy.write_text("failed", encoding="utf-8")
    monkeypatch.setattr(salad_runner, "_ROOT", root)
    monkeypatch.setattr(salad_runner, "_UNHEALTHY", unhealthy)
    process = Process([None, None])
    monkeypatch.setattr(
        salad_runner.subprocess, "Popen", lambda *args, **kwargs: process
    )
    monkeypatch.setattr(
        salad_runner.time, "sleep", lambda _: unhealthy.write_text("failed")
    )

    assert salad_runner.Supervisor().run() == 70
    assert process.terminated is True


def test_runner_rejects_missing_admin_authority(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_environment(monkeypatch)
    monkeypatch.delenv("GITHUB_RUNNER_ADMIN_TOKEN")

    with pytest.raises(RuntimeError, match="CONFIGURATION_INVALID"):
        salad_runner.Supervisor()


def test_replacement_registers_after_github_recovers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure_environment(monkeypatch)
    root = tmp_path / "runner"
    root.mkdir()
    monkeypatch.setattr(salad_runner, "_ROOT", root)
    monkeypatch.setattr(salad_runner, "_UNHEALTHY", tmp_path / "unhealthy")
    monkeypatch.setattr(
        salad_runner,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(salad_runner.URLError("down")),
    )
    with pytest.raises(RuntimeError, match="REGISTRATION_UNAVAILABLE"):
        salad_runner.Supervisor().run()

    configure_environment(monkeypatch)
    monkeypatch.setattr(salad_runner, "urlopen", lambda *args, **kwargs: Response())

    def configure(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        del kwargs
        (root / ".runner").write_text("configured", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(salad_runner.subprocess, "run", configure)
    monkeypatch.setattr(
        salad_runner.subprocess, "Popen", lambda *args, **kwargs: Process([0])
    )
    assert salad_runner.Supervisor().run() == 0
    assert (root / ".runner").is_file()
