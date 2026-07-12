"""Genesis implementation of the neutral M9 environment-adapter builder."""

from dataclasses import dataclass

from robot_cleaner.simulation.factory import EnvironmentFactoryRequest
from robot_cleaner.simulation.genesis.environment import GenesisEnvironment


@dataclass(frozen=True)
class GenesisEnvironmentBuilder:
    """Materialize the request's M8 scene and M3 robot in one Genesis world."""

    time_step_s: float = 0.01

    def build(self, request: EnvironmentFactoryRequest) -> GenesisEnvironment:
        """Create an environment using only factory-provenance inputs."""
        return GenesisEnvironment(
            seed=request.seed,
            time_step_s=self.time_step_s,
            scene_manifest=request.scene_manifest,
        )
