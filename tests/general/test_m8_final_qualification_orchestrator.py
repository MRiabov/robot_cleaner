"""Machine-stage orchestration for the final M8 qualification command."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from robot_cleaner.policy.procedural_qualification_runner import M8EvaluationExitCode
from scripts import run_m8_final_qualification


def test_orchestrator_attempts_all_machine_stages_before_fail_closed_evaluation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    evidence = tmp_path / "evidence"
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

    def evaluate(output_dir: Path, *, evidence_dir: Path) -> tuple[object, object]:
        del output_dir, evidence_dir
        calls.append("evaluate")
        return SimpleNamespace(
            status="M8_INCOMPLETE"
        ), M8EvaluationExitCode.M8_INCOMPLETE

    monkeypatch.setattr(run_m8_final_qualification, "generate_neutral", neutral)
    monkeypatch.setattr(run_m8_final_qualification, "execute_corpus", corpus)
    monkeypatch.setattr(run_m8_final_qualification, "reserve_populations", populations)
    monkeypatch.setattr(
        run_m8_final_qualification, "evaluate_procedural_environments", evaluate
    )

    exit_code = run_m8_final_qualification.main(
        [
            "--count",
            "1",
            "--evidence-dir",
            str(evidence),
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
