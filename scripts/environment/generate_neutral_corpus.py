"""Generate the preregistered neutral stage of the ENV-012 corpus."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.data.data_adequacy import DataSourceCatalog
from robot_cleaner.evaluation.data.synthesis_corpus import SynthesisPlan
from robot_cleaner.simulation.environment.residential.synthesis import (
    generate_synthesis_corpus,
)
from robot_cleaner.simulation.evaluation.data_supply import (
    synthesis_corpus_source_manifest,
    synthesis_spatial_truth_source_manifest,
    synthesis_terrain_truth_source_manifest,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    options = parser.parse_args(arguments)
    plan = SynthesisPlan.model_validate_json(options.plan.read_text(encoding="utf-8"))
    report = generate_synthesis_corpus(
        plan,
        options.output_dir,
        count=options.count,
        generate_scene=lambda seed, profile_id: materialize_o1_runtime_specification(
            seed,
            profile_id,
            require_executable_front_route=True,
        ),
    )
    if report.generated_count:
        catalog = DataSourceCatalog(
            catalog_revision=f"{report.report_revision}:{report.digest}",
            sources=(
                synthesis_corpus_source_manifest(report),
                synthesis_spatial_truth_source_manifest(report),
                synthesis_terrain_truth_source_manifest(report),
            ),
        )
        (options.output_dir / "data-source-catalog.json").write_text(
            catalog.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        report.model_dump_json(
            include={
                "report_revision",
                "plan_revision",
                "requested_count",
                "consumed_count",
                "generated_count",
                "unique_manifest_count",
                "unique_structural_signature_count",
                "stratum_counts",
                "required_stratum_minima",
                "coverage_failures",
            },
            indent=2,
        )
    )
    return 0 if report.neutral_stage_complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
