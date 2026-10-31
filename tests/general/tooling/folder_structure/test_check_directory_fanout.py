"""Unit tests for the fan-out rule; the tree itself is checked by the script."""

from __future__ import annotations

import subprocess
from pathlib import Path

from scripts.development.checks.folder_structure.check_directory_fanout import (
    FANOUT_LIMIT,
    FEATURE_CONTAINER_LIMIT,
    GrandfatheredDirectory,
    fanout_count,
    fanout_limit,
    is_exempt,
    record_problems,
    tracked_directory_entries,
    violations,
)


def test_limit_follows_the_rule_table() -> None:
    assert fanout_limit("docs/runtime/features/stability", {}) == FANOUT_LIMIT
    assert fanout_limit("docs/simulation/scene/features", {}) == FEATURE_CONTAINER_LIMIT
    assert fanout_limit("tests/general/tooling", {"tests/general/tooling": 14}) == 14
    assert is_exempt("")
    assert is_exempt("docs")
    assert is_exempt("docs/hardware/images")
    assert not is_exempt("tests/general")


def test_a_directory_over_its_limit_is_a_violation() -> None:
    entries = {
        "feature": frozenset(f"file{index}.md" for index in range(FANOUT_LIMIT + 1))
    }

    problems = violations(entries, {})

    assert len(problems) == 1
    assert problems[0].startswith(
        f"feature holds {FANOUT_LIMIT + 1} entries and allows"
    )


def test_grandfathered_records_fail_when_stale_or_missing() -> None:
    record = GrandfatheredDirectory(path="feature", entries=12, reason="until the move")
    full = frozenset(f"file{index}.md" for index in range(record.entries))

    assert record_problems({"feature": full}, (record,)) == []
    assert any(
        problem.startswith("feature holds 10 entries")
        for problem in record_problems(
            {"feature": frozenset(f"file{index}.md" for index in range(FANOUT_LIMIT))},
            (record,),
        )
    )
    assert record_problems({}, (record,)) == [
        "feature is gone; delete these from GRANDFATHERED"
    ]


def test_grandfathered_record_may_not_repeat_an_exemption() -> None:
    record = GrandfatheredDirectory(path="docs", entries=12, reason="exempt already")

    problems = record_problems({}, (record,))

    assert "docs is already allowed a larger limit; delete the record" in problems


def test_counting_uses_tracked_immediate_entries(tmp_path: Path) -> None:
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    feature = tmp_path / "feature"
    (feature / "deep").mkdir(parents=True)
    (feature / "images").mkdir()
    (feature / "models.py").write_text("", encoding="utf-8")
    (feature / "deep" / "nested.py").write_text("", encoding="utf-8")
    (feature / "images" / "one.webp").write_bytes(b"")
    (feature / "untracked.py").write_text("", encoding="utf-8")
    subprocess.run(
        (
            "git",
            "add",
            "feature/models.py",
            "feature/deep/nested.py",
            "feature/images/one.webp",
        ),
        cwd=tmp_path,
        check=True,
    )

    entries = tracked_directory_entries(tmp_path)

    assert entries[""] == frozenset({"feature"})
    assert entries["feature"] == frozenset({"models.py", "deep", "images"})
    assert fanout_count(entries["feature"]) == 2
    assert fanout_count(entries["feature/deep"]) == 1
