"""Constant-work Genesis stepping with optional development diagnostics."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from robot_cleaner.simulation.genesis.runtime.benchmarking import (
    GENESIS_STEP_STAGE,
    GENESIS_STEP_WITH_VISUALIZER_STAGE,
    MECHANISM_PREPARATION_STAGE,
    SAFETY_RECONCILIATION_STAGE,
    SAFETY_SCHEDULING_STAGE,
    SAFETY_STATE_TRANSFER_STAGE,
    STEP_BOOKKEEPING_STAGE,
    VIEWER_SCHEDULING_STAGE,
    GenesisStepProfiler,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    ElasticSafetySampleScheduler,
)
from robot_cleaner.simulation.genesis.runtime.types import GenesisSimulationClock
from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    ManualViewerUpdateScheduler,
)
from robot_cleaner.simulation.robot.elastic_mast import RuntimeElasticMastObservation

if TYPE_CHECKING:
    from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
        GenesisMechanismObservation,
        GenesisRuntimeMechanisms,
    )


class _PrebuiltAssembly(Protocol):
    reset_settle_time_s: float


class GenesisStepLoop:
    """Own the high-rate step order while leaving fault policy to the adapter."""

    time_step_s: float
    manual_viewer_controls: bool
    prebuilt_assembly: _PrebuiltAssembly | None
    clock: GenesisSimulationClock
    _scene: GenesisSceneProtocol
    _mechanisms: GenesisRuntimeMechanisms
    _mechanism_observation_cache: GenesisMechanismObservation | None
    _observation_cache: object | None
    _sequence_id: int
    _viewer_update_scheduler: ManualViewerUpdateScheduler
    _safety_sample_scheduler: ElasticSafetySampleScheduler
    _step_profiler: GenesisStepProfiler | None

    def _step_once(self, *, update_visualizer: bool | None = None) -> None:
        profiler = self._step_profiler
        self._observation_cache = None
        self._mechanism_observation_cache = None

        started_ns = profiler.mark() if profiler is not None else 0
        self._mechanisms.prepare_step(simulation_time_s=self.clock.now_s)
        if profiler is not None:
            profiler.record(MECHANISM_PREPARATION_STAGE, started_ns)

        started_ns = profiler.mark() if profiler is not None else 0
        should_update_viewer = self._viewer_update_scheduler.resolve(update_visualizer)
        if profiler is not None:
            profiler.record(VIEWER_SCHEDULING_STAGE, started_ns)
            profiler.viewer_update_count += int(should_update_viewer)

        started_ns = profiler.mark() if profiler is not None else 0
        if should_update_viewer:
            self._scene.step(refresh_visualizer=not self.manual_viewer_controls)
            scene_stage = GENESIS_STEP_WITH_VISUALIZER_STAGE
        else:
            self._scene.step(update_visualizer=False, refresh_visualizer=False)
            scene_stage = GENESIS_STEP_STAGE
        if profiler is not None:
            profiler.record(scene_stage, started_ns)

        started_ns = profiler.mark() if profiler is not None else 0
        self.clock.advanced()
        self._sequence_id += 1
        self._capture_recording_frame_if_due()
        if profiler is not None:
            profiler.record(STEP_BOOKKEEPING_STAGE, started_ns)

        started_ns = profiler.mark() if profiler is not None else 0
        should_sample_safety = self._safety_sample_scheduler.take_sample()
        if profiler is not None:
            profiler.record(SAFETY_SCHEDULING_STAGE, started_ns)
            profiler.step_count += 1
        if not should_sample_safety:
            return

        started_ns = profiler.mark() if profiler is not None else 0
        mechanism_observation = self._mechanisms.observe_state(
            simulation_time_s=self.clock.now_s
        )
        self._mechanism_observation_cache = mechanism_observation
        if profiler is not None:
            profiler.record(SAFETY_STATE_TRANSFER_STAGE, started_ns)
            profiler.safety_sample_count += 1

        started_ns = profiler.mark() if profiler is not None else 0
        self._reconcile_elastic_mast(
            mechanism_observation.elastic_mast,
            sample_period_s=self._safety_sample_scheduler.sample_period_s,
        )
        if profiler is not None:
            profiler.record(SAFETY_RECONCILIATION_STAGE, started_ns)

    def _mechanism_observation(self) -> GenesisMechanismObservation:
        if self._mechanism_observation_cache is None:
            self._mechanism_observation_cache = self._mechanisms.observe_state(
                simulation_time_s=self.clock.now_s
            )
        return self._mechanism_observation_cache

    def _capture_recording_frame_if_due(self) -> None:
        """Run the adapter's explicitly lower-cadence evidence capture hook."""
        raise NotImplementedError

    def _settle_reset_fixture(self) -> None:
        """Settle reset at full diagnostic rate before episode time starts."""
        settle_time_s = self._mechanisms.articulation_parameters.settle_time_s
        if self.prebuilt_assembly is not None:
            settle_time_s = max(
                settle_time_s,
                self.prebuilt_assembly.reset_settle_time_s,
            )
        settle_steps = round(settle_time_s / self.time_step_s)
        for _ in range(settle_steps):
            self._mechanisms.prepare_step(simulation_time_s=self.clock.now_s)
            self._scene.step()
            mechanism_observation = self._mechanisms.observe_state(
                simulation_time_s=self.clock.now_s
            )
            self._mechanism_observation_cache = mechanism_observation
            self._reconcile_elastic_mast(
                mechanism_observation.elastic_mast,
                sample_period_s=self.time_step_s,
            )

    def _reconcile_elastic_mast(
        self,
        observation: RuntimeElasticMastObservation,
        *,
        sample_period_s: float,
    ) -> None:
        raise NotImplementedError
