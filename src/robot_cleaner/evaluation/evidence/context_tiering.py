"""Fail-closed comparison for equivalent O9 context materialization modes."""

from __future__ import annotations

from math import acos, dist, sqrt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.environment.contracts import (
    SensorId,
    SimulationObservation,
)
from robot_cleaner.simulation.robot.elastic_mast import ElasticMastParameters

M8_CONTEXT_TIER_COMPARISON_REVISION = "m8-o9-context-tier-comparison-v2"
_MATERIAL_REDUCTION_FRACTION = 0.05
_POSITION_TOLERANCE_M = 0.005
_ORIENTATION_TOLERANCE_RAD = 0.01
_LINEAR_VELOCITY_TOLERANCE_MPS = 0.02
_ANGULAR_VELOCITY_TOLERANCE_RAD_S = 0.05
_JOINT_POSITION_TOLERANCE = 0.001
_COMPLIANT_STATE_TOLERANCE = 0.001
_ELASTIC_MAST_PARAMETERS = ElasticMastParameters()
_WHEEL_CONTACT_IDS = (
    SensorId.WHEEL_FRONT_LEFT_CONTACT,
    SensorId.WHEEL_REAR_LEFT_CONTACT,
    SensorId.WHEEL_FRONT_RIGHT_CONTACT,
    SensorId.WHEEL_REAR_RIGHT_CONTACT,
)
_STABILIZER_CONTACT_IDS = (
    SensorId.STABILIZER_LEFT_CONTACT,
    SensorId.STABILIZER_RIGHT_CONTACT,
)


class M8ContextTierMeasurement(BaseModel):
    """Required subset of one fresh-process integrated-scene benchmark."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    schema_revision: Annotated[str, Field(min_length=1)]
    runtime_revision: Annotated[str, Field(min_length=1)]
    genesis_version: Annotated[str, Field(min_length=1)]
    runner_identity: Annotated[str, Field(min_length=1)]
    seed: Annotated[int, Field(ge=0)]
    profile_id: Annotated[str, Field(min_length=1)]
    frontage_grade_deg: float | None
    context_materialization: str
    render_mode: str = "viewer"
    visualizer_updates: str
    viewer_resolution: tuple[int, int]
    time_step_s: Annotated[float, Field(gt=0.0)]
    solver_substeps: Annotated[int, Field(gt=0)]
    warmup_steps: Annotated[int, Field(gt=0)]
    measured_steps: Annotated[int, Field(gt=0)]
    scene_build_duration_s: Annotated[float, Field(gt=0.0)]
    reset_settle_duration_s: Annotated[float, Field(ge=0.0)]
    median_step_duration_s: Annotated[float, Field(gt=0.0)]
    p95_step_duration_s: Annotated[float, Field(gt=0.0)]
    viewer_frames_per_s: Annotated[float, Field(ge=0.0)]
    idle_viewer_frames_per_s: Annotated[float, Field(ge=0.0)]
    first_viewer_frame_latency_s: Annotated[float | None, Field(gt=0.0)]
    headless_render_duration_s: Annotated[float | None, Field(gt=0.0)] = None
    headless_render_megapixels_per_s: Annotated[float, Field(ge=0.0)] = 0.0
    peak_rss_mib: Annotated[float, Field(gt=0.0)]
    visual_context_rigid_semantic_count: Annotated[int, Field(ge=0)]
    visual_context_kinematic_semantic_count: Annotated[int, Field(ge=0)]
    semantic_ids_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reset_observation_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    final_observation_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reset_observation: SimulationObservation
    final_observation: SimulationObservation
    fault_codes: tuple[str, ...]


class M8ContextTierComparison(BaseModel):
    """Acceptance result for one tiered/all-rigid equivalent-scene pair."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str = M8_CONTEXT_TIER_COMPARISON_REVISION
    tiered: M8ContextTierMeasurement
    all_rigid: M8ContextTierMeasurement
    configuration_parity: bool
    semantic_identity_parity: bool
    task_outcome_parity: bool
    tiered_external_rigid_count_is_zero: bool
    all_rigid_external_rigid_count_is_positive: bool
    build_ratio: Annotated[float, Field(gt=0.0)]
    reset_ratio: Annotated[float, Field(gt=0.0)]
    median_step_ratio: Annotated[float, Field(gt=0.0)]
    p95_step_ratio: Annotated[float, Field(gt=0.0)]
    viewer_throughput_ratio: Annotated[float, Field(ge=0.0)]
    idle_viewer_throughput_ratio: Annotated[float, Field(ge=0.0)]
    first_viewer_frame_latency_ratio: Annotated[float | None, Field(gt=0.0)]
    headless_render_latency_ratio: Annotated[float | None, Field(gt=0.0)] = None
    peak_rss_ratio: Annotated[float, Field(gt=0.0)]
    material_reduction_metrics: tuple[str, ...]
    accepted: bool

    @model_validator(mode="after")
    def require_honest_acceptance(self) -> "M8ContextTierComparison":
        expected = all(
            (
                self.configuration_parity,
                self.semantic_identity_parity,
                self.task_outcome_parity,
                self.tiered_external_rigid_count_is_zero,
                self.all_rigid_external_rigid_count_is_positive,
                bool(self.material_reduction_metrics),
            )
        )
        if self.accepted != expected:
            raise ValueError("M8_O9_TIER_COMPARISON_ACCEPTANCE_MISMATCH")
        return self


def compare_context_tiers(
    tiered: M8ContextTierMeasurement,
    all_rigid: M8ContextTierMeasurement,
) -> M8ContextTierComparison:
    """Compare equivalent fresh-process runs without normalizing failures away."""
    if tiered.context_materialization != "tiered":
        raise ValueError("M8_O9_TIERED_MEASUREMENT_MODE_INVALID")
    if all_rigid.context_materialization != "all-rigid":
        raise ValueError("M8_O9_ALL_RIGID_MEASUREMENT_MODE_INVALID")
    configuration_fields = (
        "schema_revision",
        "runtime_revision",
        "genesis_version",
        "runner_identity",
        "seed",
        "profile_id",
        "frontage_grade_deg",
        "visualizer_updates",
        "render_mode",
        "viewer_resolution",
        "time_step_s",
        "solver_substeps",
        "warmup_steps",
        "measured_steps",
    )
    configuration_parity = all(
        getattr(tiered, field) == getattr(all_rigid, field)
        for field in configuration_fields
    )
    semantic_identity_parity = (
        tiered.semantic_ids_digest == all_rigid.semantic_ids_digest
    )
    task_outcome_parity = all(
        (
            _task_observations_equivalent(
                tiered.reset_observation,
                all_rigid.reset_observation,
            ),
            _task_observations_equivalent(
                tiered.final_observation,
                all_rigid.final_observation,
            ),
            tiered.fault_codes == all_rigid.fault_codes,
        )
    )
    ratios = {
        "build": tiered.scene_build_duration_s / all_rigid.scene_build_duration_s,
        "reset": tiered.reset_settle_duration_s
        / max(all_rigid.reset_settle_duration_s, 1.0e-12),
        "median-step": tiered.median_step_duration_s / all_rigid.median_step_duration_s,
        "p95-step": tiered.p95_step_duration_s / all_rigid.p95_step_duration_s,
        "peak-rss": tiered.peak_rss_mib / all_rigid.peak_rss_mib,
    }
    throughput_ratios = {
        "viewer-throughput": tiered.viewer_frames_per_s
        / max(all_rigid.viewer_frames_per_s, 1.0e-12),
        "idle-viewer-throughput": tiered.idle_viewer_frames_per_s
        / max(all_rigid.idle_viewer_frames_per_s, 1.0e-12),
    }
    first_frame_ratio = (
        tiered.first_viewer_frame_latency_s / all_rigid.first_viewer_frame_latency_s
        if tiered.first_viewer_frame_latency_s is not None
        and all_rigid.first_viewer_frame_latency_s is not None
        else None
    )
    if first_frame_ratio is not None:
        ratios["first-viewer-frame"] = first_frame_ratio
    headless_render_ratio = (
        tiered.headless_render_duration_s / all_rigid.headless_render_duration_s
        if tiered.headless_render_duration_s is not None
        and all_rigid.headless_render_duration_s is not None
        else None
    )
    if headless_render_ratio is not None:
        ratios["headless-render"] = headless_render_ratio
    reduction_limit = 1.0 - _MATERIAL_REDUCTION_FRACTION
    reductions = tuple(
        name for name, ratio in ratios.items() if ratio <= reduction_limit
    ) + tuple(
        name
        for name, ratio in throughput_ratios.items()
        if ratio >= 1.0 + _MATERIAL_REDUCTION_FRACTION
    )
    tiered_zero = tiered.visual_context_rigid_semantic_count == 0
    all_rigid_positive = all_rigid.visual_context_rigid_semantic_count > 0
    accepted = all(
        (
            configuration_parity,
            semantic_identity_parity,
            task_outcome_parity,
            tiered_zero,
            all_rigid_positive,
            bool(reductions),
        )
    )
    return M8ContextTierComparison(
        tiered=tiered,
        all_rigid=all_rigid,
        configuration_parity=configuration_parity,
        semantic_identity_parity=semantic_identity_parity,
        task_outcome_parity=task_outcome_parity,
        tiered_external_rigid_count_is_zero=tiered_zero,
        all_rigid_external_rigid_count_is_positive=all_rigid_positive,
        build_ratio=ratios["build"],
        reset_ratio=ratios["reset"],
        median_step_ratio=ratios["median-step"],
        p95_step_ratio=ratios["p95-step"],
        viewer_throughput_ratio=throughput_ratios["viewer-throughput"],
        idle_viewer_throughput_ratio=throughput_ratios["idle-viewer-throughput"],
        first_viewer_frame_latency_ratio=first_frame_ratio,
        headless_render_latency_ratio=headless_render_ratio,
        peak_rss_ratio=ratios["peak-rss"],
        material_reduction_metrics=reductions,
        accepted=accepted,
    )


def _task_observations_equivalent(
    tiered: SimulationObservation,
    all_rigid: SimulationObservation,
) -> bool:
    """Compare task state with explicit tolerances for solver-order noise."""
    exact_parity = all(
        (
            tiered.sequence_id == all_rigid.sequence_id,
            tiered.simulation_time_s == all_rigid.simulation_time_s,
            tiered.joint_limits == all_rigid.joint_limits,
            tiered.contacts.keys() == all_rigid.contacts.keys(),
            _contact_authorization_state(tiered)
            == _contact_authorization_state(all_rigid),
            tiered.water_enabled == all_rigid.water_enabled,
            tiered.brush_capability_mode == all_rigid.brush_capability_mode,
            tiered.brush_revision == all_rigid.brush_revision,
            tiered.elastic_mast_revision == all_rigid.elastic_mast_revision,
            tiered.elastic_mast_state_valid == all_rigid.elastic_mast_state_valid,
            tiered.elastic_mast_faults == all_rigid.elastic_mast_faults,
            _elastic_safety_state(tiered) == _elastic_safety_state(all_rigid),
            tiered.joint_positions.keys() == all_rigid.joint_positions.keys(),
        )
    )
    if not exact_parity:
        return False
    linear_delta = dist(tiered.chassis_velocity[:3], all_rigid.chassis_velocity[:3])
    angular_delta = dist(tiered.chassis_velocity[3:], all_rigid.chassis_velocity[3:])
    joint_delta = max(
        (
            abs(tiered.joint_positions[key] - all_rigid.joint_positions[key])
            for key in tiered.joint_positions
        ),
        default=0.0,
    )
    return all(
        (
            dist(tiered.chassis_position_m, all_rigid.chassis_position_m)
            <= _POSITION_TOLERANCE_M,
            _quaternion_angular_distance_rad(
                tiered.chassis_quaternion_wxyz,
                all_rigid.chassis_quaternion_wxyz,
            )
            <= _ORIENTATION_TOLERANCE_RAD,
            linear_delta <= _LINEAR_VELOCITY_TOLERANCE_MPS,
            angular_delta <= _ANGULAR_VELOCITY_TOLERANCE_RAD_S,
            joint_delta <= _JOINT_POSITION_TOLERANCE,
            _optional_scalar_delta_within_tolerance(
                tiered.brush_compression_m,
                all_rigid.brush_compression_m,
            ),
        )
    )


def _contact_authorization_state(
    observation: SimulationObservation,
) -> tuple[bool, bool, bool, bool]:
    wheel_contacts = tuple(
        observation.contacts.get(sensor_id, False) for sensor_id in _WHEEL_CONTACT_IDS
    )
    stabilizer_contacts = tuple(
        observation.contacts.get(sensor_id, False)
        for sensor_id in _STABILIZER_CONTACT_IDS
    )
    return (
        observation.contacts.get(SensorId.CHASSIS_CONTACT, False),
        all(wheel_contacts),
        any(wheel_contacts),
        all(stabilizer_contacts),
    )


def _elastic_safety_state(
    observation: SimulationObservation,
) -> tuple[bool | None, bool | None, bool | None]:
    return (
        _optional_limit_exceeded(
            observation.elastic_mast_deflection_magnitude_m,
            _ELASTIC_MAST_PARAMETERS.maximum_head_deflection_m,
        ),
        _optional_limit_exceeded(
            observation.elastic_mast_maximum_curvature_rad_m,
            _ELASTIC_MAST_PARAMETERS.maximum_curvature_rad_m,
        ),
        _optional_limit_exceeded(
            observation.elastic_mast_head_speed_m_s,
            _ELASTIC_MAST_PARAMETERS.residual_speed_m_s,
        ),
    )


def _optional_limit_exceeded(value: float | None, limit: float) -> bool | None:
    return None if value is None else value > limit


def _quaternion_angular_distance_rad(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> float:
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return float("inf")
    dot = abs(sum(a * b for a, b in zip(left, right))) / (left_norm * right_norm)
    return 2.0 * acos(min(1.0, max(-1.0, dot)))


def _optional_scalar_delta_within_tolerance(
    left: float | None,
    right: float | None,
) -> bool:
    if left is None or right is None:
        return left is right
    return abs(left - right) <= _COMPLIANT_STATE_TOLERANCE
