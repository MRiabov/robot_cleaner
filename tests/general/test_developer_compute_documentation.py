from __future__ import annotations

import re
from pathlib import Path

DOCUMENTS = (
    Path("docs/software/developer-compute.md"),
    Path("docs/decisions/0012-unified-developer-compute-provider.md"),
    Path("docs/development/developer-compute-runbook.md"),
    Path("docs/development/tasks/developer-compute-platform.md"),
)


def test_compute_documents_have_no_broken_relative_markdown_links() -> None:
    for document in DOCUMENTS:
        content = document.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", content):
            if "://" in target or target.startswith("#"):
                continue
            path = (document.parent / target.split("#", 1)[0]).resolve()
            assert path.exists(), f"{document}: {target}"


def test_agent_policy_names_local_remote_and_fallback_boundaries() -> None:
    instructions = Path("AGENTS.md").read_text(encoding="utf-8")

    assert "at most 100 simulator-neutral tests" in instructions
    assert "duration-balanced" in instructions
    assert "`--local-only`" in instructions
    assert "`--remote`" in instructions
    assert "Lightning is a manual fallback only" in instructions
    assert "runs in Lightning" not in instructions


def test_tracker_keeps_pr_draft_until_external_evidence_is_real() -> None:
    tracker = DOCUMENTS[-1].read_text(encoding="utf-8")

    assert "external pilot and canary acceptance pending" in tracker
    assert "ten CX33 cold runs and ten warm runs" in tracker
    assert "Draft PR is marked ready only" in tracker
