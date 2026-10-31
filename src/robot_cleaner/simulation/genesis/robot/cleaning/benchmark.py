"""Focused CPU and resident-memory benchmark for the two R4 capability modes."""

from dataclasses import dataclass
from platform import machine, node, platform, processor
from resource import RUSAGE_SELF, getrusage
from statistics import median
from time import perf_counter_ns

from robot_cleaner.simulation.genesis.robot.cleaning.contact import (
    GenesisBrushContactEvaluator,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushCapabilityMode,
    BrushParameters,
)

MIB_IN_KIB = 1024.0


@dataclass(frozen=True)
class BrushBenchmarkResult:
    """One fresh-process, post-warm-up stepping measurement."""

    capability_mode: BrushCapabilityMode
    runner_identity: str
    steps: int
    warmup_steps: int
    median_step_time_s: float
    raw_step_times_s: tuple[float, ...]
    peak_rss_mib: float
    process_baseline_peak_rss_mib: float
    scene_peak_rss_increment_mib: float
    particle_count: int


@dataclass(frozen=True)
class BrushBenchmarkComparison:
    """Paired otherwise-identical R4 benchmark results."""

    visual_only: BrushBenchmarkResult
    soft_contact: BrushBenchmarkResult
    maximum_soft_step_time_s: float = 0.030
    maximum_added_peak_rss_mib: float = 128.0

    @property
    def median_step_time_ratio(self) -> float:
        return (
            self.soft_contact.median_step_time_s / self.visual_only.median_step_time_s
        )

    @property
    def added_peak_rss_mib(self) -> float:
        return (
            self.soft_contact.scene_peak_rss_increment_mib
            - self.visual_only.scene_peak_rss_increment_mib
        )

    @property
    def passes(self) -> bool:
        return (
            self.visual_only.steps == self.soft_contact.steps == 1000
            and self.visual_only.warmup_steps == self.soft_contact.warmup_steps
            and self.visual_only.runner_identity == self.soft_contact.runner_identity
            and self.visual_only.particle_count == 0
            and 0 < self.soft_contact.particle_count <= 500
            and self.soft_contact.median_step_time_s <= self.maximum_soft_step_time_s
            and self.added_peak_rss_mib <= self.maximum_added_peak_rss_mib
        )


def benchmark_brush_mode(
    capability_mode: BrushCapabilityMode,
    parameters: BrushParameters | None = None,
    *,
    steps: int = 1000,
    warmup_steps: int = 100,
) -> BrushBenchmarkResult:
    """Measure one mode; invoke in a fresh process for comparable peak RSS."""
    if steps <= 0 or warmup_steps <= 0:
        raise ValueError("benchmark and warm-up step counts must be positive")
    selected = parameters or BrushParameters()
    baseline_peak_rss_mib = _peak_rss_mib()
    evaluator = GenesisBrushContactEvaluator(selected, capability_mode=capability_mode)
    try:
        evaluator.step_benchmark(warmup_steps)
        samples_ns: list[int] = []
        for _ in range(steps):
            started_ns = perf_counter_ns()
            evaluator.step_benchmark(1)
            samples_ns.append(perf_counter_ns() - started_ns)
        peak_rss_mib = _peak_rss_mib()
        times_s = tuple(value / 1_000_000_000.0 for value in samples_ns)
        return BrushBenchmarkResult(
            capability_mode=capability_mode,
            runner_identity=_runner_identity(),
            steps=steps,
            warmup_steps=warmup_steps,
            median_step_time_s=median(times_s),
            raw_step_times_s=times_s,
            peak_rss_mib=peak_rss_mib,
            process_baseline_peak_rss_mib=baseline_peak_rss_mib,
            scene_peak_rss_increment_mib=max(0.0, peak_rss_mib - baseline_peak_rss_mib),
            particle_count=evaluator.particle_count,
        )
    finally:
        evaluator.close()


def _peak_rss_mib() -> float:
    # Linux reports ru_maxrss in KiB; R4's named CPU/EGL runner is Linux.
    return getrusage(RUSAGE_SELF).ru_maxrss / MIB_IN_KIB


def _runner_identity() -> str:
    return " | ".join(
        part for part in (node(), machine(), processor(), platform()) if part
    )
