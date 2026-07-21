"""Genesis-only diagnostics for measuring the complete runtime step path."""

from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol


class GenesisBenchmarkDiagnostics:
    """Keep benchmark controls out of the simulator-neutral environment API."""

    show_viewer: bool
    _scene: GenesisSceneProtocol

    def add_viewer_plugin(self, plugin: object) -> None:
        """Attach a Genesis viewer diagnostic without exposing the owned scene."""
        if not self.show_viewer:
            raise RuntimeError("GENESIS_ENVIRONMENT_VIEWER_NOT_CONFIGURED")
        self._scene.viewer.add_plugin(plugin)

    def step_for_benchmark(
        self, steps: int = 1, *, update_visualizer: bool | None = True
    ) -> None:
        """Advance the full hot path without materializing broad observations."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        for _ in range(steps):
            self._step_once(update_visualizer=update_visualizer)

    def _step_once(self, *, update_visualizer: bool | None = None) -> None:
        raise NotImplementedError
