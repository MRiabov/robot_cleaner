"""Full rigid-runtime and render execution for one policy qualification unit."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from json import loads
from math import hypot
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import cast

from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8ExecutionPhase,
    M8ExecutionStatus,
    M8PerformanceBudget,
    M8PerformanceMetrics,
    M8RenderMeasurement,
    M8RuntimeMeasurement,
    M8SceneExecutionResult,
    canonical_digest,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    audit_oracle_truth,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    scene_manifest_digest,
)
from robot_cleaner.simulation.genesis.environment.loading import (
    bind_loaded_residential_runtime,
    load_registered_residential_scene_artifacts,
)
from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    M8_FINAL_RENDER_REVISION,
    render_m8_final_scene,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.residential import (
    O1_TERRAIN_ADAPTER_REVISION,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.infrastructure.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.corpus_execution import (
    M8PhaseFailure,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

_BACKEND_REVISION = "genesis-1.2.2-cpu"
_SENSOR_RIG_REVISION = "m9-sensor-rig-development-v1"
_OVERVIEW_VIEW_IDS = ("lot-entry",)
_OVERVIEW_RESOLUTION = (320, 240)


@dataclass(frozen=True)
class M8GenesisExecutionAssets:
    """Prepared render inputs, kept unchanged, across all corpus units."""

    texture_catalog: PreparedResidentialTextureCatalog
    vegetation_asset_root: Path
    ordinary_asset_root: Path
    ordinary_asset_profile: O8CatalogProfile
    texture_bytes: int


def execute_m8_genesis_scene(
    ordinal: int,
    unit_id: str,
    source_scene: ResidentialSceneSpec,
    oracle_truth_digest: str,
    output_dir: Path,
    budget: M8PerformanceBudget,
    *,
    assets: M8GenesisExecutionAssets,
) -> M8SceneExecutionResult:
    """Build, render, rigid-reset, and step one fixed scene."""
    source_digest = scene_manifest_digest(source_scene)
    del oracle_truth_digest
    created = build_o1_runtime_scene_specification(
        source_scene.seed,
        source_scene.profile_id,
        source_scene.terrain_profile.frontage_grade_deg,
    )
    if (
        created.seed != source_scene.seed
        or created.profile_id != source_scene.profile_id
        or created.job_specification != source_scene.job_specification
        or tuple(item.semantic_id for item in created.objects)
        != tuple(item.semantic_id for item in source_scene.objects)
    ):
        raise M8PhaseFailure(
            M8ExecutionPhase.IDENTITY,
            "M8_BUILT_SOURCE_TASK_IDENTITY_MISMATCH",
        )
    built_scene_digest = scene_manifest_digest(created)
    built_scene_audit = audit_oracle_truth(unit_id, created)
    if built_scene_audit.failures:
        raise M8PhaseFailure(
            M8ExecutionPhase.ORACLE_TRUTH, ",".join(built_scene_audit.failures)
        )
    visual_dir = output_dir / "visual"
    render_started = perf_counter()
    try:
        render_manifest_path = render_m8_final_scene(
            created.seed,
            created.profile_id,
            created.terrain_profile.frontage_grade_deg,
            visual_dir,
            texture_catalog=assets.texture_catalog,
            o7_asset_root=assets.vegetation_asset_root,
            o8_asset_root=assets.ordinary_asset_root,
            o8_catalog_profile=assets.ordinary_asset_profile,
            resolution=_OVERVIEW_RESOLUTION,
            specification=created,
            view_ids=_OVERVIEW_VIEW_IDS,
        )
    except Exception as error:
        raise M8PhaseFailure(
            M8ExecutionPhase.RENDER, f"{type(error).__name__}:{error}"
        ) from error
    render_elapsed_s = perf_counter() - render_started
    document = loads(render_manifest_path.read_text(encoding="utf-8"))
    if document["scene_spec_digest"] != built_scene_digest:
        raise M8PhaseFailure(
            M8ExecutionPhase.IDENTITY,
            "M8_RENDER_BUILT_SCENE_DIGEST_MISMATCH",
        )
    overview_path = visual_dir / "m8-final-scene.png"
    if not overview_path.is_file():
        raise M8PhaseFailure(M8ExecutionPhase.RENDER, "M8_RENDER_OVERVIEW_MISSING")
    render = M8RenderMeasurement(
        compiled_scene_digest=built_scene_digest,
        renderer_revision=M8_FINAL_RENDER_REVISION,
        manifest_relative_path=render_manifest_path.relative_to(output_dir).as_posix(),
        manifest_digest=_file_digest(render_manifest_path),
        overview_relative_path=overview_path.relative_to(output_dir).as_posix(),
        overview_digest=_file_digest(overview_path),
        camera_digest=canonical_digest(document["camera_poses"]),
        openusd_stage_inventory_digest=document["openusd_stage_inventory_digest"],
        sidecar_inventory_digest=document["sidecar_inventory_digest"],
        non_flat_terrain=document["terrain"]["sample_relief"] > 0,
        texture_catalog_digest=document["materials"]["prepared_texture_catalog_digest"],
        vegetation_catalog_revision=document["vegetation"]["catalog_revision"],
        acceptance_status=document["acceptance_status"],
    )
    source_dir = output_dir / "runtime-source"
    try:
        registration = write_development_residential_source(
            created,
            source_dir,
            renderer_revision=M8_FINAL_RENDER_REVISION,
            terrain_revision=O1_TERRAIN_ADAPTER_REVISION,
            backend_revision=_BACKEND_REVISION,
            sensor_rig_revision=_SENSOR_RIG_REVISION,
        )
    except Exception as error:
        raise M8PhaseFailure(
            M8ExecutionPhase.OPENUSD, f"{type(error).__name__}:{error}"
        ) from error
    loaded = None
    simulator_backend = None
    build_started = perf_counter()
    try:
        try:
            loaded = load_registered_residential_scene_artifacts(
                registration, created.access_plan.default_spawn_candidate_id
            )
        except Exception as error:
            raise M8PhaseFailure(
                M8ExecutionPhase.GENESIS_BUILD, f"{type(error).__name__}:{error}"
            ) from error
        build_elapsed_s = perf_counter() - build_started
        simulator_backend = bind_loaded_residential_runtime(loaded)
        reset_started = perf_counter()
        try:
            reset = simulator_backend.reset(loaded.seed)
        except Exception as error:
            raise M8PhaseFailure(
                M8ExecutionPhase.RESET, f"{type(error).__name__}:{error}"
            ) from error
        reset_elapsed_s = perf_counter() - reset_started
        step_started = perf_counter()
        try:
            stepped = simulator_backend.step(1)
        except Exception as error:
            raise M8PhaseFailure(
                M8ExecutionPhase.STEP, f"{type(error).__name__}:{error}"
            ) from error
        step_elapsed_s = perf_counter() - step_started
        if stepped.simulation_time_s <= reset.simulation_time_s:
            raise M8PhaseFailure(
                M8ExecutionPhase.STEP, "M8_RUNTIME_SIMULATION_TIME_DID_NOT_ADVANCE"
            )
        terrain_mapping_is_exact = (
            loaded.runtime_entities.get(created.terrain.semantic_id) is loaded.terrain
        )
        duplicate_ground_support_count = sum(
            semantic_id in loaded.runtime_entities
            and loaded.runtime_entities[semantic_id] is not loaded.terrain
            for semantic_id in terrain_region_ids(materialized.objects)
        )
        try:
            runtime = M8RuntimeMeasurement(
                compiled_scene_digest=built_scene_digest,
                registration_manifest_relative_path=registration.relative_to(
                    output_dir
                ).as_posix(),
                registration_manifest_digest=_file_digest(registration),
                terrain_heightmap_digest=loaded.terrain_heightmap_digest,
                native_terrain_entity_count=int(terrain_mapping_is_exact),
                duplicate_ground_support_count=duplicate_ground_support_count,
                default_spawn_candidate_id=loaded.spawn_candidate_id,
                initial_pose_digest=loaded.initial_pose_digest,
                runtime_mapping_revision=loaded.runtime_mapping_revision,
                runtime_mapping_digest=loaded.runtime_mapping_digest,
                mapped_semantic_ids=tuple(
                    sorted(item.semantic_id for item in loaded.bindings)
                ),
                reset_policy_observation_digest=canonical_digest(reset),
                stepped_policy_observation_digest=canonical_digest(stepped),
                reset_planar_speed_mps=hypot(*reset.chassis_velocity[:2]),
                reset_angular_speed_rad_s=hypot(*reset.chassis_velocity[3:]),
                simulation_step_count=1,
            )
        except ValueError as error:
            raise M8PhaseFailure(
                M8ExecutionPhase.IDENTITY, f"{type(error).__name__}:{error}"
            ) from error
        metrics = M8PerformanceMetrics(
            build_s=build_elapsed_s,
            reset_s=reset_elapsed_s,
            step_s=step_elapsed_s,
            render_s=render_elapsed_s,
            peak_rss_kib=getrusage(RUSAGE_SELF).ru_maxrss,
            mapped_entity_count=len(loaded.bindings),
            triangle_count=_triangle_count(created),
            texture_bytes=assets.texture_bytes,
        )
        budget_failures = budget.failures(metrics)
        render_failures = (
            ()
            if render.acceptance_eligible
            else (f"render-acceptance:{render.acceptance_status}",)
        )
        failures = (*render_failures, *budget_failures)
        failed_phase = (
            M8ExecutionPhase.RENDER
            if render_failures
            else M8ExecutionPhase.BUDGET
            if budget_failures
            else None
        )
        result = M8SceneExecutionResult(
            ordinal=ordinal,
            unit_id=unit_id,
            source_scene_digest=source_digest,
            oracle_truth_digest=built_scene_audit.oracle_truth_digest,
            status=(M8ExecutionStatus.FAILED if failures else M8ExecutionStatus.PASSED),
            runtime=runtime,
            render=render,
            metrics=metrics,
            failed_phase=failed_phase,
            failure_reason=",".join(failures) if failures else None,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "execution-result.json").write_text(
            result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        return result
    finally:
        if simulator_backend is not None:
            simulator_backend.close()
        elif loaded is not None:
            cast(object, loaded.scene).destroy()
        release_genesis_runtime()


def prepared_asset_bytes(*roots: Path) -> int:
    """Measure the prepared texture/mesh data once per corpus run."""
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
