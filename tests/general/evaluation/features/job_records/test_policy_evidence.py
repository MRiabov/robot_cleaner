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
from scripts.qualification.generate_probe_fixture import build_example_record

FIXTURE_PATH = (
    Path(__file__).parents[4]
    / "fixtures"
    / "m10"
    / "evid1-model-boundary-rejection.json"
)


def _payload() -> dict[str, Any]:
    return json.loads(build_example_record().canonical_bytes)


def _validate(payload: dict[str, Any]) -> ExperimentResultRecord:
    return ExperimentResultRecord.model_validate_json(
        json.dumps(payload, allow_nan=False, sort_keys=True)
    )


def test_completed_model_result_keeps_each_effect_independent() -> None:
    record = build_example_record()

    assert record.invocation.status is InvocationStatus.COMPLETED
    assert record.capability.outcome is CapabilityOutcome.FAIL
    assert record.policy_effect.outcome is PolicyEffectOutcome.CHANGED
    assert record.authorization.outcome is AuthorizationOutcome.REJECTED
    assert record.job.outcome is JobOutcome.INCOMPLETE


def test_canonical_record_round_trips_with_stable_digest() -> None:
    record = build_example_record()
    replayed = ExperimentResultRecord.model_validate_json(record.canonical_bytes)

    assert replayed == record
    assert replayed.canonical_bytes == record.canonical_bytes
    assert replayed.digest == record.digest
    assert FIXTURE_PATH.read_bytes() == record.canonical_bytes + b"\n"


def test_oracle_cannot_satisfy_model_backed_responsibility() -> None:
    payload = _payload()
    payload["invocation"]["model_provider"] = {
        "provider_kind": "ORACLE_REFERENCE_POLICY",
        "provider_id": "example-oracle",
        "oracle_revision": "oracle-v1",
        "truth_query_revision": "truth-query-v1",
    }

    with pytest.raises(ValidationError, match="EVID_MODEL_ORIGIN_MISMATCH"):
        _validate(payload)


def test_hybrid_requires_explicit_model_ownership() -> None:
    payload = _payload()
    payload["invocation"]["model_provider"] = {
        "provider_kind": "HYBRID",
        "provider_id": "example-hybrid",
        "responsibility_map_revision": "hybrid-map-v1",
        "component_invocation_ids": ["component.deterministic", "component.model"],
        "model_owned_responsibility_ids": [],
    }

    with pytest.raises(ValidationError, match="EVID_MODEL_ORIGIN_MISMATCH"):
        _validate(payload)

    payload["invocation"]["model_provider"]["model_owned_responsibility_ids"] = [
        "coarse_target_selection"
    ]
    assert _validate(payload).capability.outcome is CapabilityOutcome.FAIL


def test_timeout_preserves_transport_failure_and_unevaluated_stages() -> None:
    payload = _payload()
    payload["invocation"].update(
        {
            "status": "TIMED_OUT",
            "output_artifact": None,
            "failure": {
                "reason": "TIMEOUT",
                "retryable": True,
                "reason_code": "PROVIDER_DEADLINE_EXCEEDED",
            },
        }
    )
    capability: dict[str, Any] = {
        "responsibility_id": "coarse_target_selection",
        "required_origin": "MODEL_BACKED",
        "outcome": "NOT_EVALUATED",
        "metrics": [],
        "reason_codes": ["PROVIDER_TIMEOUT"],
        "record_references": [],
    }
    payload["capability"] = capability
    payload["policy_effect"] = {
        "outcome": "NOT_EVALUATED",
        "decision_kind": None,
        "baseline_decision": None,
        "candidate_decision": None,
        "reason_codes": ["PROVIDER_TIMEOUT"],
    }
    payload["authorization"] = {
        "outcome": "NOT_EVALUATED",
        "proposed": None,
        "authorized": None,
        "reason_codes": ["NO_PROPOSAL"],
    }

    record = _validate(payload)

    assert record.invocation.status is InvocationStatus.TIMED_OUT
    assert record.capability.outcome is CapabilityOutcome.NOT_EVALUATED
    assert record.policy_effect.outcome is PolicyEffectOutcome.NOT_EVALUATED
    assert record.authorization.outcome is AuthorizationOutcome.NOT_EVALUATED
    assert record.job.outcome is JobOutcome.INCOMPLETE


def test_completed_invocation_requires_provider_output() -> None:
    payload = _payload()
    payload["invocation"]["output_artifact"] = None

    with pytest.raises(
        ValidationError, match="EVID_INVOCATION_COMPLETED_SHAPE_INVALID"
    ):
        _validate(payload)


def test_provider_output_must_be_digest_bound_in_record_artifacts() -> None:
    payload = _payload()
    payload["artifacts"] = [
        artifact
        for artifact in payload["artifacts"]
        if artifact["artifact_kind"] != "PROVIDER_OUTPUT"
    ]

    with pytest.raises(ValidationError, match="EVID_INVOCATION_OUTPUT_NOT_PERSISTED"):
        _validate(payload)


def test_limited_authorization_requires_a_structured_reason() -> None:
    payload = _payload()
    limited_authorization: dict[str, Any] = {
        "outcome": "ACCEPTED_WITH_LIMIT",
        "proposed": payload["authorization"]["proposed"],
        "authorized": payload["authorization"]["proposed"],
        "reason_codes": [],
    }
    payload["authorization"] = limited_authorization

    with pytest.raises(
        ValidationError, match="EVID_AUTHORIZATION_ACCEPTANCE_REASON_INVALID"
    ):
        _validate(payload)


def test_nonfinite_metric_and_unknown_fields_are_rejected() -> None:
    payload = _payload()
    payload["capability"]["metrics"][0]["value"] = float("inf")
    with pytest.raises(ValueError, match="Out of range float values"):
        _validate(payload)

    payload = _payload()
    payload["undeclared_field"] = "must fail"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        _validate(payload)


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

    record = build_example_record()
    assert result.stdout.strip() == record.digest
    assert output.read_bytes() == FIXTURE_PATH.read_bytes()
