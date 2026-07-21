"""Acceptance for pytest's configurable slow-phase reporter."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_duration_reporter_lists_only_phases_above_configured_threshold(
    tmp_path: Path,
) -> None:
    test_file = tmp_path / "test_phases.py"
    test_file.write_text(
        """from time import sleep

def test_fast():
    sleep(0.001)

def test_slow():
    sleep(0.03)
""",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-n",
            "0",
            "--durations=0",
            "--durations-min=0.02",
            str(test_file),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    duration_section = result.stdout.split("slowest durations", maxsplit=1)[1]
    assert "test_slow" in duration_section
    assert "test_fast" not in duration_section
