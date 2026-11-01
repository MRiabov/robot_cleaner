"""M10 EVID-1 experiment-record contract tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.job_records.records import (
    AuthorizationOutcome,
    CapabilityOutcome,
    ExperimentResultRecord,
    InvocationStatus,
    JobOutcome,
    PolicyEffectOutcome,
)
from scripts.qualification.generate_probe_fixture import build_example_experiment_record

FIXTURE_PATH = (
    Path(__file__).parents[4]
    / "fixtures"
    / "m10"
    / "evid1-model-boundary-rejection.json"
)


def _payload() -> dict[str, Any]:
    return json.loads(build_example_experiment_record().canonical_bytes)


def _validate(document: dict[str, Any]) -> ExperimentResultRecord:
    return ExperimentResultRecord.model_validate_json(
        json.dumps(document, allow_nan=False, sort_keys=True)
    )


def test_completed_model_result_keeps_each_effect_independent() -> None:
    entry = build_example_experiment_record()

    assert entry.invocation.status is InvocationStatus.COMPLETED
    assert entry.capability.outcome is CapabilityOutcome.FAIL
    assert entry.policy_effect.outcome is PolicyEffectOutcome.CHANGED
    assert entry.authorization.outcome is AuthorizationOutcome.REJECTED
    assert entry.job.outcome is JobOutcome.INCOMPLETE


def test_canonical_record_round_trips_with_stable_digest() -> None:
    entry = build_example_experiment_record()
    replayed = ExperimentResultRecord.model_validate_json(entry.canonical_bytes)

    assert replayed == entry
    assert replayed.canonical_bytes == entry.canonical_bytes
    assert replayed.digest == entry.digest
    assert FIXTURE_PATH.read_bytes() == entry.canonical_bytes + b"\n"


def test_oracle_cannot_satisfy_model_backed_responsibility() -> None:
    document = _payload()
    document["invocation"]["model_provider"] = {
        "prediction_origin_type": "ORACLE_REFERENCE_POLICY",
        "prediction_origin_id": "example-oracle",
        "oracle_truth_revision": "oracle-v1",
        "truth_query_revision": "truth-query-v1",
    }

    with pytest.raises(ValidationError, match="EVID_MODEL_PROVIDER_ORIGIN_MISMATCH"):
        _validate(document)


def test_hybrid_requires_explicit_model_ownership() -> None:
    document = _payload()
    document["invocation"]["model_provider"] = {
        "prediction_origin_type": "HYBRID",
        "prediction_origin_id": "example-hybrid",
        "responsibility_map_revision": "hybrid-map-v1",
        "component_invocation_ids": ["component.deterministic", "component.model"],
        "model_provider_owned_responsibility_ids": [],
    }

    with pytest.raises(ValidationError, match="EVID_MODEL_PROVIDER_ORIGIN_MISMATCH"):
        _validate(document)

    document["invocation"]["model_provider"][
        "model_provider_owned_responsibility_ids"
    ] = ["coarse_target_selection"]
    assert _validate(document).capability.outcome is CapabilityOutcome.FAIL


def test_timeout_preserves_transport_failure_and_unevaluated_stages() -> None:
    document = _payload()
    document["invocation"].update(
        {
            "status": "TIMED_OUT",
            "output_artifact_reference": None,
            "failure": {
                "reason": "TIMEOUT",
                "retryable": True,
                "reason_code": "PROVIDER_DEADLINE_EXCEEDED",
            },
        }
    )
    capability: dict[str, Any] = {
        "responsibility_id": "coarse_target_selection",
        "required_origin": "MODEL_PROVIDER",
        "outcome": "NOT_EVALUATED",
        "metrics": [],
        "reason_codes": ["PROVIDER_TIMEOUT"],
        "entry_references": [],
    }
    document["capability"] = capability
    document["policy_effect"] = {
        "outcome": "NOT_EVALUATED",
        "decision_type": None,
        "baseline_decision": None,
        "candidate_decision": None,
        "reason_codes": ["PROVIDER_TIMEOUT"],
    }
    document["authorization"] = {
        "outcome": "NOT_EVALUATED",
        "proposed": None,
        "authorized": None,
        "reason_codes": ["NO_PROPOSAL"],
    }

    entry = _validate(document)

    assert entry.invocation.status is InvocationStatus.TIMED_OUT
    assert entry.capability.outcome is CapabilityOutcome.NOT_EVALUATED
    assert entry.policy_effect.outcome is PolicyEffectOutcome.NOT_EVALUATED
    assert entry.authorization.outcome is AuthorizationOutcome.NOT_EVALUATED
    assert entry.job.outcome is JobOutcome.INCOMPLETE


def test_completed_invocation_requires_provider_output() -> None:
    document = _payload()
    document["invocation"]["output_artifact_reference"] = None

    with pytest.raises(
        ValidationError, match="EVID_INVOCATION_COMPLETED_SHAPE_INVALID"
    ):
        _validate(document)


def test_provider_output_must_be_digest_bound_in_record_artifacts() -> None:
    document = _payload()
    document["artifacts"] = [
        scene_artifact
        for scene_artifact in document["artifacts"]
        if scene_artifact["artifact_reference_type"] != "MODEL_PROVIDER_OUTPUT"
    ]

    with pytest.raises(ValidationError, match="EVID_INVOCATION_OUTPUT_NOT_PERSISTED"):
        _validate(document)


def test_limited_authorization_requires_a_structured_reason() -> None:
    document = _payload()
    limited_authorization: dict[str, Any] = {
        "outcome": "ACCEPTED_WITH_LIMIT",
        "proposed": document["authorization"]["proposed"],
        "authorized": document["authorization"]["proposed"],
        "reason_codes": [],
    }
    document["authorization"] = limited_authorization

    with pytest.raises(
        ValidationError, match="EVID_AUTHORIZATION_ACCEPTANCE_REASON_INVALID"
    ):
        _validate(document)


def test_nonfinite_metric_and_unknown_fields_are_rejected() -> None:
    document = _payload()
    document["capability"]["metrics"][0]["value"] = float("inf")
    with pytest.raises(ValueError, match="Out of range float values"):
        _validate(document)

    document = _payload()
    document["undeclared_field"] = "must fail"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        _validate(document)


def test_fixture_contains_no_raw_or_secret_bearing_fields() -> None:
    banned_keys = {
        "api_key",
        "authorization_header",
        "credentials",
        "prompt",
        "raw_image",
        "secret",
        "token",
    }

    def keys(value: object) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {
                key for nested in value.values() for key in keys(nested)
            }
        if isinstance(value, list):
            return {key for nested in value for key in keys(nested)}
        return set()

    assert not (keys(_payload()) & banned_keys)


def test_generator_reproduces_checked_in_fixture(tmp_path: Path) -> None:
    output = tmp_path / "record.json"
    script = (
        Path(__file__).parents[5]
        / "scripts"
        / "qualification"
        / "generate_probe_fixture.py"
    )

    result = subprocess.run(
        [sys.executable, str(script), "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
    )

    entry = build_example_experiment_record()
    assert result.stdout.strip() == entry.digest
    assert output.read_bytes() == FIXTURE_PATH.read_bytes()
