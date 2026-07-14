"""DQA-9 fixture audit routing and non-acceptance tests."""

from robot_cleaner.domain.data_adequacy import (
    AuditArtifact,
    DataAdequacyFailureCode,
    audit_fixture_artifacts,
)


def _artifact(**updates: bool) -> AuditArtifact:
    values: dict[str, object] = {
        "requirement_id": "m9.fixture.capture",
        "artifact_digest": "a" * 64,
        "owner": "M8-P2",
        "frames_valid": True,
        "timestamps_valid": True,
        "identity_valid": True,
        "labels_valid": True,
        "visibility_valid": True,
        "temporal_continuity_valid": True,
        "observation_action_aligned": True,
        "split_isolated": True,
        "diversity_sufficient": True,
        "downstream_derivable": True,
    }
    values.update(updates)
    return AuditArtifact.model_validate(values)


def test_fixture_audit_routes_each_failed_invariant_to_earliest_owner() -> None:
    report = audit_fixture_artifacts(
        "dqa-9-fixture-v1",
        (
            _artifact(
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
    report = audit_fixture_artifacts("dqa-9-fixture-v1", (_artifact(),))
    assert report.failures == ()
    assert not report.passes
