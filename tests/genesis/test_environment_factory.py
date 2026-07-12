"""Genesis integration coverage for the current M8-to-M9 factory handoff."""

import pytest

from robot_cleaner.domain.commands import WaterSetCommand
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.factory import (
    EnvironmentFactoryRequest,
    EnvironmentRevisionBundle,
    EnvironmentStepRequest,
    RegisteredEnvironmentFactory,
)
from robot_cleaner.simulation.genesis import GenesisEnvironmentBuilder

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


def test_factory_materializes_current_m8_scene_with_robot_and_neutral_lifecycle() -> (
    None
):
    """A registered M8 manifest reaches Genesis without policy Genesis imports."""
    scene = ResidentialSceneGenerator().generate(303, "tralee-reference-09")
    request = EnvironmentFactoryRequest(
        request_id="m8-tralee-09",
        seed=scene.seed,
        scene_manifest=scene,
        revisions=EnvironmentRevisionBundle(
            generator_revision=scene.generator_revision,
            asset_catalog_revision=scene.asset_catalog_revision,
            renderer_revision="m8-genesis-rasterizer-v1",
            terrain_revision="m8-heightfield-v1",
            backend_revision="genesis-1.2.2-cpu",
            sensor_rig_revision="m9-pending-obs-1",
            robot_revision="m3-robot-urdf-v1",
            task_revision="m8-task-geometry-v1",
        ),
    )
    factory = RegisteredEnvironmentFactory(
        registered_scenes=(scene,),
        supported_revisions=(request.revisions,),
        adapter_builder=GenesisEnvironmentBuilder(),
    )
    environment = factory.create(request)

    try:
        reset = environment.reset()
        stepped = environment.step(EnvironmentStepRequest(step_count=1))
        command = environment.execute(
            WaterSetCommand(sequence_id=1, issued_at_s=0.0, enabled=True)
        )
        assert reset.observation.sequence_id == 0
        assert stepped.observation.simulation_time_s == pytest.approx(0.01)
        assert command.observation.observation.water_enabled
        assert command.observation.scene_digest == request.scene_digest
    finally:
        environment.close()
