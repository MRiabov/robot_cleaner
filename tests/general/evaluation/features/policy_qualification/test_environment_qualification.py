"""Acceptance tests for the artifact-driven policy qualification evaluator."""

from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.procedural_scene_evaluator import (
    M8EvaluationExitCode,
    M8PolicyQualificationSuiteName,
    evaluate_procedural_environments,
)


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
