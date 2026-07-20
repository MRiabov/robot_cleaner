"""Collect and execute one deterministic duration-balanced general-test shard."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from scripts.development.compute.test_planner import (
    collect_pytest_nodes,
    duration_balanced_shards,
)


def selected_nodes(
    *,
    root: Path,
    selectors: tuple[str, ...],
    duration_file: Path,
    shard_index: int,
    shard_count: int,
) -> tuple[str, ...]:
    """Return one stable shard, falling back to unit estimates for new nodes."""
    durations: dict[str, float] = {}
    if duration_file.exists():
        payload = json.loads(duration_file.read_text(encoding="utf-8"))
        if payload.get("schema_version") != "test-durations-v1":
            raise ValueError("TEST_DURATION_BASELINE_VERSION_INVALID")
        durations = {
            str(node_id): float(seconds)
            for node_id, seconds in payload.get("durations_seconds", {}).items()
        }
    nodes = collect_pytest_nodes(root, selectors)
    assignments = duration_balanced_shards(
        {node_id: max(0.001, durations.get(node_id, 1.0)) for node_id in nodes},
        shard_count,
    )
    return tuple(node_id for node_id in nodes if assignments[node_id] == shard_index)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard-index", type=int, required=True)
    parser.add_argument("--shard-count", type=int, required=True)
    parser.add_argument("--duration-file", type=Path, required=True)
    parser.add_argument("--junit", type=Path)
    parser.add_argument("selectors", nargs="+")
    arguments = parser.parse_args()
    if not 0 <= arguments.shard_index < arguments.shard_count <= 4:
        raise ValueError("GENERAL_SHARD_INDEX_INVALID")
    root = Path.cwd().resolve()
    nodes = selected_nodes(
        root=root,
        selectors=tuple(arguments.selectors),
        duration_file=arguments.duration_file,
        shard_index=arguments.shard_index,
        shard_count=arguments.shard_count,
    )
    if not nodes:
        raise ValueError("GENERAL_SHARD_EMPTY")
    command = (
        "uv",
        "run",
        "--locked",
        "pytest",
        *nodes,
        "-m",
        "not genesis",
        "--timeout=30",
        "--durations=0",
        "--durations-min=60.0",
        "--testmon-noselect",
    )
    if arguments.junit is not None:
        arguments.junit.parent.mkdir(parents=True, exist_ok=True)
        command = (*command, f"--junitxml={arguments.junit}")
    completed = subprocess.run(
        command,
        cwd=root,
        check=False,
    )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
