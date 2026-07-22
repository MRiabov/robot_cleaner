import pytest

from robot_cleaner.evaluation.evidence.context_tiering import (
    M8ContextTierMeasurement,
    compare_context_tiers,
)
from robot_cleaner.simulation.environment.contracts import (
    SensorId,
    SimulationObservation,
)

_WHEELS = (
    SensorId.WHEEL_FRONT_LEFT_CONTACT,
    SensorId.WHEEL_REAR_LEFT_CONTACT,
    SensorId.WHEEL_FRONT_RIGHT_CONTACT,
    SensorId.WHEEL_REAR_RIGHT_CONTACT,
)


def _observation(sequence_id: int) -> SimulationObservation:
    return SimulationObservation(
        sequence_id=sequence_id,
        simulation_time_s=sequence_id * 0.01,
        chassis_position_m=(1.0, 2.0, 0.4),
        chassis_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        chassis_velocity=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        joint_positions={},
        joint_limits={},
        contacts={sensor_id: False for sensor_id in SensorId if "wheel" in sensor_id},
        water_enabled=False,
    )


def _measurement(mode: str) -> M8ContextTierMeasurement:
    return M8ContextTierMeasurement(
        schema_revision="benchmark-v1",
        runtime_revision="runtime-v1",
        genesis_version="1.2.2",
        runner_identity="runner",
        seed=811,
        profile_id="dublin-street-close",
        frontage_grade_deg=3.0,
        context_materialization=mode,
        visualizer_updates="scheduled",
        viewer_resolution=(1280, 720),
        time_step_s=0.002,
        solver_substeps=5,
        warmup_steps=30,
        measured_steps=100,
        scene_build_duration_s=9.0 if mode == "tiered" else 10.0,
        reset_settle_duration_s=1.0,
        median_step_duration_s=0.09 if mode == "tiered" else 0.10,
        p95_step_duration_s=0.095 if mode == "tiered" else 0.10,
        viewer_frames_per_s=55.0 if mode == "tiered" else 50.0,
        idle_viewer_frames_per_s=60.0 if mode == "tiered" else 50.0,
        first_viewer_frame_latency_s=0.09 if mode == "tiered" else 0.10,
        peak_rss_mib=900.0 if mode == "tiered" else 1000.0,
        visual_context_rigid_semantic_count=0 if mode == "tiered" else 400,
        visual_context_kinematic_semantic_count=400 if mode == "tiered" else 0,
        semantic_ids_digest="a" * 64,
        reset_observation_digest="b" * 64,
        final_observation_digest="c" * 64,
        reset_observation=_observation(0),
        final_observation=_observation(130),
        fault_codes=(),
    )


def test_context_tier_comparison_requires_parity_and_material_reduction() -> None:
    comparison = compare_context_tiers(
        _measurement("tiered"),
        _measurement("all-rigid"),
    )

    assert comparison.accepted
    assert comparison.tiered_external_rigid_count_is_zero
    assert comparison.all_rigid_external_rigid_count_is_positive
    assert {
        "build",
        "median-step",
        "p95-step",
        "peak-rss",
        "viewer-throughput",
        "idle-viewer-throughput",
        "first-viewer-frame",
    } <= set(comparison.material_reduction_metrics)


def test_context_tier_comparison_fails_when_task_outcome_changes() -> None:
    all_rigid = _measurement("all-rigid")
    changed_observation = _observation(130).model_copy(
        update={"chassis_position_m": (1.006, 2.0, 0.4)}
    )
    changed = _measurement("tiered").model_copy(
        update={
            "final_observation_digest": "d" * 64,
            "final_observation": changed_observation,
        }
    )

    comparison = compare_context_tiers(changed, all_rigid)

    assert not comparison.accepted
    assert not comparison.task_outcome_parity


def test_context_tier_comparison_allows_bounded_solver_noise() -> None:
    all_rigid = _measurement("all-rigid")
    changed_observation = _observation(130).model_copy(
        update={
            "chassis_position_m": (1.004, 2.0, 0.4),
            "chassis_velocity": (0.019, 0.0, 0.0, 0.0, 0.049, 0.0),
        }
    )
    tiered = _measurement("tiered").model_copy(
        update={
            "final_observation_digest": "d" * 64,
            "final_observation": changed_observation,
        }
    )

    comparison = compare_context_tiers(tiered, all_rigid)

    assert comparison.task_outcome_parity
    assert comparison.accepted


def test_contact_chatter_must_preserve_support_authorization_class() -> None:
    all_rigid_observation = _observation(130).model_copy(
        update={"contacts": {**_observation(130).contacts, _WHEELS[0]: True}}
    )
    tiered_observation = _observation(130).model_copy(
        update={"contacts": {**_observation(130).contacts, _WHEELS[3]: True}}
    )
    all_rigid = _measurement("all-rigid").model_copy(
        update={"final_observation": all_rigid_observation}
    )
    tiered = _measurement("tiered").model_copy(
        update={"final_observation": tiered_observation}
    )

    comparison = compare_context_tiers(tiered, all_rigid)

    assert comparison.task_outcome_parity

    fully_supported = tiered_observation.model_copy(
        update={
            "contacts": {**tiered_observation.contacts, **dict.fromkeys(_WHEELS, True)}
        }
    )
    changed = compare_context_tiers(
        tiered.model_copy(update={"final_observation": fully_supported}),
        all_rigid,
    )
    assert not changed.task_outcome_parity


def test_headless_render_latency_can_prove_material_reduction() -> None:
    tiered = _measurement("tiered").model_copy(
        update={
            "render_mode": "headless-camera",
            "headless_render_duration_s": 0.18,
            "headless_render_megapixels_per_s": 5.12,
        }
    )
    all_rigid = _measurement("all-rigid").model_copy(
        update={
            "render_mode": "headless-camera",
            "headless_render_duration_s": 0.20,
            "headless_render_megapixels_per_s": 4.608,
        }
    )

    comparison = compare_context_tiers(tiered, all_rigid)

    assert comparison.headless_render_latency_ratio == pytest.approx(0.9)
    assert "headless-render" in comparison.material_reduction_metrics
