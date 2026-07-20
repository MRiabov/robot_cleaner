"""Requirements for the bounded Genesis CI scene-cache helper."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCRIPT = Path("scripts/development/manage_genesis_cache.py")


def run_cache_script(*arguments: str) -> subprocess.CompletedProcess[str]:
    """Run the cache helper through the current Python interpreter."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        check=False,
        capture_output=True,
        text=True,
    )


def test_report_does_not_modify_a_genesis_scene_cache(tmp_path: Path) -> None:
    cache_root = tmp_path / "genesis"
    cache_root.mkdir()
    artifact = cache_root / "scene.gsd"
    artifact.write_bytes(b"scene")

    result = run_cache_script("--cache-root", str(cache_root))

    assert result.returncode == 0
    assert artifact.read_bytes() == b"scene"
    assert "files=1 bytes=5 removed_files=0 removed_bytes=0" in result.stdout


def test_pruning_removes_oldest_derived_scene_artifact_first(tmp_path: Path) -> None:
    cache_root = tmp_path / "genesis"
    cache_root.mkdir()
    old_artifact = cache_root / "old.gsd"
    recent_artifact = cache_root / "recent.gsd"
    old_artifact.write_bytes(b"old")
    recent_artifact.write_bytes(b"recent")
    old_timestamp = (datetime.now(tz=UTC) - timedelta(days=1)).timestamp()
    os.utime(old_artifact, (old_timestamp, old_timestamp))

    result = run_cache_script(
        "--cache-root",
        str(cache_root),
        "--maximum-bytes",
        str(len(b"recent")),
    )

    assert result.returncode == 0
    assert not old_artifact.exists()
    assert recent_artifact.read_bytes() == b"recent"
    assert "files=1 bytes=6 removed_files=1 removed_bytes=3" in result.stdout


def test_negative_cache_budget_fails_without_deleting_artifacts(tmp_path: Path) -> None:
    cache_root = tmp_path / "genesis"
    cache_root.mkdir()
    artifact = cache_root / "scene.gsd"
    artifact.write_bytes(b"scene")

    result = run_cache_script(
        "--cache-root",
        str(cache_root),
        "--maximum-bytes",
        "-1",
    )

    assert result.returncode != 0
    assert artifact.read_bytes() == b"scene"
    assert "maximum_bytes must not be negative" in result.stderr
