"""Acceptance tests for M9 OpenUSD artifact admission before ``LOAD-1``."""

import json
import subprocess
import sys
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import pytest

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    DriveActuatorCommandResult,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SensorId,
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    ASSET_CLOSURE_SCHEMA_REVISION,
    OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION,
    USD_SIDECAR_SCHEMA_REVISION,
    AssetClosureEntry,
    UsdSidecar,
    UsdSidecarEntry,
    canonical_json_sha256,
    write_asset_closure,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    ArtifactReference,
    RegisteredSceneArtifacts,
    RegisteredSceneFactory,
    SceneArtifacts,
    SceneFactoryRejected,
    SceneFactoryRejectionCode,
    SceneFactoryRequest,
    ScenePhase,
    SceneRevisions,
    SceneStepRequest,
    canonical_sha256,
)
from robot_cleaner.simulation.scene.models import InteractionRole


@dataclass
class _Clock:
    now_s: float = 0.0


@dataclass
class RecordingAdapter:
    """Small M3-compatible adapter used without OpenUSD or Genesis imports."""

    clock: _Clock = field(default_factory=_Clock)
    sequence_id: int = 0
    simulation_time_s: float = 0.0
    commands: list[object] = field(default_factory=list)
    halt_count: int = 0
    close_count: int = 0

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        return ()

    def reset(self, seed: int | None = None) -> SimulationRuntimeStateSnapshot:
        del seed
        self.sequence_id = 0
        self.simulation_time_s = 0.0
        return self.observe()

    def observe(self) -> SimulationRuntimeStateSnapshot:
        return SimulationRuntimeStateSnapshot(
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

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot:
        self.sequence_id += steps
        self.simulation_time_s += steps * 0.01
        return self.observe()

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        self.commands.append(actuator_command)
        self.step()
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.simulation_time_s,
            applied_linear_velocity_mps=actuator_command.linear_velocity_mps,
            applied_angular_velocity_radps=actuator_command.angular_velocity_radps,
        )

    def execute_mast(self, actuator_command: object) -> ActuatorCommandResult:
        self.commands.append(actuator_command)
        self.step()
        return ActuatorCommandResult(
            actuator_command_sequence_id=1,
            completed_at_s=self.simulation_time_s,
            actuator_command_type="mast_position",
        )

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        self.commands.append(actuator_command)
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.simulation_time_s,
            actuator_command_type="mast_velocity",
        )

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        self.commands.append(actuator_command)
        self.sequence_id += 1
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.simulation_time_s,
            actuator_command_type="water_set",
        )

    def halt_motion(self) -> None:
        self.halt_count += 1

    def close(self) -> None:
        self.close_count += 1


@dataclass
class RecordingBuilder:
    """Captures private factory inputs that must not reach a session consumer."""

    adapter: RecordingAdapter = field(default_factory=RecordingAdapter)
    admissions: list[tuple[SceneFactoryRequest, str]] = field(default_factory=list)

    def build(
        self, request: SceneFactoryRequest, resolved_spawn_candidate_id: str
    ) -> RecordingAdapter:
        self.admissions.append((request, resolved_spawn_candidate_id))
        return self.adapter


def _capture_file_entry(tmp_path: Path, name: str, content: str) -> ArtifactReference:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return ArtifactReference(
        artifact_reference_id=name,
        location=str(path),
        sha256=sha256(content.encode("utf-8")).hexdigest(),
    )


def artifacts(tmp_path: Path) -> SceneArtifacts:
    """Create a closed, content-addressed M8-like bundle for admission tests."""
    openusd_stage = _capture_file_entry(tmp_path, "scene.usda", "openusd-stage-v1")
    entry = UsdSidecarEntry(
        semantic_id="fixture.wall",
        prim_path="/M8/fixture_wall",
        geometry_prim_path="/M8/fixture_wall/geometry",
        geometry_digest=sha256(b"fixture-wall").hexdigest(),
        interaction_role=InteractionRole.STATIC_COLLIDABLE,
        geometry_form="cube",
        collision_enabled=True,
        entity_name="fixture.wall",
        entity_locator="genesis.entity:fixture.wall",
    )
    openusd_stage_inventory_digest = sha256(b"inventory-v1").hexdigest()
    sidecar_value = UsdSidecar(
        export_revision="m8-openusd-exporter-v1",
        inventory_digest=canonical_json_sha256([entry.model_dump(mode="json")]),
        openusd_stage_inventory_digest=openusd_stage_inventory_digest,
        entries=(entry,),
    )
    sidecar = _capture_file_entry(
        tmp_path, "scene.sidecar.json", sidecar_value.model_dump_json(indent=2)
    )
    dependency = _capture_file_entry(tmp_path, "wall-layer.usda", "wall-layer-v1")
    closure_path = tmp_path / "assets.json"
    closure = write_asset_closure(
        closure_path,
        (
            AssetClosureEntry(
                artifact_reference_id=dependency.artifact_reference_id,
                authored_reference="./wall-layer.usda",
                resolved_location=dependency.location,
                sha256=dependency.sha256,
            ),
        ),
    )
    return SceneArtifacts(
        neutral_manifest=_capture_file_entry(
            tmp_path, "scene.json", "neutral-scene-v1"
        ),
        openusd_stage=openusd_stage,
        canonical_openusd_stage_inventory_digest=openusd_stage_inventory_digest,
        openusd_stage_inventory_schema_revision=OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION,
        sidecar=sidecar,
        sidecar_schema_revision=USD_SIDECAR_SCHEMA_REVISION,
        asset_closure=ArtifactReference(
            artifact_reference_id=closure_path.name,
            location=str(closure_path),
            sha256=sha256(closure_path.read_bytes()).hexdigest(),
        ),
        asset_closure_schema_revision=ASSET_CLOSURE_SCHEMA_REVISION,
        resolver_context_digest=closure.resolver_context_digest,
        openusd_exporter_revision="m8-openusd-exporter-v1",
        usd_loader_revision="m8-usd-native-loader-v1",
    )


def revisions() -> SceneRevisions:
    return SceneRevisions(
        generator_revision="m8-generator-v1",
        asset_catalog_revision="m8-assets-v1",
        renderer_revision="m8-renderer-v1",
        terrain_revision="m8-terrain-v1",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-obs-pending",
        robot_revision="m8-robot-v1",
        task_revision="m8-task-v1",
    )


def request(
    tmp_path: Path,
    *,
    request_id: str = "run-001",
    requested_spawn_candidate_id: str | None = None,
) -> SceneFactoryRequest:
    return SceneFactoryRequest(
        request_id=request_id,
        simulation_seed=17,
        artifacts=artifacts(tmp_path),
        revisions=revisions(),
        requested_spawn_candidate_id=requested_spawn_candidate_id,
    )


def factory(
    builder: RecordingBuilder, request_value: SceneFactoryRequest
) -> RegisteredSceneFactory:
    return RegisteredSceneFactory(
        registered_environments=(
            RegisteredSceneArtifacts(
                artifacts=request_value.artifacts,
                qualified_spawn_candidate_ids=("spawn.default", "spawn.side"),
                default_spawn_candidate_id="spawn.default",
            ),
        ),
        supported_revisions=(request_value.revisions,),
        adapter_builder=builder,
    )


def test_equivalent_configurations_have_one_identity_but_distinct_request_ids(
    tmp_path: Path,
) -> None:
    """Request identity cannot manufacture a distinct environment configuration."""
    first_request = request(tmp_path, request_id="run-001")
    second_request = first_request.model_copy(update={"request_id": "run-002"})
    builder = RecordingBuilder()
    session = factory(builder, first_request).create(second_request)

    reset = session.reset()
    actuator_command = session.execute(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=0.2,
            angular_velocity_radps=0.0,
        )
    )
    stepped = session.step(SceneStepRequest(step_count=3))

    assert first_request.request_digest != second_request.request_digest
    assert (
        first_request.scene_configuration_digest
        == second_request.scene_configuration_digest
    )
    assert builder.admissions == [(second_request, "spawn.default")]
    assert (
        reset.identity
        == actuator_command.runtime_state_snapshot.identity
        == stepped.identity
    )
    assert session.identity.model_dump().keys() == {
        "request_digest",
        "scene_configuration_digest",
    }
    assert not hasattr(session, "request")
    assert (
        actuator_command.runtime_state_snapshot.runtime_state_snapshot.sequence_id == 1
    )
    assert stepped.runtime_state_snapshot.sequence_id == 4


def test_stage_mismatch_fails_before_builder_initialization(tmp_path: Path) -> None:
    """A different valid USD file cannot substitute for the registered stage."""
    registered_request = request(tmp_path)
    alternate_stage = _capture_file_entry(
        tmp_path, "alternate.usda", "openusd-stage-v2"
    )
    mismatched = registered_request.model_copy(
        update={
            "artifacts": registered_request.artifacts.model_copy(
                update={"openusd_stage": alternate_stage}
            )
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, registered_request).create(mismatched)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.OPENUSD_STAGE_FILE_MISMATCH
    )
    assert builder.admissions == []


def test_stale_asset_bytes_fail_before_builder_initialization(tmp_path: Path) -> None:
    """Exact replay refuses an artifact whose path resolves to changed contents."""
    request_value = request(tmp_path)
    Path(request_value.artifacts.asset_closure.location).write_text(
        "asset-closure-v2", encoding="utf-8"
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, request_value).create(request_value)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH
    )
    assert builder.admissions == []


def test_sidecar_inventory_claim_fails_before_builder_initialization(
    tmp_path: Path,
) -> None:
    """An exact sidecar file cannot contradict the registered stage inventory."""
    request_value = request(tmp_path)
    sidecar_path = Path(request_value.artifacts.sidecar.location)
    sidecar = UsdSidecar.model_validate_json(sidecar_path.read_text(encoding="utf-8"))
    sidecar_path.write_text(
        sidecar.model_copy(
            update={"openusd_stage_inventory_digest": "0" * 64}
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    exact_sidecar = request_value.artifacts.sidecar.model_copy(
        update={"sha256": sha256(sidecar_path.read_bytes()).hexdigest()}
    )
    request_value = request_value.model_copy(
        update={
            "artifacts": request_value.artifacts.model_copy(
                update={"sidecar": exact_sidecar}
            )
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, request_value).create(request_value)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.OPENUSD_STAGE_INVENTORY_MISMATCH
    )
    assert builder.admissions == []


def test_stale_closure_member_fails_before_builder_initialization(
    tmp_path: Path,
) -> None:
    """A valid closure document cannot conceal changed referenced asset bytes."""
    request_value = request(tmp_path)
    closure = Path(request_value.artifacts.asset_closure.location)
    member = Path(
        json.loads(closure.read_text(encoding="utf-8"))["entries"][0][
            "resolved_location"
        ]
    )
    member.write_text("wall-layer-v2", encoding="utf-8")
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, request_value).create(request_value)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH
    )
    assert builder.admissions == []


def test_closure_resolver_claim_fails_before_builder_initialization(
    tmp_path: Path,
) -> None:
    """An exactly hashed closure cannot substitute a caller-declared resolver digest."""
    request_value = request(tmp_path)
    closure_path = Path(request_value.artifacts.asset_closure.location)
    closure_data = json.loads(closure_path.read_text(encoding="utf-8"))
    closure_data["resolver_context_digest"] = "0" * 64
    closure_path.write_text(json.dumps(closure_data), encoding="utf-8")
    exact_closure = request_value.artifacts.asset_closure.model_copy(
        update={"sha256": sha256(closure_path.read_bytes()).hexdigest()}
    )
    request_value = request_value.model_copy(
        update={
            "artifacts": request_value.artifacts.model_copy(
                update={"asset_closure": exact_closure}
            )
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, request_value).create(request_value)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH
    )
    assert builder.admissions == []


@pytest.mark.parametrize(
    ("field", "value", "code"),
    (
        (
            "openusd_stage_inventory_schema_revision",
            "m8-resolved-stage-inventory-v2",
            SceneFactoryRejectionCode.OPENUSD_STAGE_INVENTORY_MISMATCH,
        ),
        (
            "sidecar_schema_revision",
            "m8-usd-sidecar-v2",
            SceneFactoryRejectionCode.SIDECAR_MISMATCH,
        ),
        (
            "asset_closure_schema_revision",
            "m8-asset-closure-v2",
            SceneFactoryRejectionCode.ASSET_CLOSURE_MISMATCH,
        ),
    ),
)
def test_unregistered_artifact_schema_fails_before_builder_initialization(
    tmp_path: Path,
    field: str,
    value: str,
    code: SceneFactoryRejectionCode,
) -> None:
    registered_request = request(tmp_path)
    incompatible = registered_request.model_copy(
        update={
            "artifacts": registered_request.artifacts.model_copy(update={field: value})
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, registered_request).create(incompatible)

    assert raised.value.validation.rejections[0].code is code
    assert builder.admissions == []


def test_loader_revision_mismatch_fails_before_builder_initialization(
    tmp_path: Path,
) -> None:
    """A later loader cannot consume an artifact bundle it did not qualify."""
    registered_request = request(tmp_path)
    incompatible = registered_request.model_copy(
        update={
            "artifacts": registered_request.artifacts.model_copy(
                update={"usd_loader_revision": "m8-usd-native-loader-v2"}
            )
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, registered_request).create(incompatible)

    assert raised.value.validation.rejections[0].code is (
        SceneFactoryRejectionCode.LOADER_REVISION_MISMATCH
    )
    assert builder.admissions == []


def test_unknown_spawn_and_incompatible_revisions_fail_structurally(
    tmp_path: Path,
) -> None:
    """Factory admission never falls back to another spawn or backend revision."""
    request_value = request(tmp_path, requested_spawn_candidate_id="spawn.unqualified")
    incompatible = request_value.model_copy(
        update={
            "revisions": request_value.revisions.model_copy(
                update={"backend_revision": "genesis-1.2.3-cpu"}
            )
        }
    )
    builder = RecordingBuilder()

    with pytest.raises(SceneFactoryRejected) as raised:
        factory(builder, request_value).create(incompatible)

    assert {item.code for item in raised.value.validation.rejections} == {
        SceneFactoryRejectionCode.UNKNOWN_OR_INCOMPATIBLE_SPAWN,
        SceneFactoryRejectionCode.UNSUPPORTED_REVISIONS,
    }
    assert builder.admissions == []


def test_canonical_digest_sorts_mapping_keys_and_rejects_nonfinite_numbers() -> None:
    """Digest semantics are defined independently of Python mapping insertion order."""
    assert canonical_sha256({"b": 2, "a": {"y": 1, "x": 0}}) == canonical_sha256(
        {"a": {"x": 0, "y": 1}, "b": 2}
    )
    with pytest.raises(ValueError, match="Out of range float values"):
        canonical_sha256({"invalid": float("nan")})


def test_factory_import_does_not_load_pxr_or_genesis() -> None:
    """Neutral admission must remain usable without either simulator backend API."""
    result = subprocess.run(
        (
            sys.executable,
            "-c",
            "import sys; import robot_cleaner.simulation.scene.infrastructure.scene_factory; "
            "assert 'pxr' not in sys.modules; "
            "assert not any(name.startswith('robot_cleaner.simulation.genesis') "
            "for name in sys.modules)",
        ),
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_termination_does_not_report_task_outcome(tmp_path: Path) -> None:
    """Lifecycle termination stops the adapter without manufacturing task truth."""
    request_value = request(tmp_path)
    builder = RecordingBuilder()
    session = factory(builder, request_value).create(request_value)

    outcome = session.terminate()

    assert outcome.phase is ScenePhase.TERMINATED
    assert outcome.termination_reason == "REQUESTED"
    assert builder.adapter.halt_count == 1
    with pytest.raises(RuntimeError, match="not active"):
        session.execute(
            WaterSetActuatorCommand(sequence_id=1, issued_at_s=0.0, enabled=False)
        )
    assert session.close().phase is ScenePhase.CLOSED
    assert builder.adapter.close_count == 1
