"""Corpus-wide M8 coverage, review, and population tests."""

from robot_cleaner.domain.m8_final import (
    M8ContinuousAxis,
    M8ContinuousBin,
    M8CoverageMinimum,
    M8CoverageSpecification,
    M8SceneAnalysis,
)
from robot_cleaner.domain.population import (
    PopulationCatalog,
    PopulationEntry,
    PopulationReservation,
    PopulationSplit,
)
from robot_cleaner.simulation.environment.m8_final_analysis import (
    audit_population_catalog,
    build_coverage_report,
    select_visual_review_sample,
)


def test_coverage_and_review_selection_include_bins_extrema_and_outliers() -> None:
    specification = M8CoverageSpecification(
        revision="fixture-v1",
        categorical_minima=(M8CoverageMinimum(bucket_id="kind:a", minimum_count=20),),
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
    )
    scenes = tuple(
        M8SceneAnalysis(
            unit_id=f"unit-{index:04d}",
            scene_digest=f"{index:064x}",
            task_oracle_digest=f"{index + 1:064x}",
            profile_id="fixture",
            bucket_ids=("kind:a",),
            continuous_values={"grade": float(index % 10) + 0.5},
            performance_values={"render-s": 100.0 if index == 999 else 1.0},
        )
        for index in range(1_000)
    )

    report = build_coverage_report(specification, scenes)
    selection = select_visual_review_sample(specification, report)

    assert report.complete
    assert len(selection.selected_unit_ids) >= 100
    assert "unit-0999" in selection.required_outlier_unit_ids
    assert set(selection.required_extrema_unit_ids) <= set(selection.selected_unit_ids)


def test_population_audit_requires_sealed_eligible_stratified_soiling_truth() -> None:
    def reservation(split: PopulationSplit, count: int) -> PopulationReservation:
        return PopulationReservation(
            reservation_id=f"fixture:{split.value}",
            split=split,
            entries=tuple(
                PopulationEntry(
                    entry_id=f"{split.value}:{index}",
                    source_revision="fixture-v1",
                    artifact_digest=f"{index + split.value.__len__():064x}",
                    structural_fingerprint_revision="fixture-fingerprint-v1",
                    structural_fingerprint=f"{split.value}:{index}",
                    task_truth_digest=f"{index + 1:064x}",
                    completion_eligible=True,
                    mandatory_strata=("required", "soiling:CLEAN_CONTROL"),
                    abnormal_soiling_strata=("soiling:SOILED",) if index == 0 else (),
                )
                for index in range(count)
            ),
        )

    catalog = PopulationCatalog(
        catalog_revision="fixture-v1",
        reservations=(
            reservation(PopulationSplit.DEVELOPMENT, 20),
            reservation(PopulationSplit.VALIDATION, 100),
            reservation(PopulationSplit.FUTURE_QUALIFICATION, 100),
            reservation(PopulationSplit.CHALLENGE, 20),
        ),
    )

    audit = audit_population_catalog(catalog, ("required",))

    assert audit.complete
    assert audit.eligible_counts[PopulationSplit.VALIDATION.value] == 100
