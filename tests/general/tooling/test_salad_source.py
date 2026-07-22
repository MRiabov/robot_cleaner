import subprocess
import tarfile
from pathlib import Path

import pytest

from scripts.development.compute.salad_source import (
    apply_salad_source_overlay,
    create_salad_source_overlay,
    source_tree_digest,
)


def _repository(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repository"
    root.mkdir()
    subprocess.run(("git", "init", "-q"), cwd=root, check=True)
    subprocess.run(
        ("git", "config", "user.email", "test@example.com"), cwd=root, check=True
    )
    subprocess.run(("git", "config", "user.name", "Test"), cwd=root, check=True)
    (root / ".gitignore").write_text(".env.local\nignored/\n", encoding="utf-8")
    (root / "tracked.txt").write_text("base\n", encoding="utf-8")
    subprocess.run(("git", "add", "."), cwd=root, check=True)
    subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)
    revision = subprocess.run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return root, revision


def test_salad_overlay_is_deterministic_and_reconstructs_dirty_source(
    tmp_path: Path,
) -> None:
    root, revision = _repository(tmp_path)
    (root / "tracked.txt").write_text("dirty\n", encoding="utf-8")
    (root / "new.py").write_text("print('new')\n", encoding="utf-8")
    (root / ".env.local").write_text("SECRET=ignored\n", encoding="utf-8")

    first = create_salad_source_overlay(root, revision, tmp_path / "first.tar.gz")
    second = create_salad_source_overlay(root, revision, tmp_path / "second.tar.gz")
    checkout = tmp_path / "checkout"
    subprocess.run(("git", "clone", "-q", str(root), str(checkout)), check=True)
    subprocess.run(("git", "checkout", "-q", revision), cwd=checkout, check=True)
    manifest = apply_salad_source_overlay(first.path, checkout)

    assert first.sha256 == second.sha256
    assert tuple(item.path for item in manifest.files) == ("new.py",)
    assert (checkout / "tracked.txt").read_text() == "dirty\n"
    assert (checkout / "new.py").read_text() == "print('new')\n"
    assert not (checkout / ".env.local").exists()
    assert source_tree_digest(checkout, revision) == first.manifest.source_digest


def test_salad_overlay_includes_unpushed_commits_from_fetchable_base(
    tmp_path: Path,
) -> None:
    root, revision = _repository(tmp_path)
    (root / "tracked.txt").write_text("committed later\n", encoding="utf-8")
    subprocess.run(("git", "commit", "-am", "later", "-q"), cwd=root, check=True)

    overlay = create_salad_source_overlay(root, revision, tmp_path / "overlay.tar.gz")
    checkout = tmp_path / "checkout"
    subprocess.run(("git", "clone", "-q", str(root), str(checkout)), check=True)
    subprocess.run(("git", "checkout", "-q", revision), cwd=checkout, check=True)

    apply_salad_source_overlay(overlay.path, checkout)

    assert (checkout / "tracked.txt").read_text() == "committed later\n"


def test_salad_overlay_rejects_tracked_credentials(tmp_path: Path) -> None:
    root, revision = _repository(tmp_path)
    (root / ".env").write_text("SECRET=value\n", encoding="utf-8")
    subprocess.run(("git", "add", "-f", ".env"), cwd=root, check=True)

    with pytest.raises(ValueError, match="SALAD_SOURCE_CREDENTIAL_PATH"):
        create_salad_source_overlay(root, revision, tmp_path / "source.tar.gz")


def test_salad_overlay_omits_untracked_runtime_artifacts(tmp_path: Path) -> None:
    root, revision = _repository(tmp_path)
    telemetry = root / "artifacts/development/job-dispatch/invocations.jsonl"
    telemetry.parent.mkdir(parents=True)
    telemetry.write_text('{"status":"started"}\n', encoding="utf-8")
    (root / "new.py").write_text("pass\n", encoding="utf-8")

    overlay = create_salad_source_overlay(root, revision, tmp_path / "source.tar.gz")

    assert tuple(item.path for item in overlay.manifest.files) == ("new.py",)


def test_salad_overlay_streams_untracked_files_without_loading_them_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, revision = _repository(tmp_path)
    payload = root / "large-input.json"
    payload.write_bytes(b"x" * (2 * 1024 * 1024))
    original_read_bytes = Path.read_bytes

    def guarded_read_bytes(path: Path) -> bytes:
        if path == payload:
            raise AssertionError("large untracked input was loaded as one byte string")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read_bytes)

    overlay = create_salad_source_overlay(root, revision, tmp_path / "source.tar.gz")

    assert overlay.manifest.files[0].path == "large-input.json"
    assert overlay.manifest.files[0].size_bytes == 2 * 1024 * 1024


def test_salad_overlay_rejects_archive_traversal(tmp_path: Path) -> None:
    root, revision = _repository(tmp_path)
    checkout = tmp_path / "checkout"
    subprocess.run(("git", "clone", "-q", str(root), str(checkout)), check=True)
    subprocess.run(("git", "checkout", "-q", revision), cwd=checkout, check=True)
    archive = tmp_path / "malicious.tar.gz"
    payload = tmp_path / "payload"
    payload.write_text("bad", encoding="utf-8")
    with tarfile.open(archive, "w:gz") as stream:
        stream.add(payload, arcname="../escaped")

    with pytest.raises(ValueError, match="SALAD_OVERLAY_ARCHIVE_PATH_INVALID"):
        apply_salad_source_overlay(archive, checkout)
