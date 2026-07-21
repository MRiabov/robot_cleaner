from robot_cleaner.evaluation.evidence.context_tiering import (
    M8ContextTierMeasurement,
    compare_context_tiers,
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
    changed = _measurement("tiered").model_copy(
        update={"final_observation_digest": "d" * 64}
    )

    comparison = compare_context_tiers(changed, all_rigid)

    assert not comparison.accepted
    assert not comparison.task_outcome_parity
