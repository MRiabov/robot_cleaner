"""Acceptance tests for the artifact-driven M8 qualification command."""

import json
from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.evaluation.features.policy_qualification.procedural_scene_evaluator import (
    M8EvaluationExitCode,
    M8SuiteName,
    evaluate_procedural_environments,
)
from robot_cleaner.orchestration.cli.main import app


def test_default_command_runs_all_four_suites_and_reports_missing_evidence(
    tmp_path: Path,
) -> None:
    output = tmp_path / "evaluation"
    evidence = tmp_path / "evidence"

    result = CliRunner().invoke(
        app,
        [
            "evaluate-procedural-environments",
            "--output-dir",
            str(output),
            "--evidence-dir",
            str(evidence),
        ],
    )

    assert result.exit_code == M8EvaluationExitCode.M8_INCOMPLETE
    payload = json.loads(result.stdout)
    assert payload["status"] == "M8_INCOMPLETE"
    assert payload["selected_suites"] == [item.value for item in M8SuiteName]
    assert set(payload["missing_required_artifacts"]) == {
        "neutral",
        "execution",
        "coverage",
        "coverage_specification",
        "review_selection",
        "review_closure",
        "population_catalog",
    }
    artifact_dir = output / payload["policy_qualification_input_digest"]
    assert {path.name for path in (artifact_dir / "suite-results").glob("*.json")} == {
        f"{item.value}.json" for item in M8SuiteName
    }
    assert {path.name for path in artifact_dir.glob("*.json")} >= {
        "artifact-index.json",
        "coverage-matrix.json",
        "cost-report.json",
        "population-audit.json",
        "revisions.json",
        "summary.json",
    }
    costs = json.loads((artifact_dir / "cost-report.json").read_text(encoding="utf-8"))
    assert costs == {"execution_aggregate": None, "suite_count": 4}


def test_missing_evidence_runs_are_byte_identical_and_selected_suite_still_fails_closed(
    tmp_path: Path,
) -> None:
    evidence = tmp_path / "missing"
    first, first_code = evaluate_procedural_environments(
        tmp_path / "first", evidence_dir=evidence
    )
    second, second_code = evaluate_procedural_environments(
        tmp_path / "second", evidence_dir=evidence
    )
    selected, selected_code = evaluate_procedural_environments(
        tmp_path / "selected",
        M8SuiteName.NEUTRAL_PROPERTY,
        evidence_dir=evidence,
    )

    assert first_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert second_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert selected_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert first == second
    assert selected.selected_suites == (M8SuiteName.NEUTRAL_PROPERTY,)
    for relative_path in (
        "artifact-index.json",
        "coverage-matrix.json",
        "cost-report.json",
        "revisions.json",
        "summary.json",
    ):
        assert (
            tmp_path / "first" / first.policy_qualification_input_digest / relative_path
        ).read_bytes() == (
            tmp_path
            / "second"
            / second.policy_qualification_input_digest
            / relative_path
        ).read_bytes()


def test_malformed_evidence_is_reported_without_becoming_a_pass(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "neutral-corpus-report.json").write_text("{}\n", encoding="utf-8")

    report, exit_code = evaluate_procedural_environments(
        tmp_path / "evaluation", evidence_dir=evidence
    )

    assert exit_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert report.invalid_artifacts
    assert all(result.status.value == "FAIL" for result in report.suite_results)
