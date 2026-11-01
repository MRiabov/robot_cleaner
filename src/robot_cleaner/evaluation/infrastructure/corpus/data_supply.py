"""Canonical common-source demand derived from downstream DQA consumers."""

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    ConsumerDataRequirement,
    DataAdequacyReport,
    DataCapability,
    DataConsumerGate,
    DataSourceManifest,
    DataView,
    audit_consumer_data_supply,
)

ENV_011_MANDATORY_JOB_CONDITION_QUOTAS = frozenset(
    {
        "settlement-property-form",
        "front-access",
        "side-access",
        "rear-access",
        "target-height",
        "concrete-asphalt",
        "grass",
        "rock-irregular-obstructed-terrain",
        "positive-grade-1-through-5-degrees",
        "positive-grade-over-5-through-15-degrees",
        "positive-grade-over-15-through-30-degrees",
        "raised-or-terraced-frontage",
        "narrow-access",
        "hose-connected",
        "tank-reserve",
        "solvable-dynamic-job-site-change",
    }
)


def audit_downstream_data_supply(
    audit_id: str,
    sources: tuple[DataSourceManifest, ...],
    *,
    fixture_only: bool = True,
) -> DataAdequacyReport:
    """Run the complete DQA-10 through DQA-22 common-source preflight."""
    return audit_consumer_data_supply(
        audit_id,
        downstream_common_data_requirements(),
        sources,
        fixture_only=fixture_only,
    )


def downstream_common_data_requirements() -> tuple[ConsumerDataRequirement, ...]:
    """Return versioned supply prerequisites without replacing later DQA gates."""
    return (
        _requirement(
            DataConsumerGate.DQA_10,
            owner="M9-DQA-9",
            sources=(
                "m9.policy-observation-capture",
                "m9.training-truth-export",
                "m9.raw-trace-collector",
                "m9.seed-catalog",
            ),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.RECORD_READER,
                DataCapability.FAULT_RECOVERY,
            ),
            views=(DataView.POLICY, DataView.TRAINING, DataView.EVALUATOR),
        ),
        _requirement(
            DataConsumerGate.DQA_11,
            owner="M11-REF-1",
            sources=("m8.scene-generator", "m11.reference-episode-generator"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.TEMPORAL_SEQUENCE,
                DataCapability.DYNAMIC_EVENTS,
                DataCapability.FAULT_RECOVERY,
                DataCapability.COUNTED_JOB_ATTEMPTS,
            ),
            views=(DataView.POLICY, DataView.EVALUATOR),
            job_condition_quotas=("normal-job", "dynamic-obstruction", "runtime-fault"),
            temporal=True,
        ),
        _requirement(
            DataConsumerGate.DQA_12,
            owner="M12-COMPARE-1",
            sources=(
                "m9.policy-observation-capture",
                "m9.training-truth-export",
                "m11.reference-episode-generator",
            ),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.RECORD_READER,
                DataCapability.VISIBILITY_MISSINGNESS,
            ),
            views=(DataView.POLICY, DataView.TRAINING, DataView.EVALUATOR),
            job_condition_quotas=(
                "candidate-available",
                "candidate-missing",
                "candidate-failed",
            ),
        ),
        _requirement(
            DataConsumerGate.DQA_13,
            owner="M13-DATA-1",
            sources=("m8.render-truth-generator", "m13.perception-dataset-exporter"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.VISIBILITY_MISSINGNESS,
                DataCapability.NEGATIVE_UNSAFE_EXAMPLES,
            ),
            splits=(
                SeedSplit.SYNTHESIS,
                SeedSplit.DEVELOPMENT,
                SeedSplit.VALIDATION,
            ),
            views=(DataView.TRAINING,),
            job_condition_quotas=(
                "window-pane",
                "terrain-road-surface",
                "occluded",
                "degraded",
                "negative",
            ),
        ),
        _requirement(
            DataConsumerGate.DQA_14,
            owner="M8-spatial-truth",
            sources=("m8.render-truth-generator", "m8.spatial-truth-generator"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.VISIBILITY_MISSINGNESS,
            ),
            splits=(SeedSplit.DEVELOPMENT, SeedSplit.VALIDATION),
            views=(DataView.TRAINING,),
            job_condition_quotas=(
                "multi-view",
                "occlusion",
                "reappearance",
                "association-change",
            ),
        ),
        _requirement(
            DataConsumerGate.DQA_15,
            owner="M8-dynamic-truth",
            sources=("m8.dynamic-scene-generator", "m11.reference-episode-generator"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TEMPORAL_SEQUENCE,
                DataCapability.DYNAMIC_EVENTS,
            ),
            views=(DataView.POLICY, DataView.TRAINING),
            job_condition_quotas=(
                "camera-motion",
                "loop",
                "relocalization",
                "changed-scene-object",
            ),
            temporal=True,
        ),
        _requirement(
            DataConsumerGate.DQA_16,
            owner="M8-terrain-truth",
            sources=("m8.scene-generator", "m8.terrain-truth-generator"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
                DataCapability.NEGATIVE_UNSAFE_EXAMPLES,
            ),
            splits=(SeedSplit.DEVELOPMENT, SeedSplit.VALIDATION),
            views=(DataView.TRAINING,),
            job_condition_quotas=(
                "hard",
                "soft",
                "uneven",
                "sloped",
                "mixed",
                "unequal-support",
            ),
        ),
        _requirement(
            DataConsumerGate.DQA_17,
            owner="M17-data-collection",
            sources=(
                "m8.task-disturbance-generator",
                "m11.reference-episode-generator",
            ),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.TEMPORAL_SEQUENCE,
                DataCapability.POLICY_OBSERVATION_ACTION_ALIGNMENT,
                DataCapability.CONTACT_RESOURCE_CHANNEL_STATE,
                DataCapability.COUNTED_JOB_ATTEMPTS,
                DataCapability.FAULT_RECOVERY,
            ),
            views=(DataView.POLICY, DataView.TRAINING, DataView.EVALUATOR),
            job_condition_quotas=(
                "job-completion",
                "wind-load-contact",
                "hose",
                "water",
            ),
            temporal=True,
        ),
        _requirement(
            DataConsumerGate.DQA_18,
            owner="M18-slow-context-data",
            sources=("m8.dynamic-scene-generator", "m18.instruction-episode-generator"),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.INSTRUCTION_CONTEXT,
                DataCapability.FAULT_RECOVERY,
                DataCapability.COUNTED_JOB_ATTEMPTS,
            ),
            splits=(SeedSplit.DEVELOPMENT, SeedSplit.VALIDATION),
            views=(DataView.POLICY, DataView.EVALUATOR),
            job_condition_quotas=(
                "ambiguity",
                "counterexample",
                "priority-conflict",
                "recovery",
                "revision",
            ),
        ),
        _requirement(
            DataConsumerGate.DQA_19,
            owner="M19-TRAJ-1",
            sources=("m19.trajectory-generator",),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.TEMPORAL_SEQUENCE,
                DataCapability.POLICY_OBSERVATION_ACTION_ALIGNMENT,
                DataCapability.NEGATIVE_UNSAFE_EXAMPLES,
                DataCapability.FAULT_RECOVERY,
            ),
            splits=(
                SeedSplit.SYNTHESIS,
                SeedSplit.DEVELOPMENT,
                SeedSplit.VALIDATION,
            ),
            views=(DataView.POLICY, DataView.TRAINING),
            job_condition_quotas=(
                "navigation",
                "alignment",
                "cleaning",
                "contact",
                "interruption",
                "recovery",
                "unsafe-action",
            ),
            temporal=True,
        ),
        _requirement(
            DataConsumerGate.DQA_20,
            owner="M20-integrated-data",
            sources=("m20.integrated-episode-generator",),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.TEMPORAL_SEQUENCE,
                DataCapability.POLICY_OBSERVATION_ACTION_ALIGNMENT,
                DataCapability.DYNAMIC_EVENTS,
                DataCapability.FAULT_RECOVERY,
                DataCapability.COUNTED_JOB_ATTEMPTS,
            ),
            splits=(SeedSplit.DEVELOPMENT, SeedSplit.VALIDATION),
            views=(DataView.POLICY, DataView.EVALUATOR),
            job_condition_quotas=tuple(ENV_011_MANDATORY_JOB_CONDITION_QUOTAS),
            temporal=True,
        ),
        _requirement(
            DataConsumerGate.DQA_21,
            owner="M21-EVAL-1",
            sources=("m21.validation-policy-qualification-suite-generator",),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.COUNTED_JOB_ATTEMPTS,
                DataCapability.FAULT_RECOVERY,
            ),
            splits=(SeedSplit.VALIDATION, SeedSplit.CHALLENGE),
            views=(DataView.POLICY, DataView.EVALUATOR),
            job_condition_quotas=tuple(ENV_011_MANDATORY_JOB_CONDITION_QUOTAS),
            minimum_units=100,
            minimum_units_per_job_condition_quota=20,
        ),
        _requirement(
            DataConsumerGate.DQA_22,
            owner="M22-PQUAL-1",
            sources=("m22.policy-qualification-suite-generator",),
            capabilities=(
                DataCapability.SOURCE_ORIGIN,
                DataCapability.COUNTED_JOB_ATTEMPTS,
                DataCapability.FAULT_RECOVERY,
                DataCapability.SEALED_OUTCOMES,
            ),
            splits=(
                SeedSplit.FUTURE_POLICY_QUALIFICATION,
                SeedSplit.CHALLENGE,
            ),
            views=(DataView.POLICY, DataView.EVALUATOR),
            job_condition_quotas=tuple(ENV_011_MANDATORY_JOB_CONDITION_QUOTAS),
            minimum_units=100,
            minimum_units_per_job_condition_quota=20,
            sealed=True,
        ),
    )


def _requirement(
    gate: DataConsumerGate,
    *,
    owner: str,
    sources: tuple[str, ...],
    capabilities: tuple[DataCapability, ...],
    splits: tuple[SeedSplit, ...] = (SeedSplit.DEVELOPMENT,),
    views: tuple[DataView, ...] = (),
    job_condition_quotas: tuple[str, ...] = (),
    minimum_units: int | None = None,
    minimum_units_per_job_condition_quota: int = 1,
    temporal: bool = False,
    sealed: bool = False,
) -> ConsumerDataRequirement:
    return ConsumerDataRequirement(
        requirement_id=f"{gate.value}.common-source.v1",
        consumer_gate=gate,
        earliest_owner=owner,
        source_ids=sources,
        required_capabilities=frozenset(capabilities),
        required_splits=frozenset(splits),
        required_views=frozenset(views),
        required_job_condition_quotas=frozenset(job_condition_quotas),
        minimum_distinct_units=minimum_units or max(1, len(job_condition_quotas)),
        minimum_units_per_job_condition_quota=minimum_units_per_job_condition_quota,
        requires_temporal_continuity=temporal,
        requires_outcome_sealing=sealed,
    )
