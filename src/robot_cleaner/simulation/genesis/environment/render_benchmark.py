"""Integrated M8 house and moving-robot render performance benchmark."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

from __future__ import annotations

import os
import platform
from hashlib import sha256
from json import dumps
from math import pi, sin
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from time import perf_counter
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.domain.procedural_environment import SceneObjectKind
from robot_cleaner.simulation.environment.residential_texture_catalog import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.genesis.environment.residential_textures import (
    genesis_review_surface_resolver,
    genesis_review_uv_resolver,
    genesis_terrain_surface,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    release_genesis_review_runtime,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_TAG,
    PreparedGrassModel,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
    without_modeled_grass,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from robot_cleaner.simulation.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.render_performance import summarize_render_timings

M8_RENDER_BENCHMARK_REVISION = "m8-integrated-moving-render-benchmark-v1"


class _Camera(Protocol):
    def render(self, **kwargs: object) -> tuple[object, object, object, object]: ...


class _Robot(Protocol):
    def set_pos(self, position: object, **kwargs: object) -> object: ...


class _Scene(Protocol):
    def add_entity(self, morph: object, **kwargs: object) -> object: ...

    def add_camera(self, **kwargs: object) -> _Camera: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...


def benchmark_integrated_m8_rendering(
    output_dir: Path,
    *,
    texture_catalog: PreparedResidentialTextureCatalog,
    grass_model: PreparedGrassModel | None,
    frame_count: int = 120,
    warmup_frame_count: int = 5,
    target_fps: float = 30.0,
    resolution: tuple[int, int] = (960, 720),
    seed: int = 2,
    profile_id: str = "dublin-raised-basement-terrace",
    enforce_target: bool = True,
) -> Path:
    """Benchmark a complete O1--O8 visual scene while moving the canonical robot."""
    if frame_count < 20 or warmup_frame_count < 1 or target_fps <= 0.0:
        raise ValueError("M8_RENDER_BENCHMARK_CONFIGURATION_INVALID")
    specification = materialize_o1_runtime_specification(seed, profile_id)
    if grass_model is None:
        specification = without_modeled_grass(specification)
    output_dir.mkdir(parents=True, exist_ok=True)
    asset_root = output_dir / "o8-catalog"
    stage_dir = output_dir / "stage"
    sidecar = export_o8_imported_assets_stage(
        specification,
        stage_dir,
        asset_root=asset_root,
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
        grass_model=grass_model,
        complete_property_context=True,
    )
    imported_kinds = {
        SceneObjectKind.VEHICLE,
        SceneObjectKind.BICYCLE,
        SceneObjectKind.BIN,
        SceneObjectKind.CLUTTER,
    }
    expected_ids = {
        (
            f"asset.{item.semantic_id}"
            if item.kind in imported_kinds
            else item.semantic_id
        )
        for item in specification.objects
    }
    actual_ids = {entry.semantic_id for entry in sidecar.entries}
    if actual_ids != expected_ids:
        missing = ",".join(sorted(expected_ids - actual_ids))
        extra = ",".join(sorted(actual_ids - expected_ids))
        raise RuntimeError(f"M8_RENDER_BENCHMARK_SCENE_INCOMPLETE:{missing}:{extra}")
    grass_ids = frozenset(
        item.semantic_id
        for item in specification.objects
        if GRASS_MODEL_TAG in item.tags
    )
    runtime_meshes = load_o8_runtime_meshes(
        asset_root, catalog_profile=O8CatalogProfile.CI_FIXTURE
    )
    if grass_model is not None:
        runtime_meshes[grass_model.asset.runtime_glb_sha256] = (
            grass_model.asset.runtime_glb
        )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    release_genesis_review_runtime()
    gs = get_genesis_module(seed)
    scene, mapping = build_usd_fixture_scene(
        stage_dir / "o8-imported-assets.usda",
        sidecar,
        seed=seed,
        build=False,
        runtime_entities=runtime_entities,
        runtime_meshes=runtime_meshes,
        runtime_mesh_instance_batches=(grass_ids,) if grass_ids else (),
        surface_resolver=_benchmark_surface_resolver(specification, texture_catalog),
        review_uv_resolver=_benchmark_uv_resolver(specification, texture_catalog),
        terrain_height_field=np.asarray(
            specification.terrain.height_samples, dtype=np.int16
        ),
        terrain_profile=specification.terrain_profile,
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_surface_resolver=lambda module: genesis_terrain_surface(
            module, specification, texture_catalog
        ),
        terrain_bound_semantic_ids=O1_TERRAIN_BOUND_SURFACE_IDS.intersection(
            actual_ids
        ),
        visual_only=True,
        review_lighting=True,
    )
    typed = cast(_Scene, scene)
    spawn = next(
        candidate
        for candidate in specification.access_plan.spawn_candidates
        if candidate.candidate_id
        == specification.access_plan.default_spawn_candidate_id
    )
    state = spawn.initial_state
    xyzw = state.quaternion_xyzw
    robot = cast(
        _Robot,
        typed.add_entity(
            gs.morphs.URDF(
                file=str(robot_description_path()),
                pos=(
                    state.position_site_m.x_m,
                    state.position_site_m.y_m,
                    state.position_site_m.z_m,
                ),
                quat=(xyzw[3], xyzw[0], xyzw[1], xyzw[2]),
                fixed=False,
                merge_fixed_links=False,
                collision=False,
            ),
            material=gs.materials.Kinematic(),
            name="p0_robot",
        ),
    )
    camera_pose = _whole_site_camera(specification)
    camera = typed.add_camera(
        res=resolution,
        pos=camera_pose[0],
        lookat=camera_pose[1],
        up=(0.0, 0.0, 1.0),
        fov=48.0,
        GUI=False,
        far=180.0,
    )
    build_started = perf_counter()
    benchmark_error: RuntimeError | None = None
    try:
        build_genesis_scene(typed)
        build_duration_s = perf_counter() - build_started
        for index in range(warmup_frame_count):
            _move_robot_and_render(
                typed,
                robot,
                camera,
                state.position_site_m.x_m,
                state.position_site_m.y_m,
                state.position_site_m.z_m,
                index,
                warmup_frame_count,
            )
        frame_times_ms: list[float] = []
        update_times_ms: list[float] = []
        render_times_ms: list[float] = []
        final_rgb: object | None = None
        for index in range(frame_count):
            frame_started = perf_counter()
            update_started = perf_counter()
            offset_x = 0.35 * sin(2.0 * pi * index / max(1, frame_count - 1))
            robot.set_pos(
                (
                    state.position_site_m.x_m + offset_x,
                    state.position_site_m.y_m,
                    state.position_site_m.z_m,
                ),
                zero_velocity=True,
                relative=True,
            )
            typed.step()
            update_times_ms.append((perf_counter() - update_started) * 1000.0)
            render_started = perf_counter()
            final_rgb, _, _, _ = camera.render(rgb=True, force_render=True)
            render_times_ms.append((perf_counter() - render_started) * 1000.0)
            frame_times_ms.append((perf_counter() - frame_started) * 1000.0)
            if final_rgb is None:
                raise RuntimeError("M8_RENDER_BENCHMARK_RGB_MISSING")
        timing = summarize_render_timings(
            tuple(frame_times_ms),
            tuple(update_times_ms),
            tuple(render_times_ms),
            target_fps=target_fps,
        )
        frame_path = output_dir / "final-frame.png"
        Image.fromarray(np.asarray(final_rgb, dtype=np.uint8)).save(frame_path)
        manifest = {
            "benchmark_revision": M8_RENDER_BENCHMARK_REVISION,
            "seed": seed,
            "profile_id": profile_id,
            "resolution_px": list(resolution),
            "warmup_frame_count": warmup_frame_count,
            "timing": timing.model_dump(mode="json"),
            "build_duration_s": build_duration_s,
            "peak_rss_before_teardown_bytes": getrusage(RUSAGE_SELF).ru_maxrss * 1024,
            "scene": {
                "milestone_object_range": "O1--O8",
                "semantic_object_count": len(actual_ids),
                "runtime_mapping_count": len(mapping),
                "unique_environment_entity_count": len(
                    {id(entity) for entity in runtime_entities.values()}
                ),
                "grass_instance_count": len(grass_ids),
                "grass_tile_triangle_count": (
                    grass_model.asset.triangle_count
                    if grass_model is not None
                    else None
                ),
                "modeled_grass_enabled": grass_model is not None,
                "o8_catalog_profile": O8CatalogProfile.CI_FIXTURE.value,
                "robot_entity_kind": type(robot).__name__,
                "robot_motion_amplitude_m": 0.35,
            },
            "stage_inventory_digest": sidecar.stage_inventory_digest,
            "sidecar_inventory_digest": sidecar.inventory_digest,
            "final_frame_sha256": sha256(frame_path.read_bytes()).hexdigest(),
            "runner": {
                "github_runner_name": os.environ.get("RUNNER_NAME"),
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "processor": platform.processor(),
            },
            "claim_boundary": (
                "Integrated O1--O8 visual render throughput with deterministic "
                "kinematic robot translation only. Physics, controller quality, "
                "navigation, and M8 visual acceptance are NOT_EVALUATED. O8 uses "
                "the complete CI fixture catalog, not accepted imported assets."
            ),
        }
        manifest_path = output_dir / "benchmark-manifest.json"
        manifest_path.write_text(
            dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if enforce_target and not timing.passes_target:
            benchmark_error = RuntimeError(
                f"M8_RENDER_BENCHMARK_BELOW_30_FPS:p95_ms={timing.p95_frame_ms:.3f}"
            )
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    if benchmark_error is not None:
        raise benchmark_error
    return output_dir / "benchmark-manifest.json"


def _move_robot_and_render(
    scene: _Scene,
    robot: _Robot,
    camera: _Camera,
    x_m: float,
    y_m: float,
    z_m: float,
    index: int,
    count: int,
) -> None:
    offset_x = 0.35 * sin(2.0 * pi * index / max(1, count - 1))
    robot.set_pos((x_m + offset_x, y_m, z_m), zero_velocity=True, relative=True)
    scene.step()
    rgb, _, _, _ = camera.render(rgb=True, force_render=True)
    if rgb is None:
        raise RuntimeError("M8_RENDER_BENCHMARK_WARMUP_RGB_MISSING")


def _whole_site_camera(
    specification: Any,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    bounds = tuple(item.geometry.world_bounds for item in specification.objects)
    minimum = (
        min(item.minimum.x_m for item in bounds),
        min(item.minimum.y_m for item in bounds),
        min(item.minimum.z_m for item in bounds),
    )
    maximum = (
        max(item.maximum.x_m for item in bounds),
        max(item.maximum.y_m for item in bounds),
        max(item.maximum.z_m for item in bounds),
    )
    centre = tuple((low + high) / 2.0 for low, high in zip(minimum, maximum))
    return (
        (centre[0] + 24.0, centre[1] - 30.0, maximum[2] + 18.0),
        (centre[0], centre[1], minimum[2] + 3.0),
    )


def _benchmark_surface_resolver(
    specification: Any, catalog: PreparedResidentialTextureCatalog
) -> Any:
    base = genesis_review_surface_resolver(specification, catalog)
    objects = {item.semantic_id for item in specification.objects}

    def resolve(gs: Any, semantic_id: str, supports_uv: bool) -> Any:
        source_id = semantic_id.removeprefix("asset.")
        if source_id not in objects:
            raise ValueError(f"M8_RENDER_BENCHMARK_UNKNOWN_SURFACE:{semantic_id}")
        return base(gs, source_id, supports_uv)

    return resolve


def _benchmark_uv_resolver(
    specification: Any, catalog: PreparedResidentialTextureCatalog
) -> Any:
    base = genesis_review_uv_resolver(specification, catalog)

    def resolve(semantic_id: str) -> Any:
        return base(semantic_id.removeprefix("asset."))

    return resolve
