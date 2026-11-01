"""Acceptance tests for digest-bound M8 visual-review records and render fixtures."""

from hashlib import sha256
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    ISOLATED_VIEW_IDS,
    CameraManifest,
    ReviewCheck,
    ReviewCriterion,
    ReviewDefect,
    ReviewDisposition,
    ReviewRegistry,
    ReviewUnit,
    ReviewVerdict,
    VisualReview,
)
from robot_cleaner.simulation.scene.infrastructure.review.data_model_review import (
    FIXTURE_IDS,
    OVERLAYS,
    render_m8_review_unit,
)


def _passing_record(unit: ReviewUnit, directory: Path) -> VisualReview:
    artifacts = {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in sorted(directory.glob("*.png"))
    }
    return VisualReview(
        review_unit_id=unit.review_unit_id,
        data_model_digest=unit.data_model_digest,
        reviewer_run_id="codex-qh3-fixture-review-v1",
        checks=tuple(
            ReviewCheck(
                criterion=criterion,
                verdict=ReviewVerdict.PASS,
                rationale="inspected at original detail in canonical contact sheet",
            )
            for criterion in ReviewCriterion
        ),
        artifact_reference_digests=artifacts,
    )


def test_fixture_units_render_all_canonical_views_and_stable_camera_manifests(
    tmp_path: Path,
) -> None:
    first = tuple(
        render_m8_review_unit(fixture_id, tmp_path / "first" / fixture_id)
        for fixture_id in FIXTURE_IDS
    )
    second = tuple(
        render_m8_review_unit(fixture_id, tmp_path / "second" / fixture_id)
        for fixture_id in FIXTURE_IDS
    )

    assert first == second
    for unit in first:
        path = tmp_path / "first" / unit.review_unit_id.removeprefix("fixture.")
        assert (path / "contact-sheet.png").is_file()
        with Image.open(path / "contact-sheet.png") as contact_sheet:
            assert contact_sheet.size == (640, 480)
        assert set(unit.camera_manifest.overlays) == set(OVERLAYS)
        assert all(
            (path / f"{view_id}.png").is_file()
            for view_id in unit.camera_manifest.view_ids
        )
        with Image.open(path / f"{unit.camera_manifest.view_ids[0]}.png") as view:
            assert view.size == (640, 480)


def test_missing_view_or_any_non_passing_defect_cannot_receive_a_complete_record(
    tmp_path: Path,
) -> None:
    unit = render_m8_review_unit("box", tmp_path / "box")
    entry = _passing_record(unit, tmp_path / "box")

    with pytest.raises(ValueError, match="missing or reorders"):
        unit.model_copy(
            update={
                "camera_manifest": CameraManifest(
                    camera_revision=unit.camera_manifest.camera_revision,
                    view_ids=ISOLATED_VIEW_IDS[:-1],
                    overlays=unit.camera_manifest.overlays,
                )
            }
        ).__class__.model_validate(
            {
                **unit.model_dump(),
                "camera_manifest": {
                    **unit.camera_manifest.model_dump(),
                    "view_ids": ISOLATED_VIEW_IDS[:-1],
                },
            }
        )
    for criterion in ReviewCriterion:
        failed_checks = tuple(
            check.model_copy(update={"verdict": ReviewVerdict.FAIL})
            if check.criterion is criterion
            else check
            for check in entry.checks
        )
        with pytest.raises(ValueError, match="failing review checks"):
            VisualReview.model_validate(
                {**entry.model_dump(), "checks": failed_checks}
            )
    with pytest.raises(ValueError, match="deferred review checks or defects"):
        VisualReview.model_validate(
            {
                **entry.model_dump(),
                "defects": (
                    ReviewDefect(
                        view_id="front",
                        criterion=ReviewCriterion.COLLISION_PROXY_FIT,
                        severity=3,
                        description="proxy misses lower volume",
                        disposition=ReviewDisposition.DEFERRED,
                        resolution="await corrected proxy",
                    ),
                ),
            }
        )


def test_registry_fails_unreviewed_and_stale_visible_units_and_digest_changes() -> None:
    camera = CameraManifest(
        camera_revision="camera-v1", view_ids=ISOLATED_VIEW_IDS, overlays=OVERLAYS
    )
    unit = ReviewUnit(
        review_unit_id="fixture.box",
        data_model_digest="a" * 64,
        generator_revision="generator-v1",
        asset_catalog_revision="assets-v1",
        renderer_revision="renderer-v1",
        camera_manifest=camera,
        semantic_ids=("fixture.box",),
    )
    entry = VisualReview(
        review_unit_id=unit.review_unit_id,
        data_model_digest=unit.data_model_digest,
        reviewer_run_id="reviewer-v1",
        checks=tuple(
            ReviewCheck(criterion=item, verdict=ReviewVerdict.PASS, rationale="pass")
            for item in ReviewCriterion
        ),
        artifact_reference_digests={"contact-sheet.png": "b" * 64},
    )

    assert ReviewRegistry(
        registry_revision="v1", units=(unit,), records=()
    ).policy_qualification_failures() == ("UNREVIEWED:fixture.box",)
    assert (
        ReviewRegistry(
            registry_revision="v1", units=(unit,), records=(entry,)
        ).policy_qualification_failures()
        == ()
    )
    changed = unit.model_copy(update={"data_model_digest": "c" * 64})
    assert ReviewRegistry(
        registry_revision="v1", units=(changed,), records=(entry,)
    ).policy_qualification_failures() == ("STALE:fixture.box",)
    debug_only = unit.model_copy(update={"renderer_revision": "bounds-diagram-v1"})
    assert ReviewRegistry(
        registry_revision="v1", units=(debug_only,), records=(entry,)
    ).policy_qualification_failures() == ("DEBUG_ONLY_EVIDENCE:fixture.box",)
    reconstructed_bounds = unit.model_copy(
        update={"renderer_revision": "reconstructed-bounds-debug-v1"}
    )
    assert ReviewRegistry(
        registry_revision="v1", units=(reconstructed_bounds,), records=(entry,)
    ).policy_qualification_failures() == ("DEBUG_ONLY_EVIDENCE:fixture.box",)
    assert ReviewRegistry(
        registry_revision="v1", units=(unit,), records=(entry,)
    ).visible_semantic_failures(("fixture.box", "scene.new-visible-object")) == (
        "UNREGISTERED:scene.new-visible-object:"
        "cb46fc55dc0e6144ee0a7d27a6d749ca9ecf526bcad5617939b0ae7afe7150e7",
    )
