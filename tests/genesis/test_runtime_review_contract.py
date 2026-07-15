"""P3 provenance and verdict rules independent of Genesis rendering."""

import pytest

from robot_cleaner.domain.visual_review import ReviewCriterion, ReviewVerdict
from robot_cleaner.simulation.genesis.runtime_review_contract import (
    RuntimeReviewEvidence,
    RuntimeReviewEvidenceKind,
    neutral_fixture_checks,
)

pytestmark = pytest.mark.genesis


def _evidence(kind: RuntimeReviewEvidenceKind) -> RuntimeReviewEvidence:
    return RuntimeReviewEvidence(
        review_revision="p3-test-v1",
        scene_id="fixture",
        evidence_kind=kind,
        runtime_scene_digest="a" * 64,
        runtime_mapping_digest="b" * 64,
        artifact_digests={"front-shaded.png": "c" * 64},
        checks=neutral_fixture_checks(),
    )


def test_neutral_fixture_declares_inspectable_and_unavailable_criteria() -> None:
    checks = {check.criterion: check for check in neutral_fixture_checks()}

    assert set(checks) == set(ReviewCriterion)
    assert (
        checks[ReviewCriterion.NORMALS_TOPOLOGY].verdict
        is ReviewVerdict.NOT_IMPLEMENTED
    )
    assert checks[ReviewCriterion.NORMALS_TOPOLOGY].evidence_passes == (
        "normal",
        "edge",
    )
    for criterion in (
        ReviewCriterion.MATERIAL_UV,
        ReviewCriterion.TRANSPARENCY_GLASS,
        ReviewCriterion.LOD_TRANSITION,
        ReviewCriterion.LIGHTING,
    ):
        assert checks[criterion].verdict is ReviewVerdict.NOT_APPLICABLE


def test_genesis_camera_evidence_has_stable_digest() -> None:
    first = _evidence(RuntimeReviewEvidenceKind.GENESIS_CAMERA)
    second = _evidence(RuntimeReviewEvidenceKind.GENESIS_CAMERA)

    assert first.digest == second.digest


@pytest.mark.parametrize(
    "kind",
    (
        RuntimeReviewEvidenceKind.BOUNDS_DIAGRAM,
        RuntimeReviewEvidenceKind.RECONSTRUCTED_BOUNDS_IMAGE,
    ),
)
def test_diagram_or_reconstructed_bounds_cannot_be_runtime_review_evidence(
    kind: RuntimeReviewEvidenceKind,
) -> None:
    with pytest.raises(ValueError, match=f"P3_NON_RUNTIME_REVIEW_EVIDENCE:{kind}"):
        _evidence(kind)
