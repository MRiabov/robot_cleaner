"""Acceptance for pytest's per-item execution deadline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_timeout_fails_the_item_without_waiting_for_the_ci_deadline(
    tmp_path: Path,
) -> None:
    test_file = tmp_path / "test_slow.py"
    test_file.write_text(
        """from time import sleep

def test_slow():
    sleep(0.2)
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
            "--timeout=0.05",
            "--timeout-method=signal",
            str(test_file),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "Timeout" in output
    assert "1 failed" in output
