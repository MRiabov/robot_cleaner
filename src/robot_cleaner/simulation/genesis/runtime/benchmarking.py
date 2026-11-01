"""Genesis-only diagnostics for measuring the complete runtime step path."""

from dataclasses import dataclass, field
from time import perf_counter_ns

from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol

MECHANISM_PREPARATION_PHASE = "mechanism_preparation"
VIEWER_SCHEDULING_PHASE = "viewer_scheduling"
GENESIS_STEP_PHASE = "genesis_step"
GENESIS_STEP_WITH_VISUALIZER_PHASE = "genesis_step_with_visualizer"
STEP_BOOKKEEPING_PHASE = "step_bookkeeping"
SAFETY_SCHEDULING_PHASE = "safety_scheduling"
SAFETY_SNAPSHOT_TRANSFER_PHASE = "safety_snapshot_transfer"
SAFETY_RECONCILIATION_PHASE = "safety_reconciliation"


@dataclass(frozen=True)
class GenesisStepProfile:
    """Kept per-phase samples collected by an explicit benchmark interval."""

    phase_samples_s: dict[str, tuple[float, ...]]
    step_count: int
    safety_sample_count: int
    viewer_update_count: int


@dataclass
class GenesisStepProfiler:
    """Accumulate nanosecond phase timings only while diagnostics request it."""

    _samples_ns: dict[str, list[int]] = field(default_factory=dict)
    step_count: int = 0
    safety_sample_count: int = 0
    viewer_update_count: int = 0

    @staticmethod
    def mark() -> int:
        return perf_counter_ns()

    def sample(self, openusd_stage: str, started_ns: int) -> None:
        self._samples_ns.setdefault(openusd_stage, []).append(
            perf_counter_ns() - started_ns
        )

    def snapshot(self) -> GenesisStepProfile:
        return GenesisStepProfile(
            phase_samples_s={
                openusd_stage: tuple(sample / 1e9 for sample in samples)
                for openusd_stage, samples in self._samples_ns.items()
            },
            step_count=self.step_count,
            safety_sample_count=self.safety_sample_count,
            viewer_update_count=self.viewer_update_count,
        )


class GenesisBenchmarkDiagnostics:
    """Keep benchmark controls out of the simulator-neutral backend API."""

    show_viewer: bool
    _scene: GenesisSceneProtocol
    _step_profiler: GenesisStepProfiler | None

    def add_viewer_plugin(self, plugin: object) -> None:
        """Attach a Genesis viewer diagnostic without exposing the owned scene."""
        if not self.show_viewer:
            raise RuntimeError("GENESIS_BACKEND_VIEWER_NOT_CONFIGURED")
        self._scene.viewer.add_plugin(plugin)

    def step_for_benchmark(
        self, steps: int = 1, *, update_visualizer: bool | None = True
    ) -> None:
        """Advance the full hot path without materializing broad observations."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._step_once(update_visualizer=update_visualizer)

    def step_scene_only_for_benchmark(self, steps: int = 1) -> None:
        """Advance only Genesis for a same-scene application-overhead baseline."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._scene.step(update_visualizer=False, refresh_visualizer=False)

    def begin_step_profiling(self) -> None:
        """Enable diagnostic phase timing for the next benchmark interval."""
        if self._step_profiler is not None:
            raise RuntimeError("GENESIS_STEP_PROFILING_ALREADY_ACTIVE")
        self._step_profiler = GenesisStepProfiler()

    def finish_step_profiling(self) -> GenesisStepProfile:
        """Stop timing and return the kept measured phase samples."""
        profiler = self._step_profiler
        if profiler is None:
            raise RuntimeError("GENESIS_STEP_PROFILING_NOT_ACTIVE")
        self._step_profiler = None
        return profiler.snapshot()

    def _step_once(self, *, update_visualizer: bool | None = None) -> None:
        raise NotImplementedError
