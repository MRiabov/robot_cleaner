#!/usr/bin/env python3
"""Bind independent M8 visual-review decisions to exact selected renders."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8CorpusExecutionReport,
    M8ReviewSelection,
    M8VisualReviewSubmission,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    close_visual_review,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--submission", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args(arguments)
    selection = M8ReviewSelection.model_validate_json(
        options.selection.read_text(encoding="utf-8")
    )
    execution = M8CorpusExecutionReport.model_validate_json(
        options.execution.read_text(encoding="utf-8")
    )
    submission = M8VisualReviewSubmission.model_validate_json(
        options.submission.read_text(encoding="utf-8")
    )
    closure = close_visual_review(selection, execution, submission)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(
        closure.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(options.output)  # noqa: T201 - run output
    return 0 if not closure.failed_unit_ids else 1


if __name__ == "__main__":
    raise SystemExit(main())
