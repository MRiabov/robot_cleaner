#!/usr/bin/env python3
"""Benchmark the unchanged integrated Genesis manual-control hot path."""

from __future__ import annotations

import os
from argparse import ArgumentParser
from math import ceil
from pathlib import Path
from platform import machine, node, platform, processor
from resource import RUSAGE_SELF, getrusage
from statistics import median
from threading import Lock
from time import perf_counter, perf_counter_ns, sleep

from genesis import __version__ as genesis_version
from genesis.ext.pyrender.viewer import ViewerPlugin
from pydantic import BaseModel, ConfigDict

from robot_cleaner.evaluation.evidence.environment_qualification import (
    canonical_digest,
)
from robot_cleaner.simulation.environment.contracts import SimulationObservation
from robot_cleaner.simulation.genesis.environment.final_runtime import (
    M8_FINAL_RUNTIME_REVISION,
    load_m8_final_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_RESOLUTION,
)
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    materialize_m8_final_scene_assets,
)
from scripts.robot.control_final_scene import _settle_stationary_reset

MIB_IN_KIB = 1024.0
SCHEMA_REVISION = "m8-o9-context-tier-benchmark-v3"
VISUALIZER_MODES = ("enabled", "disabled", "scheduled")
CONTEXT_MATERIALIZATION_MODES = ("tiered", "all-rigid")


class FinalSceneBenchmarkResult(BaseModel):
    """Reproducible timing record for one fresh full-scene process."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = SCHEMA_REVISION
    runtime_revision: str = M8_FINAL_RUNTIME_REVISION
    genesis_version: str
    runner_identity: str
    seed: int
    profile_id: str
    frontage_grade_deg: float | None
    context_materialization: str
    render_mode: str
    visualizer_updates: str
    opengl_platform: str | None
    viewer_resolution: tuple[int, int]
    time_step_s: float
    solver_substeps: int
    warmup_steps: int
    measured_steps: int
    scene_build_duration_s: float
    reset_settle_duration_s: float
    reset_additional_settle_steps: int
    warmup_duration_s: float
    measured_duration_s: float
    simulated_duration_s: float
    simulation_to_wall_ratio: float
    median_step_duration_s: float
    p95_step_duration_s: float
    viewer_frame_count: int
    viewer_frames_per_s: float
    idle_viewer_frame_count: int
    idle_viewer_frames_per_s: float
    first_viewer_frame_latency_s: float | None
    median_viewer_frame_interval_s: float | None
    p95_viewer_frame_interval_s: float | None
    headless_render_duration_s: float | None
    headless_render_megapixels_per_s: float
    peak_rss_mib: float
    rigid_semantic_count: int
    kinematic_semantic_count: int
    rigid_entity_count: int
    kinematic_entity_count: int
    visual_context_rigid_semantic_count: int
    visual_context_kinematic_semantic_count: int
    semantic_mapping_digest: str
    semantic_ids_digest: str
    reset_observation_digest: str
    final_observation_digest: str
    reset_observation: SimulationObservation
    final_observation: SimulationObservation
    fault_codes: tuple[str, ...]
    final_sequence_id: int


class _FrameCounter(ViewerPlugin):
    """Count actual viewer draw callbacks during the measured interval."""

    def __init__(self) -> None:
        super().__init__()
        self._lock = Lock()
        self._active = False
        self._timestamps_s: list[float] = []

    def on_draw(self) -> None:
        with self._lock:
            if self._active:
                self._timestamps_s.append(perf_counter())

    def begin(self) -> None:
        with self._lock:
            self._timestamps_s.clear()
            self._active = True

    def finish(self) -> tuple[float, ...]:
        with self._lock:
            self._active = False
            return tuple(self._timestamps_s)


def main() -> None:
    arguments = _parser().parse_args()
    if arguments.seed < 0:
        raise ValueError("seed must be non-negative")
    if arguments.steps <= 0 or arguments.warmup_steps <= 0:
        raise ValueError("benchmark and warm-up step counts must be positive")

    assets = materialize_m8_final_scene_assets(arguments)
    build_started = perf_counter()
    headless_render = arguments.headless_render
    loaded = load_m8_final_runtime_scene(
        arguments.seed,
        arguments.profile,
        arguments.frontage_grade_deg,
        arguments.output_dir / "stage",
        texture_catalog=assets.texture_catalog,
        o7_asset_root=assets.o7_asset_root,
        o8_asset_root=assets.o8_asset_root,
        show_viewer=not headless_render,
        headless_benchmark_camera=headless_render,
        context_materialization=arguments.context_materialization,
    )
    scene_build_duration_s = perf_counter() - build_started
    environment = loaded.environment
    try:
        reset_started = perf_counter()
        initial = environment.reset(arguments.seed)
        settlement = _settle_stationary_reset(environment, initial)
        reset_settle_duration_s = perf_counter() - reset_started

        frame_counter = None if headless_render else _FrameCounter()
        idle_viewer_started_s = perf_counter()
        idle_viewer_duration_s = 2.0
        if frame_counter is not None:
            environment.add_viewer_plugin(frame_counter)
            frame_counter.begin()
            sleep(idle_viewer_duration_s)
            idle_frame_timestamps_s = frame_counter.finish()
        else:
            idle_frame_timestamps_s = ()
        update_visualizer = (
            False
            if headless_render
            else {
                "enabled": True,
                "disabled": False,
                "scheduled": None,
            }[arguments.visualizer_updates]
        )

        warmup_started = perf_counter()
        environment.step_for_benchmark(
            arguments.warmup_steps,
            update_visualizer=update_visualizer,
        )
        warmup_duration_s = perf_counter() - warmup_started

        step_samples_s: list[float] = []
        if frame_counter is not None:
            frame_counter.begin()
        measured_started = perf_counter()
        for _ in range(arguments.steps):
            step_started_ns = perf_counter_ns()
            environment.step_for_benchmark(
                update_visualizer=update_visualizer,
            )
            step_samples_s.append((perf_counter_ns() - step_started_ns) / 1e9)
        measured_duration_s = perf_counter() - measured_started
        frame_timestamps_s = frame_counter.finish() if frame_counter is not None else ()
        final_observation = environment.observe()
        headless_render_duration_s = None
        if headless_render:
            if loaded.benchmark_camera is None:
                raise RuntimeError("M8_O9_HEADLESS_BENCHMARK_CAMERA_MISSING")
            render_started = perf_counter()
            rgb, _, _, _ = loaded.benchmark_camera.render(
                rgb=True,
                force_render=True,
            )
            headless_render_duration_s = perf_counter() - render_started
            if rgb is None:
                raise RuntimeError("M8_O9_HEADLESS_BENCHMARK_RGB_MISSING")

        frame_intervals_s = tuple(
            later - earlier
            for earlier, later in zip(frame_timestamps_s, frame_timestamps_s[1:])
        )
        simulated_duration_s = arguments.steps * environment.time_step_s
        result = FinalSceneBenchmarkResult(
            genesis_version=genesis_version,
            runner_identity=_runner_identity(),
            seed=arguments.seed,
            profile_id=arguments.profile,
            frontage_grade_deg=arguments.frontage_grade_deg,
            context_materialization=arguments.context_materialization,
            render_mode="headless-camera" if headless_render else "viewer",
            visualizer_updates=arguments.visualizer_updates,
            opengl_platform=os.environ.get("PYOPENGL_PLATFORM"),
            viewer_resolution=MANUAL_VIEWER_RESOLUTION,
            time_step_s=environment.time_step_s,
            solver_substeps=environment.solver_substeps,
            warmup_steps=arguments.warmup_steps,
            measured_steps=arguments.steps,
            scene_build_duration_s=scene_build_duration_s,
            reset_settle_duration_s=reset_settle_duration_s,
            reset_additional_settle_steps=settlement.additional_steps,
            warmup_duration_s=warmup_duration_s,
            measured_duration_s=measured_duration_s,
            simulated_duration_s=simulated_duration_s,
            simulation_to_wall_ratio=(
                simulated_duration_s / measured_duration_s
                if measured_duration_s > 0.0
                else 0.0
            ),
            median_step_duration_s=median(step_samples_s),
            p95_step_duration_s=_percentile(step_samples_s, 0.95),
            viewer_frame_count=len(frame_timestamps_s),
            viewer_frames_per_s=(
                len(frame_timestamps_s) / measured_duration_s
                if measured_duration_s > 0.0
                else 0.0
            ),
            idle_viewer_frame_count=len(idle_frame_timestamps_s),
            idle_viewer_frames_per_s=(
                len(idle_frame_timestamps_s) / idle_viewer_duration_s
            ),
            first_viewer_frame_latency_s=(
                idle_frame_timestamps_s[0] - idle_viewer_started_s
                if idle_frame_timestamps_s
                else None
            ),
            median_viewer_frame_interval_s=(
                median(frame_intervals_s) if frame_intervals_s else None
            ),
            p95_viewer_frame_interval_s=(
                _percentile(frame_intervals_s, 0.95) if frame_intervals_s else None
            ),
            headless_render_duration_s=headless_render_duration_s,
            headless_render_megapixels_per_s=(
                (MANUAL_VIEWER_RESOLUTION[0] * MANUAL_VIEWER_RESOLUTION[1] / 1.0e6)
                / headless_render_duration_s
                if headless_render_duration_s is not None
                else 0.0
            ),
            peak_rss_mib=getrusage(RUSAGE_SELF).ru_maxrss / MIB_IN_KIB,
            rigid_semantic_count=loaded.rigid_semantic_count,
            kinematic_semantic_count=loaded.kinematic_semantic_count,
            rigid_entity_count=loaded.rigid_entity_count,
            kinematic_entity_count=loaded.kinematic_entity_count,
            visual_context_rigid_semantic_count=(
                loaded.visual_context_rigid_semantic_count
            ),
            visual_context_kinematic_semantic_count=(
                loaded.visual_context_kinematic_semantic_count
            ),
            semantic_mapping_digest=canonical_digest(loaded.semantic_mapping),
            semantic_ids_digest=canonical_digest(
                tuple(sorted(loaded.semantic_mapping))
            ),
            reset_observation_digest=canonical_digest(settlement.observation),
            final_observation_digest=canonical_digest(final_observation),
            reset_observation=settlement.observation,
            final_observation=final_observation,
            fault_codes=tuple(sorted(fault.code.value for fault in environment.faults)),
            final_sequence_id=final_observation.sequence_id,
        )
        arguments.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = arguments.output_dir / (
            f"benchmark-{arguments.context_materialization}-"
            f"visualizer-{arguments.visualizer_updates}.json"
        )
        output_path.write_text(
            result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        print(output_path)
        print(
            f"sim/wall={result.simulation_to_wall_ratio:.3f}; "
            f"viewer={result.viewer_frames_per_s:.1f} FPS; "
            f"step p50/p95={result.median_step_duration_s:.4f}/"
            f"{result.p95_step_duration_s:.4f} s"
        )
    finally:
        environment.close()
        release_genesis_runtime()


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    add_m8_final_asset_arguments(parser)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=float, default=3.0)
    parser.add_argument(
        "--visualizer-updates",
        choices=VISUALIZER_MODES,
        required=True,
    )
    parser.add_argument(
        "--context-materialization",
        choices=CONTEXT_MATERIALIZATION_MODES,
        default="tiered",
    )
    parser.add_argument(
        "--headless-render",
        action="store_true",
        help="Measure one real offscreen RGB frame without an X display.",
    )
    parser.add_argument("--warmup-steps", type=int, default=30)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/performance/m9-integrated-viewer"),
    )
    return parser


def _percentile(values: tuple[float, ...] | list[float], fraction: float) -> float:
    if not values:
        raise ValueError("percentile requires at least one value")
    if not 0.0 <= fraction <= 1.0:
        raise ValueError("percentile fraction must be between zero and one")
    ordered = sorted(values)
    index = max(0, ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _runner_identity() -> str:
    return " | ".join(
        part for part in (node(), machine(), processor(), platform()) if part
    )


if __name__ == "__main__":
    main()
