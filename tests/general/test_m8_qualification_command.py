"""Acceptance tests for the single M8 qualification command and suite runners."""

import json
from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.cli import app
from robot_cleaner.domain.procedural_qualification import QualificationStatus
from robot_cleaner.policy.procedural_qualification_runner import (
    M8EvaluationExitCode,
    M8SuiteName,
    evaluate_procedural_environments,
)


def test_default_command_runs_all_four_suites_writes_evidence_and_reports_incomplete(
    tmp_path: Path,
) -> None:
    output = tmp_path / "evaluation"

    result = CliRunner().invoke(
        app,
        ["evaluate-procedural-environments", "--output-dir", str(output)],
    )

    assert result.exit_code == M8EvaluationExitCode.M8_INCOMPLETE
    artifact_dir = next(output.iterdir())
    assert artifact_dir.name == json.loads(result.stdout)["qualification_input_digest"]
    summary = json.loads((artifact_dir / "summary.json").read_text())
    assert summary["status"] == "M8_INCOMPLETE"
    assert summary["selected_suites"] == [item.value for item in M8SuiteName]
    assert {path.name for path in (artifact_dir / "suite-results").glob("*.json")} == {
        f"{item.value}.json" for item in M8SuiteName
    }
    assert {path.name for path in artifact_dir.glob("*.json")} >= {
        "artifact-index.json",
        "coverage-matrix.json",
        "cost-report.json",
        "revisions.json",
        "summary.json",
    }


def test_identical_runs_are_byte_identical_and_a_selected_suite_is_a_development_aid(
    tmp_path: Path,
) -> None:
    first, first_code = evaluate_procedural_environments(tmp_path / "first")
    second, second_code = evaluate_procedural_environments(tmp_path / "second")
    selected, selected_code = evaluate_procedural_environments(
        tmp_path / "selected", M8SuiteName.NEUTRAL_PROPERTY
    )

    assert first_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert second_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert selected_code is M8EvaluationExitCode.SUCCESS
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
            tmp_path / "first" / first.qualification_input_digest / relative_path
        ).read_bytes() == (
            tmp_path / "second" / second.qualification_input_digest / relative_path
        ).read_bytes()


def test_each_non_pass_result_class_produces_a_nonzero_qualification_exit(
    tmp_path: Path,
) -> None:
    for status in (
        QualificationStatus.FAIL,
        QualificationStatus.UNSUPPORTED,
        QualificationStatus.DEFERRED,
    ):
        report, exit_code = evaluate_procedural_environments(
            tmp_path / status.value.lower(),
            M8SuiteName.NEUTRAL_PROPERTY,
            injected_status=status,
        )

        assert report.suite_results[0].status is status
        assert exit_code is M8EvaluationExitCode.QUALIFICATION_FAILED
