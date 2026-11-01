"""DQA-10 exact model-probe input audit tests."""

from __future__ import annotations

import json
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataCapability,
    DataSourceCatalog,
    DataSourceManifest,
    DataSourceMaturity,
    DataView,
)
from robot_cleaner.evaluation.infrastructure.corpus.probe_adequacy import (
    LegacyExampleAssessment,
    LegacyExampleDisposition,
    M10DataAdequacyReport,
    M10ProbeProgram,
    M10ProbeType,
    ProbeAuditFailureCode,
    ProbeDataset,
    ProbeInputFile,
    ProbeInputRole,
    ProbeSample,
    RoleRequirement,
    StableIdentityType,
    audit_m10_probe_data,
    m10_probe_requirements,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from scripts.qualification.audit_probe_data import main as audit_main

FIXTURES = Path(__file__).parents[3] / "fixtures" / "m10"
SOURCE_OWNERS = {
    "m9.policy-observation-capture": "M9-OBS-1",
    "m9.training-truth-export": "M9-TRUTH-1",
    "m9.raw-trace-collector": "M9-TRACE-1",
    "m9.seed-catalog": "M9-POP-1",
}


def _digest(label: str) -> str:
    return sha256(label.encode("utf-8")).hexdigest()


def _accepted_source(source_id: str, unit_ids: frozenset[str]) -> DataSourceManifest:
    return DataSourceManifest(
        source_id=source_id,
        earliest_owner=SOURCE_OWNERS[source_id],
        source_revision=f"{source_id}.accepted-v1",
        source_data_digest=_digest(source_id),
        maturity=DataSourceMaturity.ACCEPTED,
        acceptance_audit_reference=f"evidence://accepted/{source_id}",
        capabilities=frozenset({DataCapability.SOURCE_ORIGIN}),
        splits=frozenset({SeedSplit.DEVELOPMENT}),
        views=frozenset({DataView.POLICY, DataView.TRAINING, DataView.EVALUATOR}),
        unit_ids=unit_ids,
        repeatable_generation=True,
        generator_revision=f"{source_id}.generator-v1",
        view_isolation_verified=True,
    )


def _legacy_assessment() -> LegacyExampleAssessment:
    return LegacyExampleAssessment(
        branch_revision="963f619",
        assessment_digest=_digest("legacy-assessment"),
        disposition=LegacyExampleDisposition.EXCLUDED,
        inadequacy_codes=(
            "CALIBRATION_IDENTITY_MISSING",
            "FIXTURE_IMAGE_ONLY",
            "M9_PROVENANCE_MISSING",
            "MULTI_PROBE_COVERAGE_MISSING",
            "REAL_MODEL_EVIDENCE_MISSING",
            "TRUTH_VIEW_SEPARATION_UNPROVEN",
        ),
    )


def _capture_file_entry(
    *,
    sample_id: str,
    role_requirement: RoleRequirement,
    index: int,
    probe: M10ProbeType,
) -> ProbeInputFile:
    role = role_requirement.role
    source_id = role_requirement.source_ids[0]
    time_s = 10.0
    sequence_id = 10
    if probe is M10ProbeType.FAST_EMBODIED_ACTION:
        if role is ProbeInputRole.RGB:
            time_s = 9.0 + index
            sequence_id = 9 + index
        elif role is ProbeInputRole.ACTION_RESULT:
            time_s = 11.0
            sequence_id = 11
        elif role in {ProbeInputRole.SAFETY_EVENT, ProbeInputRole.JOB_OUTCOME}:
            time_s = 12.0
            sequence_id = 12
    artifact_reference_id = f"{sample_id}.{role.value.lower()}.{index}"
    identity_ids = {
        identity: {
            StableIdentityType.SCENE: "scene.accepted.001",
            StableIdentityType.SENSOR: "sensor.cleaning-head",
            StableIdentityType.FRAME: "frame.cleaning-head-optical",
            StableIdentityType.JOB: "job.001",
            StableIdentityType.WINDOW: "window.001",
            StableIdentityType.PANE: "pane.001",
        }[identity]
        for identity in role_requirement.required_identities
    }
    return ProbeInputFile(
        artifact_reference_id=artifact_reference_id,
        role=role,
        probe_channel_state=ChannelState.AVAILABLE,
        source_id=source_id,
        source_revision=f"{source_id}.accepted-v1",
        source_data_digest=_digest(source_id),
        earliest_owner=SOURCE_OWNERS[source_id],
        view=role_requirement.required_view,
        split=SeedSplit.DEVELOPMENT,
        seed_unit_id=sample_id,
        identity_ids=identity_ids,
        artifact_reference_digest=_digest(artifact_reference_id),
        storage_reference=f"artifact://dqa10/{artifact_reference_id}",
        frame_id="frame.site" if role_requirement.requires_frame else None,
        unit="m" if role_requirement.requires_unit else None,
        calibration_revision=(
            "m9-sensor-rig-accepted-v1"
            if role_requirement.requires_calibration
            else None
        ),
        sequence_id=sequence_id if role_requirement.requires_sequence else None,
        simulation_time_s=time_s if role_requirement.requires_timestamp else None,
    )


def _accepted_portfolio() -> tuple[DataSourceCatalog, M10ProbeProgram]:
    datasets: list[ProbeDataset] = []
    all_unit_ids: set[str] = set()
    for requirement in m10_probe_requirements():
        samples: list[ProbeSample] = []
        for condition in requirement.required_conditions:
            sample_id = f"{requirement.probe.value.lower()}.{condition}"
            all_unit_ids.add(sample_id)
            artifacts = tuple(
                sorted(
                    (
                        _capture_file_entry(
                            sample_id=sample_id,
                            role_requirement=role_requirement,
                            index=index,
                            probe=requirement.probe,
                        )
                        for role_requirement in requirement.role_requirements
                        for index in range(role_requirement.minimum_count)
                    ),
                    key=lambda scene_artifact: scene_artifact.artifact_reference_id,
                )
            )
            samples.append(
                ProbeSample(
                    sample_id=sample_id,
                    probe=requirement.probe,
                    condition_ids=(condition,),
                    artifacts=artifacts,
                )
            )
        datasets.append(
            ProbeDataset(
                probe=requirement.probe,
                dataset_revision=f"{requirement.probe.value.lower()}.accepted-v1",
                samples=tuple(samples),
            )
        )
    unit_ids = frozenset(all_unit_ids)
    catalog = DataSourceCatalog(
        catalog_revision="m10-dqa10-accepted-v1",
        sources=tuple(
            _accepted_source(source_id, unit_ids) for source_id in SOURCE_OWNERS
        ),
    )
    return catalog, M10ProbeProgram(
        program_revision="m10-dqa10-accepted-v1",
        software_revision="accepted-software-v1",
        source_catalog_digest=catalog.digest,
        datasets=tuple(datasets),
        legacy_examples=_legacy_assessment(),
    )


def _mutate_program(
    program: M10ProbeProgram, mutation: Callable[[dict[str, Any]], None]
) -> M10ProbeProgram:
    document = json.loads(program.model_dump_json())
    mutation(document)
    return M10ProbeProgram.model_validate_json(json.dumps(document))


def _current_inputs() -> tuple[DataSourceCatalog, M10ProbeProgram]:
    source_catalog = DataSourceCatalog.model_validate_json(
        (FIXTURES / "dqa10-current-source-catalog.json").read_text(encoding="utf-8")
    )
    program = M10ProbeProgram.model_validate_json(
        (FIXTURES / "dqa10-current-probe-program.json").read_text(encoding="utf-8")
    )
    return source_catalog, program


def test_requirements_cover_all_four_probe_paths_and_keep_truth_separate() -> None:
    requirements = m10_probe_requirements()

    assert tuple(requirement.probe for requirement in requirements) == tuple(
        M10ProbeType
    )
    spatial = requirements[1]
    spatial_truth = next(
        role
        for role in spatial.role_requirements
        if role.role is ProbeInputRole.SPATIAL_TRUTH
    )
    assert spatial_truth.required_view is DataView.TRAINING
    assert ProbeInputRole.POLICY_LOCALIZATION in {
        role.role for role in spatial.role_requirements
    }
    assert all(requirement.invalidates for requirement in requirements)


def test_complete_accepted_portfolio_passes_and_serializes_deterministically() -> None:
    catalog, program = _accepted_portfolio()

    first = audit_m10_probe_data(
        "dqa10-accepted-v1", catalog, program, acceptance_mode=True
    )
    second = audit_m10_probe_data(
        "dqa10-accepted-v1", catalog, program, acceptance_mode=True
    )

    assert first.passes
    assert first.failures == ()
    assert all(pane_coverage.covered for pane_coverage in first.probe_pane_coverage)
    assert first.canonical_bytes == second.canonical_bytes
    assert first.digest == second.digest
    assert M10DataAdequacyReport.model_validate_json(first.canonical_bytes) == first


def test_current_m9_portfolio_fails_at_the_four_earliest_source_owners() -> None:
    catalog, program = _current_inputs()

    report = audit_m10_probe_data(
        f"dqa-10:{program.program_revision}:{program.digest}",
        catalog,
        program,
        acceptance_mode=True,
    )

    assert not report.passes
    assert {failure.earliest_owner for failure in report.failures} >= set(
        SOURCE_OWNERS.values()
    )
    assert {failure.code for failure in report.failures} == {
        ProbeAuditFailureCode.SOURCE_MISSING,
        ProbeAuditFailureCode.DIVERSITY_INADEQUATE,
    }
    assert all(failure.invalidates for failure in report.failures)
    assert report.legacy_disposition is LegacyExampleDisposition.EXCLUDED
    assert (
        report.canonical_bytes + b"\n"
        == (FIXTURES / "dqa10-current-audit-report.json").read_bytes()
    )


def test_cli_reproduces_current_nonpassing_report(tmp_path: Path) -> None:
    output = tmp_path / "report.json"

    exit_code = audit_main(
        [
            "--sources",
            str(FIXTURES / "dqa10-current-source-catalog.json"),
            "--program",
            str(FIXTURES / "dqa10-current-probe-program.json"),
            "--output",
            str(output),
            "--acceptance",
        ]
    )

    assert exit_code == 1
    assert (
        output.read_bytes()
        == (FIXTURES / "dqa10-current-audit-report.json").read_bytes()
    )


def test_unaccepted_source_prevents_complete_samples() -> None:
    catalog, program = _accepted_portfolio()
    runtime_snapshot = catalog.sources[0].model_copy(
        update={
            "maturity": DataSourceMaturity.IMPLEMENTED_UNACCEPTED,
            "acceptance_audit_reference": None,
        }
    )
    catalog = catalog.model_copy(
        update={"sources": (runtime_snapshot, *catalog.sources[1:])}
    )
    program = program.model_copy(update={"source_catalog_digest": catalog.digest})

    report = audit_m10_probe_data(
        "dqa10-unaccepted-v1", catalog, program, acceptance_mode=True
    )

    assert not report.passes
    assert all(
        not pane_coverage.complete_sample_ids
        for pane_coverage in report.probe_pane_coverage
    )
    assert ProbeAuditFailureCode.SOURCE_UNACCEPTED in {
        failure.code for failure in report.failures
    }


def test_policy_visible_spatial_truth_is_rejected_as_view_leakage() -> None:
    catalog, program = _accepted_portfolio()

    def leak(document: dict[str, Any]) -> None:
        sample = document["datasets"][1]["samples"][0]
        scene_artifact = next(
            item for item in sample["artifacts"] if item["role"] == "SPATIAL_TRUTH"
        )
        scene_artifact["view"] = "POLICY"

    report = audit_m10_probe_data(
        "dqa10-leak-v1",
        catalog,
        _mutate_program(program, leak),
        acceptance_mode=True,
    )

    assert ProbeAuditFailureCode.VIEW_ISOLATION_INVALID in {
        failure.code for failure in report.failures
    }
    assert not report.probe_pane_coverage[1].covered


def test_unsynchronized_rgb_and_depth_are_rejected() -> None:
    catalog, program = _accepted_portfolio()

    def misalign(document: dict[str, Any]) -> None:
        sample = document["datasets"][1]["samples"][0]
        depth = next(item for item in sample["artifacts"] if item["role"] == "DEPTH")
        depth["simulation_time_s"] = 10.25

    report = audit_m10_probe_data(
        "dqa10-time-v1",
        catalog,
        _mutate_program(program, misalign),
        acceptance_mode=True,
    )

    assert ProbeAuditFailureCode.TEMPORAL_ALIGNMENT_INVALID in {
        failure.code for failure in report.failures
    }


def test_reordered_action_result_and_outcome_are_rejected() -> None:
    catalog, program = _accepted_portfolio()

    def reorder(document: dict[str, Any]) -> None:
        sample = document["datasets"][3]["samples"][0]
        actuator_command = next(
            item for item in sample["artifacts"] if item["role"] == "ACTUATOR_COMMAND"
        )
        actuator_command["simulation_time_s"] = 13.0

    report = audit_m10_probe_data(
        "dqa10-action-v1",
        catalog,
        _mutate_program(program, reorder),
        acceptance_mode=True,
    )

    assert ProbeAuditFailureCode.ACTION_RESULT_ALIGNMENT_INVALID in {
        failure.code for failure in report.failures
    }


def test_source_revision_mismatch_invalidates_the_sample() -> None:
    catalog, program = _accepted_portfolio()

    def mismatch(document: dict[str, Any]) -> None:
        document["datasets"][0]["samples"][0]["artifacts"][0]["source_revision"] = (
            "stale-source-v0"
        )

    report = audit_m10_probe_data(
        "dqa10-source-v1",
        catalog,
        _mutate_program(program, mismatch),
        acceptance_mode=True,
    )

    assert ProbeAuditFailureCode.SOURCE_REVISION_MISMATCH in {
        failure.code for failure in report.failures
    }


@pytest.mark.parametrize(
    ("mutation_kind", "expected"),
    [
        ("catalog", ProbeAuditFailureCode.SOURCE_CATALOG_MISMATCH),
        ("split", ProbeAuditFailureCode.SPLIT_INVALID),
        ("owner", ProbeAuditFailureCode.ORIGIN_INVALID),
        ("identity", ProbeAuditFailureCode.IDENTITY_INVALID),
        ("frame", ProbeAuditFailureCode.FRAME_OR_UNIT_INVALID),
        ("calibration", ProbeAuditFailureCode.CALIBRATION_INVALID),
    ],
)
def test_metadata_mutations_route_each_failure_family(
    mutation_kind: str, expected: ProbeAuditFailureCode
) -> None:
    catalog, program = _accepted_portfolio()

    def mutate(document: dict[str, Any]) -> None:
        if mutation_kind == "catalog":
            document["source_catalog_digest"] = "0" * 64
            return
        spatial_sample = document["datasets"][1]["samples"][0]
        if mutation_kind == "calibration":
            scene_artifact = next(
                item
                for item in spatial_sample["artifacts"]
                if item["role"] == "CAMERA_CALIBRATION"
            )
            scene_artifact["calibration_revision"] = None
            return
        scene_artifact = next(
            item
            for item in spatial_sample["artifacts"]
            if item["role"] == "POLICY_LOCALIZATION"
        )
        if mutation_kind == "split":
            scene_artifact["split"] = "SYNTHESIS"
        elif mutation_kind == "owner":
            scene_artifact["earliest_owner"] = "WRONG_OWNER"
        elif mutation_kind == "identity":
            scene_artifact["identity_ids"].pop("FRAME")
        elif mutation_kind == "frame":
            scene_artifact["frame_id"] = None

    report = audit_m10_probe_data(
        f"dqa10-{mutation_kind}-v1",
        catalog,
        _mutate_program(program, mutate),
        acceptance_mode=True,
    )

    assert expected in {failure.code for failure in report.failures}


def test_unavailable_artifact_carries_reason_without_fabricated_payload() -> None:
    catalog, program = _accepted_portfolio()

    def unavailable(document: dict[str, Any]) -> None:
        scene_artifact = document["datasets"][0]["samples"][0]["artifacts"][0]
        scene_artifact.update(
            {
                "probe_channel_state": "OCCLUDED",
                "artifact_reference_digest": None,
                "storage_reference": None,
                "unavailable_reason_code": "PANE_OCCLUDED",
            }
        )

    report = audit_m10_probe_data(
        "dqa10-unavailable-v1",
        catalog,
        _mutate_program(program, unavailable),
        acceptance_mode=True,
    )

    assert {failure.code for failure in report.failures} >= {
        ProbeAuditFailureCode.INPUT_FILE_UNAVAILABLE,
        ProbeAuditFailureCode.REQUIRED_ROLE_MISSING,
    }


def test_unknown_fields_and_nonfinite_times_are_rejected() -> None:
    _, program = _accepted_portfolio()
    document = json.loads(program.model_dump_json())
    document["unknown"] = "not allowed"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        M10ProbeProgram.model_validate_json(json.dumps(document))

    document = json.loads(program.model_dump_json())
    document["datasets"][0]["samples"][0]["artifacts"][0]["simulation_time_s"] = float(
        "inf"
    )
    with pytest.raises(ValidationError):
        M10ProbeProgram.model_validate_json(json.dumps(document))
