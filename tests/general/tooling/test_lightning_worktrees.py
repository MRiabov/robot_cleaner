from __future__ import annotations

import json
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

import pytest

from scripts.development.lightning_studio import LightningStudioSettings
from scripts.development.lightning_worktrees import (
    OVERLAY_MANIFEST,
    build_commit_bundle,
    build_dirty_overlay,
    dirty_overlay_paths,
    remote_cleanup_script,
    remote_finish_job_command,
    remote_git_state_command,
    remote_job_command,
    remote_job_recipe_command,
    remote_prepare_job_command,
    remote_workspace,
    validate_job_id,
)


def settings() -> LightningStudioSettings:
    return LightningStudioSettings(
        name="robot-cleaner",
        teamspace="owner/teamspace",
        ssh="s_studio@ssh.lightning.ai",
    )


def initialize_repository(root: Path) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "lightning-worktree@example.test"],
        cwd=root,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Lightning Worktree Test"],
        cwd=root,
        check=True,
    )
    (root / ".gitignore").write_text("artifacts/\n.env\n", encoding="utf-8")
    (root / "kept.py").write_text("value = 1\n", encoding="utf-8")
    (root / "deleted.py").write_text("delete = True\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "initial"], cwd=root, check=True)


@pytest.mark.parametrize("value", ["", "../escape", "job/child", "-option", "a" * 129])
def test_job_id_rejects_remote_path_escape(value: str) -> None:
    with pytest.raises(ValueError, match="job id"):
        validate_job_id(value)


def test_remote_workspace_uses_persistent_git_and_isolated_job_roots() -> None:
    workspace = remote_workspace(settings(), "render-20260717-abc123")

    assert workspace.git_dir == PurePosixPath(
        "/teamspace/studios/this_studio/.robot-cleaner-render-git"
    )
    assert workspace.path == PurePosixPath(
        "/teamspace/studios/this_studio/.robot-cleaner-render-jobs/"
        "render-20260717-abc123"
    )
    assert workspace.environments_dir.name == ".robot-cleaner-render-venvs"


def test_dirty_overlay_contains_only_changed_untracked_and_deleted_source(
    tmp_path: Path,
) -> None:
    initialize_repository(tmp_path)
    (tmp_path / "kept.py").write_text("value = 2\n", encoding="utf-8")
    (tmp_path / "deleted.py").unlink()
    (tmp_path / "new.py").write_text("new = True\n", encoding="utf-8")
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts" / "render.png").write_bytes(b"png")
    archive_path = tmp_path / "overlay.tar.gz"

    copied, deleted = dirty_overlay_paths(tmp_path)
    build_dirty_overlay(tmp_path, archive_path)

    assert copied == (Path("kept.py"), Path("new.py"))
    assert deleted == (Path("deleted.py"),)
    with tarfile.open(archive_path, mode="r:gz") as archive:
        assert set(archive.getnames()) == {"kept.py", "new.py", OVERLAY_MANIFEST}
        manifest_file = archive.extractfile(OVERLAY_MANIFEST)
        assert manifest_file is not None
        manifest = json.loads(manifest_file.read())
    assert manifest == {"version": 1, "deleted": ["deleted.py"]}


def test_commit_bundle_bootstraps_and_then_imports_incremental_commit(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    initialize_repository(source)
    first_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=source,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    first_bundle = tmp_path / "first.bundle"
    build_commit_bundle(source, first_bundle, first_revision, None)
    bare = tmp_path / "objects.git"
    subprocess.run(["git", "init", "--bare", "--quiet", bare], check=True)
    subprocess.run(
        [
            "git",
            f"--git-dir={bare}",
            "fetch",
            str(first_bundle),
            "HEAD:refs/render-dispatch/latest",
        ],
        check=True,
    )

    (source / "kept.py").write_text("value = 3\n", encoding="utf-8")
    subprocess.run(["git", "add", "kept.py"], cwd=source, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "second"], cwd=source, check=True)
    second_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=source,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    second_bundle = tmp_path / "second.bundle"
    build_commit_bundle(source, second_bundle, second_revision, first_revision)
    subprocess.run(
        [
            "git",
            f"--git-dir={bare}",
            "fetch",
            str(second_bundle),
            "HEAD:refs/render-dispatch/latest",
        ],
        check=True,
    )

    imported = subprocess.run(
        ["git", f"--git-dir={bare}", "rev-parse", "refs/render-dispatch/latest"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert imported == second_revision
    assert second_bundle.stat().st_size < first_bundle.stat().st_size

    subprocess.run(
        ["git", "checkout", "--quiet", "-b", "divergent", first_revision],
        cwd=source,
        check=True,
    )
    (source / "kept.py").write_text("value = 4\n", encoding="utf-8")
    subprocess.run(["git", "add", "kept.py"], cwd=source, check=True)
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "divergent"], cwd=source, check=True
    )
    divergent_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=source,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    divergent_bundle = tmp_path / "divergent.bundle"
    build_commit_bundle(source, divergent_bundle, divergent_revision, second_revision)
    subprocess.run(
        [
            "git",
            f"--git-dir={bare}",
            "fetch",
            str(divergent_bundle),
            "+HEAD:refs/render-dispatch/latest",
        ],
        check=True,
    )
    replaced = subprocess.run(
        ["git", f"--git-dir={bare}", "rev-parse", "refs/render-dispatch/latest"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert replaced == divergent_revision


def test_remote_git_state_probe_executes_against_existing_object_store(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    initialize_repository(source)
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=source,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    configured = LightningStudioSettings(
        name="robot-cleaner",
        teamspace="owner/teamspace",
        ssh="s_studio@ssh.lightning.ai",
        repo_dir=PurePosixPath(str(tmp_path / "repo")),
    )
    workspace = remote_workspace(configured, "probe-job")
    bundle = tmp_path / "snapshot.bundle"
    build_commit_bundle(source, bundle, revision, None)
    subprocess.run(["git", "init", "--bare", "--quiet", workspace.git_dir], check=True)
    subprocess.run(
        [
            "git",
            f"--git-dir={workspace.git_dir}",
            "fetch",
            str(bundle),
            "HEAD:refs/render-dispatch/latest",
        ],
        check=True,
    )

    result = subprocess.run(
        ["bash", "-c", remote_git_state_command(workspace, revision)],
        check=True,
        capture_output=True,
        text=True,
    )

    assert json.loads(result.stdout) == {
        "head_exists": True,
        "latest_revision": revision,
    }


def test_remote_commands_isolate_jobs_share_locked_dependencies_and_expire() -> None:
    workspace = remote_workspace(settings(), "job-123")
    state = remote_git_state_command(workspace, "a" * 40)
    cleanup = remote_cleanup_script(workspace, 86_400)
    prepare = remote_prepare_job_command(
        workspace,
        "a" * 40,
        PurePosixPath(
            "/teamspace/studios/this_studio/.robot-cleaner-transfer/job.bundle"
        ),
        PurePosixPath(
            "/teamspace/studios/this_studio/.robot-cleaner-transfer/job.tar.gz"
        ),
        86_400,
    )
    recipe = remote_job_recipe_command(
        workspace,
        "render-m8-p1-fixture",
        ("artifacts/job-123",),
        1,
    )
    validation = remote_job_command(
        workspace,
        ("uv", "run", "--locked", "pytest", "tests/general/test_example.py"),
        0,
    )
    finish = remote_finish_job_command(workspace)

    assert "cat-file" in state
    assert '"head_exists"' in state
    assert "time.time() - 86400" in cleanup
    assert 'worktree", "remove", "--force' in cleanup
    assert 'candidate.name.startswith(("overlay-", "snapshot-"))' in cleanup
    assert str(workspace.jobs_dir) in cleanup
    assert "flock" in prepare
    assert "+HEAD:refs/render-dispatch/latest" in prepare
    assert "worktree add --detach" in prepare
    assert "unsafe overlay deletion" in prepare
    assert "test ! -e" in prepare
    assert "UV_PROJECT_ENVIRONMENT" in recipe
    assert "sha256sum uv.lock" in recipe
    assert "--no-install-project" in recipe
    assert "UV_NO_SYNC=1" in recipe
    assert str(workspace.path / "src") in recipe
    assert ".robot-cleaner-genesis-cpu-cache-1" in recipe
    assert "pytest tests/general/test_example.py" in validation
    assert ".robot-cleaner-genesis-cpu-cache-0" in validation
    assert "--no-install-project" in validation
    assert ".render-job-finished" in finish
    assert ".render-job-active" in finish
