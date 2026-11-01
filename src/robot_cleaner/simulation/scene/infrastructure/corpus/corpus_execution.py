"""Exact, backend-neutral accounting around a policy qualification corpus executor."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8AggregatePerformance,
    M8CorpusExecutionReport,
    M8ExecutionPhase,
    M8ExecutionStatus,
    M8PerformanceBudget,
    M8SceneExecutionResult,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    audit_oracle_truth,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneStatus,
    scene_manifest_digest,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

M8SceneExecutor = Callable[
    [int, str, ResidentialSceneSpec, str, Path, M8PerformanceBudget],
    M8SceneExecutionResult,
]


class M8PhaseFailure(RuntimeError):
    """A structured failure at one execution step, kept in the exact counted job attempts."""

    def __init__(self, openusd_stage: M8ExecutionPhase, reason: str) -> None:
        super().__init__(reason)
        self.openusd_stage = openusd_stage
        self.reason = reason


def execute_m8_corpus(
    neutral: SynthesisCorpusReport,
    neutral_root: Path,
    output_dir: Path,
    budget: M8PerformanceBudget,
    execute_scene: M8SceneExecutor,
    *,
    count: int,
) -> M8CorpusExecutionReport:
    """Execute an exact ordered prefix once and retain every original failure."""
    if count < 1 or count > len(neutral.results):
        raise ValueError("M8_EXECUTION_COUNT_OUTSIDE_NEUTRAL_REPORT")
    selected = neutral.results[:count]
    results: list[M8SceneExecutionResult] = []
    for ordinal, source in enumerate(selected):
        scene_digest = source.manifest_digest
        task_digest: str | None = None
        openusd_stage = M8ExecutionPhase.SOURCE
        try:
            if (
                source.status is not SynthesisSceneStatus.GENERATED
                or source.manifest_relative_path is None
                or scene_digest is None
            ):
                raise M8PhaseFailure(
                    M8ExecutionPhase.SOURCE,
                    "M8_EXECUTION_NEUTRAL_SOURCE_UNAVAILABLE",
                )
            scene = ResidentialSceneSpec.model_validate_json(
                (neutral_root / source.manifest_relative_path).read_text(
                    encoding="utf-8"
                )
            )
            if scene_manifest_digest(scene) != scene_digest:
                raise M8PhaseFailure(
                    M8ExecutionPhase.SOURCE,
                    "M8_EXECUTION_NEUTRAL_DIGEST_MISMATCH",
                )
            openusd_stage = M8ExecutionPhase.ORACLE_TRUTH
            audit = audit_oracle_truth(source.unit_id, scene)
            task_digest = audit.oracle_truth_digest
            if audit.failures:
                raise M8PhaseFailure(openusd_stage, ",".join(audit.failures))
            result = execute_scene(
                ordinal,
                source.unit_id,
                scene,
                task_digest,
                output_dir / "units" / f"{ordinal:04d}",
                budget,
            )
            if result.ordinal != ordinal or result.unit_id != source.unit_id:
                raise M8PhaseFailure(
                    M8ExecutionPhase.IDENTITY,
                    "M8_EXECUTION_CALLBACK_IDENTITY_MISMATCH",
                )
            if result.source_scene_digest != scene_digest:
                raise M8PhaseFailure(
                    M8ExecutionPhase.IDENTITY,
                    "M8_EXECUTION_CALLBACK_SOURCE_DIGEST_MISMATCH",
                )
            results.append(result)
        except M8PhaseFailure as error:
            results.append(
                M8SceneExecutionResult(
                    ordinal=ordinal,
                    unit_id=source.unit_id,
                    source_scene_digest=scene_digest,
                    oracle_truth_digest=task_digest,
                    status=M8ExecutionStatus.FAILED,
                    failed_phase=error.openusd_stage,
                    failure_reason=error.reason,
                )
            )
        except Exception as error:  # noqa: BLE001 - exact failure accounting
            results.append(
                M8SceneExecutionResult(
                    ordinal=ordinal,
                    unit_id=source.unit_id,
                    source_scene_digest=scene_digest,
                    oracle_truth_digest=task_digest,
                    status=M8ExecutionStatus.FAILED,
                    failed_phase=openusd_stage,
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
