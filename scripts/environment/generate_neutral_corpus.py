"""Generate the preregistered neutral phase of the ENV-012 corpus."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceCatalog,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisPlan,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.data_supply_manifests import (
    synthesis_corpus_source_manifest,
    synthesis_spatial_truth_source_manifest,
    synthesis_terrain_truth_source_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.synthesis import (
    generate_synthesis_corpus,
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
                "job_condition_quota_counts",
                "required_job_condition_quota_minima",
                "pane_coverage_failures",
            },
            indent=2,
        )
    )
    return 0 if report.neutral_phase_complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
