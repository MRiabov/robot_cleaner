"""Acceptance tests for the artifact-driven M8 qualification command."""

import json
from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.evaluation.features.policy_qualification.procedural_scene_evaluator import (
    M8EvaluationExitCode,
    M8PolicyQualificationSuiteName,
    evaluate_procedural_environments,
)
from robot_cleaner.orchestration.cli.main import app


def test_default_command_runs_all_four_suites_and_reports_missing_evidence(
    tmp_path: Path,
) -> None:
    output = tmp_path / "evaluation"
    measurement = tmp_path / "review"

    result = CliRunner().invoke(
        app,
        [
            "evaluate-procedural-environments",
            "--output-dir",
            str(output),
            "--audit-dir",
            str(measurement),
        ],
    )

    assert result.exit_code == M8EvaluationExitCode.M8_INCOMPLETE
    document = json.loads(result.stdout)
    assert document["status"] == "M8_INCOMPLETE"
    assert document["selected_suites"] == [
        item.value for item in M8PolicyQualificationSuiteName
    ]
    assert set(document["missing_required_artifacts"]) == {
        "neutral",
        "execution",
        "pane_coverage",
        "pane_coverage_specification",
        "review_selection",
        "review_closure",
        "seed_catalog",
    }
    scene_artifacts_dir = output / document["policy_qualification_input_digest"]
    assert {
        path.name
        for path in (scene_artifacts_dir / "policy-qualification-suite-results").glob(
            "*.json"
        )
    } == {f"{item.value}.json" for item in M8PolicyQualificationSuiteName}
    assert {path.name for path in scene_artifacts_dir.glob("*.json")} >= {
        "scene-artifacts-index.json",
        "pane-coverage-matrix.json",
        "cost-report.json",
        "seed-audit.json",
        "revisions.json",
        "summary.json",
    }
    costs = json.loads(
        (scene_artifacts_dir / "cost-report.json").read_text(encoding="utf-8")
    )
    assert costs == {"execution_aggregate": None, "policy_qualification_suite_count": 4}


def test_missing_evidence_runs_are_byte_identical_and_selected_suite_still_fails_closed(
    tmp_path: Path,
) -> None:
    measurement = tmp_path / "missing"
    first, first_code = evaluate_procedural_environments(
        tmp_path / "first", scene_artifacts_dir=measurement
    )
    second, second_code = evaluate_procedural_environments(
        tmp_path / "second", scene_artifacts_dir=measurement
    )
    selected, selected_code = evaluate_procedural_environments(
        tmp_path / "selected",
        M8PolicyQualificationSuiteName.NEUTRAL_PROPERTY,
        scene_artifacts_dir=measurement,
    )

    assert first_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert second_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert selected_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert first == second
    assert selected.selected_suites == (
        M8PolicyQualificationSuiteName.NEUTRAL_PROPERTY,
    )
    for relative_path in (
        "scene-artifacts-index.json",
        "pane-coverage-matrix.json",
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
    measurement = tmp_path / "review"
    measurement.mkdir()
    (measurement / "neutral-corpus-report.json").write_text("{}\n", encoding="utf-8")

    report, exit_code = evaluate_procedural_environments(
        tmp_path / "evaluation", scene_artifacts_dir=measurement
    )

    assert exit_code is M8EvaluationExitCode.M8_INCOMPLETE
    assert report.invalid_artifacts
    assert all(
        result.status.value == "FAIL"
        for result in report.policy_qualification_suite_results
    )
