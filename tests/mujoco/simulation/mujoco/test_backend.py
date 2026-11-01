"""MJ-0: the MuJoCo package starts, resets, steps, and measures."""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
)
from robot_cleaner.simulation.infrastructure.rendering.appearance import (
    GLASS_OPACITY,
    MATERIAL_ALBEDO,
    material_albedo,
)
from robot_cleaner.simulation.models import ActuatorId, SensorId
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoSpawn,
    build_mujoco_environment,
)
from robot_cleaner.simulation.mujoco.models import (
    CONTROL_TICK_S,
    SUBSTEPS_PER_TICK,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObjectType,
)


def test_flat_scene_resets_settles_and_steps() -> None:
    environment = build_mujoco_environment(seed=801)
    observation = environment.observe()
    assert observation.simulation_time_s == 0.0
    assert all(np.isfinite(observation.chassis_position_m))
    assert all(np.isfinite(observation.chassis_velocity))
    assert environment.substeps_per_tick == SUBSTEPS_PER_TICK
    wheel_contacts = [
        observation.contacts[sensor]
        for sensor in (
            SensorId.WHEEL_FRONT_LEFT_CONTACT,
            SensorId.WHEEL_FRONT_RIGHT_CONTACT,
            SensorId.WHEEL_REAR_LEFT_CONTACT,
            SensorId.WHEEL_REAR_RIGHT_CONTACT,
        )
    ]
    assert sum(wheel_contacts) >= 3
    stepped = environment.step(5)
    assert stepped.simulation_time_s == pytest.approx(5 * CONTROL_TICK_S)
    assert stepped.sequence_id > observation.sequence_id
    environment.close()


def test_commands_apply_targets_without_advancing_time() -> None:
    environment = build_mujoco_environment(seed=801)
    before = environment.observe().simulation_time_s
    environment.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=0.1,
            angular_velocity_radps=0.0,
        )
    )
    environment.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=2,
            issued_at_s=0.0,
            yaw_rad=0.1,
            elevation_rad=0.2,
            extension_m=0.3,
        )
    )
    assert environment.observe().simulation_time_s == before
    environment.close()


def test_wheel_direction_matches_the_forward_command() -> None:
    environment = build_mujoco_environment(seed=801)
    start = np.asarray(environment.observe().chassis_position_m)
    for sequence_id in range(1, 11):
        environment.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=sequence_id,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.2,
                angular_velocity_radps=0.0,
            )
        )
        environment.step(10)
    moved = np.asarray(environment.observe().chassis_position_m) - start
    assert moved[0] == pytest.approx(0.2, abs=0.08)
    assert abs(moved[1]) < 0.05
    environment.close()


def test_repeated_reset_reproduces_the_final_pose() -> None:
    environment = build_mujoco_environment(seed=801)

    def run() -> str:
        environment.reset()
        for _ in range(40):
            environment.execute_drive(
                DriveVelocityActuatorCommand(
                    sequence_id=1,
                    issued_at_s=environment.clock.now_s,
                    linear_velocity_mps=0.05,
                    angular_velocity_radps=0.1,
                )
            )
            environment.step(1)
        return hashlib.sha256(environment.data.qpos.tobytes()).hexdigest()

    assert run() == run()
    environment.close()


def test_generated_scene_has_one_terrain_and_one_entity_per_id(
    scene_801: ResidentialSceneSpec,
) -> None:
    environment = build_mujoco_environment(scene=scene_801)
    regions = {item.semantic_id for item in scene_801.objects if item.terrain_region}
    assert regions
    geoms = {
        (environment.mj_model.geom(index).name or "")
        for index in range(environment.mj_model.ngeom)
    }
    assert not regions & geoms, "a terrain region must not become a slab geom"
    assert environment.scene_stats.terrain_region_count == len(regions)
    assert environment.scene_stats.degree_of_freedom_count >= 53
    environment.close()


def test_mast_reaches_a_window_height_target() -> None:
    environment = build_mujoco_environment(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    environment.set_outrigger_anchor(True)
    environment.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=0.35,
            extension_m=2.4,
        )
    )
    observation = environment.step(200)
    assert observation.joint_positions[ActuatorId.MAST_EXTENSION] == pytest.approx(
        2.4, abs=0.12
    )
    head = environment.data.xpos[environment.binding.cleaning_head_body_id]
    assert head[2] > 3.0
    assert abs(observation.chassis_position_m[2] - 0.16) < 0.10
    environment.close()


def test_scene_appearance_comes_from_the_declared_material(
    scene_801: ResidentialSceneSpec,
) -> None:
    """A timber panel is not glass because "PANE" sits inside "PANEL"."""
    environment = build_mujoco_environment(scene=scene_801)
    model = environment.mj_model

    def appearance(semantic_id: str) -> tuple[float, ...]:
        return tuple(float(channel) for channel in model.geom(semantic_id).rgba)

    glass = next(
        item
        for item in scene_801.objects
        if item.material is MountingSurfaceMaterial.GLASS
        and not item.semantic_id.startswith("house.door")
    )
    panel = next(
        item
        for item in scene_801.objects
        if "panel" in item.semantic_id
        and item.material is MountingSurfaceMaterial.TIMBER
    )
    skipped = next(
        item
        for item in scene_801.objects
        if item.interaction_role is InteractionRole.KINEMATIC_VISUAL
        and item.material is not None
        and item.scene_object_type is not SceneObjectType.PANE_SOILING
    )

    assert appearance(glass.semantic_id) == pytest.approx(
        (*MATERIAL_ALBEDO[MountingSurfaceMaterial.GLASS], GLASS_OPACITY)
    )
    assert appearance(panel.semantic_id) == pytest.approx(
        (*MATERIAL_ALBEDO[MountingSurfaceMaterial.TIMBER], 1.0)
    )
    assert appearance(skipped.semantic_id) == pytest.approx(
        (*material_albedo(skipped.material), 1.0)
    )
    environment.close()
