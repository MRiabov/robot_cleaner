"""Fail-closed decision contract for the M8 Genesis soft-ground gate."""

from enum import StrEnum
from statistics import median
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

M8_SOFT_GROUND_BENCHMARK_REVISION = "m8-soft-ground-benchmark-v1"
M8_SOFT_GROUND_DECISION_REVISION = "m8-soft-ground-decision-v1"


class SoftGroundMode(StrEnum):
    """Fresh-process materialization modes in the bounded experiment."""

    RIGID_TERRAIN = "rigid-terrain"
    LOCALIZED_PBD = "localized-pbd"


class SoftGroundDecision(StrEnum):
    """Permitted outcomes of the architecture decision gate."""

    ADOPT_LOCALIZED_PBD = "ADOPT_LOCALIZED_PBD"
    RETAIN_RIGID_TERRAIN = "RETAIN_RIGID_TERRAIN"
    INCONCLUSIVE = "INCONCLUSIVE"


class SoftGroundRepeat(BaseModel):
    """One reset/settle measurement with timing excluded from its state digest."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    repeat_index: Annotated[int, Field(ge=0)]
    reset_duration_s: Annotated[float, Field(ge=0.0)]
    median_step_duration_s: Annotated[float, Field(gt=0.0)]
    p95_step_duration_s: Annotated[float, Field(gt=0.0)]
    chassis_position_m: tuple[float, float, float]
    slope_roll_rad: float
    slope_pitch_rad: float
    support_loads_n: dict[str, Annotated[float, Field(ge=0.0)]]
    wheel_contacts: tuple[bool, bool, bool, bool]
    chassis_contact: bool
    maximum_pbd_sinkage_m: Annotated[float, Field(ge=0.0)]
    safe_to_move: bool
    safe_to_clean: bool
    stability_reasons: tuple[str, ...]
    state_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SoftGroundMeasurement(BaseModel):
    """Raw fresh-process result for one rigid or localized-PBD mode."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: str = M8_SOFT_GROUND_BENCHMARK_REVISION
    mode: SoftGroundMode
    genesis_version: Annotated[str, Field(min_length=1)]
    runner_identity: Annotated[str, Field(min_length=1)]
    seed: Annotated[int, Field(ge=0)]
    time_step_s: Annotated[float, Field(gt=0.0)]
    solver_substeps: Annotated[int, Field(gt=0)]
    settle_steps: Annotated[int, Field(gt=0)]
    repetition_count: Annotated[int, Field(ge=2)]
    patch_size_m: tuple[float, float, float]
    pbd_particle_size_m: Annotated[float, Field(gt=0.0)]
    terrain_runtime_kind: Annotated[str, Field(min_length=1)]
    pbd_particle_count: Annotated[int, Field(ge=0)]
    pbd_anchored_particle_count: Annotated[int, Field(ge=0)]
    scene_build_duration_s: Annotated[float, Field(gt=0.0)]
    peak_rss_mib: Annotated[float, Field(gt=0.0)]
    repeats: tuple[SoftGroundRepeat, ...]

    @model_validator(mode="after")
    def require_mode_specific_entities(self) -> "SoftGroundMeasurement":
        if len(self.repeats) != self.repetition_count:
            raise ValueError("M8_SOFT_GROUND_REPEAT_COUNT_MISMATCH")
        if tuple(item.repeat_index for item in self.repeats) != tuple(
            range(self.repetition_count)
        ):
            raise ValueError("M8_SOFT_GROUND_REPEAT_ORDER_INVALID")
        if self.terrain_runtime_kind != "RigidEntity":
            raise ValueError("M8_SOFT_GROUND_NATIVE_TERRAIN_NOT_RIGID")
        if self.mode is SoftGroundMode.RIGID_TERRAIN:
            if self.pbd_particle_count or self.pbd_anchored_particle_count:
                raise ValueError("M8_SOFT_GROUND_RIGID_MODE_HAS_PBD_PARTICLES")
        elif (
            self.pbd_particle_count < 1
            or self.pbd_anchored_particle_count < 1
            or self.pbd_anchored_particle_count >= self.pbd_particle_count
        ):
            raise ValueError("M8_SOFT_GROUND_PBD_PARTICLE_EVIDENCE_INVALID")
        return self


class SoftGroundComparison(BaseModel):
    """Auditable adoption or rigid-retention decision from two raw records."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str = M8_SOFT_GROUND_DECISION_REVISION
    rigid: SoftGroundMeasurement
    localized_pbd: SoftGroundMeasurement
    configuration_parity: bool
    rigid_reproducible: bool
    localized_pbd_reproducible: bool
    pbd_coupling_observed: bool
    stability_authorization_changed: bool
    build_cost_ratio: Annotated[float, Field(gt=0.0)]
    median_step_cost_ratio: Annotated[float, Field(gt=0.0)]
    peak_rss_ratio: Annotated[float, Field(gt=0.0)]
    acceptable_cost: bool
    decision: SoftGroundDecision
    reasons: tuple[str, ...]
    gate_complete: bool

    @model_validator(mode="after")
    def require_honest_decision(self) -> "SoftGroundComparison":
        adopt = all(
            (
                self.configuration_parity,
                self.rigid_reproducible,
                self.localized_pbd_reproducible,
                self.pbd_coupling_observed,
                self.stability_authorization_changed,
                self.acceptable_cost,
            )
        )
        expected = (
            SoftGroundDecision.ADOPT_LOCALIZED_PBD
            if adopt
            else SoftGroundDecision.RETAIN_RIGID_TERRAIN
            if self.configuration_parity
            else SoftGroundDecision.INCONCLUSIVE
        )
        if self.decision is not expected:
            raise ValueError("M8_SOFT_GROUND_DECISION_MISMATCH")
        if self.gate_complete != self.configuration_parity:
            raise ValueError("M8_SOFT_GROUND_COMPLETION_MISMATCH")
        return self


def compare_soft_ground(
    rigid: SoftGroundMeasurement,
    localized_pbd: SoftGroundMeasurement,
) -> SoftGroundComparison:
    """Apply the preregistered adoption rule without discarding failed repeats."""
    if rigid.mode is not SoftGroundMode.RIGID_TERRAIN:
        raise ValueError("M8_SOFT_GROUND_RIGID_MEASUREMENT_MODE_INVALID")
    if localized_pbd.mode is not SoftGroundMode.LOCALIZED_PBD:
        raise ValueError("M8_SOFT_GROUND_PBD_MEASUREMENT_MODE_INVALID")
    configuration_fields = (
        "schema_revision",
        "genesis_version",
        "runner_identity",
        "seed",
        "time_step_s",
        "solver_substeps",
        "settle_steps",
        "repetition_count",
        "patch_size_m",
        "pbd_particle_size_m",
    )
    configuration_parity = all(
        getattr(rigid, field) == getattr(localized_pbd, field)
        for field in configuration_fields
    )
    rigid_reproducible = _reproducible(rigid)
    pbd_reproducible = _reproducible(localized_pbd)
    coupling_observed = all(
        item.maximum_pbd_sinkage_m > 0.0
        and any(item.wheel_contacts)
        and any(load > 0.0 for load in item.support_loads_n.values())
        for item in localized_pbd.repeats
    )
    stability_changed = _authorization(localized_pbd) != _authorization(rigid)
    build_ratio = localized_pbd.scene_build_duration_s / rigid.scene_build_duration_s
    step_ratio = _median_step(localized_pbd) / _median_step(rigid)
    rss_ratio = localized_pbd.peak_rss_mib / rigid.peak_rss_mib
    acceptable_cost = build_ratio <= 5.0 and step_ratio <= 5.0 and rss_ratio <= 2.0

    reasons: list[str] = []
    for failed, reason in (
        (not configuration_parity, "CONFIGURATION_MISMATCH"),
        (not rigid_reproducible, "RIGID_BASELINE_NOT_REPRODUCIBLE"),
        (not pbd_reproducible, "LOCALIZED_PBD_NOT_REPRODUCIBLE"),
        (not coupling_observed, "PBD_RIGID_COUPLING_NOT_OBSERVED"),
        (not stability_changed, "STABILITY_AUTHORIZATION_UNCHANGED"),
        (not acceptable_cost, "LOCALIZED_PBD_COST_EXCEEDS_BOUND"),
    ):
        if failed:
            reasons.append(reason)
    adopt = all(
        (
            configuration_parity,
            rigid_reproducible,
            pbd_reproducible,
            coupling_observed,
            stability_changed,
            acceptable_cost,
        )
    )
    decision = (
        SoftGroundDecision.ADOPT_LOCALIZED_PBD
        if adopt
        else SoftGroundDecision.RETAIN_RIGID_TERRAIN
        if configuration_parity
        else SoftGroundDecision.INCONCLUSIVE
    )
    return SoftGroundComparison(
        rigid=rigid,
        localized_pbd=localized_pbd,
        configuration_parity=configuration_parity,
        rigid_reproducible=rigid_reproducible,
        localized_pbd_reproducible=pbd_reproducible,
        pbd_coupling_observed=coupling_observed,
        stability_authorization_changed=stability_changed,
        build_cost_ratio=build_ratio,
        median_step_cost_ratio=step_ratio,
        peak_rss_ratio=rss_ratio,
        acceptable_cost=acceptable_cost,
        decision=decision,
        reasons=tuple(reasons),
        gate_complete=configuration_parity,
    )


def _reproducible(measurement: SoftGroundMeasurement) -> bool:
    return len({item.state_digest for item in measurement.repeats}) == 1


def _authorization(
    measurement: SoftGroundMeasurement,
) -> tuple[bool, bool, tuple[str, ...]]:
    sample = measurement.repeats[0]
    return sample.safe_to_move, sample.safe_to_clean, sample.stability_reasons


def _median_step(measurement: SoftGroundMeasurement) -> float:
    return median(item.median_step_duration_s for item in measurement.repeats)
