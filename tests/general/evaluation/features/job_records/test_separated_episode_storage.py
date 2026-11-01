"""M9 physical record separation and append-only storage tests."""

from pathlib import Path
from typing import cast

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.job_records.episode_storage import (
    AuthorizedEvaluationReader,
    AuthorizedTrainingReader,
    EpisodeStorageRoots,
    SeparatedEpisodeStores,
    StoredContentReference,
)
from robot_cleaner.evaluation.features.job_records.trace import (
    RawTraceEntry,
    TraceIdentity,
)
from robot_cleaner.evaluation.features.job_records.truth import (
    EvaluatorTruth,
    PolicyObservationJoinKey,
    PolicyObservationRecord,
    TrainingTruth,
)


def _key(sequence_id: int = 1) -> PolicyObservationJoinKey:
    return PolicyObservationJoinKey(
        scene_configuration_digest="a" * 64,
        scene_id="residential:fixture",
        sensor_id="camera.front",
        sensor_frame_id="robot.camera.front",
        sequence_id=sequence_id,
        simulation_time_s=sequence_id / 10.0,
    )


def _policy(sequence_id: int = 1) -> PolicyObservationRecord:
    return PolicyObservationRecord(
        join_key=_key(sequence_id),
        policy_observation_record_reference=f"artifact:policy:{sequence_id}",
        localization_reference=f"artifact:localization:{sequence_id}",
    )


def _training(sequence_id: int = 1) -> TrainingTruth:
    return TrainingTruth(
        join_key=_key(sequence_id),
        exact_job_site_from_sensor_translation_m=(1.0, 2.0, 0.5),
        exact_job_site_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        semantic_labels_reference=f"artifact:labels:{sequence_id}",
    )


def _evaluator(sequence_id: int = 1) -> EvaluatorTruth:
    return EvaluatorTruth(
        join_key=_key(sequence_id),
        spawn_qualified=True,
        job_specification_reference="artifact:private-task",
        expected_outcome_reference="artifact:private-outcome",
        job_completion_counted_attempts_id="denominator:fixture",
    )


def _trace_record(sequence_id: int, time_s: float) -> RawTraceEntry:
    return RawTraceEntry(
        identity=TraceIdentity(
            scene_configuration_digest="a" * 64,
            openusd_stage_inventory_digest="b" * 64,
            sidecar_inventory_digest="c" * 64,
            runtime_mapping_revision="m9-load-fixture-v1",
            runtime_mapping_digest="d" * 64,
            sensor_rig_revision="m9-sensor-rig-development-v1",
            scene_id="residential:fixture",
            sensor_id="camera.front",
            sensor_frame_id="robot.camera.front",
            frame_id="job_site.local",
        ),
        sequence_id=sequence_id,
        simulation_time_s=time_s,
        policy_observation_reference=f"artifact:observation:{sequence_id}",
    )


def _stores(tmp_path: Path) -> SeparatedEpisodeStores:
    return SeparatedEpisodeStores(
        EpisodeStorageRoots(
            policy_root=tmp_path / "policy",
            training_root=tmp_path / "training",
            evaluator_root=tmp_path / "evaluator",
            trace_root=tmp_path / "trace",
        )
    )


def test_layout_rejects_shared_physical_roots(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="ROOTS_NOT_PHYSICALLY_SEPARATE"):
        EpisodeStorageRoots(
            policy_root=tmp_path / "shared",
            training_root=tmp_path / "shared",
            evaluator_root=tmp_path / "evaluator",
            trace_root=tmp_path / "trace",
        )


def test_each_view_writes_only_to_its_own_content_addressed_root(
    tmp_path: Path,
) -> None:
    stores = _stores(tmp_path)
    policy_reference = stores.policy.append(_policy())
    training_reference = stores.training.append(_training())
    evaluator_reference = stores.evaluator.append(_evaluator())

    policy_files = tuple((tmp_path / "policy" / "records").iterdir())
    training_files = tuple((tmp_path / "training" / "records").iterdir())
    evaluator_files = tuple((tmp_path / "evaluator" / "records").iterdir())
    assert len(policy_files) == len(training_files) == len(evaluator_files) == 1
    assert policy_reference.uri.startswith("artifact-reference:m9-policy:sha256:")
    assert str(tmp_path) not in policy_reference.uri
    assert b"spawn_qualified" not in policy_files[0].read_bytes()
    assert b"semantic_labels_reference" not in policy_files[0].read_bytes()
    assert stores.policy.read(policy_reference) == _policy()
    assert stores.training.read(training_reference) == _training()
    assert stores.evaluator.read(evaluator_reference) == _evaluator()


def test_type_specific_store_rejects_a_cross_namespace_reference(
    tmp_path: Path,
) -> None:
    stores = _stores(tmp_path)
    truth_reference = stores.training.append(_training())

    with pytest.raises(ValidationError):
        stores.policy.append(cast(PolicyObservationRecord, _evaluator()))
    with pytest.raises(ValueError, match="REFERENCE_NAMESPACE_MISMATCH"):
        stores.policy.read(truth_reference)
    fabricated = StoredContentReference(
        namespace="policy",
        sha256=truth_reference.sha256,
    )
    with pytest.raises(ValueError, match="ENTRY_UNAVAILABLE"):
        stores.policy.read(fabricated)


def test_authorized_readers_join_only_identical_complete_keys(tmp_path: Path) -> None:
    stores = _stores(tmp_path)
    policy_reference = stores.policy.append(_policy())
    training_reference = stores.training.append(_training())
    evaluator_reference = stores.evaluator.append(_evaluator())

    training_pair = AuthorizedTrainingReader(stores.policy, stores.training).read(
        policy_reference,
        training_reference,
    )
    evaluation_pair = AuthorizedEvaluationReader(stores.policy, stores.evaluator).read(
        policy_reference,
        evaluator_reference,
    )
    assert training_pair.policy.join_key == training_pair.truth.join_key
    assert evaluation_pair.policy.join_key == evaluation_pair.truth.join_key

    mismatched = stores.training.append(_training(sequence_id=2))
    with pytest.raises(ValidationError, match="join key"):
        AuthorizedTrainingReader(stores.policy, stores.training).read(
            policy_reference,
            mismatched,
        )


def test_raw_trace_reopens_with_exact_append_order_and_digest(tmp_path: Path) -> None:
    stores = _stores(tmp_path)
    first = stores.trace.append("episode-1", _trace_record(1, 0.1))
    second = stores.trace.append("episode-1", _trace_record(2, 0.2))

    replay = stores.trace.episode_replay("episode-1")
    reopened = _stores(tmp_path).trace.episode_replay("episode-1")
    assert replay.records == (_trace_record(1, 0.1), _trace_record(2, 0.2))
    assert reopened.digest == replay.digest
    assert first.sequence_id == 1
    assert second.sequence_id == 2
    assert str(tmp_path) not in second.uri


def test_rejected_trace_append_leaves_stream_bytes_unchanged(tmp_path: Path) -> None:
    stores = _stores(tmp_path)
    stores.trace.append("episode-1", _trace_record(1, 0.1))
    trace_files = tuple((tmp_path / "trace" / "traces").glob("*/records.jsonl"))
    assert len(trace_files) == 1
    original = trace_files[0].read_bytes()

    with pytest.raises(ValidationError, match="TRACE_SEQUENCE_NOT_APPEND_ONLY"):
        stores.trace.append("episode-1", _trace_record(1, 0.2))
    with pytest.raises(ValidationError, match="TRACE_TIME_REORDERED"):
        stores.trace.append("episode-1", _trace_record(2, 0.05))

    assert trace_files[0].read_bytes() == original


def test_trace_replay_fails_closed_on_partial_or_modified_jsonl(tmp_path: Path) -> None:
    stores = _stores(tmp_path)
    stores.trace.append("episode-1", _trace_record(1, 0.1))
    trace_file = next((tmp_path / "trace" / "traces").glob("*/records.jsonl"))
    with trace_file.open("ab") as stream:
        stream.write(b"{partial")

    with pytest.raises(ValueError, match="TRACE_STORAGE_CORRUPT"):
        stores.trace.episode_replay("episode-1")


def test_trace_replay_rejects_valid_json_with_modified_record(tmp_path: Path) -> None:
    stores = _stores(tmp_path)
    stores.trace.append("episode-1", _trace_record(1, 0.1))
    trace_file = next((tmp_path / "trace" / "traces").glob("*/records.jsonl"))
    document = trace_file.read_text(encoding="utf-8").replace(
        "artifact:observation:1",
        "artifact:observation:modified",
    )
    trace_file.write_text(document, encoding="utf-8")

    with pytest.raises(ValueError, match="TRACE_STORAGE_CORRUPT"):
        stores.trace.episode_replay("episode-1")
