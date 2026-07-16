"""Acceptance tests for the M8 qualification capability and evidence schemas."""

from pathlib import Path

import pytest

from robot_cleaner.domain.procedural_environment import SceneObjectKind, SurfaceMaterial
from robot_cleaner.domain.procedural_qualification import (
    ArtifactEntry,
    ArtifactIndex,
    CapabilityManifest,
    CoveragePredicate,
    CoveragePredicateResult,
    DeferredApproval,
    QualificationResult,
    QualificationStatus,
    QualificationSummary,
    evaluate_coverage_predicate,
    qualification_input_digest,
    qualify_scene,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)


def _manifest() -> CapabilityManifest:
    return CapabilityManifest.model_validate_json(
        (
            Path(__file__).parents[2]
            / "config"
            / "procedural-environments"
            / "m8-capability-manifest-v1.json"
        ).read_text(encoding="utf-8")
    )


def test_manifest_schema_serialization_digest_and_compatible_pairs_are_stable() -> None:
    manifest = _manifest()

    reparsed = CapabilityManifest.model_validate_json(manifest.model_dump_json())

    assert manifest.schema_version == 1
    assert manifest == reparsed
    assert manifest.digest == reparsed.digest
    assert [
        (pair.first_capability_id, pair.second_capability_id)
        for pair in manifest.compatible_pairs
    ] == [
        ("asset.imported_mesh", "renderer.debug_overview"),
        ("geometry.box", "renderer.debug_overview"),
    ]
    assert manifest.compatible_pairs[0].state.value == "UNSUPPORTED"


def test_unknown_capability_ids_are_rejected() -> None:
    manifest = _manifest()

    with pytest.raises(ValueError, match="unknown capability ID"):
        manifest.capability("asset.unknown")
    with pytest.raises(ValueError, match="unknown capability ID"):
        evaluate_coverage_predicate(
            ResidentialSceneGenerator().generate(10, "dublin-raised-basement-terrace"),
            manifest,
            CoveragePredicate(
                predicate_id="unknown.asset",
                capability_id="asset.unknown",
                required_kinds=(SceneObjectKind.VEHICLE,),
            ),
        )


def test_removing_compiled_scene_evidence_fails_even_when_the_requested_tag_remains() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(0, "dublin-mixed-lawn-drive-row")
    predicate = CoveragePredicate(
        predicate_id="terrain.paving_drive",
        capability_id="terrain.paving_drive",
        required_kinds=(SceneObjectKind.DRIVEWAY,),
        required_materials=(SurfaceMaterial.PAVING,),
        required_semantic_ids=("terrain.driveway",),
    )

    passing = evaluate_coverage_predicate(scene, _manifest(), predicate)
    without_evidence = scene.model_copy(
        update={
            "objects": tuple(
                item for item in scene.objects if item.semantic_id != "terrain.driveway"
            )
        }
    )
    failing = evaluate_coverage_predicate(without_evidence, _manifest(), predicate)

    assert "drive" in without_evidence.coverage_tags
    assert passing.status is QualificationStatus.PASS
    assert failing.status is QualificationStatus.FAIL
    assert failing.matching_semantic_ids == ()


def test_unsupported_and_deferred_are_not_pass_in_json_or_summary_counts() -> None:
    deferred = CoveragePredicateResult(
        predicate_id="review.deferred",
        capability_id="renderer.debug_overview",
        status=QualificationStatus.DEFERRED,
        seed=1,
        generator_revision="generator-v1",
        asset_catalog_revision="assets-v1",
        capability_revision="capabilities-v1",
        deferred_approval=DeferredApproval(
            owner="environment-owner",
            rationale="review hardware is unavailable",
            approving_reference="PR #1",
        ),
        detail="approved deferral",
    )
    unsupported = CoveragePredicateResult(
        predicate_id="asset.imported",
        capability_id="asset.imported_mesh",
        status=QualificationStatus.UNSUPPORTED,
        seed=1,
        generator_revision="generator-v1",
        asset_catalog_revision="assets-v1",
        capability_revision="capabilities-v1",
        detail="not delivered in the current capability revision",
    )

    assert deferred.status is not QualificationStatus.PASS
    assert unsupported.status is not QualificationStatus.PASS
    assert '"DEFERRED"' in deferred.model_dump_json()
    assert '"UNSUPPORTED"' in unsupported.model_dump_json()
    result = QualificationResult(
        qualification_revision="qh-1-v1",
        input_digest="b" * 64,
        results=(deferred, unsupported),
        summary=QualificationSummary(
            passed=0,
            failed=0,
            unsupported=1,
            deferred=1,
        ),
    )
    assert result.summary.passed == 0
    assert result.summary.unsupported == 1
    assert result.summary.deferred == 1
    assert '"passed":0' in result.model_dump_json()
    with pytest.raises(ValueError, match="deferred results require"):
        CoveragePredicateResult.model_validate(
            {**deferred.model_dump(), "deferred_approval": None}
        )


def test_input_and_artifact_digests_change_for_all_qualification_inputs() -> None:
    scene = ResidentialSceneGenerator().generate(10, "dublin-mixed-lawn-drive-row")
    predicate = CoveragePredicate(
        predicate_id="terrain.paving_drive",
        capability_id="terrain.paving_drive",
        required_kinds=(SceneObjectKind.DRIVEWAY,),
    )
    first = qualification_input_digest(scene, _manifest(), (predicate,), "qh-1-v1")
    second = qualification_input_digest(
        scene.model_copy(update={"generator_revision": "generator-v2"}),
        _manifest(),
        (predicate,),
        "qh-1-v1",
    )
    manifest_changed = qualification_input_digest(
        scene,
        _manifest().model_copy(update={"capability_revision": "capabilities-v2"}),
        (predicate,),
        "qh-1-v1",
    )
    predicate_changed = qualification_input_digest(
        scene,
        _manifest(),
        (predicate.model_copy(update={"require_approach_pose": True}),),
        "qh-1-v1",
    )
    revision_changed = qualification_input_digest(
        scene, _manifest(), (predicate,), "qh-1-v2"
    )
    index = ArtifactIndex(
        schema_version=1,
        qualification_input_digest=first,
        artifacts=(
            ArtifactEntry(
                artifact_id="qualification.result",
                relative_path="qualification-result.json",
                digest="a" * 64,
                media_type="application/json",
            ),
        ),
    )

    assert first != second
    assert first != manifest_changed
    assert first != predicate_changed
    assert first != revision_changed
    assert (
        index.digest
        == ArtifactIndex.model_validate_json(index.model_dump_json()).digest
    )


def test_checked_in_qualification_result_is_reproducible_compiled_evidence() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-mixed-lawn-drive-row")
    predicate = CoveragePredicate(
        predicate_id="terrain.paving_drive",
        capability_id="terrain.paving_drive",
        required_kinds=(SceneObjectKind.DRIVEWAY,),
        required_materials=(SurfaceMaterial.PAVING,),
        required_semantic_ids=("terrain.driveway",),
    )
    checked_in = (
        Path(__file__).parents[2]
        / "docs"
        / "evaluations"
        / "milestone-8"
        / "qh-1-qualification-result.json"
    )
    result = qualify_scene(scene, _manifest(), (predicate,), "m8-qh-1-v1")

    assert (
        checked_in.read_text(encoding="utf-8")
        == result.model_dump_json(indent=2) + "\n"
    )
