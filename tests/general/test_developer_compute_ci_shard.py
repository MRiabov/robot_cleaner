from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.developer_compute import ci_shard


def test_ci_shards_use_historical_durations_and_are_deterministic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nodes = (
        "tests/general/test_a.py::test_long",
        "tests/general/test_b.py::test_medium",
        "tests/general/test_c.py::test_short",
        "tests/general/test_d.py::test_tiny",
    )
    monkeypatch.setattr(ci_shard, "collect_pytest_nodes", lambda root, selectors: nodes)
    durations = tmp_path / "durations.json"
    durations.write_text(
        json.dumps(
            {
                "schema_version": "test-durations-v1",
                "producer_revision": "1" * 40,
                "durations_seconds": {
                    nodes[0]: 8.0,
                    nodes[1]: 5.0,
                    nodes[2]: 3.0,
                    nodes[3]: 1.0,
                },
            }
        ),
        encoding="utf-8",
    )

    first = ci_shard.selected_nodes(
        root=tmp_path,
        selectors=("tests/general",),
        duration_file=durations,
        shard_index=0,
        shard_count=2,
    )
    second = ci_shard.selected_nodes(
        root=tmp_path,
        selectors=("tests/general",),
        duration_file=durations,
        shard_index=1,
        shard_count=2,
    )

    assert set(first) | set(second) == set(nodes)
    assert set(first).isdisjoint(second)
    assert first == (nodes[0], nodes[3])
    assert second == (nodes[1], nodes[2])


def test_ci_shard_rejects_unknown_duration_baseline(tmp_path: Path) -> None:
    durations = tmp_path / "durations.json"
    durations.write_text('{"schema_version":"future"}', encoding="utf-8")

    with pytest.raises(ValueError, match="TEST_DURATION_BASELINE_VERSION_INVALID"):
        ci_shard.selected_nodes(
            root=tmp_path,
            selectors=("tests/general",),
            duration_file=durations,
            shard_index=0,
            shard_count=1,
        )
