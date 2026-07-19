import subprocess
import tarfile
from pathlib import Path

import pytest

from scripts.developer_compute.salad_source import (
    create_salad_source_archive,
    extract_salad_source_archive,
)


def _repository(tmp_path: Path) -> Path:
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
    return root


def test_salad_source_is_deterministic_and_includes_dirty_files(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    (root / "tracked.txt").write_text("dirty\n", encoding="utf-8")
    (root / "new.py").write_text("print('new')\n", encoding="utf-8")
    (root / ".env.local").write_text("SECRET=ignored\n", encoding="utf-8")

    first = create_salad_source_archive(root, tmp_path / "first.tar.gz")
    second = create_salad_source_archive(root, tmp_path / "second.tar.gz")
    extracted = tmp_path / "extracted"
    manifest = extract_salad_source_archive(first.path, extracted)

    assert first.sha256 == second.sha256
    assert tuple(item.path for item in manifest.files) == (
        ".gitignore",
        "new.py",
        "tracked.txt",
    )
    assert (extracted / "source/tracked.txt").read_text() == "dirty\n"


def test_salad_source_rejects_tracked_credentials(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    (root / ".env").write_text("SECRET=value\n", encoding="utf-8")
    subprocess.run(("git", "add", "-f", ".env"), cwd=root, check=True)

    with pytest.raises(ValueError, match="SALAD_SOURCE_CREDENTIAL_PATH"):
        create_salad_source_archive(root, tmp_path / "source.tar.gz")


def test_salad_source_omits_untracked_runtime_artifacts(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    telemetry = root / "artifacts/development/job-dispatch/invocations.jsonl"
    telemetry.parent.mkdir(parents=True)
    telemetry.write_text('{"status":"started"}\n', encoding="utf-8")

    archive = create_salad_source_archive(root, tmp_path / "source.tar.gz")

    assert "artifacts/development/job-dispatch/invocations.jsonl" not in {
        item.path for item in archive.manifest.files
    }


def test_salad_source_rejects_tracked_runtime_artifacts(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    artifact = root / "artifacts/result.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("{}\n", encoding="utf-8")
    subprocess.run(("git", "add", "-f", artifact), cwd=root, check=True)

    with pytest.raises(ValueError, match="SALAD_SOURCE_CREDENTIAL_PATH"):
        create_salad_source_archive(root, tmp_path / "source.tar.gz")


def test_salad_source_rejects_archive_traversal(tmp_path: Path) -> None:
    archive = tmp_path / "malicious.tar.gz"
    payload = tmp_path / "payload"
    payload.write_text("bad", encoding="utf-8")
    with tarfile.open(archive, "w:gz") as stream:
        stream.add(payload, arcname="../escaped")

    with pytest.raises(ValueError, match="SALAD_SOURCE_ARCHIVE_PATH_INVALID"):
        extract_salad_source_archive(archive, tmp_path / "destination")
