"""Acceptance tests for the first M9 neutral environment-factory contract."""

from dataclasses import dataclass, field

import pytest

from robot_cleaner.domain.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    WaterSetCommand,
)
from robot_cleaner.domain.results import ActuatorCommandResult, CommandResult
from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.contracts import (
    ActuatorId,
    SensorId,
    SimulationFault,
    SimulationObservation,
)
from robot_cleaner.simulation.factory import (
    EnvironmentFactoryRejected,
    EnvironmentFactoryRejectionCode,
    EnvironmentFactoryRequest,
    EnvironmentPhase,
    EnvironmentRevisionBundle,
    EnvironmentStepRequest,
    RegisteredEnvironmentFactory,
)


@dataclass
class RecordingAdapter:
    """Minimal backend double proving that the factory owns no simulator behavior."""

    seed: int = 0
    sequence_id: int = 0
    simulation_time_s: float = 0.0
    commands: list[object] = field(default_factory=list)
    halt_count: int = 0
    close_count: int = 0
    _faults: tuple[SimulationFault, ...] = ()

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        return self._faults

    def reset(self, seed: int | None = None) -> SimulationObservation:
        if seed is not None:
            self.seed = seed
        self.sequence_id = 0
        self.simulation_time_s = 0.0
        self._faults = ()
        return self.observe()

    def observe(self) -> SimulationObservation:
        return SimulationObservation(
            sequence_id=self.sequence_id,
            simulation_time_s=self.simulation_time_s,
            chassis_position_m=(0.0, 0.0, 0.2),
            chassis_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
            chassis_velocity=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
            joint_positions={
                ActuatorId.MAST_YAW: 0.0,
                ActuatorId.MAST_ELEVATION: 0.0,
                ActuatorId.MAST_EXTENSION: 0.0,
            },
            joint_limits={
                ActuatorId.MAST_YAW: (-3.14, 3.14),
                ActuatorId.MAST_ELEVATION: (0.0, 1.57),
                ActuatorId.MAST_EXTENSION: (0.0, 1.5),
            },
            contacts={
                SensorId.STABILIZER_LEFT_CONTACT: False,
                SensorId.STABILIZER_RIGHT_CONTACT: False,
            },
            water_enabled=False,
        )

    def step(self, steps: int = 1) -> SimulationObservation:
        self.sequence_id += steps
        self.simulation_time_s += steps * 0.01
        return self.observe()

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        self.commands.append(command)
        self.step()
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.simulation_time_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        self.commands.append(command)
        self.step()
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.simulation_time_s,
            command_type="mast_position",
        )

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        self.commands.append(command)
        self.sequence_id += 1
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.simulation_time_s,
            command_type="water_set",
        )

    def halt_motion(self) -> None:
        self.halt_count += 1

    def close(self) -> None:
        self.close_count += 1


@dataclass
class RecordingBuilder:
    """Isolated adapter seam for neutral factory contract tests."""

    adapter: RecordingAdapter = field(default_factory=RecordingAdapter)
    requests: list[EnvironmentFactoryRequest] = field(default_factory=list)

    def build(self, request: EnvironmentFactoryRequest) -> RecordingAdapter:
        self.requests.append(request)
        return self.adapter


def revision_bundle(scene: ResidentialSceneSpec) -> EnvironmentRevisionBundle:
    """Return the complete explicit revision set for the currently generated fixture."""
    return EnvironmentRevisionBundle(
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        renderer_revision="m8-genesis-rasterizer-v1",
        terrain_revision="m8-heightfield-v1",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-pending-obs-1",
        robot_revision="m3-robot-urdf-v1",
        task_revision="m8-task-geometry-v1",
    )


def request(*, request_id: str = "fixture-001") -> EnvironmentFactoryRequest:
    """Build a complete request from an available deterministic M8 fixture."""
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    return EnvironmentFactoryRequest(
        request_id=request_id,
        seed=scene.seed,
        scene_manifest=scene,
        revisions=revision_bundle(scene),
    )


def factory(
    builder: RecordingBuilder, request_value: EnvironmentFactoryRequest
) -> RegisteredEnvironmentFactory:
    """Create a factory that recognizes exactly the supplied M8 fixture revision."""
    return RegisteredEnvironmentFactory(
        registered_scenes=(request_value.scene_manifest,),
        supported_revisions=(request_value.revisions,),
        adapter_builder=builder,
    )


def test_equivalent_registered_requests_keep_provenance_across_lifecycle() -> None:
    """Reset, command, and step envelopes retain one exact request/scene binding."""
    first_request = request()
    builder = RecordingBuilder()
    environment = factory(builder, first_request).create(request())

    reset = environment.reset()
    command = environment.execute(
        DriveVelocityCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    stepped = environment.step(EnvironmentStepRequest(step_count=3))

    assert builder.requests == [first_request]
    assert (
        reset.request_digest
        == command.observation.request_digest
        == stepped.request_digest
    )
    assert (
        reset.scene_digest == command.observation.scene_digest == stepped.scene_digest
    )
    assert reset.revisions == command.observation.revisions == stepped.revisions
    assert command.observation.observation.sequence_id == 1
    assert stepped.observation.sequence_id == 4


def test_factory_rejects_unknown_scene_before_backend_initialization() -> None:
    """A manifest outside the registered M8 population cannot reach a backend."""
    builder = RecordingBuilder()
    registered_request = request()
    unknown_scene = ResidentialSceneGenerator().generate(
        102, "dublin-raised-basement-terrace"
    )
    unknown_request = EnvironmentFactoryRequest(
        request_id="fixture-002",
        seed=102,
        scene_manifest=unknown_scene,
        revisions=revision_bundle(unknown_scene),
    )

    with pytest.raises(EnvironmentFactoryRejected) as raised:
        factory(builder, registered_request).create(unknown_request)

    assert raised.value.validation.rejections[0].code is (
        EnvironmentFactoryRejectionCode.SCENE_NOT_REGISTERED
    )
    assert builder.requests == []


def test_factory_rejects_stale_or_incompatible_revisions_before_building() -> None:
    """A caller cannot relabel a manifest with a backend revision it did not use."""
    builder = RecordingBuilder()
    valid_request = request()
    incompatible = valid_request.model_copy(
        update={
            "revisions": valid_request.revisions.model_copy(
                update={"backend_revision": "genesis-1.2.3-cpu"}
            )
        }
    )

    with pytest.raises(EnvironmentFactoryRejected) as raised:
        factory(builder, valid_request).create(incompatible)

    assert raised.value.validation.rejections[0].code is (
        EnvironmentFactoryRejectionCode.UNSUPPORTED_REVISIONS
    )
    assert builder.requests == []


def test_termination_is_not_a_task_outcome_and_prevents_further_execution() -> None:
    """Termination halts the adapter but never manufactures evaluator-only truth."""
    request_value = request()
    builder = RecordingBuilder()
    environment = factory(builder, request_value).create(request_value)

    outcome = environment.terminate()

    assert outcome.phase is EnvironmentPhase.TERMINATED
    assert outcome.termination_reason == "REQUESTED"
    assert builder.adapter.halt_count == 1
    with pytest.raises(RuntimeError, match="not active"):
        environment.execute(
            WaterSetCommand(sequence_id=1, issued_at_s=0.0, enabled=False)
        )
    assert environment.close().phase is EnvironmentPhase.CLOSED
    assert environment.close().phase is EnvironmentPhase.CLOSED
    assert builder.adapter.close_count == 1
