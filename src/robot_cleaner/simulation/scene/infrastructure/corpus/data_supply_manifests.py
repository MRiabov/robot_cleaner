"""Source-manifest adapters for implemented scene generators."""

from hashlib import sha256
from json import dumps

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataCapability,
    DataSourceManifest,
    DataSourceMaturity,
    DataView,
)
from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    GenesisCaptureReport,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneStatus,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


def residential_scene_source_manifest(
    scenes: tuple[ResidentialSceneSpec, ...],
    *,
    split: SeedSplit,
) -> DataSourceManifest:
    """Describe measured neutral-scene supply without claiming M8 acceptance."""
    if not scenes:
        raise ValueError("DQA_RESIDENTIAL_SOURCE_EMPTY")
    revisions = {scene.generator_revision for scene in scenes}
    if len(revisions) != 1:
        raise ValueError("DQA_RESIDENTIAL_SOURCE_REVISION_MIXED")
    generator_revision = next(iter(revisions))
    unit_ids = {_scene_unit_id(scene) for scene in scenes}
    if len(unit_ids) != len(scenes):
        raise ValueError("DQA_RESIDENTIAL_SOURCE_UNIT_DUPLICATE")
    job_condition_quota_unit_ids: dict[str, set[str]] = {}
    for scene in scenes:
        unit_id = _scene_unit_id(scene)
        for tag in scene.feature_tags:
            job_condition_quota_unit_ids.setdefault(tag, set()).add(unit_id)
    return DataSourceManifest(
        source_id="m8.scene-generator",
        earliest_owner="M8-ENV-012",
        source_revision=generator_revision,
        source_data_digest=_scenes_digest(scenes),
        maturity=DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
        capabilities=frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
            }
        ),
        splits=frozenset({split}),
        views=frozenset({DataView.TRAINING}),
        unit_ids=frozenset(unit_ids),
        job_condition_quota_unit_ids={
            job_condition_quota: frozenset(ids)
            for job_condition_quota, ids in sorted(job_condition_quota_unit_ids.items())
        },
        repeatable_generation=True,
        generator_revision=generator_revision,
        view_isolation_verified=True,
    )


def synthesis_corpus_source_manifest(
    report: SynthesisCorpusReport,
) -> DataSourceManifest:
    """Register exact generated corpus units without claiming M8 acceptance."""
    generated = tuple(
        result
        for result in report.results
        if result.status is SynthesisSceneStatus.GENERATED
    )
    if not generated:
        raise ValueError("DQA_SYNTHESIS_CORPUS_EMPTY")
    revisions = {
        result.generator_revision for result in generated if result.generator_revision
    }
    if len(revisions) != 1:
        raise ValueError("DQA_SYNTHESIS_CORPUS_REVISION_MIXED")
    generator_revision = next(iter(revisions))
    return DataSourceManifest(
        source_id="m8.scene-generator",
        earliest_owner="M8-ENV-012",
        source_revision=report.report_revision,
        source_data_digest=report.digest,
        maturity=DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
        capabilities=frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
            }
        ),
        splits=frozenset({SeedSplit.SYNTHESIS}),
        views=frozenset({DataView.TRAINING}),
        unit_ids=frozenset(result.unit_id for result in generated),
        job_condition_quota_unit_ids={
            job_condition_quota: frozenset(
                result.unit_id
                for result in generated
                if job_condition_quota in result.derived_job_condition_quotas
            )
            for job_condition_quota in sorted(report.job_condition_quota_counts)
        },
        repeatable_generation=True,
        generator_revision=generator_revision,
        view_isolation_verified=True,
    )


def genesis_render_source_manifest(
    report: GenesisCaptureReport,
    neutral: SynthesisCorpusReport,
) -> DataSourceManifest:
    """Describe successful calibrated render/truth pairs and retain partial runs."""
    if report.neutral_report_digest != neutral.digest:
        raise ValueError("DQA_RENDER_NEUTRAL_REPORT_DIGEST_MISMATCH")
    captures = report.captures
    if not captures:
        raise ValueError("DQA_RENDER_SOURCE_EMPTY")
    revisions = {
        (capture.generator_revision, capture.renderer_revision) for capture in captures
    }
    if len(revisions) != 1:
        raise ValueError("DQA_RENDER_SOURCE_REVISION_MIXED")
    neutral_by_id = {result.unit_id: result for result in neutral.results}
    unknown = {capture.unit_id for capture in captures} - set(neutral_by_id)
    if unknown:
        raise ValueError("DQA_RENDER_SOURCE_UNIT_UNKNOWN")
    generator_revision, renderer_revision = next(iter(revisions))
    unit_ids = frozenset(capture.unit_id for capture in captures)
    job_condition_quotas: dict[str, set[str]] = {}
    for capture in captures:
        result = neutral_by_id[capture.unit_id]
        for job_condition_quota in result.derived_job_condition_quotas:
            job_condition_quotas.setdefault(job_condition_quota, set()).add(
                capture.unit_id
            )
        labels = set(capture.visible_semantic_labels)
        if "PANE" in labels:
            job_condition_quotas.setdefault("window-pane", set()).add(capture.unit_id)
        if "TERRAIN" in labels:
            job_condition_quotas.setdefault("terrain-road-surface", set()).add(
                capture.unit_id
            )
    return DataSourceManifest(
        source_id="m8.render-truth-generator",
        earliest_owner="M8-ENV-012",
        source_revision=report.report_revision,
        source_data_digest=report.digest,
        maturity=DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
        capabilities=frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.RECORD_READER,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
            }
        ),
        splits=frozenset({SeedSplit.SYNTHESIS}),
        views=frozenset({DataView.TRAINING}),
        unit_ids=unit_ids,
        job_condition_quota_unit_ids={
            job_condition_quota: frozenset(ids)
            for job_condition_quota, ids in sorted(job_condition_quotas.items())
        },
        repeatable_generation=True,
        generator_revision=f"{generator_revision}+{renderer_revision}",
        view_isolation_verified=True,
    )


def synthesis_spatial_truth_source_manifest(
    report: SynthesisCorpusReport,
) -> DataSourceManifest:
    """Expose exact manifest geometry under the DQA-14 source identity."""
    source = synthesis_corpus_source_manifest(report)
    return _retarget_source(
        source,
        "m8.spatial-truth-generator",
        frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
            }
        ),
    )


def synthesis_terrain_truth_source_manifest(
    report: SynthesisCorpusReport,
) -> DataSourceManifest:
    """Expose exact height/support truth under the DQA-16 source identity."""
    source = synthesis_corpus_source_manifest(report)
    return _retarget_source(
        source,
        "m8.terrain-truth-generator",
        frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
            }
        ),
    )


def _retarget_source(
    source: DataSourceManifest,
    source_id: str,
    capabilities: frozenset[DataCapability],
) -> DataSourceManifest:
    return DataSourceManifest(
        source_id=source_id,
        earliest_owner=source.earliest_owner,
        source_revision=source.source_revision,
        source_data_digest=source.source_data_digest,
        maturity=source.maturity,
        capabilities=capabilities,
        splits=source.splits,
        views=source.views,
        unit_ids=source.unit_ids,
        job_condition_quota_unit_ids=source.job_condition_quota_unit_ids,
        temporal_continuity=source.temporal_continuity,
        repeatable_generation=source.repeatable_generation,
        generator_revision=source.generator_revision,
        view_isolation_verified=source.view_isolation_verified,
        outcomes_sealed=source.outcomes_sealed,
    )


def _scene_unit_id(scene: ResidentialSceneSpec) -> str:
    return f"{scene.generator_revision}:{scene.profile_id}:{scene.seed}"


def _scenes_digest(scenes: tuple[ResidentialSceneSpec, ...]) -> str:
    document = [
        scene.model_dump(mode="json")
        for scene in sorted(
            scenes,
            key=lambda item: (item.generator_revision, item.profile_id, item.seed),
        )
    ]
    encoded = dumps(
        document, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()
    return sha256(encoded).hexdigest()
