"""Cheap regression coverage for step-coherent Genesis observation reads."""

from typing import cast

import pytest

from robot_cleaner.simulation.environment.contracts import ActuatorId, SensorId
from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
    GenesisMechanismObservation,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisEnvironment,
    _clamped_measurement,
)
from robot_cleaner.simulation.genesis.runtime.benchmarking import (
    GENESIS_STEP_STAGE,
    MECHANISM_PREPARATION_STAGE,
    SAFETY_RECONCILIATION_STAGE,
    SAFETY_STATE_TRANSFER_STAGE,
)
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    ElasticSafetySampleScheduler,
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisSimulationClock,
    JointBinding,
)
from robot_cleaner.simulation.genesis.runtime.viewer_schedule import (
    ManualViewerUpdateScheduler,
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

    def __init__(self, robot: _Robot) -> None:
        self._robot = robot

    def prepare_step(self, *, simulation_time_s: float) -> None:
        del simulation_time_s

    def observe_state(self, *, simulation_time_s: float) -> GenesisMechanismObservation:
        positions = self._robot.get_dofs_position().tolist()
        velocities = self._robot.get_dofs_velocity().tolist()
        assert isinstance(positions[0], float)
        assert isinstance(velocities[0], float)
        elastic_mast = RuntimeElasticMastObservation(
            revision="test",
            simulation_time_s=simulation_time_s,
            extension_m=0.4,
            deflection_from_rigid_axis_m=(0.0, 0.0, 0.0),
            deflection_magnitude_m=0.0,
            maximum_reduced_curvature_rad_m=0.0,
            estimated_head_speed_m_s=0.0,
            state_valid=True,
        )
        return GenesisMechanismObservation(
            dof_positions=tuple(cast(list[float], positions)),
            dof_velocities=tuple(cast(list[float], velocities)),
            elastic_mast=elastic_mast,
        )


class _Scene:
    def __init__(self) -> None:
        self.step_options: list[dict[str, bool]] = []

    def step(self, **kwargs: bool) -> None:
        self.step_options.append(kwargs)


class _Link:
    def get_pos(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 1.0])

    def get_quat(self) -> _Tensor:
        return _Tensor([1.0, 0.0, 0.0, 0.0])

    def get_vel(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 0.0])

    def get_ang(self) -> _Tensor:
        return _Tensor([0.0, 0.0, 0.0])


def _environment(
    profile: GenesisExecutionProfile = GenesisExecutionProfile.DEVELOPMENT,
) -> tuple[GenesisEnvironment, _Robot]:
    environment = cast(GenesisEnvironment, object.__new__(GenesisEnvironment))
    robot = _Robot()
    environment._robot = cast(object, robot)  # type: ignore[assignment]
    environment._mechanisms = cast(object, _Mechanisms(robot))  # type: ignore[assignment]
    environment._scene = cast(object, _Scene())  # type: ignore[assignment]
    environment.clock = GenesisSimulationClock(0.01)
    environment.time_step_s = 0.01
    environment._sequence_id = 0
    environment._water_enabled = False
    environment._observation_cache = None
    environment._mechanism_observation_cache = None
    environment._recording_active = False
    environment.recording_capture_stride_steps = 100
    environment._viewer_update_scheduler = ManualViewerUpdateScheduler(
        0.01, 30, enabled=False
    )
    environment.execution_profile = profile
    environment._safety_sample_scheduler = ElasticSafetySampleScheduler(  # noqa: SLF001
        0.01, profile.elastic_safety_rate_hz
    )
    environment._step_profiler = None  # noqa: SLF001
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
    reads_after_step = dict(robot.reads)
    advanced = environment.observe()

    assert repeated == first
    assert repeated is not first
    assert advanced.sequence_id == first.sequence_id + 1
    assert reads_after_step == {
        "qpos": 1,
        "position": 2,
        "velocity": 2,
        "contact": 1,
    }
    assert robot.reads == {"qpos": 2, "position": 2, "velocity": 2, "contact": 2}


def test_development_step_isolates_visualizer_and_samples_safety_at_ten_hz() -> None:
    environment, robot = _environment()
    scene = cast(_Scene, environment._scene)  # noqa: SLF001

    environment.step_for_benchmark(2, update_visualizer=False)

    assert scene.step_options == [
        {"update_visualizer": False, "refresh_visualizer": False},
        {"update_visualizer": False, "refresh_visualizer": False},
    ]
    assert environment.clock.now_s == pytest.approx(0.02)
    assert robot.reads == {"qpos": 0, "position": 1, "velocity": 1, "contact": 0}


def test_production_step_retains_every_tick_safety_sampling() -> None:
    environment, robot = _environment(GenesisExecutionProfile.PRODUCTION)

    environment.step_for_benchmark(2, update_visualizer=False)

    assert robot.reads == {"qpos": 0, "position": 2, "velocity": 2, "contact": 0}


def test_bare_scene_baseline_executes_no_application_loop_work() -> None:
    environment, robot = _environment(GenesisExecutionProfile.PRODUCTION)
    scene = cast(_Scene, environment._scene)  # noqa: SLF001

    environment.step_scene_only_for_benchmark(2)

    assert scene.step_options == [
        {"update_visualizer": False, "refresh_visualizer": False},
        {"update_visualizer": False, "refresh_visualizer": False},
    ]
    assert environment.clock.now_s == 0.0
    assert robot.reads == {"qpos": 0, "position": 0, "velocity": 0, "contact": 0}


def test_development_profile_samples_ten_of_one_hundred_and_profiles_all_stages() -> (
    None
):
    environment, robot = _environment()
    environment.begin_step_profiling()

    environment.step_for_benchmark(100, update_visualizer=False)
    profile = environment.finish_step_profiling()

    assert profile.step_count == 100
    assert profile.safety_sample_count == 10
    assert profile.viewer_update_count == 0
    assert robot.reads == {"qpos": 0, "position": 10, "velocity": 10, "contact": 0}
    assert len(profile.stage_samples_s[MECHANISM_PREPARATION_STAGE]) == 100
    assert len(profile.stage_samples_s[GENESIS_STEP_STAGE]) == 100
    assert len(profile.stage_samples_s[SAFETY_STATE_TRANSFER_STAGE]) == 10
    assert len(profile.stage_samples_s[SAFETY_RECONCILIATION_STAGE]) == 10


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


def test_measured_joint_settling_past_a_hard_limit_is_clamped_not_rejected() -> None:
    """A joint may settle just outside a commanded bound without being a fault.

    Retracting to the 0.02 m home position settled the extension at -0.000178 m,
    and reading it through the command-bounded `MastTargetPose` aborted a render
    that had already cleaned every stroke.
    """
    assert _clamped_measurement(-0.000178, 0.0, 6.0) == 0.0
    assert _clamped_measurement(6.0004, 0.0, 6.0) == 6.0
    assert _clamped_measurement(0.4, 0.0, 6.0) == 0.4


def test_measured_joint_genuinely_out_of_range_still_fails() -> None:
    """The clamp is solver slack, not a way to hide a real out-of-range joint."""
    with pytest.raises(ValueError, match="MEASURED_JOINT_BELOW_RANGE"):
        _clamped_measurement(-0.05, 0.0, 6.0)
    with pytest.raises(ValueError, match="MEASURED_JOINT_ABOVE_RANGE"):
        _clamped_measurement(6.5, 0.0, 6.0)
