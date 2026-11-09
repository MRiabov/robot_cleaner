"""The live review session measures, stages, and prepares a generated scene."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_MANUAL_VERIFICATION_ROOT = (
    Path(__file__).resolve().parents[5] / "scripts" / "manual-verification"
)
if str(_MANUAL_VERIFICATION_ROOT) not in sys.path:
    sys.path.insert(0, str(_MANUAL_VERIFICATION_ROOT))

from review.measure import measure, mobility_runtime  # noqa: E402
from review.session import ReviewSession, review_controls  # noqa: E402
from review.window_pass import (  # noqa: E402
    WindowPassOptions,
    spawn_for,
)

from robot_cleaner.policy.features.cleaning.window.cleaning import (  # noqa: E402
    build_window_target,
)
from robot_cleaner.policy.features.cleaning.window.executor import (  # noqa: E402
    prepare_window_cleaning,
)
from robot_cleaner.simulation.hardware_definition.kinematics import (  # noqa: E402
    MAST_LEAD_EXTENSION_M,
)
from robot_cleaner.simulation.models import ActuatorId  # noqa: E402
from robot_cleaner.simulation.mujoco.backend import (  # noqa: E402
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.models import MuJoCoCamera  # noqa: E402
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec  # noqa: E402


def test_a_review_session_measures_and_restages_on_the_anchor(
    scene_801: ResidentialSceneSpec,
) -> None:
    """A stage rebuilds the machine so the chassis anchor follows the new pose."""
    spawn = MuJoCoSpawn.for_scene(scene_801)
    machine = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    session = ReviewSession(
        scene=scene_801,
        machine=machine,
        runtime=mobility_runtime(machine),
        options=WindowPassOptions(
            brush_width_m=0.36, brush_height_m=0.07127411872482185
        ),
        seed=801,
        spawn_mode="default",
    )
    try:
        first = session.measurement()
        # The qualified front spawn stands on the frontage grade, and the
        # measured pitch there is beyond the accepted slope.
        assert first.tilt.gate == "UNSAFE_TILT"
        assert not first.mast_ready
        assert not first.left.locked
        assert session.brush_markers() == (), "a mobility frame compares nothing"

        target = build_window_target(scene_801, session.selected_window_id)
        staged = spawn_for(target, scene_801, 0.0)
        session.place_to(staged)

        assert session.machine is not machine
        moved = session.measurement()
        assert moved.tilt.gate == "OK"
        assert moved.chassis_position_m[0] == pytest.approx(staged.x_m, abs=0.25)
        assert moved.chassis_position_m[1] == pytest.approx(staged.y_m, abs=0.25)

        prepare_window_cleaning(session.machine, session.runtime)
        deployed = session.measurement()
        assert deployed.mast_ready
        assert deployed.left.locked and deployed.right.locked
        assert deployed.left.extension_m >= 0.24
        assert deployed.right.extension_m >= 0.24
        assert deployed.left.load_n >= 50.0
        assert deployed.right.load_n >= 50.0
        expected, measured = session.brush_markers()
        assert expected.marker_id == "brush.expected"
        assert measured.marker_id == "brush.measured"
        assert "lead" in "\n".join(session.readout_lines())
        assert deployed.blocked_mast_axes == ()
        assert abs(deployed.mast_lead_extension_m) <= MAST_LEAD_EXTENSION_M
    finally:
        session.machine.close()


def test_the_copied_diagnostics_name_the_draw_the_robot_and_the_camera(
    scene_801: ResidentialSceneSpec,
) -> None:
    """`C` copies the block a reader needs to reopen the view on screen."""
    spawn = MuJoCoSpawn.for_scene(scene_801)
    machine = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    session = ReviewSession(
        scene=scene_801,
        machine=machine,
        runtime=mobility_runtime(machine),
        options=WindowPassOptions(
            brush_width_m=0.36, brush_height_m=0.07127411872482185
        ),
        seed=801,
        spawn_mode="approach",
    )
    try:
        camera = MuJoCoCamera(
            lookat=(1.0, 2.0, 3.0),
            distance_m=6.0,
            azimuth_deg=90.0,
            elevation_deg=-25.0,
        )
        block = session.diagnostics(camera).as_text()

        assert "seed 801" in block
        assert scene_801.profile_id in block
        assert "robot: x=" in block
        assert "camera: lookat (1.00, 2.00, 3.00) m" in block
        assert "--seed 801" in block
        assert "--spawn approach" in block
        assert "C copy diagnostics" in "\n".join(session.legend())
        assert "c" in session.key_actions()
        assert "C straighten" not in "\n".join(review_controls())
    finally:
        machine.close()


def test_an_episode_ends_cleanly_and_restarts_at_the_opening_pose(
    scene_801: ResidentialSceneSpec,
) -> None:
    """A failure names itself and offers a restart instead of a traceback."""
    spawn = MuJoCoSpawn.for_scene(scene_801)
    machine = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    session = ReviewSession(
        scene=scene_801,
        machine=machine,
        runtime=mobility_runtime(machine),
        options=WindowPassOptions(
            brush_width_m=0.36, brush_height_m=0.07127411872482185
        ),
        seed=801,
        spawn_mode="default",
    )
    try:
        restarted = session._end_episode(RuntimeError("a rejected command"))  # noqa: SLF001
        assert restarted is False
        assert session.episode_message is not None
        assert session.readout_lines()[0].startswith("EPISODE ENDED")
        assert session.key_actions()["r"] == session.restart

        session.restart()

        assert session.machine is not machine
        assert session.machine.spawn == spawn
        assert session.episode_message is None
        assert session.measurement().chassis_position_m[0] == pytest.approx(
            spawn.x_m, abs=0.25
        )
    finally:
        session.machine.close()


def test_a_leg_a_hair_past_its_stop_still_reports(
    scene_801: ResidentialSceneSpec,
) -> None:
    """The retracted stop is the joint's zero, and the solver resolves past it."""
    spawn = MuJoCoSpawn.for_scene(scene_801)
    machine = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    try:
        machine.set_stabilizers(0.0)
        address = machine.binding.joints[ActuatorId.STABILIZER_LEFT].qpos_addresses[0]
        machine.data.qpos[address] = -2.5e-05

        measurement = measure(
            machine, mobility_runtime(machine), baseline_z_m=spawn.z_m
        )

        assert measurement.left.extension_m == 0.0
        assert "legs" in "\n".join(measurement.format_lines())
    finally:
        machine.close()
