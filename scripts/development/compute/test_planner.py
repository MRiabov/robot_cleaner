"""Pytest collection and deterministic duration-balanced sharding."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path


def collect_pytest_nodes(root: Path, selection: tuple[str, ...]) -> tuple[str, ...]:
    """Collect node IDs without importing or initializing Genesis itself."""
    if not selection:
        raise ValueError("TEST_COLLECTION_SELECTION_EMPTY")
    result = subprocess.run(
        (
            "uv",
            "run",
            "--locked",
            "pytest",
            "--collect-only",
            "-q",
            "-n",
            "0",
            *selection,
        ),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GENESIS_TEST_COLLECTION_ONLY": "1"},
    )
    nodes = tuple(
        sorted(
            {
                line.strip()
                for line in result.stdout.splitlines()
                if line.strip().startswith("tests/") and "::" in line
            }
        )
    )
    if not nodes:
        raise ValueError("TEST_COLLECTION_NO_NODES")
    return nodes


def duration_balanced_shards(
    durations: Mapping[str, float], requested_shards: int
) -> dict[str, int]:
    """Apply deterministic longest-processing-time assignment to up to four shards."""
    if not 1 <= requested_shards <= 4:
        raise ValueError("TEST_PLAN_SHARD_COUNT_INVALID")
    totals = [0.0] * requested_shards
    assignments: dict[str, int] = {}
    for node_id, duration in sorted(
        durations.items(), key=lambda item: (-item[1], item[0])
    ):
        shard = min(range(requested_shards), key=lambda index: (totals[index], index))
        assignments[node_id] = shard
        totals[shard] += duration
    return assignments
