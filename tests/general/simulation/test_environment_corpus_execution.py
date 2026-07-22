"""Exact accounting tests around the backend-neutral M8 corpus executor."""

from pathlib import Path

import pytest

from robot_cleaner.evaluation.data.population import PopulationSplit
from robot_cleaner.evaluation.data.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisPlan,
    SynthesisPlanEntry,
)
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8DynamicSiteChangeEvidence,
    M8ExecutionStage,
    M8ExecutionStatus,
    M8PerformanceBudget,
    M8PerformanceMetrics,
    M8RenderEvidence,
    M8RouteExecutionEvidence,
    M8RouteExecutionStatus,
    M8RuntimeEvidence,
    M8SceneExecutionResult,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential.synthesis import (
    generate_synthesis_corpus,
)
from robot_cleaner.simulation.evaluation.corpus_execution import (
    M8StageFailure,
    execute_m8_corpus,
    merge_m8_corpus_reports,
)


def _budget() -> M8PerformanceBudget:
    return M8PerformanceBudget(
        revision="fixture-budget-v1",
        maximum_build_s=10.0,
        maximum_reset_s=10.0,
        maximum_step_s=10.0,
        maximum_render_s=10.0,
        maximum_peak_rss_kib=100,
        maximum_mapped_entities=100,
        maximum_triangles=100,
        maximum_texture_bytes=100,
    )


def _neutral(tmp_path: Path) -> tuple[SynthesisCorpusReport, Path]:
    root = tmp_path / "neutral"
    report = generate_synthesis_corpus(
        SynthesisPlan(
            schema_version=1,
            plan_revision="fixture-plan-v1",
            split=PopulationSplit.SYNTHESIS,
            entries=(
                SynthesisPlanEntry(
                    ordinal=0, seed=10, profile_id="dublin-mixed-lawn-drive-row"
                ),
            ),
        ),
        root,
        count=1,
    )
    return report, root


def test_executor_retains_a_complete_measured_result_and_aggregate(
    tmp_path: Path,
) -> None:
    neutral, root = _neutral(tmp_path)

    def execute(
        ordinal: int,
        unit_id: str,
        scene: ResidentialSceneSpec,
        task_digest: str,
        output_dir: Path,
        budget: M8PerformanceBudget,
    ) -> M8SceneExecutionResult:
        del scene, output_dir, budget
        source_digest = neutral.results[0].manifest_digest
        assert source_digest is not None
        digest = "a" * 64
        return M8SceneExecutionResult(
            ordinal=ordinal,
            unit_id=unit_id,
            source_scene_digest=source_digest,
            task_oracle_digest=task_digest,
            status=M8ExecutionStatus.PASSED,
            runtime=M8RuntimeEvidence(
                materialized_scene_digest=digest,
                materialized_task_oracle_digest="9" * 64,
                registration_manifest_relative_path="runtime/registration.json",
                registration_manifest_digest="b" * 64,
                terrain_heightmap_digest="c" * 64,
                native_terrain_entity_count=1,
                duplicate_ground_support_count=0,
                default_spawn_candidate_id="spawn",
                initial_state_digest="d" * 64,
                runtime_mapping_revision="mapping-v1",
                runtime_mapping_digest="e" * 64,
                mapped_semantic_ids=("house",),
                reset_observation_digest="f" * 64,
                stepped_observation_digest="1" * 64,
                reset_planar_speed_mps=0.0,
                reset_angular_speed_rad_s=0.0,
                simulation_step_count=1,
            ),
            render=M8RenderEvidence(
                materialized_scene_digest=digest,
                renderer_revision="renderer-v1",
                manifest_relative_path="visual/manifest.json",
                manifest_digest="2" * 64,
                overview_relative_path="visual/overview.png",
                overview_digest="3" * 64,
                camera_digest="4" * 64,
                stage_inventory_digest="5" * 64,
                sidecar_inventory_digest="6" * 64,
                non_flat_terrain=True,
                texture_catalog_digest="7" * 64,
                vegetation_catalog_revision="vegetation-v1",
                acceptance_status="M8_ACCEPTANCE_ELIGIBLE",
            ),
            metrics=M8PerformanceMetrics(
                build_s=1.0,
                reset_s=1.0,
                step_s=1.0,
                render_s=1.0,
                peak_rss_kib=10,
                mapped_entity_count=10,
                triangle_count=10,
                texture_bytes=10,
            ),
        )

    report = execute_m8_corpus(
        neutral, root, tmp_path / "result", _budget(), execute, count=1
    )

    assert report.results[0].status is M8ExecutionStatus.PASSED
    assert report.results[0].runtime is not None
    assert report.results[0].runtime.simulation_step_count == 1
    assert report.results[0].runtime.route_executions == ()
    assert report.aggregate_performance.measured_scene_count == 1
    assert report.aggregate_performance.total_render_s == 1.0
    assert not report.complete


def test_executor_retains_the_original_unit_when_a_backend_stage_fails(
    tmp_path: Path,
) -> None:
    neutral, root = _neutral(tmp_path)

    def fail(*args: object, **kwargs: object) -> M8SceneExecutionResult:
        del args, kwargs
        raise M8StageFailure(M8ExecutionStage.GENESIS_BUILD, "fixture-build-failed")

    report = execute_m8_corpus(
        neutral, root, tmp_path / "result", _budget(), fail, count=1
    )

    assert report.results[0].unit_id == neutral.results[0].unit_id
    assert report.results[0].failed_stage is M8ExecutionStage.GENESIS_BUILD
    assert report.results[0].failure_reason == "fixture-build-failed"
    assert report.aggregate_performance.failed_scene_count == 1


def test_executor_preserves_global_ordinals_for_a_contiguous_shard(
    tmp_path: Path,
) -> None:
    root = tmp_path / "neutral"
    neutral = generate_synthesis_corpus(
        SynthesisPlan(
            schema_version=1,
            plan_revision="fixture-shard-plan-v1",
            split=PopulationSplit.SYNTHESIS,
            entries=tuple(
                SynthesisPlanEntry(
                    ordinal=ordinal,
                    seed=10 + ordinal,
                    profile_id="dublin-mixed-lawn-drive-row",
                )
                for ordinal in range(3)
            ),
        ),
        root,
        count=3,
    )

    def fail(*args: object, **kwargs: object) -> M8SceneExecutionResult:
        del args, kwargs
        raise M8StageFailure(M8ExecutionStage.GENESIS_BUILD, "fixture-build-failed")

    report = execute_m8_corpus(
        neutral,
        root,
        tmp_path / "result",
        _budget(),
        fail,
        start_ordinal=1,
        count=2,
    )

    assert tuple(result.ordinal for result in report.results) == (1, 2)
    assert report.requested_unit_ids == tuple(
        result.unit_id for result in neutral.results[1:3]
    )


def test_shard_merge_rejects_gaps_and_restores_exact_order(tmp_path: Path) -> None:
    root = tmp_path / "neutral"
    neutral = generate_synthesis_corpus(
        SynthesisPlan(
            schema_version=1,
            plan_revision="fixture-merge-plan-v1",
            split=PopulationSplit.SYNTHESIS,
            entries=tuple(
                SynthesisPlanEntry(
                    ordinal=ordinal,
                    seed=20 + ordinal,
                    profile_id="dublin-mixed-lawn-drive-row",
                )
                for ordinal in range(3)
            ),
        ),
        root,
        count=3,
    )

    def fail(*args: object, **kwargs: object) -> M8SceneExecutionResult:
        del args, kwargs
        raise M8StageFailure(M8ExecutionStage.GENESIS_BUILD, "fixture-build-failed")

    first = execute_m8_corpus(
        neutral, root, tmp_path / "first", _budget(), fail, count=1
    )
    second = execute_m8_corpus(
        neutral,
        root,
        tmp_path / "second",
        _budget(),
        fail,
        start_ordinal=1,
        count=2,
    )

    with pytest.raises(ValueError, match="SHARD_DENOMINATOR_MISMATCH"):
        merge_m8_corpus_reports(neutral, (second,))

    merged = merge_m8_corpus_reports(neutral, (second, first))

    assert tuple(result.ordinal for result in merged.results) == (0, 1, 2)
    assert merged.requested_unit_ids == tuple(
        result.unit_id for result in neutral.results
    )


def test_runtime_evidence_rejects_the_old_single_step_route_placeholder() -> None:
    with pytest.raises(ValueError, match="M8_ROUTE_MOTION_EVIDENCE_MISSING"):
        M8RouteExecutionEvidence(
            route_id="route.front.nominal",
            expected_executable=True,
            route_mode="FORWARD",
            route_reason="VALID",
            status=M8RouteExecutionStatus.COMPLETED_SAFE_RETREAT,
            commanded_waypoint_count=0,
            reached_waypoint_count=0,
            required_approach_window_ids=(),
            reached_approach_window_ids=(),
            safe_retreat_completed=True,
            simulation_step_count=1,
            maximum_arrival_error_m=0.0,
            contacted_wheel_ids=("a", "b", "c", "d"),
            chassis_contact_observed=False,
            mobility_hold_recovery_count=0,
            initial_observation_digest="1" * 64,
            final_observation_digest="2" * 64,
        )


def test_blocked_route_cannot_claim_motion_or_safe_retreat() -> None:
    with pytest.raises(ValueError, match="M8_BLOCKED_ROUTE_CLAIMS_EXECUTION"):
        M8RouteExecutionEvidence(
            route_id="route.rear.blocked",
            expected_executable=False,
            route_mode="BLOCKED",
            route_reason="OBSTACLE_BLOCKED",
            status=M8RouteExecutionStatus.DECLARED_BLOCKED,
            commanded_waypoint_count=0,
            reached_waypoint_count=0,
            required_approach_window_ids=(),
            reached_approach_window_ids=(),
            safe_retreat_completed=True,
            simulation_step_count=0,
            maximum_arrival_error_m=0.0,
            contacted_wheel_ids=(),
            chassis_contact_observed=False,
            mobility_hold_recovery_count=0,
            initial_observation_digest="1" * 64,
            final_observation_digest="1" * 64,
        )


def test_runtime_evidence_accepts_an_honest_all_blocked_scene() -> None:
    blocked = M8RouteExecutionEvidence(
        route_id="route.front.blocked",
        expected_executable=False,
        route_mode="BLOCKED",
        route_reason="OBSTACLE_BLOCKED",
        status=M8RouteExecutionStatus.DECLARED_BLOCKED,
        commanded_waypoint_count=0,
        reached_waypoint_count=0,
        required_approach_window_ids=(),
        reached_approach_window_ids=(),
        safe_retreat_completed=False,
        simulation_step_count=0,
        maximum_arrival_error_m=0.0,
        contacted_wheel_ids=(),
        chassis_contact_observed=False,
        mobility_hold_recovery_count=0,
        initial_observation_digest="1" * 64,
        final_observation_digest="1" * 64,
    )

    evidence = M8RuntimeEvidence(
        materialized_scene_digest="a" * 64,
        materialized_task_oracle_digest="9" * 64,
        registration_manifest_relative_path="registration.json",
        registration_manifest_digest="b" * 64,
        terrain_heightmap_digest="c" * 64,
        native_terrain_entity_count=1,
        duplicate_ground_support_count=0,
        default_spawn_candidate_id="spawn.front",
        initial_state_digest="d" * 64,
        runtime_mapping_revision="fixture",
        runtime_mapping_digest="e" * 64,
        mapped_semantic_ids=("terrain",),
        reset_observation_digest="f" * 64,
        stepped_observation_digest="f" * 64,
        reset_planar_speed_mps=0.0,
        reset_angular_speed_rad_s=0.0,
        simulation_step_count=1,
        route_execution_revision="fixture",
        route_executions=(blocked,),
    )

    assert evidence.simulation_step_count == 1


def test_dynamic_evidence_rejects_unchanged_stale_route_digest() -> None:
    with pytest.raises(ValueError, match="M8_DYNAMIC_ROUTE_NOT_REPLANNED"):
        M8DynamicSiteChangeEvidence(
            event_id="change-1",
            event_family="MOVABLE_OBJECT",
            trigger_time_s=5.0,
            observed_time_s=5.0,
            affected_object_ids=("front.clutter.bicycle",),
            mutation_kind="TRANSLATE",
            target_position_xy_m=(4.0, 5.0),
            invalidated_evidence=("route",),
            invalidated_route_ids=("route.front.nominal",),
            original_route_digest="a" * 64,
            replanned_route_digest="a" * 64,
            measured_aabb_digest="b" * 64,
            expected_response="REPLAN",
            actual_response="REPLAN",
            semantic_identity_retained=True,
            stale_route_rejected=True,
        )
