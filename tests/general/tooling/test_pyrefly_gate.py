"""The type gate's own test: it passes a fitting call and fails a mismatched one."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

MISMATCHED_CALL = """\
def takes_int(value: int) -> int:
    return value


takes_int("not an int")
"""

FITTING_CALL = """\
def takes_int(value: int) -> int:
    return value


takes_int(1)
"""

PROJECT = """\
[tool.pyrefly]
preset = "strict"
project-includes = ["**/*.py"]
min-severity = "warn"
"""


def _check(tmp_path: Path, source: str) -> subprocess.CompletedProcess[str]:
    """Run the pinned checker over one temporary module and its config."""
    pyrefly = shutil.which("pyrefly")
    assert pyrefly is not None, "pyrefly is pinned in the dev dependency group"
    project = tmp_path / "pyproject.toml"
    project.write_text(PROJECT, encoding="utf-8")
    (tmp_path / "sample.py").write_text(source, encoding="utf-8")
    return subprocess.run(
        (pyrefly, "check", "--config", str(project)),
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_a_fitting_call_passes(tmp_path: Path) -> None:
    completed = _check(tmp_path, FITTING_CALL)

    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_a_mismatched_argument_fails(tmp_path: Path) -> None:
    completed = _check(tmp_path, MISMATCHED_CALL)

    assert completed.returncode == 1, completed.stdout + completed.stderr
    assert "bad-argument-type" in completed.stdout + completed.stderr
