#!/usr/bin/env python3
"""Execute and analyse the exact ENV-012 corpus through final M8 paths."""

from __future__ import annotations

from argparse import ArgumentParser
from functools import partial
from pathlib import Path

from robot_cleaner.evaluation.data.synthesis_corpus import SynthesisCorpusReport
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8CoverageSpecification,
    M8ExecutionStage,
    M8PerformanceBudget,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.evaluation.corpus_analysis import (
    analyze_scene,
    attach_execution_metrics,
    build_coverage_report,
    select_visual_review_sample,
)
from robot_cleaner.simulation.evaluation.corpus_execution import (
    M8StageFailure,
    execute_m8_corpus,
)
from robot_cleaner.simulation.genesis.environment.qualification_corpus import (
    M8GenesisExecutionAssets,
    execute_m8_genesis_scene,
    prepared_asset_bytes,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from scripts.assets.asset_store import primary_checkout, repository_root
from scripts.qualification.render_final_scene import materialize_final_scene_assets


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--neutral-report", type=Path, required=True)
    parser.add_argument("--count", type=int, default=1_000)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--budget",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-final-performance-budget-v1.json"
        ),
    )
    parser.add_argument(
        "--o8-profile",
        type=O8CatalogProfile,
        choices=tuple(O8CatalogProfile),
        default=O8CatalogProfile.M8_REVIEW,
    )
    parser.add_argument(
        "--coverage",
        type=Path,
        default=Path("config/procedural-environments/m8-final-coverage-v1.json"),
    )
    parser.add_argument(
        "--texture-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-residential-textures-development-v1.json"),
    )
    parser.add_argument(
        "--o8-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-o8-development-v1.json"),
    )
    parser.add_argument(
        "--o7-source-manifest",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
        ),
    )
    parser.add_argument("--o7-asset-root", type=Path)
    parser.add_argument("--cache-root", type=Path)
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
    coverage_specification = M8CoverageSpecification.model_validate_json(
        options.coverage.read_text(encoding="utf-8")
    )
    coverage_copy = options.output_dir / "m8-coverage-specification.json"
    if coverage_copy.resolve() != options.coverage.resolve():
        coverage_copy.write_bytes(options.coverage.read_bytes())
    root = repository_root()
    primary = primary_checkout(root)
    try:
        texture_catalog, o7_root, o8_root = materialize_final_scene_assets(
            root=root,
            primary=primary,
            texture_manifest_path=options.texture_manifest,
            o8_manifest_path=options.o8_manifest,
            o7_source_manifest_path=options.o7_source_manifest,
            cache_root=options.cache_root or primary / "data/distributed-assets",
            o7_asset_root=options.o7_asset_root,
            o8_catalog_profile=options.o8_profile,
        )
        assets = M8GenesisExecutionAssets(
            texture_catalog=texture_catalog,
            vegetation_asset_root=o7_root,
            ordinary_asset_root=o8_root,
            ordinary_asset_profile=options.o8_profile,
            texture_bytes=prepared_asset_bytes(o7_root, o8_root),
        )
        execute_scene = partial(execute_m8_genesis_scene, assets=assets)
    except Exception as error:  # noqa: BLE001 - retain all units after asset failure
        reason = f"M8_ASSET_MATERIALIZATION_FAILED:{type(error).__name__}:{error}"

        def execute_scene(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise M8StageFailure(M8ExecutionStage.RENDER, reason)

    execution = execute_m8_corpus(
        neutral,
        options.neutral_report.parent,
        options.output_dir,
        budget,
        execute_scene,  # type: ignore[arg-type]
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
            scene = materialize_o1_runtime_specification(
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
    coverage = build_coverage_report(coverage_specification, tuple(analyses))
    review = select_visual_review_sample(coverage_specification, coverage)
    (options.output_dir / "m8-coverage-report.json").write_text(
        coverage.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (options.output_dir / "m8-review-selection.json").write_text(
        review.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(options.output_dir / "m8-corpus-execution-report.json")
    return 0 if execution.complete and coverage.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
