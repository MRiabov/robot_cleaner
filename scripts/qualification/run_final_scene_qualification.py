#!/usr/bin/env python3
"""Run every machine-owned M8-FINAL stage, then evaluate available evidence."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from robot_cleaner.orchestration.qualification.procedural_environment import (
    M8EvaluationExitCode,
    evaluate_procedural_environments,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from scripts.environment.generate_neutral_corpus import main as generate_neutral
from scripts.qualification.close_visual_review import main as close_review
from scripts.qualification.execute_final_scene_corpus import main as execute_corpus
from scripts.qualification.final_scene_assets import add_m8_final_asset_arguments
from scripts.qualification.reserve_populations import main as reserve_populations


class M8PreparationReport(BaseModel):
    """Exit accounting for all machine stages, including attempted failures."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    neutral_exit_code: int
    corpus_exit_code: int | None
    population_exit_code: int
    review_closure_exit_code: int | None
    evaluation_exit_code: int
    evaluation_status: str


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--count", type=int, default=1_000)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument(
        "--synthesis-plan",
        type=Path,
        default=Path("config/procedural-environments/m8-synthesis-plan-v2.json"),
    )
    add_m8_final_asset_arguments(parser, default_o8_profile=O8CatalogProfile.M8_REVIEW)
    parser.add_argument("--review-submission", type=Path)
    options = parser.parse_args(arguments)
    options.evidence_dir.mkdir(parents=True, exist_ok=True)
    neutral_code = generate_neutral(
        [
            "--plan",
            str(options.synthesis_plan),
            "--count",
            str(options.count),
            "--output-dir",
            str(options.evidence_dir),
        ]
    )
    neutral_report = options.evidence_dir / "neutral-corpus-report.json"
    corpus_arguments = [
        "--neutral-report",
        str(neutral_report),
        "--count",
        str(options.count),
        "--output-dir",
        str(options.evidence_dir),
        "--o8-manifest",
        str(options.o8_manifest),
        "--o8-profile",
        "M8_REVIEW",
        "--texture-manifest",
        str(options.texture_manifest),
        "--o7-source-manifest",
        str(options.o7_source_manifest),
    ]
    if options.cache_root is not None:
        corpus_arguments.extend(("--cache-root", str(options.cache_root)))
    if options.o7_asset_root is not None:
        corpus_arguments.extend(("--o7-asset-root", str(options.o7_asset_root)))
    if options.offline_assets:
        corpus_arguments.append("--offline-assets")
    corpus_code = execute_corpus(corpus_arguments) if neutral_report.is_file() else None
    population_code = reserve_populations(["--output-dir", str(options.evidence_dir)])
    closure_code = None
    if options.review_submission is not None:
        closure_code = close_review(
            [
                "--selection",
                str(options.evidence_dir / "m8-review-selection.json"),
                "--execution",
                str(options.evidence_dir / "m8-corpus-execution-report.json"),
                "--submission",
                str(options.review_submission),
                "--output",
                str(options.evidence_dir / "m8-visual-review-closure.json"),
            ]
        )
    evaluation, evaluation_code = evaluate_procedural_environments(
        options.evaluation_dir, evidence_dir=options.evidence_dir
    )
    report = M8PreparationReport(
        neutral_exit_code=neutral_code,
        corpus_exit_code=corpus_code,
        population_exit_code=population_code,
        review_closure_exit_code=closure_code,
        evaluation_exit_code=int(evaluation_code),
        evaluation_status=evaluation.status,
    )
    report_path = options.evaluation_dir / "m8-final-preparation-report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(report_path)  # noqa: T201 - command result
    machine_failed = any(
        code not in (None, 0)
        for code in (neutral_code, corpus_code, population_code, closure_code)
    )
    if machine_failed and evaluation_code is M8EvaluationExitCode.SUCCESS:
        return int(M8EvaluationExitCode.QUALIFICATION_FAILED)
    return int(evaluation_code)


if __name__ == "__main__":
    raise SystemExit(main())
