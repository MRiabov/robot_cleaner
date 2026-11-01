"""DQA-9 fixture audit routing and non-acceptance tests."""

from json import loads
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    AuditSceneArtifactsEntry,
    ConsumerDataRequirement,
    DataAdequacyFailureCode,
    DataCapability,
    DataConsumerGate,
    DataSourceCatalog,
    DataSourceManifest,
    DataSourceMaturity,
    DataView,
    audit_consumer_data_supply,
    audit_fixture_artifacts,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_supply import (
    audit_downstream_data_supply,
    downstream_common_data_requirements,
)
from scripts.qualification.audit_downstream_data_supply import main as audit_supply_main


def _capture_file_entry(**updates: bool) -> AuditSceneArtifactsEntry:
    values: dict[str, object] = {
        "requirement_id": "m9.fixture.capture",
        "artifact_reference_digest": "a" * 64,
        "owner": "M8-P2",
        "frames_valid": True,
        "timestamps_valid": True,
        "identity_valid": True,
        "labels_valid": True,
        "visibility_valid": True,
        "temporal_continuity_valid": True,
        "policy_observation_action_aligned": True,
        "split_isolated": True,
        "diversity_sufficient": True,
        "downstream_derivable": True,
    }
    values.update(updates)
    return AuditSceneArtifactsEntry.model_validate(values)


def test_fixture_audit_routes_each_failed_invariant_to_earliest_owner() -> None:
    report = audit_fixture_artifacts(
        "dqa-9-fixture-v1",
        (
            _capture_file_entry(
                frames_valid=False, split_isolated=False, diversity_sufficient=False
            ),
        ),
    )
    assert not report.passes
    assert {failure.code for failure in report.failures} == {
        DataAdequacyFailureCode.CALIBRATION_OR_FRAME_INVALID,
        DataAdequacyFailureCode.SPLIT_LEAKAGE,
        DataAdequacyFailureCode.DIVERSITY_INADEQUATE,
    }
    assert all(
        failure.earliest_owner == "M8-P2" and failure.invalidates_downstream
        for failure in report.failures
    )


def test_fixture_audit_retains_empty_failure_set_without_claiming_final_pass() -> None:
    report = audit_fixture_artifacts("dqa-9-fixture-v1", (_capture_file_entry(),))
    assert report.failures == ()
    assert not report.passes


def _consumer_requirement() -> ConsumerDataRequirement:
    return ConsumerDataRequirement(
        requirement_id="DQA-13.perception-source.v1",
        consumer_gate=DataConsumerGate.DQA_13,
        earliest_owner="M13-DATA-1",
        source_ids=("m13.fixture-generator",),
        required_capabilities=frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SEALED_OUTCOMES,
            }
        ),
        required_splits=frozenset(
            {SeedSplit.DEVELOPMENT, SeedSplit.FUTURE_POLICY_QUALIFICATION}
        ),
        required_views=frozenset({DataView.POLICY, DataView.EVALUATOR}),
        required_job_condition_quotas=frozenset({"visible", "occluded"}),
        minimum_distinct_units=2,
        minimum_units_per_job_condition_quota=1,
        requires_temporal_continuity=True,
        requires_outcome_sealing=True,
    )


def _source(**updates: object) -> DataSourceManifest:
    values: dict[str, object] = {
        "source_id": "m13.fixture-generator",
        "earliest_owner": "M13-DATA-1",
        "source_revision": "m13-fixture-v1",
        "source_data_digest": "b" * 64,
        "maturity": DataSourceMaturity.ACCEPTED,
        "acceptance_audit_reference": "pr://accepted/m13-fixture-v1",
        "capabilities": frozenset(
            {
                DataCapability.SOURCE_ORIGIN,
                DataCapability.CALIBRATED_POLICY_OBSERVATION,
                DataCapability.SEMANTIC_LABELS,
                DataCapability.SEALED_OUTCOMES,
            }
        ),
        "splits": frozenset(
            {SeedSplit.DEVELOPMENT, SeedSplit.FUTURE_POLICY_QUALIFICATION}
        ),
        "views": frozenset({DataView.POLICY, DataView.EVALUATOR}),
        "unit_ids": frozenset({"scene-1", "scene-2"}),
        "job_condition_quota_unit_ids": {
            "visible": frozenset({"scene-1"}),
            "occluded": frozenset({"scene-2"}),
        },
        "temporal_continuity": True,
        "repeatable_generation": True,
        "generator_revision": "fixture-generator-v1",
        "view_isolation_verified": True,
        "outcomes_sealed": True,
    }
    values.update(updates)
    return DataSourceManifest.model_validate(values)


def test_accepted_complete_supply_can_pass_without_claiming_fixture_acceptance() -> (
    None
):
    requirement = _consumer_requirement()
    accepted = audit_consumer_data_supply(
        "dqa-13-accepted-v1", (requirement,), (_source(),), fixture_only=False
    )
    fixture = audit_consumer_data_supply(
        "dqa-13-fixture-v1", (requirement,), (_source(),)
    )

    assert accepted.passes
    assert accepted.failures == ()
    assert accepted.requirement_pane_coverage[0].covered
    assert not fixture.passes
    assert fixture.failures == ()


def test_missing_mapped_source_fails_closed_at_the_requirement_owner() -> None:
    report = audit_consumer_data_supply(
        "dqa-13-missing-v1", (_consumer_requirement(),), (), fixture_only=False
    )

    assert not report.passes
    assert report.requirement_pane_coverage[0].missing_source_ids == (
        "m13.fixture-generator",
    )
    assert {failure.code for failure in report.failures} >= {
        DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE
    }
    assert {failure.earliest_owner for failure in report.failures} == {"M13-DATA-1"}


def test_source_mutations_route_every_supply_insufficiency() -> None:
    requirement = _consumer_requirement()
    mutations = (
        (
            {
                "maturity": DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
                "acceptance_audit_reference": None,
            },
            DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE,
        ),
        (
            {"capabilities": frozenset({DataCapability.SOURCE_ORIGIN})},
            DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE,
        ),
        (
            {"splits": frozenset()},
            DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE,
        ),
        (
            {"views": frozenset({DataView.TRAINING})},
            DataAdequacyFailureCode.LABEL_OR_TRUTH_INVALID,
        ),
        (
            {"job_condition_quota_unit_ids": {"visible": frozenset({"scene-1"})}},
            DataAdequacyFailureCode.DIVERSITY_INADEQUATE,
        ),
        (
            {
                "unit_ids": frozenset({"scene-1"}),
                "job_condition_quota_unit_ids": {
                    "visible": frozenset({"scene-1"}),
                    "occluded": frozenset({"scene-1"}),
                },
            },
            DataAdequacyFailureCode.STATISTICAL_POWER_INADEQUATE,
        ),
        (
            {"temporal_continuity": False},
            DataAdequacyFailureCode.TEMPORAL_ALIGNMENT_INVALID,
        ),
        (
            {"repeatable_generation": False, "generator_revision": None},
            DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE,
        ),
        (
            {"view_isolation_verified": False},
            DataAdequacyFailureCode.LABEL_OR_TRUTH_INVALID,
        ),
        ({"outcomes_sealed": False}, DataAdequacyFailureCode.SPLIT_LEAKAGE),
    )

    for updates, expected in mutations:
        report = audit_consumer_data_supply(
            "dqa-13-mutation-v1",
            (requirement,),
            (_source(**updates),),
            fixture_only=False,
        )
        assert expected in {failure.code for failure in report.failures}
        assert not report.requirement_pane_coverage[0].covered


def test_downstream_common_supply_inventory_covers_every_later_gate_once() -> None:
    requirements = downstream_common_data_requirements()

    assert tuple(requirement.consumer_gate for requirement in requirements) == tuple(
        DataConsumerGate
    )
    assert len({requirement.requirement_id for requirement in requirements}) == len(
        requirements
    )
    assert all(requirement.source_ids for requirement in requirements)
    for gate in (DataConsumerGate.DQA_21, DataConsumerGate.DQA_22):
        requirement = next(item for item in requirements if item.consumer_gate is gate)
        assert requirement.minimum_distinct_units == 100
        assert requirement.minimum_units_per_job_condition_quota == 20


def test_supply_counts_unique_units_instead_of_summing_joined_views() -> None:
    requirement = _consumer_requirement().model_copy(
        update={
            "source_ids": ("m13.fixture-generator", "m13.truth-export"),
            "minimum_distinct_units": 3,
        }
    )
    runtime_snapshot = _source()
    truth = _source(source_id="m13.truth-export")

    report = audit_consumer_data_supply(
        "dqa-13-joined-v1",
        (requirement,),
        (runtime_snapshot, truth),
        fixture_only=False,
    )

    assert report.requirement_pane_coverage[0].distinct_unit_count == 2
    assert DataAdequacyFailureCode.STATISTICAL_POWER_INADEQUATE in {
        failure.code for failure in report.failures
    }


def test_supply_enforces_each_stratum_quota_independently() -> None:
    requirement = _consumer_requirement().model_copy(
        update={"minimum_units_per_job_condition_quota": 2}
    )

    report = audit_consumer_data_supply(
        "dqa-13-stratum-quota-v1",
        (requirement,),
        (_source(),),
        fixture_only=False,
    )

    pane_coverage = report.requirement_pane_coverage[0]
    assert pane_coverage.job_condition_quota_unit_counts == {
        "occluded": 1,
        "visible": 1,
    }
    assert pane_coverage.missing_job_condition_quotas == ("occluded", "visible")
    assert DataAdequacyFailureCode.DIVERSITY_INADEQUATE in pane_coverage.failure_codes


def test_source_rejects_stratum_membership_for_an_unknown_unit() -> None:
    try:
        _source(job_condition_quota_unit_ids={"visible": frozenset({"unknown-scene"})})
    except ValueError as error:
        assert "DQA_SOURCE_JOB_CONDITION_QUOTA_UNIT_UNKNOWN" in str(error)
    else:
        raise AssertionError("expected unknown stratum unit rejection")


def test_source_cannot_self_promote_without_acceptance_evidence() -> None:
    try:
        _source(acceptance_audit_reference=None)
    except ValueError as error:
        assert "DQA_SOURCE_ACCEPTANCE_AUDIT_REFERENCE_MISSING" in str(error)
    else:
        raise AssertionError("expected acceptance evidence rejection")


def test_cli_writes_complete_nonpassing_gap_report(tmp_path: Path) -> None:
    sources = tmp_path / "sources.json"
    output = tmp_path / "report.json"
    sources.write_text(
        DataSourceCatalog(
            catalog_revision="empty-current-supply-v1", sources=()
        ).model_dump_json(),
        encoding="utf-8",
    )

    exit_code = audit_supply_main(
        ["--sources", str(sources), "--output", str(output), "--acceptance"]
    )
    report = loads(output.read_text(encoding="utf-8"))

    assert exit_code == 1
    assert len(report["requirement_pane_coverage"]) == len(DataConsumerGate)
    assert report["fixture_only"] is False
    assert report["failures"]


def test_currently_absent_downstream_sources_remain_machine_visible_blockers() -> None:
    report = audit_downstream_data_supply(
        "dqa-9-downstream-supply-v1",
        (),
        fixture_only=False,
    )

    assert not report.passes
    assert len(report.requirement_pane_coverage) == len(DataConsumerGate)
    assert all(
        not entry.covered and entry.missing_source_ids
        for entry in report.requirement_pane_coverage
    )
    assert {
        failure.requirement_id
        for failure in report.failures
        if failure.code is DataAdequacyFailureCode.SOURCE_PANE_COVERAGE_INADEQUATE
    } == {
        requirement.requirement_id
        for requirement in downstream_common_data_requirements()
    }


def test_supply_report_digest_is_byte_stable_and_input_sensitive() -> None:
    requirement = _consumer_requirement()
    first = audit_consumer_data_supply("dqa-13-v1", (requirement,), (_source(),))
    second = audit_consumer_data_supply("dqa-13-v1", (requirement,), (_source(),))
    changed = audit_consumer_data_supply(
        "dqa-13-v1",
        (requirement,),
        (
            _source(
                unit_ids=frozenset({"scene-1", "scene-2", "scene-3"}),
                job_condition_quota_unit_ids={
                    "visible": frozenset({"scene-1", "scene-3"}),
                    "occluded": frozenset({"scene-2"}),
                },
            ),
        ),
    )

    assert first.model_dump_json() == second.model_dump_json()
    assert first.digest == second.digest
    assert first.digest != changed.digest


def test_supply_audit_rejects_duplicate_requirement_or_source_identity() -> None:
    requirement = _consumer_requirement()
    source = _source()

    for requirements, sources, reason in (
        ((requirement, requirement), (source,), "DQA_REQUIREMENT_DUPLICATE"),
        ((requirement,), (source, source), "DQA_SOURCE_DUPLICATE"),
    ):
        try:
            audit_consumer_data_supply("dqa-13-v1", requirements, sources)
        except ValueError as error:
            assert str(error) == reason
        else:
            raise AssertionError(f"expected {reason}")
