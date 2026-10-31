"""Capture real Genesis channels for an exact neutral corpus prefix."""

from argparse import ArgumentParser
from json import dumps
from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceCatalog,
)
from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    GenesisCaptureFailure,
    GenesisCaptureReport,
    GenesisFrameCapture,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneResult,
    SynthesisSceneStatus,
)
from robot_cleaner.simulation.genesis.environment.corpus_capture import (
    capture_genesis_scene_batch,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.data_supply_manifests import (
    genesis_render_source_manifest,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--neutral-report", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--width", type=int, default=256)
    parser.add_argument("--height", type=int, default=192)
    parser.add_argument("--output-dir", type=Path, required=True)
    options = parser.parse_args(arguments)
    if options.count < 1 or options.batch_size < 1:
        raise ValueError("CAPTURE_COUNT_OR_BATCH_INVALID")
    neutral = SynthesisCorpusReport.model_validate_json(
        options.neutral_report.read_text(encoding="utf-8")
    )
    if options.count > len(neutral.results):
        raise ValueError("CAPTURE_COUNT_OUTSIDE_NEUTRAL_REPORT")
    selected = neutral.results[: options.count]
    captures: list[GenesisFrameCapture] = []
    failures: list[GenesisCaptureFailure] = []
    neutral_root = options.neutral_report.parent
    for offset in range(0, len(selected), options.batch_size):
        batch_results = selected[offset : offset + options.batch_size]
        available: list[tuple[SynthesisSceneResult, ResidentialSceneSpec]] = []
        for result in batch_results:
            if (
                result.status is not SynthesisSceneStatus.GENERATED
                or result.manifest_relative_path is None
            ):
                failures.append(
                    GenesisCaptureFailure(
                        unit_id=result.unit_id,
                        reason="CAPTURE_NEUTRAL_SOURCE_UNAVAILABLE",
                    )
                )
                continue
            try:
                scene = ResidentialSceneSpec.model_validate_json(
                    (neutral_root / result.manifest_relative_path).read_text(
                        encoding="utf-8"
                    )
                )
            except Exception as error:  # noqa: BLE001 - retain every source failure
                failures.append(
                    GenesisCaptureFailure(
                        unit_id=result.unit_id,
                        reason=f"CAPTURE_NEUTRAL_SOURCE_INVALID:{type(error).__name__}:{error}",
                    )
                )
                continue
            available.append((result, scene))
        if not available:
            continue
        try:
            captures.extend(
                capture_genesis_scene_batch(
                    tuple(available),
                    options.output_dir / "frames",
                    resolution=(options.width, options.height),
                )
            )
        except Exception as error:  # noqa: BLE001 - failure retention is required
            failures.extend(
                GenesisCaptureFailure(
                    unit_id=result.unit_id,
                    reason=f"{type(error).__name__}:{error}",
                )
                for result, _ in available
            )
    report = GenesisCaptureReport(
        neutral_report_digest=neutral.digest,
        requested_unit_ids=tuple(result.unit_id for result in selected),
        captures=tuple(captures),
        failures=tuple(failures),
    )
    options.output_dir.mkdir(parents=True, exist_ok=True)
    (options.output_dir / "genesis-capture-report.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    if report.captures:
        source = genesis_render_source_manifest(report, neutral)
        catalog = DataSourceCatalog(
            catalog_revision=f"{report.report_revision}:{report.digest}",
            sources=(source,),
        )
        (options.output_dir / "data-source-catalog.json").write_text(
            catalog.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        dumps(
            {
                "report_revision": report.report_revision,
                "requested_count": len(report.requested_unit_ids),
                "captured_count": len(report.captures),
                "failure_count": len(report.failures),
                "complete": report.complete,
                "digest": report.digest,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
