from __future__ import annotations

import io
import json
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

import pytest
from pydantic import ValidationError

from scripts.lightning_studio import (
    R2_CREDENTIAL_KEYS,
    SYNC_MANIFEST,
    LightningAuthentication,
    LightningCIFleetSettings,
    LightningCIStudio,
    LightningStudioSettings,
    build_source_archive,
    entrypoint,
    lifecycle_environment,
    lightning_start_command,
    push_path,
    r2_credential_payload,
    remote_apply_archive_command,
    remote_bootstrap_command,
    remote_ci_provision_command,
    remote_recipe_command,
    remote_source_manifest_command,
    safe_extract,
    sync_r2_credentials,
    validate_recipe,
    validate_relative_path,
)


def settings() -> LightningStudioSettings:
    return LightningStudioSettings(
        name="robot-cleaner",
        teamspace="maksym/robotics",
        ssh="m_studio@ssh.lightning.ai",
    )


def test_settings_require_noninteractive_provider_coordinates() -> None:
    with pytest.raises(ValidationError, match="OWNER/TEAMSPACE"):
        LightningStudioSettings(
            name="robot-cleaner",
            teamspace="robotics",
            ssh="m_studio@ssh.lightning.ai",
        )
    with pytest.raises(ValidationError, match="USER@HOST"):
        LightningStudioSettings(
            name="robot-cleaner",
            teamspace="maksym/robotics",
            ssh="ssh.lightning.ai",
        )


def test_start_command_selects_named_cpu_studio_without_prompting() -> None:
    assert lightning_start_command(settings()) == (
        "lightning",
        "studio",
        "start",
        "--name",
        "robot-cleaner",
        "--teamspace",
        "maksym/robotics",
        "--machine",
        "CPU",
    )


def test_ci_provision_command_bounds_ordinary_runners_without_embedding_token() -> None:
    command = remote_ci_provision_command(
        settings(),
        "https://github.com/MRiabov/robot_cleaner",
        "2.327.1",
        "a" * 64,
        "lightning-ci-3",
    )

    assert "provision_lightning_github_runners.sh" in command
    assert "--runner-name lightning-ci-3" in command
    assert "registration" not in command.lower()

    with pytest.raises(ValueError, match="invalid Lightning CI runner name"):
        remote_ci_provision_command(
            settings(),
            "https://github.com/MRiabov/robot_cleaner",
            "2.327.1",
            "a" * 64,
            "lightning-ci-4",
        )


def test_ci_fleet_requires_unique_independent_studios() -> None:
    studios = (
        LightningCIStudio(name="ci-1", ssh="studio-1@ssh.lightning.ai"),
        LightningCIStudio(name="ci-2", ssh="studio-2@ssh.lightning.ai"),
        LightningCIStudio(name="ci-3", ssh="studio-3@ssh.lightning.ai"),
    )

    assert LightningCIFleetSettings(studios=studios).studios == studios
    with pytest.raises(ValidationError, match="unique Studio names and SSH targets"):
        LightningCIFleetSettings(studios=(studios[0], studios[0]))


def test_bootstrap_installs_process_lock_required_by_runner_launcher() -> None:
    assert "util-linux" in remote_bootstrap_command(settings())


def test_ssh_only_configuration_can_run_but_cannot_manage_lifecycle() -> None:
    ssh_only = LightningStudioSettings(ssh="m_studio@ssh.lightning.ai")

    assert "render-m8-p1-fixture" in remote_recipe_command(
        ssh_only, "render-m8-p1-fixture", ()
    )
    with pytest.raises(ValueError, match="LIGHTNING_STUDIO_NAME"):
        lightning_start_command(ssh_only)


def test_lifecycle_credentials_are_passed_through_environment_not_commands() -> None:
    authentication = LightningAuthentication(
        user_id="user-id",
        api_key="private-api-key",
    )

    environment = lifecycle_environment(authentication)

    assert environment["LIGHTNING_USER_ID"] == "user-id"
    assert environment["LIGHTNING_API_KEY"] == "private-api-key"
    assert "private-api-key" not in lightning_start_command(settings())


def test_r2_payload_excludes_cloudflare_management_credentials(tmp_path: Path) -> None:
    source = tmp_path / ".env.r2"
    source.write_text(
        "CLOUDFLARE_ACCOUNT_ID=account\n"
        "CLOUDFLARE_API_TOKEN=management-secret\n"
        "CLOUDFLARE_R2_ACCESS_KEY_ID=access-key\n"
        "CLOUDFLARE_SECRET_ACCESS_KEY=s3-secret\n"
        "CLOUDFLARE_S3_API_ENDPOINT=https://account.r2.example\n",
        encoding="utf-8",
    )

    payload = r2_credential_payload(source).decode()

    assert tuple(line.partition("=")[0] for line in payload.splitlines()) == (
        R2_CREDENTIAL_KEYS
    )
    assert "CLOUDFLARE_ACCOUNT_ID" not in payload
    assert "management-secret" not in payload


def test_r2_provisioning_streams_secrets_over_stdin_not_ssh_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / ".env.r2"
    source.write_text(
        "CLOUDFLARE_R2_ACCESS_KEY_ID=access-key\n"
        "CLOUDFLARE_SECRET_ACCESS_KEY=s3-secret\n"
        "CLOUDFLARE_S3_API_ENDPOINT=https://account.r2.example\n",
        encoding="utf-8",
    )
    calls: list[tuple[tuple[str, ...], dict[str, object]]] = []

    def run(
        command: tuple[str, ...], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, stdout="")

    monkeypatch.setattr(subprocess, "run", run)

    assert sync_r2_credentials(settings(), tmp_path)
    assert len(calls) == 2
    commands = "\n".join(" ".join(command) for command, _ in calls)
    assert "access-key" not in commands
    assert "s3-secret" not in commands
    assert calls[1][1]["input"] == r2_credential_payload(source)
    assert "chmod 600" in calls[1][0][-1]


@pytest.mark.parametrize("value", ["", ".", "../secret", "/tmp/output"])
def test_relative_paths_reject_escape_or_ambiguous_roots(value: str) -> None:
    with pytest.raises(ValueError, match="repository-relative"):
        validate_relative_path(value)


@pytest.mark.parametrize("value", ["", "--list", "render recipe"])
def test_recipe_rejects_options_and_shell_words(value: str) -> None:
    with pytest.raises(ValueError, match="invalid just recipe"):
        validate_recipe(value)


def test_remote_recipe_preserves_arguments_and_cpu_cache_contract() -> None:
    command = remote_recipe_command(
        settings(),
        "render-m8-o4-complex-glazing",
        ("101", "profile with space", "$(touch /tmp/not-run)"),
    )

    assert "PYOPENGL_PLATFORM=egl" in command
    assert "QD_OFFLINE_CACHE=1" in command
    assert "rust-just==1.56.0" in command
    assert "'profile with space'" in command
    assert "'$(touch /tmp/not-run)'" in command


def test_source_archive_contains_git_visible_files_but_not_ignored_state(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".env\nartifacts/\n", encoding="utf-8")
    (tmp_path / "tracked.py").write_text("print('tracked')\n", encoding="utf-8")
    (tmp_path / "new.py").write_text("print('new')\n", encoding="utf-8")
    (tmp_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts" / "render.png").write_bytes(b"png")
    subprocess.run(["git", "add", ".gitignore", "tracked.py"], cwd=tmp_path, check=True)
    archive_path = tmp_path / "source.tar.gz"

    archived_paths, changed_paths = build_source_archive(tmp_path, archive_path)

    assert Path("tracked.py") in archived_paths
    assert Path("new.py") in archived_paths
    assert Path(".env") not in archived_paths
    assert changed_paths == archived_paths
    with tarfile.open(archive_path, mode="r:gz") as archive:
        names = set(archive.getnames())
        assert ".env" not in names
        assert "artifacts/render.png" not in names
        manifest_file = archive.extractfile(SYNC_MANIFEST)
        assert manifest_file is not None
        manifest = json.loads(manifest_file.read())
    assert manifest["version"] == 2
    assert sorted(manifest["files"]) == [".gitignore", "new.py", "tracked.py"]


def test_source_archive_excludes_unignored_local_artifacts_and_logs(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    (tmp_path / "source.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts" / "render.png").write_bytes(b"png")
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "application.jsonl").write_text("{}\n", encoding="utf-8")

    paths, _ = build_source_archive(tmp_path, tmp_path / "source.tar.gz")

    assert paths == (Path("source.py"),)


def test_source_archive_sends_only_files_changed_from_remote_manifest(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("*.tar.gz\n", encoding="utf-8")
    (tmp_path / "unchanged.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "changed.py").write_text("value = 2\n", encoding="utf-8")
    first_archive = tmp_path / "first.tar.gz"
    paths, _ = build_source_archive(tmp_path, first_archive)
    with tarfile.open(first_archive, mode="r:gz") as archive:
        manifest_file = archive.extractfile(SYNC_MANIFEST)
        assert manifest_file is not None
        previous = json.loads(manifest_file.read())["files"]

    (tmp_path / "changed.py").write_text("value = 3\n", encoding="utf-8")
    delta_archive = tmp_path / "delta.tar.gz"
    _, changed_paths = build_source_archive(tmp_path, delta_archive, previous)

    assert paths == (Path(".gitignore"), Path("changed.py"), Path("unchanged.py"))
    assert changed_paths == (Path("changed.py"),)
    with tarfile.open(delta_archive, mode="r:gz") as archive:
        assert set(archive.getnames()) == {"changed.py", SYNC_MANIFEST}


def test_source_archive_fails_when_visible_file_looks_like_a_credential(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    (tmp_path / "accidental.pem").write_text("secret", encoding="utf-8")

    with pytest.raises(ValueError, match="credential"):
        build_source_archive(tmp_path, tmp_path / "source.tar.gz")


def test_remote_sync_removes_only_files_owned_by_previous_manifest() -> None:
    command = remote_apply_archive_command(
        settings(),
        PurePosixPath(
            "/teamspace/studios/this_studio/robot_cleaner/"
            ".robot-cleaner-transfer/source.tar.gz"
        ),
    )

    assert SYNC_MANIFEST in command
    assert "candidate.unlink()" in command
    assert "old_paths - new_paths" in command
    assert "tar -xOf" in command
    assert "rm -rf" not in command
    assert ".robot-cleaner-genesis-cpu-cache" not in command


def test_remote_manifest_query_hashes_legacy_and_incremental_sources() -> None:
    command = remote_source_manifest_command(settings())

    assert 'raw.get("files", {}).keys()' in command
    assert "isinstance(raw, dict)" in command
    assert "hashlib.sha256" in command
    assert "set -euo pipefail" in command


def test_remote_bootstrap_retries_provider_package_lock_contention() -> None:
    command = remote_bootstrap_command(settings())

    assert "apt_with_retry update" in command
    assert 'until sudo apt-get "$@"' in command
    assert 'if [ "$attempt" -ge 30 ]; then return 1; fi' in command
    assert "sleep 2" in command
    assert "libegl1 libopengl0" in command
    assert "p7zip-full" in command


@pytest.mark.parametrize("name", [".env", "operator.pem", "access.key"])
def test_explicit_push_rejects_credential_files(tmp_path: Path, name: str) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / name).write_text("secret", encoding="utf-8")

    with pytest.raises(ValueError, match="credential"):
        push_path(settings(), tmp_path, "data")


def test_safe_extract_rejects_path_traversal(tmp_path: Path) -> None:
    archive_path = tmp_path / "malicious.tar.gz"
    payload = b"secret"
    with tarfile.open(archive_path, mode="w:gz") as archive:
        member = tarfile.TarInfo("../outside")
        member.size = len(payload)
        archive.addfile(member, io.BytesIO(payload))

    with pytest.raises(tarfile.OutsideDestinationError):
        safe_extract(archive_path, tmp_path / "destination")


def test_entrypoint_reports_missing_configuration_without_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("scripts.lightning_studio.local_env_file", lambda root: None)
    for name in (
        "LIGHTNING_STUDIO_NAME",
        "LIGHTNING_STUDIO_TEAMSPACE",
        "LIGHTNING_STUDIO_SSH",
    ):
        monkeypatch.delenv(name, raising=False)

    assert entrypoint(("sync",)) == 2
    error = capsys.readouterr().err
    assert error.startswith("LIGHTNING_CONFIG_INVALID:")
    assert "Traceback" not in error
