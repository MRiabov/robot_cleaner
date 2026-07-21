from __future__ import annotations

import io
import json
import subprocess
import tarfile
from pathlib import Path

import pytest

from scripts.development.compute import github_dispatch


def test_clean_dispatch_uses_github_without_loading_r2_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []

    def run(
        command: tuple[str, ...] | list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        del kwargs
        argv = tuple(command)
        calls.append(argv)
        output = (
            json.dumps([{"databaseId": 42, "displayTitle": "Development request-1"}])
            if argv[1:3] == ("run", "list")
            else ""
        )
        return subprocess.CompletedProcess(argv, 0, stdout=output)

    monkeypatch.setattr(github_dispatch.subprocess, "run", run)
    monkeypatch.setattr(
        github_dispatch,
        "R2Credentials",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("R2 loaded")),
    )

    run_id = github_dispatch.dispatch(
        root=tmp_path,
        request_id="request-1",
        command=("just", "check"),
        source_revision="a" * 40,
        source_dirty=False,
        source_digest="b" * 64,
    )

    assert run_id == 42
    assert calls[0][:5] == ("gh", "workflow", "run", "salad-manual.yml", "--ref")
    assert ("gh", "run", "watch", "42", "--exit-status", "--interval", "5") in calls


def test_failed_github_run_is_never_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []

    def run(
        command: tuple[str, ...] | list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        del kwargs
        argv = tuple(command)
        calls.append(argv)
        if argv[1:3] == ("run", "list"):
            output = json.dumps(
                [{"databaseId": 42, "displayTitle": "Development request-2"}]
            )
            return subprocess.CompletedProcess(argv, 0, stdout=output)
        return subprocess.CompletedProcess(
            argv, 1 if argv[1:3] == ("run", "watch") else 0, stdout=""
        )

    monkeypatch.setattr(github_dispatch.subprocess, "run", run)
    with pytest.raises(subprocess.CalledProcessError):
        github_dispatch.dispatch(
            root=tmp_path,
            request_id="request-2",
            command=("just", "check"),
            source_revision="a" * 40,
            source_dirty=False,
            source_digest="b" * 64,
        )

    assert not any("rerun" in command for command in calls)


def test_dispatch_rejects_source_change_before_github_submission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Overlay:
        path = tmp_path / "overlay.tar.gz"
        manifest = type("Manifest", (), {"source_digest": "c" * 64})()

    monkeypatch.setattr(
        github_dispatch, "create_salad_source_overlay", lambda *args: Overlay()
    )
    monkeypatch.setattr(github_dispatch, "R2Credentials", lambda **kwargs: object())
    monkeypatch.setattr(github_dispatch, "credential_files", lambda _: ())
    monkeypatch.setattr(github_dispatch, "make_r2_client", lambda _: object())
    monkeypatch.setattr(github_dispatch, "r2_bucket", lambda _: "bucket")
    monkeypatch.setattr(
        github_dispatch.subprocess,
        "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("GitHub called")),
    )

    with pytest.raises(RuntimeError, match="SOURCE_CHANGED"):
        github_dispatch.dispatch(
            root=tmp_path,
            request_id="request-3",
            command=("just", "check"),
            source_revision="a" * 40,
            source_dirty=True,
            source_digest="b" * 64,
        )


def test_remote_artifact_extraction_rejects_parent_escape(tmp_path: Path) -> None:
    archive = tmp_path / "result.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        member = tarfile.TarInfo("../outside")
        member.size = 1
        stream.addfile(member, io.BytesIO(b"x"))

    with pytest.raises(ValueError, match="ARTIFACT_PATH_INVALID"):
        github_dispatch._extract(archive, tmp_path / "root")
