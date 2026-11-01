"""Register one admitted simulator-neutral robot pose as Genesis reset truth."""

from typing import Protocol

from robot_cleaner.simulation.scene.features.backyard.access_models import (
    RobotResetSnapshot,
)

_MAST_EXTENSION_JOINTS = (
    "mast_extension",
    "mast_extension_tube_2",
    "mast_extension_tube_3",
    "mast_extension_tube_4",
)


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class InitialPoseRobot(Protocol):
    n_dofs: int
    joints: tuple[_Joint, ...] | list[_Joint]

    def set_dofs_position(
        self,
        positions: list[float],
        indices: list[int],
        *,
        zero_velocity: bool,
    ) -> None: ...

    def set_dofs_velocity(
        self, velocities: list[float], dofs_idx_local: list[int]
    ) -> None: ...


class InitialPoseScene(Protocol):
    def get_state(self) -> object: ...

    def reset(self, run_state: object | None = None) -> None: ...


def register_initial_robot_pose(
    scene: InitialPoseScene,
    robot: InitialPoseRobot,
    run_state: RobotResetSnapshot,
) -> None:
    """Apply admitted joints once and register the complete scene reset snapshot."""
    apply_robot_initial_pose(robot, run_state)
    scene.reset(scene.get_state())


def apply_robot_initial_pose(
    robot: InitialPoseRobot,
    run_state: RobotResetSnapshot,
) -> None:
    """Apply one complete admitted actuator pose to an already-built robot."""
    joints = {joint.name: joint for joint in robot.joints}
    indices: list[int] = []
    positions: list[float] = []
    for semantic_id, value in run_state.actuator_positions.items():
        for joint_name, target in _joint_targets(semantic_id, value):
            joint = joints.get(joint_name)
            if joint is None or len(joint.dofs_idx_local) != 1:
                raise ValueError(f"INITIAL_STATE_JOINT_MISSING:{joint_name}")
            indices.extend(joint.dofs_idx_local)
            positions.append(target)
    robot.set_dofs_position(positions, indices, zero_velocity=True)
    all_indices = list(range(robot.n_dofs))
    robot.set_dofs_velocity([0.0] * len(all_indices), all_indices)


def _joint_targets(semantic_id: str, value: float) -> tuple[tuple[str, float], ...]:
    mapping = {
        "mast.yaw": "mast_yaw",
        "mast.elevation": "mast_elevation",
        "stabilizer.left": "stabilizer_left",
        "stabilizer.right": "stabilizer_right",
        "camera.elevated.extension": "elevated_camera_extension",
    }
    if semantic_id == "mast.extension":
        return tuple(
            (joint_name, value / len(_MAST_EXTENSION_JOINTS))
            for joint_name in _MAST_EXTENSION_JOINTS
        )
    joint_name = mapping.get(semantic_id)
    if joint_name is None:
        raise ValueError(f"INITIAL_STATE_ACTUATOR_UNKNOWN:{semantic_id}")
    return ((joint_name, value),)
