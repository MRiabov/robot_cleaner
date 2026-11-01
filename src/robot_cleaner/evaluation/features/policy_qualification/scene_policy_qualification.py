"""Refuse-with-a-reason contracts for the ENV-012 and M8-FINAL policy qualification run."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    ENV_012_REQUIRED_COUNT,
)


class M8ExecutionPhase(StrEnum):
    """Ordered stages whose failures remain attached to the original unit."""

    SOURCE = "SOURCE"
    ORACLE_TRUTH = "ORACLE_TRUTH"
    OPENUSD = "OPENUSD"
    RENDER = "RENDER"
    GENESIS_BUILD = "GENESIS_BUILD"
    RESET = "RESET"
    STEP = "STEP"
    IDENTITY = "IDENTITY"
    BUDGET = "BUDGET"


class M8ExecutionStatus(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"


class M8PerformanceMetrics(BaseModel):
    """Measured per-scene costs used by checked-in policy qualification budgets."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    build_s: Annotated[float, Field(ge=0.0)]
    reset_s: Annotated[float, Field(ge=0.0)]
    step_s: Annotated[float, Field(ge=0.0)]
    render_s: Annotated[float, Field(ge=0.0)]
    peak_rss_kib: Annotated[int, Field(ge=0)]
    mapped_entity_count: Annotated[int, Field(ge=1)]
    triangle_count: Annotated[int, Field(ge=0)]
    texture_bytes: Annotated[int, Field(ge=0)]


class M8PerformanceBudget(BaseModel):
    """Hard upper bounds fixed before the corpus execution."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    maximum_build_s: Annotated[float, Field(gt=0.0)]
    maximum_reset_s: Annotated[float, Field(gt=0.0)]
    maximum_step_s: Annotated[float, Field(gt=0.0)]
    maximum_render_s: Annotated[float, Field(gt=0.0)]
    maximum_peak_rss_kib: Annotated[int, Field(gt=0)]
    maximum_mapped_entities: Annotated[int, Field(gt=0)]
    maximum_triangles: Annotated[int, Field(gt=0)]
    maximum_texture_bytes: Annotated[int, Field(gt=0)]

    def failures(self, metrics: M8PerformanceMetrics) -> tuple[str, ...]:
        limits: tuple[tuple[str, float | int, float | int], ...] = (
            ("build_s", metrics.build_s, self.maximum_build_s),
            ("reset_s", metrics.reset_s, self.maximum_reset_s),
            ("step_s", metrics.step_s, self.maximum_step_s),
            ("render_s", metrics.render_s, self.maximum_render_s),
            ("peak_rss_kib", metrics.peak_rss_kib, self.maximum_peak_rss_kib),
            (
                "mapped_entity_count",
                metrics.mapped_entity_count,
                self.maximum_mapped_entities,
            ),
            ("triangle_count", metrics.triangle_count, self.maximum_triangles),
            ("texture_bytes", metrics.texture_bytes, self.maximum_texture_bytes),
        )
        return tuple(
            f"{name}:{actual}>{maximum}"
            for name, actual, maximum in limits
            if actual > maximum
        )


class M8RuntimeMeasurement(BaseModel):
    """Rigid runtime measurement bound to one exact compiled scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    compiled_scene_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    registration_manifest_relative_path: Annotated[str, Field(min_length=1)]
    registration_manifest_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    terrain_heightmap_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    native_terrain_entity_count: Annotated[int, Field(ge=0)]
    duplicate_ground_support_count: Annotated[int, Field(ge=0)]
    default_spawn_candidate_id: Annotated[str, Field(min_length=1)]
    initial_pose_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    runtime_mapping_revision: Annotated[str, Field(min_length=1)]
    runtime_mapping_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    mapped_semantic_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    reset_policy_observation_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    stepped_policy_observation_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reset_planar_speed_mps: Annotated[float, Field(ge=0.0)]
    reset_angular_speed_rad_s: Annotated[float, Field(ge=0.0)]
    simulation_step_count: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def require_runtime_invariants(self) -> "M8RuntimeMeasurement":
        if self.native_terrain_entity_count != 1:
            raise ValueError("M8_RUNTIME_NATIVE_TERRAIN_COUNT_INVALID")
        if self.duplicate_ground_support_count:
            raise ValueError("M8_RUNTIME_DUPLICATE_GROUND_SUPPORT")
        if self.mapped_semantic_ids != tuple(sorted(set(self.mapped_semantic_ids))):
            raise ValueError("M8_RUNTIME_SEMANTIC_MAPPING_NONCANONICAL")
        if self.reset_planar_speed_mps > 0.02:
            raise ValueError("M8_RUNTIME_RESET_PLANAR_SPEED_EXCEEDED")
        if self.reset_angular_speed_rad_s > 0.05:
            raise ValueError("M8_RUNTIME_RESET_ANGULAR_SPEED_EXCEEDED")
        return self


class M8RenderMeasurement(BaseModel):
    """Actual O1--O9 overview measurement bound to the same compiled scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    compiled_scene_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    renderer_revision: Annotated[str, Field(min_length=1)]
    manifest_relative_path: Annotated[str, Field(min_length=1)]
    manifest_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    overview_relative_path: Annotated[str, Field(min_length=1)]
    overview_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    camera_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    openusd_stage_inventory_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    sidecar_inventory_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    non_flat_terrain: bool
    texture_catalog_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    vegetation_catalog_revision: Annotated[str, Field(min_length=1)]
    acceptance_status: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def reject_flat_render(self) -> "M8RenderMeasurement":
        if not self.non_flat_terrain:
            raise ValueError("M8_RENDER_TERRAIN_FLAT")
        return self

    @property
    def acceptance_eligible(self) -> bool:
        return self.acceptance_status == "M8_ACCEPTANCE_ELIGIBLE"


class M8SceneExecutionResult(BaseModel):
    """One exact requested unit, never replaced after any phase failure."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    ordinal: Annotated[int, Field(ge=0)]
    unit_id: Annotated[str, Field(min_length=1)]
    source_scene_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    oracle_truth_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    status: M8ExecutionStatus
    runtime: M8RuntimeMeasurement | None = None
    render: M8RenderMeasurement | None = None
    metrics: M8PerformanceMetrics | None = None
    failed_phase: M8ExecutionPhase | None = None
    failure_reason: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_complete_success_or_exact_failure(self) -> "M8SceneExecutionResult":
        passed = self.status is M8ExecutionStatus.PASSED
        complete = (
            self.source_scene_digest is not None
            and self.oracle_truth_digest is not None
            and self.runtime is not None
            and self.render is not None
            and self.metrics is not None
            and self.failed_phase is None
            and self.failure_reason is None
        )
        if passed != complete:
            raise ValueError("M8_EXECUTION_STATUS_MEASUREMENT_MISMATCH")
        if not passed and (self.failed_phase is None or self.failure_reason is None):
            raise ValueError("M8_EXECUTION_FAILURE_MEASUREMENT_MISSING")
        if (
            passed
            and self.runtime is not None
            and self.render is not None
            and self.runtime.compiled_scene_digest != self.render.compiled_scene_digest
        ):
            raise ValueError("M8_EXECUTION_RENDER_RUNTIME_SCENE_MISMATCH")
        return self


class M8AggregatePerformance(BaseModel):
    """Reproducible aggregate of every recorded per-scene measurement."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    measured_scene_count: Annotated[int, Field(ge=0)]
    failed_scene_count: Annotated[int, Field(ge=0)]
    total_build_s: Annotated[float, Field(ge=0.0)]
    total_reset_s: Annotated[float, Field(ge=0.0)]
    total_step_s: Annotated[float, Field(ge=0.0)]
    total_render_s: Annotated[float, Field(ge=0.0)]
    maximum_peak_rss_kib: Annotated[int, Field(ge=0)]
    maximum_mapped_entity_count: Annotated[int, Field(ge=0)]
    maximum_triangle_count: Annotated[int, Field(ge=0)]
    maximum_texture_bytes: Annotated[int, Field(ge=0)]


class M8CorpusExecutionReport(BaseModel):
    """Exact execution accounting for a preregistered corpus prefix or full run."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: str = "m8-env012-genesis-execution-v1"
    neutral_report_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    budget_revision: Annotated[str, Field(min_length=1)]
    requested_unit_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    results: Annotated[tuple[M8SceneExecutionResult, ...], Field(min_length=1)]
    aggregate_performance: M8AggregatePerformance

    @model_validator(mode="after")
    def require_exact_ordered_accounting(self) -> "M8CorpusExecutionReport":
        result_ids = tuple(item.unit_id for item in self.results)
        if len(set(self.requested_unit_ids)) != len(self.requested_unit_ids):
            raise ValueError("M8_EXECUTION_REQUEST_DUPLICATE")
        if result_ids != self.requested_unit_ids:
            raise ValueError("M8_EXECUTION_ORDER_OR_ACCOUNTING_MISMATCH")
        if tuple(item.ordinal for item in self.results) != tuple(
            range(len(self.results))
        ):
            raise ValueError("M8_EXECUTION_ORDINAL_MISMATCH")
        measured = tuple(
            item.metrics for item in self.results if item.metrics is not None
        )
        expected = M8AggregatePerformance(
            measured_scene_count=len(measured),
            failed_scene_count=sum(
                item.status is M8ExecutionStatus.FAILED for item in self.results
            ),
            total_build_s=sum(item.build_s for item in measured),
            total_reset_s=sum(item.reset_s for item in measured),
            total_step_s=sum(item.step_s for item in measured),
            total_render_s=sum(item.render_s for item in measured),
            maximum_peak_rss_kib=max(
                (item.peak_rss_kib for item in measured), default=0
            ),
            maximum_mapped_entity_count=max(
                (item.mapped_entity_count for item in measured), default=0
            ),
            maximum_triangle_count=max(
                (item.triangle_count for item in measured), default=0
            ),
            maximum_texture_bytes=max(
                (item.texture_bytes for item in measured), default=0
            ),
        )
        if self.aggregate_performance != expected:
            raise ValueError("M8_EXECUTION_AGGREGATE_PERFORMANCE_MISMATCH")
        return self

    @property
    def complete(self) -> bool:
        return len(self.results) == ENV_012_REQUIRED_COUNT and all(
            item.status is M8ExecutionStatus.PASSED for item in self.results
        )

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class M8PaneCoverageMinimum(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    bucket_id: Annotated[str, Field(min_length=1)]
    minimum_count: Annotated[int, Field(ge=1)]


class M8CompatiblePairMinimum(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_bucket_id: Annotated[str, Field(min_length=1)]
    second_bucket_id: Annotated[str, Field(min_length=1)]
    minimum_count: Annotated[int, Field(ge=1)] = 5

    @model_validator(mode="after")
    def require_canonical_pair(self) -> "M8CompatiblePairMinimum":
        if self.first_bucket_id >= self.second_bucket_id:
            raise ValueError("M8_PANE_COVERAGE_PAIR_NONCANONICAL")
        return self


class M8ContinuousBin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    bin_id: Annotated[str, Field(min_length=1)]
    minimum_inclusive: float
    maximum_exclusive: float
    minimum_count: Annotated[int, Field(ge=1)] = 20

    @model_validator(mode="after")
    def require_positive_interval(self) -> "M8ContinuousBin":
        if self.maximum_exclusive <= self.minimum_inclusive:
            raise ValueError("M8_CONTINUOUS_BIN_INVALID")
        return self


class M8ContinuousAxis(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    axis_id: Annotated[str, Field(min_length=1)]
    bins: Annotated[tuple[M8ContinuousBin, ...], Field(min_length=1)]
    fewer_bins_justification: Annotated[str, Field(min_length=1)] | None = None

    @model_validator(mode="after")
    def require_ordered_nonoverlapping_bins(self) -> "M8ContinuousAxis":
        if tuple(item.minimum_inclusive for item in self.bins) != tuple(
            sorted(item.minimum_inclusive for item in self.bins)
        ):
            raise ValueError("M8_CONTINUOUS_BINS_UNORDERED")
        if any(
            first.maximum_exclusive > second.minimum_inclusive
            for first, second in zip(self.bins, self.bins[1:])
        ):
            raise ValueError("M8_CONTINUOUS_BINS_OVERLAP")
        if len(self.bins) < 10 and self.fewer_bins_justification is None:
            raise ValueError("M8_CONTINUOUS_AXIS_FEWER_BINS_UNJUSTIFIED")
        return self


class M8PaneCoverageSpecification(BaseModel):
    """Pane coverage requirements fixed independently of generated outcomes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    categorical_minima: Annotated[
        tuple[M8PaneCoverageMinimum, ...], Field(min_length=1)
    ]
    compatible_pair_minima: tuple[M8CompatiblePairMinimum, ...] = ()
    continuous_axes: Annotated[tuple[M8ContinuousAxis, ...], Field(min_length=1)]
    required_bucket_prefixes: Annotated[tuple[str, ...], Field(min_length=1)]
    monitored_continuous_axis_ids: tuple[str, ...] = ()
    fixed_unit_ids: tuple[str, ...] = ()
    fixed_profile_ids: tuple[str, ...] = ()
    minimum_review_count: Annotated[int, Field(ge=100)] = 100
    minimum_reviews_per_bucket: Annotated[int, Field(ge=2)] = 2

    @model_validator(mode="after")
    def require_unique_pane_coverage_declarations(
        self,
    ) -> "M8PaneCoverageSpecification":
        bucket_ids = tuple(item.bucket_id for item in self.categorical_minima)
        axis_ids = tuple(item.axis_id for item in self.continuous_axes)
        if len(bucket_ids) != len(set(bucket_ids)):
            raise ValueError("M8_PANE_COVERAGE_BUCKET_DECLARATION_DUPLICATE")
        if len(axis_ids) != len(set(axis_ids)):
            raise ValueError("M8_PANE_COVERAGE_AXIS_DECLARATION_DUPLICATE")
        if set(axis_ids).intersection(self.monitored_continuous_axis_ids):
            raise ValueError("M8_PANE_COVERAGE_AXIS_DECLARATION_OVERLAP")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class M8SceneAnalysis(BaseModel):
    """Compiled-scene facts used by pane coverage and review selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: Annotated[str, Field(min_length=1)]
    scene_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    oracle_truth_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    profile_id: Annotated[str, Field(min_length=1)]
    bucket_ids: tuple[str, ...]
    continuous_values: dict[str, float]
    performance_values: dict[str, float]

    @model_validator(mode="after")
    def require_canonical_buckets(self) -> "M8SceneAnalysis":
        if self.bucket_ids != tuple(sorted(set(self.bucket_ids))):
            raise ValueError("M8_SCENE_BUCKETS_NONCANONICAL")
        return self


class M8OracleTruthAudit(BaseModel):
    """Completeness result for private evaluator truth in one scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: Annotated[str, Field(min_length=1)]
    scene_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    oracle_truth_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    failures: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return not self.failures


class M8PaneCoverageReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: str = "m8-env012-pane-coverage-v1"
    specification_revision: Annotated[str, Field(min_length=1)]
    specification_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    scene_count: Annotated[int, Field(ge=0)]
    bucket_counts: dict[str, Annotated[int, Field(ge=0)]]
    compatible_pair_counts: dict[str, Annotated[int, Field(ge=0)]]
    continuous_bin_counts: dict[str, Annotated[int, Field(ge=0)]]
    failures: tuple[str, ...]
    scenes: tuple[M8SceneAnalysis, ...]

    @property
    def complete(self) -> bool:
        return self.scene_count == ENV_012_REQUIRED_COUNT and not self.failures

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class M8ReviewSelection(BaseModel):
    """Repeatable candidates for human review; selection is not approval."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    selection_revision: str = "m8-env012-review-selection-v1"
    pane_coverage_report_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    selected_unit_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    reasons_by_unit_id: dict[str, tuple[str, ...]]
    required_extrema_unit_ids: tuple[str, ...]
    required_outlier_unit_ids: tuple[str, ...]

    @model_validator(mode="after")
    def require_exact_reasoned_selection(self) -> "M8ReviewSelection":
        if len(self.selected_unit_ids) != len(set(self.selected_unit_ids)):
            raise ValueError("M8_REVIEW_SELECTION_DUPLICATE")
        if set(self.reasons_by_unit_id) != set(self.selected_unit_ids):
            raise ValueError("M8_REVIEW_SELECTION_REASON_MISMATCH")
        required = set(self.required_extrema_unit_ids) | set(
            self.required_outlier_unit_ids
        )
        if not required <= set(self.selected_unit_ids):
            raise ValueError("M8_REVIEW_SELECTION_MISSING_REQUIRED_UNIT")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class M8ReviewVerdict(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"


class M8VisualReviewDecision(BaseModel):
    """One reviewer-authored decision over exact render-manifest bytes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    unit_id: Annotated[str, Field(min_length=1)]
    render_manifest_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    verdict: M8ReviewVerdict
    notes: Annotated[str, Field(min_length=1)] | None = None


class M8VisualReviewSubmission(BaseModel):
    """Independent input consumed by the repeatable closure step."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_revision: Annotated[str, Field(min_length=1)]
    selection_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reviewer_id: Annotated[str, Field(min_length=1)]
    decisions: Annotated[tuple[M8VisualReviewDecision, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def require_canonical_decisions(self) -> "M8VisualReviewSubmission":
        unit_ids = tuple(item.unit_id for item in self.decisions)
        if unit_ids != tuple(sorted(set(unit_ids))):
            raise ValueError("M8_REVIEW_SUBMISSION_DECISIONS_NONCANONICAL")
        return self


class M8VisualReviewClosure(BaseModel):
    """Human inspection findings kept separate from repeatable selection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_revision: Annotated[str, Field(min_length=1)]
    selection_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reviewer_id: Annotated[str, Field(min_length=1)]
    reviewed_unit_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    failed_unit_ids: tuple[str, ...] = ()
    render_manifest_digests: dict[str, Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]]

    @model_validator(mode="after")
    def require_exact_canonical_closure(self) -> "M8VisualReviewClosure":
        if self.reviewed_unit_ids != tuple(sorted(set(self.reviewed_unit_ids))):
            raise ValueError("M8_REVIEW_CLOSURE_UNITS_NONCANONICAL")
        if self.failed_unit_ids != tuple(sorted(set(self.failed_unit_ids))):
            raise ValueError("M8_REVIEW_CLOSURE_FAILURES_NONCANONICAL")
        if not set(self.failed_unit_ids) <= set(self.reviewed_unit_ids):
            raise ValueError("M8_REVIEW_CLOSURE_FAILURE_NOT_REVIEWED")
        if set(self.render_manifest_digests) != set(self.reviewed_unit_ids):
            raise ValueError("M8_REVIEW_CLOSURE_RENDER_DIGEST_MISMATCH")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class M8SeedAudit(BaseModel):
    """ENV-011 and M8 soiling-reservation outcome."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    catalog_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    eligible_counts: dict[str, Annotated[int, Field(ge=0)]]
    mandatory_job_condition_quota_counts: dict[str, Annotated[int, Field(ge=0)]]
    abnormal_soiling_job_condition_quota_counts: dict[str, Annotated[int, Field(ge=0)]]
    failures: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not self.failures


def canonical_digest(value: object) -> str:
    """Public digest helper for kept job specification and policy observation values."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return _digest(value)


def _digest(value: object) -> str:
    return sha256(
        dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
