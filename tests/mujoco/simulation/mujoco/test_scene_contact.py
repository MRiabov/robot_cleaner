"""The scene must collide with the robot instead of letting it pass through."""

from __future__ import annotations

from collections.abc import Sequence
from math import cos, sin
from typing import Protocol

import numpy as np
import pytest

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (
    prepare_window_cleaning,
)
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    MastPositionActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.scene.infrastructure.materials import (
    P0_SCENE_PHYSICS,
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

WINDOW_ID = "house.window.front.centre-east"
# The planter beside the front elevation blocks the left outrigger at 0.4 m.
STANDOFF_M = 0.2


def test_the_material_table_declares_no_solver_softness() -> None:
    """The scene table carries friction and density, not the solver's contact pair."""
    material = P0_SCENE_PHYSICS.for_material(MountingSurfaceMaterial.GLASS)
    assert not hasattr(material, "contact_solref")
    assert not hasattr(material, "contact_solimp")


def test_static_scene_geoms_keep_the_solver_default_contact(
    scene_801: ResidentialSceneSpec,
) -> None:
    """No static scene box may carry a direct-form contact pair."""
    backend = build_mujoco_backend(scene=scene_801, seed=801)
    try:
        model: _Mechanism = backend.mechanism
        static = [geom for geom in range(model.ngeom) if model.geom_contype[geom] & 2]
        assert len(static) > 0
        for geom in static:
            assert list(model.geom_solref[geom]) == pytest.approx([0.02, 1.0])
    finally:
        backend.close()


def test_the_brush_cannot_be_commanded_through_a_pane(
    scene_801: ResidentialSceneSpec,
) -> None:
    """A command past the glass leaves the tuft face on the pane, not inside it.

    The command names the rigid bed's point, so a command at the pane already
    bottoms the tuft slides out: the press rides the stop, and the stop's
    near-rigid pair shows about `1.3 mm` of penetration under the `400 N`
    elevation servo at a `100 mm` over-command. The face itself must stay on the
    pane — a hidden head box that met the frame first used to hold the whole bed
    `22 mm` off the glass and still pass the old assertions, so the test also
    requires the bed to reach it.
    """
    target = build_window_target(scene_801, WINDOW_ID)
    backend = build_mujoco_backend(
        scene=scene_801,
        spawn=_spawn_for(target, scene_801, STANDOFF_M),
        seed=801,
    )
    try:
        runtime = _runtime(backend)
        prepare_window_cleaning(backend, runtime)
        kinematics = measure_mast_kinematics(backend)
        frame = target.frame
        normal = np.asarray(frame.normal, dtype=float)
        surface = np.asarray(
            frame.to_world_frame(
                frame.width_m / 2.0, frame.height_m / 2.0, frame.glass_depth_m
            )
        )
        model: _Mechanism = backend.mechanism
        head_geoms = [
            geom
            for geom in range(model.ngeom)
            if model.geom_bodyid[geom] == backend.binding.cleaning_head_body_id
        ]
        tuft_bodies = _tuft_bodies(model)
        tuft_slots = [_tuft_slot(model, body) for body in tuft_bodies]
        travel = backend.brush_parameters.tuft_slide_travel_m
        for depth_m in (0.0, 0.02, 0.10):
            target_point = surface - normal * depth_m
            yaw, elevation, extension = kinematics.solve(
                (
                    float(target_point[0]),
                    float(target_point[1]),
                    float(target_point[2]),
                )
            )
            result = backend.execute_mast(
                MastPositionActuatorCommand(
                    sequence_id=1 + int(depth_m * 1000),
                    issued_at_s=runtime.clock.now_s,
                    authority=ActuatorCommandAuthority.AUTONOMY,
                    yaw_rad=yaw,
                    elevation_rad=elevation,
                    extension_m=extension,
                )
            )
            assert result.status is ActuatorCommandResultStatus.SUCCEEDED
            for _ in range(300):
                backend.step(1)
            head_front_m = max(
                float((np.asarray(backend.data.geom_xpos[geom]) - surface) @ normal)
                for geom in head_geoms
            )
            tuft_face_m = min(
                float((backend.data.xpos[body] - surface) @ normal)
                for body in tuft_bodies
            )
            slide_m = max(
                max(0.0, -float(backend.data.qpos[slot])) for slot in tuft_slots
            )
            assert head_front_m > 0.0, f"head crossed the pane at {depth_m} m"
            assert tuft_face_m >= -0.001, f"tuft crossed the pane at {depth_m} m"
            assert tuft_face_m <= 0.002, f"bed never reached the pane at {depth_m} m"
            assert slide_m <= travel + 0.002, f"slide left its travel at {depth_m} m"
    finally:
        backend.close()


class _Joint(Protocol):
    qposadr: Sequence[int]


class _Body(Protocol):
    name: str | None


class _Mechanism(Protocol):
    nbody: int
    ngeom: int
    geom_bodyid: Sequence[int]
    geom_contype: Sequence[int]
    geom_solref: Sequence[Sequence[float]]

    def body(self, key: int | str) -> _Body: ...

    def joint(self, key: str) -> _Joint: ...


def _tuft_bodies(model: _Mechanism) -> list[int]:
    return [
        body
        for body in range(model.nbody)
        if (model.body(body).name or "").startswith("tuft_")
    ]


def _tuft_slot(model: _Mechanism, body: int) -> int:
    name = model.body(body).name
    assert name is not None
    return model.joint(name).qposadr[0]


def _spawn_for(
    target: WindowTargetSet, scene: ResidentialSceneSpec, standoff_m: float
) -> MuJoCoSpawn:
    base_x = target.approach_x_m + cos(target.heading_rad) * standoff_m
    base_y = target.approach_y_m + sin(target.heading_rad) * standoff_m
    return MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene.terrain.height_at_m(base_x, base_y),
        heading_rad=target.heading_rad,
        standoff_m=standoff_m,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    ).model_copy(update={"stabilizer_m": 0.0})


def _runtime(backend: MuJoCoBackend) -> RuntimeController:
    runtime = RuntimeController(
        simulator_backend=backend,
        clock=backend.clock,
        safety_inputs=SafetyInputs(
            observed_at_s=backend.clock.now_s,
            mast_head_mobility_safe=True,
            stabilizers_retracted=True,
            chassis_stationary=False,
        ),
    )
    runtime.persist_run_seed(backend.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime
