"""Deterministic affected-test selection and duration-balanced sharding."""

from __future__ import annotations

import os
import subprocess
from collections import defaultdict
from collections.abc import Iterable, Mapping
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from scripts.developer_compute.contracts import (
    ExecutionProfile,
    TestNode,
    TestPlan,
    TestSelectionReason,
)

_FULL_TIER_PATHS = {
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/ci.yml",
    "tests/conftest.py",
    "tests/general/conftest.py",
    "tests/simulation/conftest.py",
}
_FULL_TIER_FRAGMENTS = (
    "conftest.py",
    "genesis_ci_atlas",
    "genesis_lifecycle",
    "materialization",
    "development_dispatch",
)


class KnownFailure(BaseModel):
    """One node retained until two complete green main runs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    node_id: str = Field(pattern=r"^tests/[^\n]+")
    first_failure_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    latest_failure_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    consecutive_main_passes: int = Field(default=0, ge=0, le=1)


class KnownFailureLedger(BaseModel):
    """Versioned known-failure state derived only from authoritative main CI."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = Field(
        default="known-failure-ledger-v1", pattern=r"^known-failure-ledger-v1$"
    )
    baseline_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    failures: tuple[KnownFailure, ...] = ()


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


def build_test_plan(
    *,
    base_revision: str,
    source_digest: str,
    profile: ExecutionProfile,
    all_nodes: Iterable[str],
    changed_paths: Iterable[str],
    direct_test_dependencies: Mapping[str, Iterable[str]],
    safety_canaries: Iterable[str],
    known_failures: Iterable[str],
    durations: Mapping[str, float],
    requested_shards: int,
) -> TestPlan:
    """Select explicit tests and assign them using stable longest-first packing."""
    available = tuple(sorted(set(all_nodes)))
    available_set = set(available)
    paths = tuple(sorted(set(changed_paths)))
    full_tier = any(_forces_full_tier(path) for path in paths)
    reasons: dict[str, set[TestSelectionReason]] = defaultdict(set)
    if full_tier:
        for node_id in available:
            reasons[node_id].add(TestSelectionReason.FULL_TIER)
    else:
        for path in paths:
            if path.startswith("tests/"):
                _select_test_file(path, available, reasons)
            for node_id in direct_test_dependencies.get(path, ()):
                if node_id in available_set:
                    reasons[node_id].add(TestSelectionReason.DEPENDENCY)
    for node_id in safety_canaries:
        if node_id in available_set:
            reasons[node_id].add(TestSelectionReason.SAFETY_CANARY)
    for node_id in known_failures:
        if node_id in available_set:
            reasons[node_id].add(TestSelectionReason.KNOWN_FAILURE)
    if not reasons:
        raise ValueError("TEST_PLAN_NO_AFFECTED_NODES")
    assignments = duration_balanced_shards(
        {node_id: max(0.001, durations.get(node_id, 1.0)) for node_id in reasons},
        requested_shards,
    )
    nodes = tuple(
        TestNode(
            node_id=node_id,
            reasons=tuple(sorted(node_reasons, key=str)),
            estimated_seconds=max(0.001, durations.get(node_id, 1.0)),
            shard=assignments[node_id],
        )
        for node_id, node_reasons in sorted(reasons.items())
    )
    return TestPlan(
        base_revision=base_revision,
        source_digest=source_digest,
        profile=profile,
        requested_shards=requested_shards,
        nodes=nodes,
    )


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


def update_known_failure_ledger(
    ledger: KnownFailureLedger,
    *,
    main_revision: str,
    failed_nodes: Iterable[str],
    completed_successfully: bool,
) -> KnownFailureLedger:
    """Retain failures until two later complete authoritative main passes."""
    failed = set(failed_nodes)
    previous = {item.node_id: item for item in ledger.failures}
    updated: list[KnownFailure] = []
    for node_id in sorted(set(previous) | failed):
        item = previous.get(node_id)
        if node_id in failed:
            updated.append(
                KnownFailure(
                    node_id=node_id,
                    first_failure_revision=(
                        item.first_failure_revision if item else main_revision
                    ),
                    latest_failure_revision=main_revision,
                    consecutive_main_passes=0,
                )
            )
        elif item is not None:
            passes = item.consecutive_main_passes + (1 if completed_successfully else 0)
            if passes < 2:
                updated.append(
                    item.model_copy(update={"consecutive_main_passes": passes})
                )
    return KnownFailureLedger(
        baseline_revision=main_revision
        if completed_successfully
        else ledger.baseline_revision,
        failures=tuple(updated),
    )


def source_tree_digest(paths: Iterable[Path], root: Path) -> str:
    """Hash ordered path names and bytes for an immutable plan identity."""
    digest = sha256()
    for path in sorted(paths, key=lambda item: item.as_posix()):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8") + b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _forces_full_tier(path: str) -> bool:
    return path in _FULL_TIER_PATHS or any(
        fragment in path for fragment in _FULL_TIER_FRAGMENTS
    )


def _select_test_file(
    path: str,
    available: tuple[str, ...],
    reasons: dict[str, set[TestSelectionReason]],
) -> None:
    for node_id in available:
        if node_id == path or node_id.startswith(f"{path}::"):
            reasons[node_id].add(TestSelectionReason.CHANGED)
