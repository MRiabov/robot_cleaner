"""Full rigid-runtime and render execution for one qualification unit."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from json import dumps, loads
from math import hypot
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import Callable, Protocol

from robot_cleaner.evaluation.data.synthesis_corpus import scene_manifest_digest
from robot_cleaner.evaluation.evidence.environment_qualification import (
    M8DynamicSiteChangeEvidence,
    M8ExecutionStage,
    M8ExecutionStatus,
    M8PerformanceBudget,
    M8PerformanceMetrics,
    M8RenderEvidence,
    M8RouteExecutionEvidence,
    M8RuntimeEvidence,
    M8SceneExecutionResult,
    canonical_digest,
)
from robot_cleaner.scene.model.geometry import TriangleMeshGeometry
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.contracts import SimulationObservation
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.evaluation.corpus_analysis import audit_task_oracle
from robot_cleaner.simulation.evaluation.corpus_execution import M8StageFailure
from robot_cleaner.simulation.genesis.environment.final_runtime import (
    M8FinalRuntimeScene,
    load_m8_final_runtime_scene,
)
from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    M8_FINAL_RENDER_REVISION,
    render_m8_final_scene,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile

_OVERVIEW_VIEW_IDS = ("lot-entry",)
_OVERVIEW_RESOLUTION = (320, 240)


class _RouteQualificationRun(Protocol):
    revision: str
    route_executions: tuple[M8RouteExecutionEvidence, ...]
    dynamic_site_change_revision: str
    dynamic_site_changes: tuple[M8DynamicSiteChangeEvidence, ...]
    final_observation: SimulationObservation
    simulation_step_count: int


M8RouteExecutor = Callable[
    [GenesisEnvironment, ResidentialSceneSpec, SimulationObservation],
    _RouteQualificationRun,
]


@dataclass(frozen=True)
class M8GenesisExecutionAssets:
    """Prepared immutable render inputs shared across all corpus units."""

    texture_catalog: PreparedResidentialTextureCatalog
    vegetation_asset_root: Path
    ordinary_asset_root: Path
    ordinary_asset_profile: O8CatalogProfile
    texture_bytes: int
    route_executor: M8RouteExecutor


def execute_m8_genesis_scene(
    ordinal: int,
    unit_id: str,
    source_scene: ResidentialSceneSpec,
    task_oracle_digest: str,
    output_dir: Path,
    budget: M8PerformanceBudget,
    *,
    assets: M8GenesisExecutionAssets,
) -> M8SceneExecutionResult:
    """Materialize, render, rigid-reset, and step one immutable scene."""
    source_digest = scene_manifest_digest(source_scene)
    try:
        materialized = materialize_o1_runtime_specification(
            source_scene.seed,
            source_scene.profile_id,
            source_scene.terrain_profile.frontage_grade_deg,
            require_heightfield_support=True,
        )
    except Exception as error:
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY,
            f"M8_MATERIALIZED_SOURCE_REJECTED:{type(error).__name__}:{error}",
        ) from error
    if (
        materialized.seed != source_scene.seed
        or materialized.profile_id != source_scene.profile_id
        or materialized.task_truth != source_scene.task_truth
        or tuple(item.semantic_id for item in materialized.objects)
        != tuple(item.semantic_id for item in source_scene.objects)
    ):
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY,
            "M8_MATERIALIZED_SOURCE_TASK_IDENTITY_MISMATCH",
        )
    materialized_digest = scene_manifest_digest(materialized)
    materialized_audit = audit_task_oracle(unit_id, materialized)
    if materialized_audit.failures:
        raise M8StageFailure(
            M8ExecutionStage.TASK_ORACLE, ",".join(materialized_audit.failures)
        )
    _validate_materialized_task_identity(source_scene, materialized)
    visual_dir = output_dir / "visual"
    render_started = perf_counter()
    try:
        render_manifest_path = render_m8_final_scene(
            materialized.seed,
            materialized.profile_id,
            materialized.terrain_profile.frontage_grade_deg,
            visual_dir,
            texture_catalog=assets.texture_catalog,
            o7_asset_root=assets.vegetation_asset_root,
            o8_asset_root=assets.ordinary_asset_root,
            o8_catalog_profile=assets.ordinary_asset_profile,
            resolution=_OVERVIEW_RESOLUTION,
            specification=materialized,
            view_ids=_OVERVIEW_VIEW_IDS,
        )
    except Exception as error:
        raise M8StageFailure(
            M8ExecutionStage.RENDER, f"{type(error).__name__}:{error}"
        ) from error
    render_elapsed_s = perf_counter() - render_started
    payload = loads(render_manifest_path.read_text(encoding="utf-8"))
    if payload["scene_spec_digest"] != materialized_digest:
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY,
            "M8_RENDER_MATERIALIZED_SCENE_DIGEST_MISMATCH",
        )
    overview_path = visual_dir / "m8-final-scene.png"
    if not overview_path.is_file():
        raise M8StageFailure(M8ExecutionStage.RENDER, "M8_RENDER_OVERVIEW_MISSING")
    render = M8RenderEvidence(
        materialized_scene_digest=materialized_digest,
        renderer_revision=M8_FINAL_RENDER_REVISION,
        manifest_relative_path=render_manifest_path.relative_to(output_dir).as_posix(),
        manifest_digest=_file_digest(render_manifest_path),
        overview_relative_path=overview_path.relative_to(output_dir).as_posix(),
        overview_digest=_file_digest(overview_path),
        camera_digest=canonical_digest(payload["camera_poses"]),
        stage_inventory_digest=payload["stage_inventory_digest"],
        sidecar_inventory_digest=payload["sidecar_inventory_digest"],
        non_flat_terrain=payload["terrain"]["sample_relief"] > 0,
        texture_catalog_digest=payload["materials"]["prepared_texture_catalog_digest"],
        vegetation_catalog_revision=payload["vegetation"]["catalog_revision"],
        acceptance_status=payload["acceptance_status"],
    )
    source_dir = output_dir / "runtime-source"
    loaded = None
    environment = None
    build_started = perf_counter()
    try:
        try:
            loaded = load_m8_final_runtime_scene(
                materialized.seed,
                materialized.profile_id,
                materialized.terrain_profile.frontage_grade_deg,
                source_dir,
                texture_catalog=assets.texture_catalog,
                o7_asset_root=assets.vegetation_asset_root,
                o8_asset_root=assets.ordinary_asset_root,
                o8_catalog_profile=assets.ordinary_asset_profile,
                show_viewer=False,
                specification=materialized,
            )
        except Exception as error:
            raise M8StageFailure(
                M8ExecutionStage.GENESIS_BUILD, f"{type(error).__name__}:{error}"
            ) from error
        build_elapsed_s = perf_counter() - build_started
        environment = loaded.environment
        if (
            loaded.sidecar_inventory_digest != render.sidecar_inventory_digest
            or loaded.stage_inventory_digest != render.stage_inventory_digest
        ):
            raise M8StageFailure(
                M8ExecutionStage.IDENTITY,
                "M8_RENDER_RUNTIME_INVENTORY_MISMATCH",
            )
        registration = _write_final_runtime_registration(
            source_dir, materialized_digest, loaded, assets.ordinary_asset_profile
        )
        reset_started = perf_counter()
        try:
            reset = environment.reset(materialized.seed)
        except Exception as error:
            raise M8StageFailure(
                M8ExecutionStage.RESET, f"{type(error).__name__}:{error}"
            ) from error
        reset_elapsed_s = perf_counter() - reset_started
        step_started = perf_counter()
        try:
            route_run = assets.route_executor(environment, materialized, reset)
        except Exception as error:
            raise M8StageFailure(
                M8ExecutionStage.ROUTE, f"{type(error).__name__}:{error}"
            ) from error
        step_elapsed_s = perf_counter() - step_started
        stepped = route_run.final_observation
        if (
            route_run.simulation_step_count > 0
            and stepped.simulation_time_s <= reset.simulation_time_s
        ):
            raise M8StageFailure(
                M8ExecutionStage.STEP, "M8_RUNTIME_SIMULATION_TIME_DID_NOT_ADVANCE"
            )
        _validate_route_accounting(materialized, route_run.route_executions)
        _validate_dynamic_site_accounting(
            materialized,
            route_run.dynamic_site_changes,
        )
        terrain_mapping_is_exact = (
            loaded.runtime_entities.get(materialized.terrain.semantic_id)
            is loaded.terrain
        )
        duplicate_ground_support_count = sum(
            semantic_id in loaded.runtime_entities
            and loaded.runtime_entities[semantic_id] is not loaded.terrain
            for semantic_id in O6_TERRAIN_BOUND_SURFACE_IDS
        )
        try:
            runtime = M8RuntimeEvidence(
                materialized_scene_digest=materialized_digest,
                materialized_task_oracle_digest=(materialized_audit.task_oracle_digest),
                registration_manifest_relative_path=registration.relative_to(
                    output_dir
                ).as_posix(),
                registration_manifest_digest=_file_digest(registration),
                terrain_heightmap_digest=loaded.terrain_heightmap_digest,
                native_terrain_entity_count=int(terrain_mapping_is_exact),
                duplicate_ground_support_count=duplicate_ground_support_count,
                default_spawn_candidate_id=loaded.spawn_candidate.candidate_id,
                initial_state_digest=loaded.initial_state_digest,
                runtime_mapping_revision=loaded.runtime_mapping_revision,
                runtime_mapping_digest=loaded.runtime_mapping_digest,
                mapped_semantic_ids=loaded.mapped_semantic_ids,
                reset_observation_digest=canonical_digest(reset),
                stepped_observation_digest=canonical_digest(stepped),
                reset_planar_speed_mps=hypot(*reset.chassis_velocity[:2]),
                reset_angular_speed_rad_s=hypot(*reset.chassis_velocity[3:]),
                simulation_step_count=route_run.simulation_step_count,
                route_execution_revision=route_run.revision,
                route_executions=route_run.route_executions,
                dynamic_site_change_revision=(route_run.dynamic_site_change_revision),
                dynamic_site_changes=route_run.dynamic_site_changes,
            )
        except ValueError as error:
            raise M8StageFailure(
                M8ExecutionStage.IDENTITY, f"{type(error).__name__}:{error}"
            ) from error
        metrics = M8PerformanceMetrics(
            build_s=build_elapsed_s,
            reset_s=reset_elapsed_s,
            step_s=step_elapsed_s,
            render_s=render_elapsed_s,
            peak_rss_kib=getrusage(RUSAGE_SELF).ru_maxrss,
            mapped_entity_count=len(loaded.mapped_semantic_ids),
            triangle_count=_triangle_count(materialized),
            texture_bytes=assets.texture_bytes,
        )
        budget_failures = budget.failures(metrics)
        render_failures = (
            ()
            if render.acceptance_eligible
            else (f"render-acceptance:{render.acceptance_status}",)
        )
        failures = (*render_failures, *budget_failures)
        failed_stage = (
            M8ExecutionStage.RENDER
            if render_failures
            else M8ExecutionStage.BUDGET
            if budget_failures
            else None
        )
        result = M8SceneExecutionResult(
            ordinal=ordinal,
            unit_id=unit_id,
            source_scene_digest=source_digest,
            task_oracle_digest=task_oracle_digest,
            status=(M8ExecutionStatus.FAILED if failures else M8ExecutionStatus.PASSED),
            runtime=runtime,
            render=render,
            metrics=metrics,
            failed_stage=failed_stage,
            failure_reason=",".join(failures) if failures else None,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "execution-result.json").write_text(
            result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        return result
    finally:
        if environment is not None:
            environment.close()
        release_genesis_runtime()


def _write_final_runtime_registration(
    source_dir: Path,
    materialized_scene_digest: str,
    loaded: M8FinalRuntimeScene,
    o8_catalog_profile: O8CatalogProfile,
) -> Path:
    """Persist the exact integrated runtime identity used by qualification."""
    registration = source_dir / "m8-final-runtime-registration.json"
    payload = {
        "registration_revision": loaded.runtime_mapping_revision,
        "materialized_scene_digest": materialized_scene_digest,
        "terrain_heightmap_digest": loaded.terrain_heightmap_digest,
        "initial_state_digest": loaded.initial_state_digest,
        "runtime_mapping_digest": loaded.runtime_mapping_digest,
        "mapped_semantic_ids": loaded.mapped_semantic_ids,
        "sidecar_inventory_digest": loaded.sidecar_inventory_digest,
        "stage_inventory_digest": loaded.stage_inventory_digest,
        "o8_catalog_profile": o8_catalog_profile.value,
    }
    source_dir.mkdir(parents=True, exist_ok=True)
    registration.write_text(
        dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return registration


def prepared_asset_bytes(*roots: Path) -> int:
    """Measure the immutable prepared texture/mesh payload once per corpus run."""
    return sum(
        path.stat().st_size
        for root in roots
        for path in root.rglob("*")
        if path.is_file()
    )


def _triangle_count(scene: ResidentialSceneSpec) -> int:
    count = 0
    for item in scene.objects:
        geometry = item.geometry.shared_geometry
        if isinstance(geometry, TriangleMeshGeometry):
            count += len(geometry.faces)
        else:
            count += 12
    return count


def _file_digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _validate_route_accounting(
    scene: ResidentialSceneSpec,
    evidence: tuple[M8RouteExecutionEvidence, ...],
) -> None:
    expected = tuple(sorted(scene.access_plan.routes, key=lambda item: item.route_id))
    if tuple(item.route_id for item in evidence) != tuple(
        item.route_id for item in expected
    ):
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY, "M8_ROUTE_EVIDENCE_SET_MISMATCH"
        )
    for route, result in zip(expected, evidence, strict=True):
        if (
            result.expected_executable != route.executable
            or result.route_mode != route.mode.value
            or result.route_reason != route.reason.value
            or result.required_approach_window_ids != route.approach_window_ids
        ):
            raise M8StageFailure(
                M8ExecutionStage.IDENTITY,
                f"M8_ROUTE_EVIDENCE_TRUTH_MISMATCH:{route.route_id}",
            )


def _validate_dynamic_site_accounting(
    scene: ResidentialSceneSpec,
    evidence: tuple[M8DynamicSiteChangeEvidence, ...],
) -> None:
    expected = tuple(
        sorted(scene.task_truth.dynamic_site_changes, key=lambda item: item.event_id)
    )
    observed = tuple(sorted(evidence, key=lambda item: item.event_id))
    if tuple(item.event_id for item in observed) != tuple(
        item.event_id for item in expected
    ):
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY,
            "M8_DYNAMIC_EVENT_EVIDENCE_SET_MISMATCH",
        )
    for event, result in zip(expected, observed, strict=True):
        if (
            result.event_family != event.event_family.value
            or result.affected_object_ids != tuple(sorted(event.affected_object_ids))
            or result.mutation_kind != event.mutation_kind.value
            or result.invalidated_evidence != event.invalidates
            or result.invalidated_route_ids
            != tuple(sorted(event.invalidated_route_ids))
            or result.expected_response != event.expected_response.value
        ):
            raise M8StageFailure(
                M8ExecutionStage.IDENTITY,
                f"M8_DYNAMIC_EVENT_EVIDENCE_TRUTH_MISMATCH:{event.event_id}",
            )


def _validate_materialized_task_identity(
    source: ResidentialSceneSpec,
    materialized: ResidentialSceneSpec,
) -> None:
    """Allow only support-bound reset refinements at the Genesis boundary."""
    source_access = source.access_plan
    materialized_access = materialized.access_plan
    source_spawns = source_access.spawn_candidates
    materialized_spawns = materialized_access.spawn_candidates
    stable_access = (
        source_access.contract_revision == materialized_access.contract_revision
        and source_access.robot_revision == materialized_access.robot_revision
        and source_access.default_spawn_candidate_id
        == materialized_access.default_spawn_candidate_id
        and source_access.routes == materialized_access.routes
        and source_access.backyard_accesses == materialized_access.backyard_accesses
        and source.safe_completion_pose == materialized.safe_completion_pose
        and source.approach_poses == materialized.approach_poses
        and len(source_spawns) == len(materialized_spawns)
    )
    if not stable_access:
        raise M8StageFailure(
            M8ExecutionStage.IDENTITY,
            "M8_MATERIALIZED_ACCESS_TRUTH_MISMATCH",
        )
    for expected, observed in zip(source_spawns, materialized_spawns, strict=True):
        expected_state = expected.initial_state
        observed_state = observed.initial_state
        stable_spawn = (
            expected.candidate_id == observed.candidate_id
            and expected.scene_seed == observed.scene_seed
            and expected.sampling_seed == observed.sampling_seed
            and expected.sampler_revision == observed.sampler_revision
            and expected.qualified == observed.qualified
            and expected.rejection_reason == observed.rejection_reason
            and expected_state.robot_revision == observed_state.robot_revision
            and expected_state.position_site_m.x_m == observed_state.position_site_m.x_m
            and expected_state.position_site_m.y_m == observed_state.position_site_m.y_m
            and expected_state.base_linear_velocity_m_s
            == observed_state.base_linear_velocity_m_s
            and expected_state.base_angular_velocity_rad_s
            == observed_state.base_angular_velocity_rad_s
            and expected_state.actuator_positions == observed_state.actuator_positions
            and expected_state.mode == observed_state.mode
        )
        if not stable_spawn:
            raise M8StageFailure(
                M8ExecutionStage.IDENTITY,
                f"M8_MATERIALIZED_SPAWN_TRUTH_MISMATCH:{expected.candidate_id}",
            )
