"""Cheap regression coverage for step-coherent Genesis observation reads."""

from typing import cast

import pytest

from robot_cleaner.simulation.environment.contracts import ActuatorId, SensorId
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisSimulationClock,
    GenesisStaticBoxAsset,
    JointBinding,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters
from robot_cleaner.simulation.robot.elastic_mast import RuntimeElasticMastObservation

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


class _Tensor:
    def __init__(self, values: list[float] | list[list[float]]) -> None:
        self._values = values

    def detach(self) -> "_Tensor":
        return self

    def cpu(self) -> "_Tensor":
        return self

    def tolist(self) -> list[float] | list[list[float]]:
        return self._values


class _Robot:
    def __init__(self) -> None:
        self.reads = {"qpos": 0, "position": 0, "velocity": 0, "contact": 0}

    def get_qpos(self) -> _Tensor:
        self.reads["qpos"] += 1
        return _Tensor([1.0, 2.0, 3.0, 1.0, 0.0, 0.0, 0.0])

    def get_dofs_position(self) -> _Tensor:
        self.reads["position"] += 1
        return _Tensor([0.2, 0.3, 0.4])

    def get_dofs_velocity(self) -> _Tensor:
        self.reads["velocity"] += 1
        return _Tensor([0.0] * 6)

    def get_links_net_contact_force(self) -> _Tensor:
        self.reads["contact"] += 1
        return _Tensor([[0.0, 0.0, 0.0]])


class _Mechanisms:
    elastic_fault_confirmation_s = 0.01

    def prepare_step(self, *, simulation_time_s: float) -> None:
        del simulation_time_s

    def observe_elastic_mast(
        self, *, simulation_time_s: float
    ) -> RuntimeElasticMastObservation:
        return RuntimeElasticMastObservation(
            revision="test",
            simulation_time_s=simulation_time_s,
            extension_m=0.4,
            deflection_from_rigid_axis_m=(0.0, 0.0, 0.0),
            deflection_magnitude_m=0.0,
            maximum_reduced_curvature_rad_m=0.0,
            estimated_head_speed_m_s=0.0,
            state_valid=True,
        )


class _Scene:
    def step(self) -> None:
        pass


class _Link:
    def get_pos(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 1.0])

    def get_quat(self) -> _Tensor:
        return _Tensor([1.0, 0.0, 0.0, 0.0])

    def get_vel(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 0.0])

    def get_ang(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 0.0])


class _MutableVisual:
    def __init__(self) -> None:
        self.positions: list[tuple[float, float, float]] = []

    def set_pos(
        self,
        position: tuple[float, float, float],
        *,
        zero_velocity: bool,
        relative: bool,
    ) -> None:
        assert zero_velocity
        assert not relative
        self.positions.append(position)


def _environment() -> tuple[GenesisEnvironment, _Robot]:
    environment = cast(GenesisEnvironment, object.__new__(GenesisEnvironment))
    robot = _Robot()
    environment._robot = cast(object, robot)  # type: ignore[assignment]
    environment._mechanisms = cast(object, _Mechanisms())  # type: ignore[assignment]
    environment._scene = cast(object, _Scene())  # type: ignore[assignment]
    environment.clock = GenesisSimulationClock(0.01)
    environment.time_step_s = 0.01
    environment._sequence_id = 0
    environment._water_enabled = False
    environment._observation_cache = None
    environment._brush = None
    cleaning_head_link = _Link()
    environment._cleaning_head_link = cast(object, cleaning_head_link)  # type: ignore[assignment]
    environment._mast_centerline_links = cast(
        tuple[object, ...], (cleaning_head_link,) * 6
    )  # type: ignore[assignment]
    environment.tool_pose_position_error_bound_m = 0.0
    environment.tool_pose_orientation_error_bound_rad = 0.0
    environment.brush_capability_mode = BrushCapabilityMode.VISUAL_ONLY
    environment.brush_parameters = BrushParameters()
    environment._bindings = {
        ActuatorId.MAST_YAW: JointBinding((0,), ((-1.0, 1.0),)),
        ActuatorId.MAST_ELEVATION: JointBinding((1,), ((0.0, 1.0),)),
        ActuatorId.MAST_EXTENSION: JointBinding((2,), ((0.0, 5.0),)),
    }
    environment._link_indices = {SensorId.CHASSIS_CONTACT: 0}
    environment._faults = []
    environment._elastic_faults_seen = set()
    environment._elastic_fault_counts = {}
    return environment, robot


def test_full_observation_is_materialized_once_per_step() -> None:
    environment, robot = _environment()

    first = environment.observe()
    repeated = environment.observe()
    environment._step_once()
    advanced = environment.observe()

    assert repeated == first
    assert repeated is not first
    assert advanced.sequence_id == first.sequence_id + 1
    assert robot.reads == {"qpos": 2, "position": 2, "velocity": 2, "contact": 2}


def test_mutable_visual_box_hides_off_scene_and_restores_to_authored_pose() -> None:
    environment = cast(GenesisEnvironment, object.__new__(GenesisEnvironment))
    asset = GenesisStaticBoxAsset(
        center_m=(0.8, 0.2, 2.5),
        size_m=(0.1, 0.004, 0.1),
        euler_deg=(0.0, 0.0, -90.0),
        name="dirt.cell",
        colour=(0.4, 0.3, 0.2),
        collision=False,
        runtime_mutable=True,
    )
    entity = _MutableVisual()
    environment.static_box_assets = (asset,)
    environment._mutable_static_box_entities = {"dirt.cell": cast(object, entity)}  # type: ignore[dict-item]

    environment.set_static_box_visible("dirt.cell", False)
    environment._restore_mutable_static_boxes()

    assert entity.positions == [(0.0, 0.0, -10_000.0), asset.center_m]


def test_mast_pose_read_does_not_materialize_a_broad_observation() -> None:
    environment, robot = _environment()

    pose = environment.observe_mast_pose()

    assert pose.model_dump() == {
        "yaw_rad": 0.2,
        "elevation_rad": 0.3,
        "extension_m": 0.4,
    }
    assert robot.reads == {"qpos": 0, "position": 1, "velocity": 0, "contact": 0}


def test_mast_command_arrival_uses_the_narrow_pose_read() -> None:
    environment, robot = _environment()

    pose = environment._measured_mast_pose()

    assert pose.model_dump() == {
        "yaw_rad": 0.2,
        "elevation_rad": 0.3,
        "extension_m": 0.4,
    }
    assert robot.reads == {"qpos": 0, "position": 1, "velocity": 0, "contact": 0}


def test_brush_compression_read_skips_base_velocity_and_contact_tensors() -> None:
    environment, robot = _environment()

    assert environment.observe_brush_compression() is None
    assert robot.reads == {"qpos": 0, "position": 1, "velocity": 0, "contact": 0}
