#!/usr/bin/env python3
"""Measure Genesis build time: full/dressed terrain vs lean cropped terrain.

Isolates the geometry the cull change touches. It uses the real compiled 193^2
residential terrain field and the asset-free P1 fixture stage (so no R2 assets
are needed), then builds one Genesis scene each way and times ``scene.build()``:

* baseline  -- full collidable 193^2 terrain, full content (today's default).
* lean      -- collidable terrain cropped to the reachable rectangle plus the
               physics_eval_only content preset (the new online eval build).

Both builds share the same stage, seed, and SDF resolution, so the delta is the
terrain collision SDF compile plus the culled visual entities.
"""

from __future__ import annotations

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any, cast

import numpy as np

from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.reachable import (
    reachable_terrain_bounds,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    SceneContentToggles,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.stage import export_fixture_stage

_SEED = 811
_PROFILE = "dublin-street-close"
_GRADE = 3.0
_TERRAIN_SDF_RESOLUTION = 16
_REPEATS = 6


def _build_once(
    stage_path: Path,
    sidecar: Any,
    samples: np.ndarray,
    terrain_position: tuple[float, float, float],
    *,
    lean: bool,
    collision_bounds: tuple[float, float, float, float] | None,
) -> tuple[float, int, int]:
    """Build one scene and return (build_seconds, rigid_count, kinematic_count)."""
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    scene, _ = build_usd_fixture_scene(
        stage_path,
        sidecar,
        seed=_SEED,
        accepted_runtime_rigid_options=True,
        build=False,
        content=(
            SceneContentToggles.physics_eval_only()
            if lean
            else SceneContentToggles.rendering()
        ),
        terrain_height_field=samples,
        terrain_horizontal_scale_m=0.25,
        terrain_vertical_scale_m=0.005,
        terrain_position=terrain_position,
        terrain_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        rigid_sdf_resolution=_TERRAIN_SDF_RESOLUTION,
        terrain_collision_bounds=collision_bounds,
        native_terrain_semantic_id="terrain.site.heightfield",
        runtime_entities=runtime_entities,
    )
    try:
        started = perf_counter()
        build_genesis_scene(scene)
        elapsed = perf_counter() - started
        kinds = [type(entity).__name__ for entity in cast(Any, scene).entities]
        return elapsed, kinds.count("RigidEntity"), kinds.count("KinematicEntity")
    finally:
        scene.destroy()


def main() -> None:
    specification = materialize_o1_runtime_specification(_SEED, _PROFILE, _GRADE)
    samples = np.asarray(specification.terrain.height_samples, dtype=np.int16)
    terrain_position = (
        specification.terrain.origin_x_m,
        specification.terrain.origin_y_m,
        0.0,
    )
    bounds = reachable_terrain_bounds(specification)
    collision_bounds = (
        bounds.min_x_m,
        bounds.min_y_m,
        bounds.max_x_m,
        bounds.max_y_m,
    )

    full_extent_m = (
        (samples.shape[0] - 1) * 0.25,
        (samples.shape[1] - 1) * 0.25,
    )
    crop_extent_m = (
        bounds.max_x_m - bounds.min_x_m,
        bounds.max_y_m - bounds.min_y_m,
    )
    print(f"terrain samples: {samples.shape}  extent_m: {full_extent_m}")
    print(
        f"reachable crop:  extent_m: "
        f"({crop_extent_m[0]:.1f}, {crop_extent_m[1]:.1f})  "
        f"area fraction: "
        f"{(crop_extent_m[0] * crop_extent_m[1]) / (full_extent_m[0] * full_extent_m[1]):.3f}"
    )

    with TemporaryDirectory() as raw_dir:
        stage_dir = Path(raw_dir)
        sidecar = export_fixture_stage(stage_dir)
        stage_path = stage_dir / "p1-fixture.usda"

        baseline: list[float] = []
        lean: list[float] = []
        baseline_counts = (0, 0)
        lean_counts = (0, 0)
        for index in range(_REPEATS):
            b_s, b_r, b_k = _build_once(
                stage_path,
                sidecar,
                samples,
                terrain_position,
                lean=False,
                collision_bounds=None,
            )
            baseline.append(b_s)
            baseline_counts = (b_r, b_k)
            l_s, l_r, l_k = _build_once(
                stage_path,
                sidecar,
                samples,
                terrain_position,
                lean=True,
                collision_bounds=collision_bounds,
            )
            lean.append(l_s)
            lean_counts = (l_r, l_k)
            print(
                f"  run {index + 1}/{_REPEATS}: "
                f"baseline={b_s:.2f}s  lean={l_s:.2f}s"
            )

    # Drop the first run of each: it pays one-time Genesis kernel JIT that is
    # shared by both paths and is not part of the terrain/content delta.
    warm_baseline = baseline[1:] or baseline
    warm_lean = lean[1:] or lean
    base_med = median(warm_baseline)
    lean_med = median(warm_lean)
    print()
    print(f"=== scene build (scene.build()), warm of {_REPEATS} (first run dropped) ===")
    print(
        f"baseline (full terrain + full content): "
        f"median {base_med:.2f}s  min {min(warm_baseline):.2f}s  "
        f"rigid={baseline_counts[0]} kinematic={baseline_counts[1]}"
    )
    print(
        f"lean     (cropped terrain + physics_eval_only): "
        f"median {lean_med:.2f}s  min {min(warm_lean):.2f}s  "
        f"rigid={lean_counts[0]} kinematic={lean_counts[1]}"
    )
    if lean_med > 0:
        print(
            f"speedup: {base_med / lean_med:.2f}x  "
            f"(saved {base_med - lean_med:.2f}s / {(1 - lean_med / base_med) * 100:.0f}%)"
        )


if __name__ == "__main__":
    main()
