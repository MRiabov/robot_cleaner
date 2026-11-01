#!/usr/bin/env python3
"""Execute and analyse the exact ENV-012 corpus through final M8 paths."""

from __future__ import annotations

from argparse import ArgumentParser
from functools import partial
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8ExecutionPhase,
    M8PaneCoverageSpecification,
    M8PerformanceBudget,
    M8SceneExecutionResult,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    analyze_scene,
    attach_execution_metrics,
    build_pane_coverage_report,
    select_visual_review_sample,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisCorpusReport,
)
from robot_cleaner.simulation.genesis.environment.qualification_corpus import (
    M8GenesisExecutionAssets,
    execute_m8_genesis_scene,
    prepared_asset_bytes,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.corpus_execution import (
    M8PhaseFailure,
    M8SceneExecutor,
    execute_m8_corpus,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    create_m8_final_scene_assets,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--neutral-report", type=Path, required=True)
    parser.add_argument("--count", type=int, default=1_000)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--budget",
        type=Path,
        default=Path(
            "config/procedural-environments/policy-qualification/m8-final-performance-budget-v1.json"
        ),
    )
    parser.add_argument(
        "--pane-coverage",
        type=Path,
        default=Path(
            "config/procedural-environments/policy-qualification/m8-final-pane-coverage-v1.json"
        ),
    )
    add_m8_final_asset_arguments(parser, default_o8_profile=O8CatalogProfile.M8_REVIEW)
    options = parser.parse_args(arguments)
    neutral = SynthesisCorpusReport.model_validate_json(
        options.neutral_report.read_text(encoding="utf-8")
    )
    options.output_dir.mkdir(parents=True, exist_ok=True)
    neutral_copy = options.output_dir / "neutral-corpus-report.json"
    if neutral_copy.resolve() != options.neutral_report.resolve():
        neutral_copy.write_bytes(options.neutral_report.read_bytes())
    for source in neutral.results:
        if source.manifest_relative_path is None:
            continue
        source_path = options.neutral_report.parent / source.manifest_relative_path
        target_path = options.output_dir / source.manifest_relative_path
        if source_path.resolve() == target_path.resolve():
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(source_path.read_bytes())
    budget = M8PerformanceBudget.model_validate_json(
        options.budget.read_text(encoding="utf-8")
    )
    pane_coverage_specification = M8PaneCoverageSpecification.model_validate_json(
        options.pane_coverage.read_text(encoding="utf-8")
    )
    pane_coverage_copy = options.output_dir / "m8-pane-coverage-specification.json"
    if pane_coverage_copy.resolve() != options.pane_coverage.resolve():
        pane_coverage_copy.write_bytes(options.pane_coverage.read_bytes())
    execute_scene: M8SceneExecutor
    try:
        prepared = create_m8_final_scene_assets(options)
        assets = M8GenesisExecutionAssets(
            texture_catalog=prepared.texture_catalog,
            vegetation_asset_root=prepared.o7_asset_root,
            ordinary_asset_root=prepared.o8_asset_root,
            ordinary_asset_profile=options.o8_profile,
            texture_bytes=prepared_asset_bytes(
                prepared.o7_asset_root, prepared.o8_asset_root
            ),
        )
        execute_scene = partial(execute_m8_genesis_scene, assets=assets)
    except Exception as error:  # noqa: BLE001 - retain all units after asset failure
        reason = f"M8_ASSET_MATERIALIZATION_FAILED:{type(error).__name__}:{error}"

        def execute_scene(
            ordinal: int,
            unit_id: str,
            source_scene: ResidentialSceneSpec,
            oracle_truth_digest: str,
            output_dir: Path,
            budget: M8PerformanceBudget,
        ) -> M8SceneExecutionResult:
            del ordinal, unit_id, source_scene, oracle_truth_digest, output_dir, budget
            raise M8PhaseFailure(M8ExecutionPhase.RENDER, reason)

    execution = execute_m8_corpus(
        neutral,
        options.neutral_report.parent,
        options.output_dir,
        budget,
        execute_scene,
        count=options.count,
    )
    analyses = []
    for source in neutral.results[: options.count]:
        if source.manifest_relative_path is None:
            continue
        try:
            source_scene = ResidentialSceneSpec.model_validate_json(
                (
                    options.neutral_report.parent / source.manifest_relative_path
                ).read_text(encoding="utf-8")
            )
            scene = build_o1_runtime_scene_specification(
                source_scene.seed,
                source_scene.profile_id,
                source_scene.terrain_profile.frontage_grade_deg,
            )
            analyses.append(
                attach_execution_metrics(
                    analyze_scene(source.unit_id, scene), execution
                )
            )
        except Exception:
            continue
    pane_coverage = build_pane_coverage_report(
        pane_coverage_specification, tuple(analyses)
    )
    review = select_visual_review_sample(pane_coverage_specification, pane_coverage)
    (options.output_dir / "m8-pane-coverage-report.json").write_text(
        pane_coverage.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (options.output_dir / "m8-review-selection.json").write_text(
        review.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(options.output_dir / "m8-corpus-execution-report.json")
    return 0 if execution.complete and pane_coverage.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
