"""Exact, backend-neutral accounting around a qualification corpus executor."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from robot_cleaner.evaluation.data.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneStatus,
    scene_manifest_digest,
)
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8AggregatePerformance,
    M8CorpusExecutionReport,
    M8ExecutionStage,
    M8ExecutionStatus,
    M8PerformanceBudget,
    M8SceneExecutionResult,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.evaluation.corpus_analysis import audit_task_oracle

M8SceneExecutor = Callable[
    [int, str, ResidentialSceneSpec, str, Path, M8PerformanceBudget],
    M8SceneExecutionResult,
]


class M8StageFailure(RuntimeError):
    """A structured stage boundary retained in the exact corpus denominator."""

    def __init__(self, stage: M8ExecutionStage, reason: str) -> None:
        super().__init__(reason)
        self.stage = stage
        self.reason = reason


def execute_m8_corpus(
    neutral: SynthesisCorpusReport,
    neutral_root: Path,
    output_dir: Path,
    budget: M8PerformanceBudget,
    execute_scene: M8SceneExecutor,
    *,
    count: int,
    start_ordinal: int = 0,
) -> M8CorpusExecutionReport:
    """Execute one exact contiguous corpus slice and retain every failure."""
    if start_ordinal < 0 or count < 1 or start_ordinal + count > len(neutral.results):
        raise ValueError("M8_EXECUTION_COUNT_OUTSIDE_NEUTRAL_REPORT")
    selected = neutral.results[start_ordinal : start_ordinal + count]
    results: list[M8SceneExecutionResult] = []
    for ordinal, source in enumerate(selected, start=start_ordinal):
        scene_digest = source.manifest_digest
        task_digest: str | None = None
        stage = M8ExecutionStage.SOURCE
        try:
            if (
                source.status is not SynthesisSceneStatus.GENERATED
                or source.manifest_relative_path is None
                or scene_digest is None
            ):
                raise M8StageFailure(
                    M8ExecutionStage.SOURCE,
                    "M8_EXECUTION_NEUTRAL_SOURCE_UNAVAILABLE",
                )
            scene = ResidentialSceneSpec.model_validate_json(
                (neutral_root / source.manifest_relative_path).read_text(
                    encoding="utf-8"
                )
            )
            if scene_manifest_digest(scene) != scene_digest:
                raise M8StageFailure(
                    M8ExecutionStage.SOURCE,
                    "M8_EXECUTION_NEUTRAL_DIGEST_MISMATCH",
                )
            stage = M8ExecutionStage.TASK_ORACLE
            audit = audit_task_oracle(source.unit_id, scene)
            task_digest = audit.task_oracle_digest
            if audit.failures:
                raise M8StageFailure(stage, ",".join(audit.failures))
            result = execute_scene(
                ordinal,
                source.unit_id,
                scene,
                task_digest,
                output_dir / "units" / f"{ordinal:04d}",
                budget,
            )
            if result.ordinal != ordinal or result.unit_id != source.unit_id:
                raise M8StageFailure(
                    M8ExecutionStage.IDENTITY,
                    "M8_EXECUTION_CALLBACK_IDENTITY_MISMATCH",
                )
            if result.source_scene_digest != scene_digest:
                raise M8StageFailure(
                    M8ExecutionStage.IDENTITY,
                    "M8_EXECUTION_CALLBACK_SOURCE_DIGEST_MISMATCH",
                )
            results.append(result)
        except M8StageFailure as error:
            results.append(
                M8SceneExecutionResult(
                    ordinal=ordinal,
                    unit_id=source.unit_id,
                    source_scene_digest=scene_digest,
                    task_oracle_digest=task_digest,
                    status=M8ExecutionStatus.FAILED,
                    failed_stage=error.stage,
                    failure_reason=error.reason,
                )
            )
        except Exception as error:  # noqa: BLE001 - exact failure accounting
            results.append(
                M8SceneExecutionResult(
                    ordinal=ordinal,
                    unit_id=source.unit_id,
                    source_scene_digest=scene_digest,
                    task_oracle_digest=task_digest,
                    status=M8ExecutionStatus.FAILED,
                    failed_stage=stage,
                    failure_reason=f"{type(error).__name__}:{error}",
                )
            )
    report = M8CorpusExecutionReport(
        neutral_report_digest=neutral.digest,
        budget_revision=budget.revision,
        requested_unit_ids=tuple(item.unit_id for item in selected),
        results=tuple(results),
        aggregate_performance=_aggregate_performance(tuple(results)),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "m8-corpus-execution-report.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def merge_m8_corpus_reports(
    neutral: SynthesisCorpusReport,
    reports: tuple[M8CorpusExecutionReport, ...],
) -> M8CorpusExecutionReport:
    """Merge disjoint contiguous shards into the exact neutral denominator."""
    if not reports:
        raise ValueError("M8_EXECUTION_SHARDS_REQUIRED")
    budget_revision = reports[0].budget_revision
    by_ordinal: dict[int, M8SceneExecutionResult] = {}
    for report in reports:
        if report.neutral_report_digest != neutral.digest:
            raise ValueError("M8_EXECUTION_SHARD_NEUTRAL_DIGEST_MISMATCH")
        if report.budget_revision != budget_revision:
            raise ValueError("M8_EXECUTION_SHARD_BUDGET_MISMATCH")
        for result in report.results:
            if result.ordinal in by_ordinal:
                raise ValueError("M8_EXECUTION_SHARD_ORDINAL_DUPLICATE")
            by_ordinal[result.ordinal] = result
    expected_ordinals = tuple(range(len(neutral.results)))
    if tuple(sorted(by_ordinal)) != expected_ordinals:
        raise ValueError("M8_EXECUTION_SHARD_DENOMINATOR_MISMATCH")
    results = tuple(by_ordinal[ordinal] for ordinal in expected_ordinals)
    expected_ids = tuple(item.unit_id for item in neutral.results)
    if tuple(item.unit_id for item in results) != expected_ids:
        raise ValueError("M8_EXECUTION_SHARD_UNIT_ID_MISMATCH")
    return M8CorpusExecutionReport(
        neutral_report_digest=neutral.digest,
        budget_revision=budget_revision,
        requested_unit_ids=expected_ids,
        results=results,
        aggregate_performance=_aggregate_performance(results),
    )


def _aggregate_performance(
    results: tuple[M8SceneExecutionResult, ...],
) -> M8AggregatePerformance:
    measured = tuple(item.metrics for item in results if item.metrics is not None)
    return M8AggregatePerformance(
        measured_scene_count=len(measured),
        failed_scene_count=sum(
            item.status is M8ExecutionStatus.FAILED for item in results
        ),
        total_build_s=sum(item.build_s for item in measured),
        total_reset_s=sum(item.reset_s for item in measured),
        total_step_s=sum(item.step_s for item in measured),
        total_render_s=sum(item.render_s for item in measured),
        maximum_peak_rss_kib=max((item.peak_rss_kib for item in measured), default=0),
        maximum_mapped_entity_count=max(
            (item.mapped_entity_count for item in measured), default=0
        ),
        maximum_triangle_count=max(
            (item.triangle_count for item in measured), default=0
        ),
        maximum_texture_bytes=max((item.texture_bytes for item in measured), default=0),
    )
