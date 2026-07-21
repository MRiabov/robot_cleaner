from __future__ import annotations

import subprocess
from pathlib import Path


def test_emergency_compute_pool_additions_stay_below_fifteen_hundred() -> None:
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run(
        ("git", "diff", "--numstat", "origin/main", "--", "."),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    additions = 0
    for line in result.stdout.splitlines():
        added, _, path = line.split("\t", 2)
        if not path.startswith(("tests/", "docs/")) and path != "AGENTS.md":
            additions += int(added)
    assert additions <= 1499, f"production/config additions: {additions} > 1499"
