"""Source-manifest adapters for implemented environment generators."""

from hashlib import sha256
from json import dumps

from robot_cleaner.domain.data_adequacy import (
    DataCapability,
    DataSourceManifest,
    DataSourceMaturity,
    DataView,
)
from robot_cleaner.domain.population import PopulationSplit
from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneStatus,
)


def residential_scene_source_manifest(
    scenes: tuple[ResidentialSceneSpec, ...],
    *,
    split: PopulationSplit,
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
    stratum_unit_ids: dict[str, set[str]] = {}
    for scene in scenes:
        unit_id = _scene_unit_id(scene)
        for tag in scene.coverage_tags:
            stratum_unit_ids.setdefault(tag, set()).add(unit_id)
    return DataSourceManifest(
        source_id="m8.scene-generator",
        earliest_owner="M8-ENV-012",
        source_revision=generator_revision,
        evidence_digest=_scenes_digest(scenes),
        maturity=DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
        capabilities=frozenset(
            {
                DataCapability.PROVENANCE,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
            }
        ),
        splits=frozenset({split}),
        views=frozenset({DataView.TRAINING}),
        unit_ids=frozenset(unit_ids),
        stratum_unit_ids={
            stratum: frozenset(ids) for stratum, ids in sorted(stratum_unit_ids.items())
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
        evidence_digest=report.digest,
        maturity=DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
        capabilities=frozenset(
            {
                DataCapability.PROVENANCE,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SPATIAL_TRUTH,
                DataCapability.TERRAIN_SUPPORT_TRUTH,
            }
        ),
        splits=frozenset({PopulationSplit.SYNTHESIS}),
        views=frozenset({DataView.TRAINING}),
        unit_ids=frozenset(result.unit_id for result in generated),
        stratum_unit_ids={
            stratum: frozenset(
                result.unit_id
                for result in generated
                if stratum in result.derived_strata
            )
            for stratum in sorted(report.stratum_counts)
        },
        repeatable_generation=True,
        generator_revision=generator_revision,
        view_isolation_verified=True,
    )


def _scene_unit_id(scene: ResidentialSceneSpec) -> str:
    return f"{scene.generator_revision}:{scene.profile_id}:{scene.seed}"


def _scenes_digest(scenes: tuple[ResidentialSceneSpec, ...]) -> str:
    payload = [
        scene.model_dump(mode="json")
        for scene in sorted(
            scenes,
            key=lambda item: (item.generator_revision, item.profile_id, item.seed),
        )
    ]
    encoded = dumps(
        payload, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()
    return sha256(encoded).hexdigest()
