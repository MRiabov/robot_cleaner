#!/usr/bin/env python3
"""Benchmark the integrated Genesis manual-control and render hot paths."""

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
from typing import Protocol, cast

from genesis import __version__ as genesis_version
from genesis.ext.pyrender.viewer import ViewerPlugin
from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.genesis.environment.final_runtime import (
    M8_FINAL_RUNTIME_REVISION,
    load_m8_final_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.benchmarking import (
    GENESIS_STEP_PHASE,
    GENESIS_STEP_WITH_VISUALIZER_PHASE,
    SAFETY_RECONCILIATION_PHASE,
    SAFETY_SNAPSHOT_TRANSFER_PHASE,
    GenesisStepProfile,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    MANUAL_VIEWER_RESOLUTION,
)
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    create_m8_final_scene_assets,
)
from scripts.robot.control_final_scene import _settle_stationary_reset

MIB_IN_KIB = 1024.0
SCHEMA_REVISION = "m9-integrated-viewer-benchmark-v5"
VISUALIZER_MODES = ("enabled", "disabled", "scheduled", "camera-scheduled")
LOOP_MODES = ("full-runtime", "bare-scene")
OFFSCREEN_CAMERA_RATE_HZ = 30
PHYSICS_RATE_HZ = 100


class FinalSceneBenchmarkResult(BaseModel):
    """Reproducible timing entry for one fresh full-scene process."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = SCHEMA_REVISION
    runtime_revision: str = M8_FINAL_RUNTIME_REVISION
    genesis_version: str
    runner_identity: str
    seed: int
    profile_id: str
    frontage_grade_deg: float | None
    visualizer_updates: str
    loop_mode: str
    execution_profile: GenesisExecutionProfile
    elastic_safety_rate_hz: int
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
    phase_timings: dict[str, "PhaseTimingResult"]
    genesis_step_duration_s: float
    non_genesis_step_duration_s: float
    non_genesis_step_fraction: float
    safety_sample_count: int
    safety_overhead_duration_s: float
    safety_overhead_fraction: float
    profiler_unattributed_duration_s: float
    final_runtime_snapshot_duration_s: float | None
    viewer_frame_count: int
    viewer_frames_per_s: float
    idle_viewer_frame_count: int
    idle_viewer_frames_per_s: float
    median_viewer_frame_interval_s: float | None
    p95_viewer_frame_interval_s: float | None
    peak_rss_mib: float
    rigid_semantic_count: int
    kinematic_semantic_count: int
    rigid_entity_count: int
    kinematic_entity_count: int
    omitted_visual_semantic_count: int
    offscreen_render_count: int
    offscreen_render_duration_s: float
    final_sequence_id: int | None


class PhaseTimingResult(BaseModel):
    """Distribution and total for one instrumented hot-loop phase."""

    model_config = ConfigDict(frozen=True)

    sample_count: int
    total_duration_s: float
    mean_duration_s: float
    median_duration_s: float
    p95_duration_s: float
    measured_fraction: float


class _Camera(Protocol):
    def render(
        self,
        *,
        rgb: bool,
        depth: bool,
        segmentation: bool,
        normal: bool,
        force_render: bool,
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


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
    if (
        arguments.loop_mode == "bare-scene"
        and arguments.visualizer_updates != "disabled"
    ):
        raise ValueError("bare scene benchmark requires disabled visualizer updates")

    assets = create_m8_final_scene_assets(arguments)
    build_started = perf_counter()
    camera_scheduled = arguments.visualizer_updates == "camera-scheduled"
    loaded = load_m8_final_runtime_scene(
        arguments.seed,
        arguments.profile,
        arguments.frontage_grade_deg,
        arguments.output_dir / "openusd-stage",
        texture_catalog=assets.texture_catalog,
        o7_asset_root=assets.o7_asset_root,
        o8_asset_root=assets.o8_asset_root,
        show_viewer=not camera_scheduled,
        execution_profile=GenesisExecutionProfile(arguments.execution_profile),
        include_occluded_vegetation_visuals=(
            True if arguments.include_occluded_vegetation_visuals else None
        ),
        add_benchmark_camera=camera_scheduled,
    )
    scene_build_duration_s = perf_counter() - build_started
    simulator_backend = loaded.simulator_backend
    try:
        reset_started = perf_counter()
        initial = simulator_backend.reset(arguments.seed)
        settlement = _settle_stationary_reset(simulator_backend, initial)
        reset_settle_duration_s = perf_counter() - reset_started

        frame_counter = _FrameCounter() if not camera_scheduled else None
        if frame_counter is not None:
            simulator_backend.add_viewer_plugin(frame_counter)
            frame_counter.begin()
            idle_viewer_duration_s = 2.0
            sleep(idle_viewer_duration_s)
            idle_frame_timestamps_s = frame_counter.finish()
        else:
            idle_viewer_duration_s = 0.0
            idle_frame_timestamps_s = ()
        update_visualizer = {
            "enabled": True,
            "disabled": False,
            "scheduled": None,
            "camera-scheduled": False,
        }[arguments.visualizer_updates]
        camera = loaded.benchmark_camera
        if camera_scheduled and camera is None:
            raise RuntimeError("BENCHMARK_OFFSCREEN_CAMERA_MISSING")

        warmup_started = perf_counter()
        if arguments.loop_mode == "bare-scene":
            simulator_backend.step_scene_only_for_benchmark(arguments.warmup_steps)
        elif camera_scheduled:
            for tick in range(arguments.warmup_steps):
                simulator_backend.step_for_benchmark(update_visualizer=False)
                if _scheduled_camera_render(tick):
                    _render_camera(camera)
        else:
            simulator_backend.step_for_benchmark(
                arguments.warmup_steps,
                update_visualizer=update_visualizer,
            )
        warmup_duration_s = perf_counter() - warmup_started

        step_samples_s: list[float] = []
        camera_render_samples_s: list[float] = []
        camera_frame_timestamps_s: list[float] = []
        if frame_counter is not None:
            frame_counter.begin()
        measured_started = perf_counter()
        if arguments.loop_mode == "full-runtime":
            simulator_backend.begin_step_profiling()
            try:
                for tick in range(arguments.steps):
                    step_started_ns = perf_counter_ns()
                    simulator_backend.step_for_benchmark(
                        update_visualizer=update_visualizer,
                    )
                    if camera_scheduled and _scheduled_camera_render(tick):
                        render_started = perf_counter()
                        _render_camera(camera)
                        camera_render_samples_s.append(perf_counter() - render_started)
                        camera_frame_timestamps_s.append(perf_counter())
                    step_samples_s.append((perf_counter_ns() - step_started_ns) / 1e9)
            finally:
                step_profile = simulator_backend.finish_step_profiling()
        else:
            for _ in range(arguments.steps):
                step_started_ns = perf_counter_ns()
                simulator_backend.step_scene_only_for_benchmark()
                step_samples_s.append((perf_counter_ns() - step_started_ns) / 1e9)
            step_profile = GenesisStepProfile(
                phase_samples_s={GENESIS_STEP_PHASE: tuple(step_samples_s)},
                step_count=arguments.steps,
                safety_sample_count=0,
                viewer_update_count=0,
            )
        measured_duration_s = perf_counter() - measured_started
        frame_timestamps_s = (
            tuple(camera_frame_timestamps_s)
            if camera_scheduled
            else frame_counter.finish()
            if frame_counter is not None
            else ()
        )
        if arguments.loop_mode == "full-runtime":
            runtime_snapshot_started = perf_counter()
            final_runtime_snapshot = simulator_backend.observe()
            final_runtime_snapshot_duration_s = (
                perf_counter() - runtime_snapshot_started
            )
            final_sequence_id = final_runtime_snapshot.sequence_id
        else:
            final_runtime_snapshot_duration_s = None
            final_sequence_id = None

        frame_intervals_s = tuple(
            later - earlier
            for earlier, later in zip(frame_timestamps_s, frame_timestamps_s[1:])
        )
        simulated_duration_s = arguments.steps * simulator_backend.time_step_s
        phase_timings = _phase_timing_results(step_profile, measured_duration_s)
        if camera_render_samples_s:
            phase_timings["offscreen_camera_render"] = _timing_result(
                camera_render_samples_s,
                measured_duration_s,
            )
        genesis_step_duration_s = sum(
            phase_timings[openusd_stage].total_duration_s
            for openusd_stage in (
                GENESIS_STEP_PHASE,
                GENESIS_STEP_WITH_VISUALIZER_PHASE,
            )
            if openusd_stage in phase_timings
        )
        safety_overhead_duration_s = sum(
            phase_timings[openusd_stage].total_duration_s
            for openusd_stage in (
                SAFETY_SNAPSHOT_TRANSFER_PHASE,
                SAFETY_RECONCILIATION_PHASE,
            )
            if openusd_stage in phase_timings
        )
        accounted_duration_s = sum(
            timing.total_duration_s for timing in phase_timings.values()
        )
        non_genesis_step_duration_s = accounted_duration_s - genesis_step_duration_s
        result = FinalSceneBenchmarkResult(
            genesis_version=genesis_version,
            runner_identity=_runner_identity(),
            seed=arguments.seed,
            profile_id=arguments.profile,
            frontage_grade_deg=arguments.frontage_grade_deg,
            visualizer_updates=arguments.visualizer_updates,
            loop_mode=arguments.loop_mode,
            execution_profile=simulator_backend.execution_profile,
            elastic_safety_rate_hz=(
                simulator_backend.execution_profile.elastic_safety_rate_hz
                or round(1.0 / simulator_backend.time_step_s)
            ),
            opengl_platform=os.environ.get("PYOPENGL_PLATFORM"),
            viewer_resolution=MANUAL_VIEWER_RESOLUTION,
            time_step_s=simulator_backend.time_step_s,
            solver_substeps=simulator_backend.solver_substeps,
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
            phase_timings=phase_timings,
            genesis_step_duration_s=genesis_step_duration_s,
            non_genesis_step_duration_s=non_genesis_step_duration_s,
            non_genesis_step_fraction=(
                non_genesis_step_duration_s / measured_duration_s
            ),
            safety_sample_count=step_profile.safety_sample_count,
            safety_overhead_duration_s=safety_overhead_duration_s,
            safety_overhead_fraction=(safety_overhead_duration_s / measured_duration_s),
            profiler_unattributed_duration_s=max(
                0.0, measured_duration_s - accounted_duration_s
            ),
            final_runtime_snapshot_duration_s=final_runtime_snapshot_duration_s,
            viewer_frame_count=len(frame_timestamps_s),
            viewer_frames_per_s=(
                len(frame_timestamps_s) / measured_duration_s
                if measured_duration_s > 0.0
                else 0.0
            ),
            idle_viewer_frame_count=len(idle_frame_timestamps_s),
            idle_viewer_frames_per_s=(
                len(idle_frame_timestamps_s) / idle_viewer_duration_s
                if idle_viewer_duration_s > 0.0
                else 0.0
            ),
            median_viewer_frame_interval_s=(
                median(frame_intervals_s) if frame_intervals_s else None
            ),
            p95_viewer_frame_interval_s=(
                _percentile(frame_intervals_s, 0.95) if frame_intervals_s else None
            ),
            peak_rss_mib=getrusage(RUSAGE_SELF).ru_maxrss / MIB_IN_KIB,
            rigid_semantic_count=loaded.rigid_semantic_count,
            kinematic_semantic_count=loaded.kinematic_semantic_count,
            rigid_entity_count=loaded.rigid_entity_count,
            kinematic_entity_count=loaded.kinematic_entity_count,
            omitted_visual_semantic_count=loaded.omitted_visual_semantic_count,
            offscreen_render_count=len(camera_render_samples_s),
            offscreen_render_duration_s=sum(camera_render_samples_s),
            final_sequence_id=final_sequence_id,
        )
        arguments.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = (
            arguments.output_dir
            / f"benchmark-visualizer-{arguments.visualizer_updates}.json"
        )
        output_path.write_text(
            result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        print(output_path)
        print(
            f"sim/wall={result.simulation_to_wall_ratio:.3f}; "
            f"viewer={result.viewer_frames_per_s:.1f} FPS; "
            f"step p50/p95={result.median_step_duration_s:.4f}/"
            f"{result.p95_step_duration_s:.4f} s; "
            f"non-Genesis={result.non_genesis_step_fraction:.1%}; "
            f"safety={result.safety_overhead_fraction:.1%} "
            f"({result.safety_sample_count} samples)"
        )
    finally:
        simulator_backend.close()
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
    parser.add_argument("--loop-mode", choices=LOOP_MODES, default="full-runtime")
    parser.add_argument(
        "--execution-profile",
        choices=tuple(profile.value for profile in GenesisExecutionProfile),
        default=GenesisExecutionProfile.DEVELOPMENT.value,
    )
    parser.add_argument(
        "--include-occluded-vegetation-visuals",
        action="store_true",
        help="retain imported foliage shells normally omitted in development",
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


def _scheduled_camera_render(tick: int) -> bool:
    """Select exactly 30 renders for each 100 physics ticks."""
    return ((tick + 1) * OFFSCREEN_CAMERA_RATE_HZ) // PHYSICS_RATE_HZ > (
        tick * OFFSCREEN_CAMERA_RATE_HZ
    ) // PHYSICS_RATE_HZ


def _render_camera(camera: object | None) -> None:
    if camera is None:
        raise RuntimeError("BENCHMARK_OFFSCREEN_CAMERA_MISSING")
    cast(_Camera, camera).render(
        rgb=True,
        depth=False,
        segmentation=False,
        normal=False,
        force_render=True,
    )


def _timing_result(
    samples: tuple[float, ...] | list[float], measured_duration_s: float
) -> PhaseTimingResult:
    return PhaseTimingResult(
        sample_count=len(samples),
        total_duration_s=sum(samples),
        mean_duration_s=sum(samples) / len(samples),
        median_duration_s=median(samples),
        p95_duration_s=_percentile(samples, 0.95),
        measured_fraction=sum(samples) / measured_duration_s,
    )


def _phase_timing_results(
    profile: GenesisStepProfile, measured_duration_s: float
) -> dict[str, PhaseTimingResult]:
    return {
        openusd_stage: _timing_result(samples, measured_duration_s)
        for openusd_stage, samples in sorted(profile.phase_samples_s.items())
        if samples
    }


def _runner_identity() -> str:
    return " | ".join(
        part for part in (node(), machine(), processor(), platform()) if part
    )


if __name__ == "__main__":
    main()
