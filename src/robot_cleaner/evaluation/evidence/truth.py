"""M9 TRUTH-1 physically separate policy, training, and evaluator records."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.features.openings.models import (
    ResidentialPaneSoiling,
)


class ObservationJoinKey(BaseModel):
    """The only identity authorized to join separately stored M9 views."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    environment_configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    scene_id: str = Field(min_length=1)
    sensor_id: str = Field(min_length=1)
    sensor_frame_id: str = Field(min_length=1)
    sequence_id: int = Field(ge=0)
    simulation_time_s: float = Field(ge=0.0)


class PolicyObservationRecord(BaseModel):
    """Storage view available to policy code; contains no exact simulator truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    join_key: ObservationJoinKey
    policy_payload_reference: str = Field(min_length=1)
    localization_reference: str = Field(min_length=1)


class TrainingTruthRecord(BaseModel):
    """Training-only paired truth, stored independently from policy payloads."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal["m9-training-truth-v1"] = "m9-training-truth-v1"
    join_key: ObservationJoinKey
    exact_site_from_sensor_translation_m: tuple[float, float, float]
    exact_site_from_sensor_quaternion_wxyz: tuple[float, float, float, float]
    semantic_labels_reference: str = Field(min_length=1)
    pane_soiling_labels: tuple[ResidentialPaneSoiling, ...] = ()

    @model_validator(mode="after")
    def require_canonical_soiling_labels(self) -> "TrainingTruthRecord":
        """Keep privileged pane labels unambiguous within one captured scene."""
        pane_ids = [item.pane_id for item in self.pane_soiling_labels]
        if len(pane_ids) != len(set(pane_ids)):
            raise ValueError("TRAINING_PANE_SOILING_DUPLICATE")
        if len({item.generation_seed for item in self.pane_soiling_labels}) > 1:
            raise ValueError("TRAINING_PANE_SOILING_SEED_MISMATCH")
        return self


class EvaluatorTruthRecord(BaseModel):
    """Evaluator-only task and qualification truth, never joined into policy input."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    join_key: ObservationJoinKey
    spawn_qualified: bool
    task_truth_reference: str = Field(min_length=1)
    expected_outcome_reference: str = Field(min_length=1)
    completion_denominator_id: str = Field(min_length=1)


class AuthorizedTrainingPair(BaseModel):
    """Explicit training-only pairing; evaluator truth is deliberately absent."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    policy: PolicyObservationRecord
    truth: TrainingTruthRecord

    @model_validator(mode="after")
    def require_identical_join_key(self) -> "AuthorizedTrainingPair":
        if self.policy.join_key != self.truth.join_key:
            raise ValueError("training truth join key differs from policy observation")
        return self


class AuthorizedEvaluationPair(BaseModel):
    """Evaluator-only pairing; never exposed through the policy store API."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    policy: PolicyObservationRecord
    truth: EvaluatorTruthRecord

    @model_validator(mode="after")
    def require_identical_join_key(self) -> "AuthorizedEvaluationPair":
        if self.policy.join_key != self.truth.join_key:
            raise ValueError("evaluator truth join key differs from policy observation")
        return self
