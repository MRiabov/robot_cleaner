"""MJ-0: the MuJoCo package starts, resets, steps, and measures."""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
)
from robot_cleaner.simulation.infrastructure.rendering.appearance import (
    GLASS_OPACITY,
    MATERIAL_ALBEDO,
    material_albedo,
)
from robot_cleaner.simulation.models import ActuatorId, SensorId
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.models import (
    CONTROL_TICK_S,
    SUBSTEPS_PER_TICK,
    RobotBuildOptions,
)
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import build_robot_spec
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObjectType,
)


def test_a_spawn_accepts_an_absolute_height_below_the_origin() -> None:
    """A raised-basement terrace drops to a street level below scene zero."""
    spawn = MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=-0.047)

    assert spawn.z_m == pytest.approx(-0.047)


def test_flat_scene_resets_settles_and_steps() -> None:
    backend = build_mujoco_backend(seed=801)
    observation = backend.observe()
    assert observation.simulation_time_s == 0.0
    assert all(np.isfinite(observation.chassis_position_m))
    assert all(np.isfinite(observation.chassis_velocity))
    assert backend.substeps_per_tick == SUBSTEPS_PER_TICK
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
    stepped = backend.step(5)
    assert stepped.simulation_time_s == pytest.approx(5 * CONTROL_TICK_S)
    assert stepped.sequence_id > observation.sequence_id
    backend.close()


def test_commands_apply_targets_without_advancing_time() -> None:
    backend = build_mujoco_backend(seed=801)
    before = backend.observe().simulation_time_s
    backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=0.1,
            angular_velocity_radps=0.0,
        )
    )
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=2,
            issued_at_s=0.0,
            yaw_rad=0.1,
            elevation_rad=0.2,
            extension_m=0.3,
        )
    )
    assert backend.observe().simulation_time_s == before
    backend.close()


def test_wheel_direction_matches_the_forward_command() -> None:
    backend = build_mujoco_backend(seed=801)
    start = np.asarray(backend.observe().chassis_position_m)
    for sequence_id in range(1, 11):
        backend.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=sequence_id,
                issued_at_s=backend.clock.now_s,
                linear_velocity_mps=0.2,
                angular_velocity_radps=0.0,
            )
        )
        backend.step(10)
    moved = np.asarray(backend.observe().chassis_position_m) - start
    assert moved[0] == pytest.approx(0.2, abs=0.08)
    assert abs(moved[1]) < 0.05
    backend.close()


def test_the_anchor_holds_a_driven_chassis_where_it_stands() -> None:
    """Engaging the anchor away from the spawn must not pull the chassis back.

    The compiled weld targets the spawn pose; a chassis that turned and drove
    away was snapped back across the whole distance in two ticks.
    """
    backend = build_mujoco_backend(seed=801)
    spawn = np.asarray(backend.observe().chassis_position_m)
    for sequence_id, (linear_mps, angular_radps, duration_s) in enumerate(
        ((0.0, -0.3, 3.0), (0.2, 0.0, 5.0), (0.0, 0.0, 1.0)), start=1
    ):
        backend.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=sequence_id,
                issued_at_s=backend.clock.now_s,
                linear_velocity_mps=linear_mps,
                angular_velocity_radps=angular_radps,
            )
        )
        backend.step(round(duration_s / CONTROL_TICK_S))
    driven = np.asarray(backend.observe().chassis_position_m)
    assert np.linalg.norm(driven - spawn) > 0.5, "the drive must leave the spawn"

    backend.set_outrigger_anchor(True)
    backend.step(round(1.0 / CONTROL_TICK_S))
    held = np.asarray(backend.observe().chassis_position_m)
    assert np.linalg.norm(held - driven) < 0.002
    backend.close()


def test_repeated_reset_reproduces_the_final_pose() -> None:
    backend = build_mujoco_backend(seed=801)

    def run() -> str:
        backend.reset()
        for _ in range(40):
            backend.execute_drive(
                DriveVelocityActuatorCommand(
                    sequence_id=1,
                    issued_at_s=backend.clock.now_s,
                    linear_velocity_mps=0.05,
                    angular_velocity_radps=0.1,
                )
            )
            backend.step(1)
        return hashlib.sha256(backend.data.qpos.tobytes()).hexdigest()

    assert run() == run()
    backend.close()


def test_generated_scene_has_one_terrain_and_one_entity_per_id(
    scene_801: ResidentialSceneSpec,
) -> None:
    backend = build_mujoco_backend(scene=scene_801)
    regions = {item.semantic_id for item in scene_801.objects if item.terrain_region}
    assert regions
    geoms = {
        (backend.mechanism.geom(index).name or "")
        for index in range(backend.mechanism.ngeom)
    }
    assert not regions & geoms, "a terrain region must not become a slab geom"
    assert backend.scene_stats.terrain_region_count == len(regions)
    assert backend.scene_stats.degree_of_freedom_count >= 53
    backend.close()


def test_mast_reaches_a_window_height_target() -> None:
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_outrigger_anchor(True)
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=0.35,
            extension_m=2.4,
        )
    )
    # 2.4 m of telescope at 0.6 m/s takes 4 s, and elevation 0.275 rad at
    # 0.2 rad/s takes 1.4 s, so the pose is reached on the extension's clock.
    observation = backend.step(460)
    assert backend.mast_setpoint_reached()
    assert observation.joint_positions[ActuatorId.MAST_EXTENSION] == pytest.approx(
        2.4, abs=0.12
    )
    head = backend.data.xpos[backend.binding.cleaning_head_body_id]
    assert head[2] > 3.0
    assert abs(observation.chassis_position_m[2] - 0.16) < 0.10
    backend.close()


def test_a_mast_pose_command_is_reached_at_the_axis_rate() -> None:
    """A position command is a setpoint the joints walk to, not a displacement."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    started = backend.mast_setpoint()[1]
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=0.5,
            extension_m=0.0,
        )
    )
    # A command advances no time, so installing it moves nothing.
    assert backend.mast_setpoint()[1] == pytest.approx(started, abs=1.0e-9)
    backend.step(10)
    # Ten ticks at 0.20 rad/s is 0.020 rad, not the 0.425 rad to the target.
    assert backend.mast_setpoint()[1] == pytest.approx(started + 0.020, abs=0.002)
    assert not backend.mast_setpoint_reached()
    backend.step(220)
    assert backend.mast_setpoint_reached()
    assert backend.observe().joint_positions[ActuatorId.MAST_ELEVATION] == (
        pytest.approx(0.5, abs=0.03)
    )
    backend.close()


def test_the_mast_pose_setup_action_walks_instead_of_jacking_the_mast_up() -> None:
    """Entering mast operation moves at 0.6 m/s, not in one control tick."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_mast_pose(extension_m=0.8, elevation_rad=0.30)
    # Installing the setup target moves nothing by itself.
    assert backend.observe().joint_positions[ActuatorId.MAST_EXTENSION] == (
        pytest.approx(0.0, abs=0.01)
    )
    observation = backend.step(10)
    assert observation.joint_positions[ActuatorId.MAST_EXTENSION] < 0.08
    assert not backend.mast_setpoint_reached()
    # Arrival is measured (runtime ADR 04), so the loaded servo settles after
    # the setpoint's own ramp has finished.
    backend.step(210)
    assert backend.mast_setpoint_reached()
    assert backend.observe().joint_positions[ActuatorId.MAST_EXTENSION] == (
        pytest.approx(0.8, abs=0.05)
    )
    backend.close()


def test_a_deployed_outrigger_locks_under_a_support_load() -> None:
    """Simulation ADR 09: the deployed leg is a strut, not a loaded servo."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.0),
    )
    lock_ids = backend.outrigger_lock.equality_ids
    assert not any(bool(backend.data.eq_active[index]) for index in lock_ids)
    backend.set_outrigger_anchor(True)
    backend.set_stabilizers(0.3)
    backend.step(200)
    assert all(bool(backend.data.eq_active[index]) for index in lock_ids)
    held_m = backend.observe().joint_positions[ActuatorId.STABILIZER_LEFT]
    assert held_m >= 0.24

    # Load the mast at a working pose. The deployed leg's servo ceiling cannot
    # carry this; the lock must, and the foot contact must still read the load.
    backend.set_mast_pose(extension_m=1.6, elevation_rad=0.5)
    observations = backend.step(600)
    loaded_m = observations.joint_positions[ActuatorId.STABILIZER_LEFT]
    left_load_n, right_load_n = backend.support_loads_n()
    assert loaded_m == pytest.approx(held_m, abs=0.002)
    assert left_load_n >= 50.0
    assert right_load_n >= 50.0

    backend.set_stabilizers(0.0)
    assert not any(bool(backend.data.eq_active[index]) for index in lock_ids)
    backend.close()


def test_the_chassis_imu_measures_the_chassis_tilt() -> None:
    """Hardware ADR 17: the tilt is the measured gravity direction, not a pose."""
    for pitch_rad, roll_rad in ((0.05, 0.0), (0.0, 0.04), (0.03, -0.02)):
        backend = build_mujoco_backend(
            seed=801,
            spawn=MuJoCoSpawn(
                x_m=0.0,
                y_m=0.0,
                z_m=0.16,
                pitch_rad=pitch_rad,
                roll_rad=roll_rad,
            ),
        )
        # A jig, not the mast-entry anchor: the compiled weld targets the spawn
        # pose, so activating it directly holds the declared tilt the settled
        # reset levelled out. `set_outrigger_anchor` would hold the level pose.
        anchor_id = backend.mechanism.equality("outrigger_anchor").id
        backend.data.eq_active[anchor_id] = 1
        backend.step(200)
        tilt = backend.observe().chassis_tilt
        assert tilt is not None
        assert tilt.pitch_rad == pytest.approx(pitch_rad, abs=5.0e-3)
        assert tilt.roll_rad == pytest.approx(roll_rad, abs=5.0e-3)
        assert tilt.observed_at_s == pytest.approx(backend.clock.now_s)
        backend.close()


def test_the_elevation_stop_holds_against_an_overturning_load() -> None:
    """The stroke end supports the mast; a sustained moment cannot pass it."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_outrigger_anchor(True)
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=1.047,
            extension_m=0.0,
        )
    )
    backend.step(200)
    dof = int(backend.mechanism.joint("mast_elevation").dofadr[0])
    peak = 0.0
    for _ in range(500):
        backend.data.qfrc_applied[dof] = 200.0
        peak = max(peak, backend.step(1).joint_positions[ActuatorId.MAST_ELEVATION])
    backend.data.qfrc_applied[dof] = 0.0
    assert peak == pytest.approx(1.047, abs=0.05)
    backend.close()


def test_the_lower_elevation_stop_holds_against_an_upright_moment() -> None:
    """ADR 15: the bottom of the band is structural, not a soft joint default."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_outrigger_anchor(True)
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=0.18,
            extension_m=0.0,
        )
    )
    backend.step(200)
    dof = int(backend.mechanism.joint("mast_elevation").dofadr[0])
    lowest = 1.0
    for _ in range(500):
        backend.data.qfrc_applied[dof] = -200.0
        lowest = min(lowest, backend.step(1).joint_positions[ActuatorId.MAST_ELEVATION])
    backend.data.qfrc_applied[dof] = 0.0
    assert lowest == pytest.approx(0.18, abs=0.05)
    backend.close()


def test_a_zero_mast_velocity_holds_the_commanded_pose() -> None:
    """A held mast velocity command keeps the commanded pose instead of following the sag."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_mast_pose(extension_m=0.8, elevation_rad=0.30)
    backend.step(200)
    held = backend.observe().joint_positions
    for sequence_id in range(1, 501):
        backend.execute_mast_velocity(
            MastVelocityActuatorCommand(
                sequence_id=sequence_id,
                issued_at_s=backend.clock.now_s,
                yaw_velocity_radps=0.0,
                elevation_velocity_radps=0.0,
                extension_velocity_mps=0.0,
            )
        )
        backend.step(1)
    after = backend.observe().joint_positions
    assert after[ActuatorId.MAST_ELEVATION] == pytest.approx(
        held[ActuatorId.MAST_ELEVATION], abs=0.02
    )
    assert after[ActuatorId.MAST_EXTENSION] == pytest.approx(
        held[ActuatorId.MAST_EXTENSION], abs=0.02
    )
    backend.close()


def test_the_brush_tips_lie_on_the_quarter_cylinder() -> None:
    """Hardware ADR 12: tips at 0.127 m about one centre, tufts on both sides."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    samples = backend._tuft_samples()  # noqa: SLF001 - measures the built bed
    assert len(samples) == 40
    head = backend.binding.cleaning_head_body_id
    rotation = np.asarray(backend.data.xmat[head], dtype=float).reshape(3, 3)
    centre = np.asarray(backend.data.xpos[head], dtype=float) + rotation[:, 0] * (
        0.10 - 0.127
    )
    curved = 0
    ends = 0
    for position, _ in samples:
        local = rotation.T @ (np.asarray(position) - centre)
        radial = float(np.hypot(local[0], local[2]))
        if abs(float(local[1])) > 0.19:
            # An end tuft stands on the end face and leans at the pane.
            ends += 1
            assert abs(float(local[1])) == pytest.approx(0.2040, abs=1.0e-3)
            assert 0.1000 <= radial <= 0.1200
        else:
            curved += 1
            assert abs(float(local[1])) <= 0.18 + 1.0e-9
            assert radial == pytest.approx(0.121, abs=1.0e-3)
    assert (curved, ends) == (30, 10)
    assert backend.engaged_tip_count() == 0
    assert backend.contact_center_world_frame() == pytest.approx(
        backend.brush_center_world_frame()
    )
    backend.close()


def test_every_tuft_carries_its_declared_mass() -> None:
    """Hardware-definition ADR 10: the hard tip pair holds only for a 5 g tuft.

    The compiler otherwise takes the mass from the contact sphere, 0.9 g, and
    the lighter tuft bounces into the glass instead of resting on it.
    """
    model = build_robot_spec(RobotBuildOptions()).spec.compile()
    masses = [
        float(model.body_mass[body])
        for body in range(model.nbody)
        if (model.body(body).name or "").startswith("tuft_")
    ]
    assert len(masses) == 40
    assert masses == pytest.approx([0.005] * 40)


def test_the_visible_brush_is_a_carrier_and_a_cluster_per_tuft() -> None:
    """ADR 10: the carrier is solid and every sliding tuft draws its bristles."""
    mujoco = native_mujoco()
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    model = backend.mechanism
    names = {
        mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, index): index
        for index in range(model.ngeom)
    }

    carrier = names["brush_carrier"]
    assert model.geom_type[carrier] == mujoco.mjtGeom.mjGEOM_MESH
    assert model.geom_group[carrier] == 1
    # The carrier is the head's rigid contact; no hidden box stands in for it.
    assert model.geom_contype[carrier] != 0
    # An inward-wound mesh is culled and the head shows through it instead.
    mesh = int(model.geom_dataid[carrier])
    vertex_adr = int(model.mesh_vertadr[mesh])
    vertices = model.mesh_vert[vertex_adr : vertex_adr + int(model.mesh_vertnum[mesh])]
    face_adr = int(model.mesh_faceadr[mesh])
    faces = model.mesh_face[face_adr : face_adr + int(model.mesh_facenum[mesh])]
    volume = sum(
        float(np.dot(vertices[a], np.cross(vertices[b], vertices[c])))
        for a, b, c in faces
    )
    assert volume > 0.0

    bristles = {
        name: index
        for name, index in names.items()
        if name is not None and name.startswith("bristle_")
    }
    assert len(bristles) == 40
    for geom in bristles.values():
        assert model.geom_type[geom] == mujoco.mjtGeom.mjGEOM_MESH
        assert model.geom_group[geom] == 1
        assert model.geom_contype[geom] == 0
        mesh = int(model.geom_dataid[geom])
        assert int(model.mesh_vertnum[mesh]) >= 16
        # The cluster rides the tuft's own slide, so it retracts when it compresses.
        body = int(model.geom_bodyid[geom])
        assert int(model.body_jntnum[body]) == 1
        joint = int(model.body_jntadr[body])
        assert model.jnt_type[joint] == mujoco.mjtJoint.mjJNT_SLIDE

    head = backend.binding.cleaning_head_body_id
    visible = sorted(
        drawn
        for index in range(model.ngeom)
        if model.geom_bodyid[index] == head and model.geom_group[index] < 3
        for drawn in (mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, index),)
    )
    assert visible == ["brush_carrier"]
    backend.close()


def test_the_carrier_stands_one_bristle_length_behind_the_tip_envelope() -> None:
    """Cleaning ADR 06: a pane at first contact is 0.0762 m from the carrier."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    head = backend.binding.cleaning_head_body_id
    rotation = np.asarray(backend.data.xmat[head], dtype=float).reshape(3, 3)
    face = rotation[:, 0]
    tip = np.asarray(backend.data.xpos[head], dtype=float) + face * 0.10
    carrier = backend.brush_carrier_pose()

    point, clearance = carrier.closest_point_to_plane(
        (float(tip[0]), float(tip[1]), float(tip[2])),
        (float(-face[0]), float(-face[1]), float(-face[2])),
    )

    assert clearance == pytest.approx(0.0762, abs=1.0e-6)
    assert float((np.asarray(point) - tip) @ face) == pytest.approx(-0.0762, abs=1e-6)
    backend.close()


def test_the_snapshot_reports_the_mast_joint_efforts() -> None:
    """The contact channel needs effort; a held boom carries its own weight."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(
            x_m=0.0,
            y_m=0.0,
            z_m=0.16,
            stabilizer_m=0.3,
            mast_elevation_rad=0.4,
            mast_extension_m=1.0,
        ),
    )
    backend.step(200)

    efforts = backend.observe().joint_efforts

    assert set(efforts) >= {
        ActuatorId.MAST_YAW,
        ActuatorId.MAST_ELEVATION,
        ActuatorId.MAST_EXTENSION,
    }
    assert abs(efforts[ActuatorId.MAST_ELEVATION]) > 1.0
    backend.close()


def test_scene_appearance_comes_from_the_declared_material(
    scene_801: ResidentialSceneSpec,
) -> None:
    """A timber panel is not glass because "PANE" sits inside "PANEL"."""
    backend = build_mujoco_backend(scene=scene_801)
    mechanism = backend.mechanism

    def appearance(semantic_id: str) -> tuple[float, ...]:
        return tuple(float(channel) for channel in mechanism.geom(semantic_id).rgba)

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
    backend.close()


def test_the_mast_spends_the_tip_section_before_the_section_below_it() -> None:
    """ADR 11: the simulated telescope extends sequentially, lightest first."""
    backend = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    backend.set_outrigger_anchor(True)
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            yaw_rad=0.0,
            elevation_rad=0.35,
            extension_m=1.6,
        )
    )
    observation = backend.step(320)
    assert backend.mast_setpoint_reached()
    addresses = backend.binding.joints[ActuatorId.MAST_EXTENSION].qpos_addresses
    sections = [float(backend.data.qpos[address]) for address in addresses]

    # Base first: the tip section is fully out, the next one is part way, and
    # the two outer sections have not moved.
    assert sections[3] == pytest.approx(1.25, abs=0.02)
    assert sections[2] == pytest.approx(0.35, abs=0.05)
    assert sections[0] == pytest.approx(0.0, abs=0.02)
    assert sections[1] == pytest.approx(0.0, abs=0.02)
    # The semantic extension stays the sum of the joints.
    assert observation.joint_positions[ActuatorId.MAST_EXTENSION] == pytest.approx(
        1.6, abs=0.10
    )
    backend.close()


def test_scene_box_orientation_matches_the_declared_transform() -> None:
    """A pitched, yawed box keeps the scene's rotation in the simulator.

    The opposite row is placed with a 180 degree yaw and is still pitched, so it
    is the case where an Euler-order mismatch flips a roof instead of merely
    turning a symmetric member.
    """
    scene = ResidentialSceneGenerator().generate(435486148, "tralee-bungalow-estate")
    backend = build_mujoco_backend(scene=scene)
    item = next(
        item
        for item in scene.objects
        if item.semantic_id == "context.property.opposite-row.1.house.roof.east"
    )
    geom = backend.mechanism.geom(item.semantic_id)
    expected = np.asarray(item.geometry.shared_geometry.transform.rotation_matrix)
    actual = np.asarray(backend.data.geom_xmat[geom.id]).reshape(3, 3)

    assert np.allclose(actual, expected, atol=1e-6)
    backend.close()
