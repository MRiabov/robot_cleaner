#!/usr/bin/env python3
"""Merge exact M8-FINAL execution shards and reproduce coverage artifacts."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from shutil import copy2, copytree

from robot_cleaner.evaluation.data.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneResult,
)
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8CorpusExecutionReport,
    M8CoverageSpecification,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.evaluation.corpus_analysis import (
    analyze_scene,
    attach_execution_metrics,
    build_coverage_report,
    select_visual_review_sample,
)
from robot_cleaner.simulation.evaluation.corpus_execution import (
    merge_m8_corpus_reports,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--neutral-report", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--coverage",
        type=Path,
        default=Path("config/procedural-environments/m8-final-coverage-v1.json"),
    )
    parser.add_argument("shard_roots", type=Path, nargs="+")
    options = parser.parse_args(arguments)
    neutral = SynthesisCorpusReport.model_validate_json(
        options.neutral_report.read_text(encoding="utf-8")
    )
    reports = tuple(
        M8CorpusExecutionReport.model_validate_json(
            (root / "m8-corpus-execution-report.json").read_text(encoding="utf-8")
        )
        for root in options.shard_roots
    )
    execution = merge_m8_corpus_reports(neutral, reports)
    options.output_dir.mkdir(parents=True, exist_ok=True)
    _copy_neutral_artifacts(neutral, options.neutral_report, options.output_dir)
    _copy_execution_artifacts(reports, options.shard_roots, options.output_dir)
    (options.output_dir / "m8-corpus-execution-report.json").write_text(
        execution.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    specification = M8CoverageSpecification.model_validate_json(
        options.coverage.read_text(encoding="utf-8")
    )
    copy2(options.coverage, options.output_dir / "m8-coverage-specification.json")
    analyses = tuple(
        attach_execution_metrics(
            analyze_scene(
                source.unit_id,
                _materialized_scene(source, options.neutral_report.parent),
            ),
            execution,
        )
        for source in neutral.results
    )
    coverage = build_coverage_report(specification, analyses)
    selection = select_visual_review_sample(specification, coverage)
    (options.output_dir / "m8-coverage-report.json").write_text(
        coverage.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (options.output_dir / "m8-review-selection.json").write_text(
        selection.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(options.output_dir / "m8-corpus-execution-report.json")  # noqa: T201
    return 0 if execution.complete and coverage.complete else 1


def _materialized_scene(
    source: SynthesisSceneResult, neutral_root: Path
) -> ResidentialSceneSpec:
    relative_path = source.manifest_relative_path
    if relative_path is None:
        raise ValueError("M8_MERGE_NEUTRAL_SOURCE_MISSING")
    scene = ResidentialSceneSpec.model_validate_json(
        (neutral_root / relative_path).read_text(encoding="utf-8")
    )
    return materialize_o1_runtime_specification(
        scene.seed,
        scene.profile_id,
        scene.terrain_profile.frontage_grade_deg,
    )


def _copy_neutral_artifacts(
    neutral: SynthesisCorpusReport, report_path: Path, output_dir: Path
) -> None:
    destination_report = output_dir / "neutral-corpus-report.json"
    if report_path.resolve() != destination_report.resolve():
        copy2(report_path, destination_report)
    for source in neutral.results:
        if source.manifest_relative_path is None:
            raise ValueError("M8_MERGE_NEUTRAL_SOURCE_MISSING")
        source_path = report_path.parent / source.manifest_relative_path
        target = output_dir / source.manifest_relative_path
        if source_path.resolve() == target.resolve():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(source_path, target)


def _copy_execution_artifacts(
    reports: tuple[M8CorpusExecutionReport, ...],
    roots: list[Path],
    output_dir: Path,
) -> None:
    for report, root in zip(reports, roots, strict=True):
        for result in report.results:
            source = root / "units" / f"{result.ordinal:04d}"
            target = output_dir / "units" / f"{result.ordinal:04d}"
            if not source.is_dir():
                continue
            if target.exists():
                raise ValueError(f"M8_MERGE_UNIT_TARGET_EXISTS:{result.ordinal}")
            copytree(source, target)


if __name__ == "__main__":
    raise SystemExit(main())
