"""Machine-stage orchestration for the final M8 qualification command."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from robot_cleaner.evaluation.features.policy_qualification.procedural_scene_evaluator import (
    M8EvaluationExitCode,
)
from scripts.qualification import run_final_scene_qualification


def test_orchestrator_attempts_all_machine_stages_before_fail_closed_evaluation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    measurement = tmp_path / "review"
    evaluation = tmp_path / "evaluation"

    def neutral(arguments: list[str]) -> int:
        calls.append("neutral")
        output = Path(arguments[arguments.index("--output-dir") + 1])
        output.mkdir(parents=True, exist_ok=True)
        (output / "neutral-corpus-report.json").write_text("{}\n", encoding="utf-8")
        return 0

    def corpus(arguments: list[str]) -> int:
        calls.append("corpus")
        assert arguments[arguments.index("--o8-profile") + 1] == "M8_REVIEW"
        return 1

    def populations(arguments: list[str]) -> int:
        del arguments
        calls.append("populations")
        return 0

    def evaluate(
        output_dir: Path, *, scene_artifacts_dir: Path
    ) -> tuple[object, object]:
        del output_dir, scene_artifacts_dir
        calls.append("evaluate")
        return SimpleNamespace(
            status="M8_INCOMPLETE"
        ), M8EvaluationExitCode.M8_INCOMPLETE

    monkeypatch.setattr(run_final_scene_qualification, "generate_neutral", neutral)
    monkeypatch.setattr(run_final_scene_qualification, "execute_corpus", corpus)
    monkeypatch.setattr(
        run_final_scene_qualification, "reserve_populations", populations
    )
    monkeypatch.setattr(
        run_final_scene_qualification, "evaluate_procedural_environments", evaluate
    )

    exit_code = run_final_scene_qualification.main(
        [
            "--count",
            "1",
            "--audit-dir",
            str(measurement),
            "--evaluation-dir",
            str(evaluation),
        ]
    )

    assert exit_code == M8EvaluationExitCode.M8_INCOMPLETE
    assert calls == ["neutral", "corpus", "populations", "evaluate"]
    report = json.loads(
        (evaluation / "m8-final-preparation-report.json").read_text(encoding="utf-8")
    )
    assert report["corpus_exit_code"] == 1
    assert report["evaluation_status"] == "M8_INCOMPLETE"
