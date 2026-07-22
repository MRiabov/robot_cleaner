"""Simulator-neutral support fixture for residential grammar tests."""

from robot_cleaner.scene.model.residential.environment import (
    HeightFieldTerrain,
    ResidentialGenerationProfile,
    ResidentialSceneSpec,
    ResidentialTerrainProfile,
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.scene.model.residential.topology import ResidentialSiteTopology
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
    SceneSupportCompiler,
)
from robot_cleaner.simulation.environment.residential.generation.site.vegetation import (
    tree_assembly_id,
    tree_assembly_lifts,
)


def compile_test_support(
    profile: ResidentialTerrainProfile, objects: tuple[SceneObject, ...]
) -> tuple[HeightFieldTerrain, tuple[SceneObject, ...]]:
    """Supply a bounded flat field where a test does not exercise Genesis terrain."""
    del profile
    terrain = HeightFieldTerrain(
        semantic_id="terrain.site.heightfield",
        origin_x_m=-64.0,
        origin_y_m=-64.0,
        horizontal_scale_m=128.0,
        vertical_scale_m=0.005,
        height_samples=((0, 0), (0, 0)),
    )
    shifts = tree_assembly_lifts(objects, terrain.height_at_m)
    grounded = []
    for item in objects:
        tree_id = tree_assembly_id(item.semantic_id, shifts)
        if tree_id is not None:
            lift_m = shifts[tree_id]
        elif (
            item.kind in {SceneObjectKind.HEDGE, SceneObjectKind.SHRUB}
            and "wall-mounted" not in item.tags
        ):
            lift_m = -item.geometry.world_bounds.minimum.z_m
        else:
            grounded.append(item)
            continue
        grounded.append(
            item.model_copy(
                update={
                    "geometry": item.geometry.model_copy(
                        update={"center_z_m": item.geometry.center_z_m + lift_m}
                    )
                }
            )
        )
    return terrain, tuple(grounded)


def generate_residential_scene(
    seed: int,
    profile_id: str | ResidentialGenerationProfile,
    *,
    frontage_grade_deg: float | None = None,
    topology_override: ResidentialSiteTopology | None = None,
    support_compiler: SceneSupportCompiler = compile_test_support,
    require_executable_front_route: bool = False,
) -> ResidentialSceneSpec:
    """Generate grammar output against an explicit test-owned support field."""
    return ResidentialSceneGenerator().generate(
        seed,
        profile_id,
        frontage_grade_deg=frontage_grade_deg,
        topology_override=topology_override,
        support_compiler=support_compiler,
        require_executable_front_route=require_executable_front_route,
    )
