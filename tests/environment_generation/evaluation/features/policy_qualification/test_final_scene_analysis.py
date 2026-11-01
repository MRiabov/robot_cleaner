"""Corpus-wide M8 coverage, review, and population tests."""

import pytest

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedCatalog,
    SeedEntry,
    SeedReservation,
    SeedSplit,
)
from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8ContinuousAxis,
    M8ContinuousBin,
    M8CorpusExecutionReport,
    M8PaneCoverageMinimum,
    M8PaneCoverageSpecification,
    M8RenderMeasurement,
    M8ReviewSelection,
    M8ReviewVerdict,
    M8SceneAnalysis,
    M8SceneExecutionResult,
    M8VisualReviewDecision,
    M8VisualReviewSubmission,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    analyze_scene,
    audit_seed_catalog,
    build_pane_coverage_report,
    close_visual_review,
    select_visual_review_sample,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_coverage_and_review_selection_include_bins_extrema_and_outliers() -> None:
    specification = M8PaneCoverageSpecification(
        revision="fixture-v1",
        categorical_minima=(
            M8PaneCoverageMinimum(bucket_id="kind:a", minimum_count=20),
        ),
        continuous_axes=(
            M8ContinuousAxis(
                axis_id="grade",
                bins=tuple(
                    M8ContinuousBin(
                        bin_id=str(index),
                        minimum_inclusive=float(index),
                        maximum_exclusive=float(index + 1),
                    )
                    for index in range(10)
                ),
            ),
        ),
        required_bucket_prefixes=("kind:",),
    )
    scenes = tuple(
        M8SceneAnalysis(
            unit_id=f"unit-{index:04d}",
            scene_digest=f"{index:064x}",
            oracle_truth_digest=f"{index + 1:064x}",
            profile_id="fixture",
            bucket_ids=("kind:a",),
            continuous_values={"grade": float(index % 10) + 0.5},
            performance_values={"render-s": 100.0 if index == 999 else 1.0},
        )
        for index in range(1_000)
    )

    report = build_pane_coverage_report(specification, scenes)
    selection = select_visual_review_sample(specification, report)

    assert report.complete
    assert len(selection.selected_unit_ids) >= 100
    assert "unit-0999" in selection.required_outlier_unit_ids
    assert set(selection.required_extrema_unit_ids) <= set(selection.selected_unit_ids)


def test_review_selection_uses_one_deterministic_member_per_fixed_profile() -> None:
    specification = M8PaneCoverageSpecification(
        revision="fixture-v1",
        categorical_minima=(
            M8PaneCoverageMinimum(bucket_id="kind:a", minimum_count=1),
        ),
        continuous_axes=(
            M8ContinuousAxis(
                axis_id="grade",
                bins=(
                    M8ContinuousBin(
                        bin_id="all",
                        minimum_inclusive=0.0,
                        maximum_exclusive=2.0,
                        minimum_count=1,
                    ),
                ),
                fewer_bins_justification="Fixture has one physically meaningful bin.",
            ),
        ),
        required_bucket_prefixes=("kind:",),
        fixed_profile_ids=("fixed",),
    )
    scenes = tuple(
        M8SceneAnalysis(
            unit_id=f"unit-{index:04d}",
            scene_digest=f"{index + 1:064x}",
            oracle_truth_digest=f"{index + 2:064x}",
            profile_id="fixed" if index < 10 else "other",
            bucket_ids=("kind:a",),
            continuous_values={"grade": 1.0},
            performance_values={},
        )
        for index in range(100)
    )

    selection = select_visual_review_sample(
        specification, build_pane_coverage_report(specification, scenes)
    )

    fixed_reasons = {
        unit_id: reasons
        for unit_id, reasons in selection.reasons_by_unit_id.items()
        if any(reason.startswith("fixed-profile:") for reason in reasons)
    }
    assert set(fixed_reasons) == {"unit-0000"}
    assert "fixed-profile:fixed" in fixed_reasons["unit-0000"]


def test_scene_analysis_keeps_terrain_case_as_one_categorical_bucket() -> None:
    scene = ResidentialSceneGenerator().generate(10, "dublin-mixed-lawn-drive-row")

    analysis = analyze_scene("unit", scene)

    assert f"terrain-case:{scene.terrain_profile.terrain_case}" in analysis.bucket_ids
    assert ":" not in analysis.bucket_ids


def test_population_audit_requires_sealed_eligible_stratified_soiling_truth() -> None:
    def reservation(split: SeedSplit, count: int) -> SeedReservation:
        return SeedReservation(
            reservation_id=f"fixture:{split.value}",
            split=split,
            entries=tuple(
                SeedEntry(
                    entry_id=f"{split.value}:{index}",
                    source_revision="fixture-v1",
                    artifact_reference_digest=f"{index + split.value.__len__():064x}",
                    structural_fingerprint_revision="fixture-fingerprint-v1",
                    structural_fingerprint=f"{split.value}:{index}",
                    job_specification_digest=f"{index + 1:064x}",
                    job_completion_eligible=True,
                    mandatory_job_condition_quotas=(
                        "required",
                        "soiling:CLEAN_CONTROL",
                    ),
                    abnormal_soiling_job_condition_quotas=("soiling:SOILED",)
                    if index == 0
                    else (),
                )
                for index in range(count)
            ),
        )

    catalog = SeedCatalog(
        catalog_revision="fixture-v1",
        reservations=(
            reservation(SeedSplit.DEVELOPMENT, 20),
            reservation(SeedSplit.VALIDATION, 100),
            reservation(SeedSplit.FUTURE_POLICY_QUALIFICATION, 100),
            reservation(SeedSplit.CHALLENGE, 20),
        ),
    )

    audit = audit_seed_catalog(catalog, ("required",))

    assert audit.complete
    assert audit.eligible_counts[SeedSplit.VALIDATION.value] == 100


def test_coverage_rejects_observed_categories_and_axes_omitted_from_contract() -> None:
    specification = M8PaneCoverageSpecification(
        revision="fixture-v1",
        categorical_minima=(
            M8PaneCoverageMinimum(bucket_id="kind:a", minimum_count=1),
        ),
        continuous_axes=(
            M8ContinuousAxis(
                axis_id="grade",
                bins=(
                    M8ContinuousBin(
                        bin_id="all",
                        minimum_inclusive=0.0,
                        maximum_exclusive=2.0,
                        minimum_count=1,
                    ),
                ),
                fewer_bins_justification="Fixture has one physically meaningful bin.",
            ),
        ),
        required_bucket_prefixes=("kind:",),
    )
    scene = M8SceneAnalysis(
        unit_id="unit",
        scene_digest="1" * 64,
        oracle_truth_digest="2" * 64,
        profile_id="fixture",
        bucket_ids=("kind:a", "kind:new"),
        continuous_values={"grade": 1.0, "new-axis": 1.0},
        performance_values={},
    )

    report = build_pane_coverage_report(specification, (scene,))

    assert "categorical-undeclared:kind:new" in report.failures
    assert "continuous-axis-undeclared:new-axis" in report.failures


def test_visual_review_closure_requires_exact_selected_render_digests() -> None:
    selection = M8ReviewSelection(
        pane_coverage_report_digest="1" * 64,
        selected_unit_ids=("unit",),
        reasons_by_unit_id={"unit": ("fixture",)},
        required_extrema_unit_ids=(),
        required_outlier_unit_ids=(),
    )
    render = M8RenderMeasurement(
        compiled_scene_digest="2" * 64,
        renderer_revision="fixture",
        manifest_relative_path="manifest.json",
        manifest_digest="3" * 64,
        overview_relative_path="overview.png",
        overview_digest="4" * 64,
        camera_digest="5" * 64,
        openusd_stage_inventory_digest="6" * 64,
        sidecar_inventory_digest="7" * 64,
        non_flat_terrain=True,
        texture_catalog_digest="8" * 64,
        vegetation_catalog_revision="fixture",
        acceptance_status="M8_ACCEPTANCE_ELIGIBLE",
    )
    execution = M8CorpusExecutionReport.model_construct(
        results=(M8SceneExecutionResult.model_construct(unit_id="unit", render=render),)
    )
    submission = M8VisualReviewSubmission(
        review_revision="independent-v1",
        selection_digest=selection.digest,
        reviewer_id="reviewer",
        decisions=(
            M8VisualReviewDecision(
                unit_id="unit",
                render_manifest_digest=render.manifest_digest,
                verdict=M8ReviewVerdict.PASS,
            ),
        ),
    )

    closure = close_visual_review(selection, execution, submission)

    assert not closure.failed_unit_ids
    assert closure.render_manifest_digests == {"unit": render.manifest_digest}
    stale = submission.model_copy(
        update={
            "decisions": (
                submission.decisions[0].model_copy(
                    update={"render_manifest_digest": "9" * 64}
                ),
            )
        }
    )
    with pytest.raises(ValueError, match="RENDER_DIGEST_MISMATCH"):
        close_visual_review(selection, execution, stale)
