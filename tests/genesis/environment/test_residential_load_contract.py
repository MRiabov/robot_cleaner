"""LOAD-1 residential assembly contracts without constructing Genesis."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Never, cast
from xml.etree import ElementTree

import pytest
from pxr import Usd

from robot_cleaner.contracts.control.policy_observation import CameraCalibration
from robot_cleaner.scene.model.residential.environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.evaluation.artifact_contracts import (
    UsdSidecarEntry,
    canonical_json_sha256,
)
from robot_cleaner.simulation.genesis.environment import loading
from robot_cleaner.simulation.genesis.geometry import openusd as genesis_openusd
from robot_cleaner.simulation.genesis.geometry import usd_meshes
from robot_cleaner.simulation.genesis.geometry.static_aggregate import (
    STATIC_COLLIDABLE_AGGREGATE_BASE_LINK,
    STATIC_COLLIDABLE_AGGREGATE_NAME,
    static_aggregate_member_link_name,
    static_aggregate_member_locator,
    write_static_collidable_aggregate_urdf,
)
from robot_cleaner.simulation.genesis.runtime import adapter as genesis_adapter
from robot_cleaner.simulation.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
)
from robot_cleaner.simulation.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.openusd.stage import UsdStageSidecar
from scripts.environment.ablate_residential_reset import select_reset_ablation_members


@dataclass
class FakeEntity:
    name: str
    genesis_entity_kind: str
    links: tuple[object, ...] = ()


@dataclass
class FakeJoint:
    name: str
    dofs_idx_local: tuple[int, ...]


class FakeRobot(FakeEntity):
    def __init__(self) -> None:
        super().__init__("p0_robot", "RigidEntity")
        names = (
            "mast_yaw",
            "mast_elevation",
            "mast_extension",
            "mast_extension_stage_2",
            "mast_extension_stage_3",
            "mast_extension_stage_4",
            "stabilizer_left",
            "stabilizer_right",
            "elevated_camera_extension",
        )
        self.joints = tuple(
            FakeJoint(name, (index + 6,)) for index, name in enumerate(names)
        )
        self.n_dofs = 20
        self.position_calls: list[tuple[list[float], list[int], bool]] = []
        self.velocity_calls: list[tuple[list[float], list[int]]] = []

    def set_dofs_position(
        self,
        positions: list[float],
        indices: list[int],
        *,
        zero_velocity: bool,
    ) -> None:
        self.position_calls.append((positions, indices, zero_velocity))

    def set_dofs_velocity(
        self, velocities: list[float], dofs_idx_local: list[int]
    ) -> None:
        self.velocity_calls.append((velocities, dofs_idx_local))


class FakeScene:
    def __init__(self) -> None:
        self.robot = FakeRobot()
        self.robot_morph: object | None = None
        self.destroyed = False
        self.registered_states: list[object] = []

    def add_entity(self, morph: object, *, name: str) -> FakeRobot:
        assert name == "p0_robot"
        self.robot_morph = morph
        return self.robot

    def get_state(self) -> object:
        return tuple(self.robot.position_calls)

    def reset(self, state: object | None = None) -> None:
        assert state is not None
        self.registered_states.append(state)

    def destroy(self) -> None:
        self.destroyed = True


class FakeMorphs:
    def URDF(self, **kwargs: object) -> object:
        return kwargs


class FakeGenesis:
    morphs = FakeMorphs()


def _source(tmp_path: Path) -> tuple[Path, ResidentialSceneSpec]:
    scene = ResidentialSceneGenerator().generate(2, "dublin-raised-basement-terrace")
    path = write_development_residential_source(
        scene,
        tmp_path,
        renderer_revision="m8-o6-runtime-review-v2",
        terrain_revision="m8-o1-genesis-terrain-v10",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-sensor-rig-development-v1",
    )
    return path, scene


def _fake_stage_builder(
    scene: FakeScene,
    *,
    corrupt_entity_name: bool = False,
) -> tuple[
    dict[str, object],
    Callable[..., tuple[FakeScene, dict[str, str]]],
]:
    captured: dict[str, object] = {}

    def build(
        stage_path: Path,
        sidecar: UsdStageSidecar,
        **kwargs: object,
    ) -> tuple[FakeScene, dict[str, str]]:
        captured.update(stage_path=stage_path, sidecar=sidecar, kwargs=kwargs)
        entities = cast(dict[str, FakeEntity], kwargs["runtime_entities"])
        terrain_id = cast(str, kwargs["native_terrain_semantic_id"])
        terrain = FakeEntity(terrain_id, "RigidEntity")
        entities[terrain_id] = terrain
        terrain_bound = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
            entry.semantic_id for entry in sidecar.entries
        )
        static_entries = tuple(
            entry
            for entry in sidecar.entries
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            and entry.semantic_id not in terrain_bound
            and (
                kwargs.get("selected_semantic_ids") is None
                or entry.semantic_id
                in cast(frozenset[str], kwargs["selected_semantic_ids"])
            )
        )
        aggregate = FakeEntity(
            "wrong.runtime.name"
            if corrupt_entity_name
            else STATIC_COLLIDABLE_AGGREGATE_NAME,
            "RigidEntity",
            links=(
                SimpleNamespace(
                    name=STATIC_COLLIDABLE_AGGREGATE_BASE_LINK,
                    geoms=(),
                ),
                *(
                    SimpleNamespace(
                        name=static_aggregate_member_link_name(index),
                        geoms=(object(),),
                    )
                    for index, _entry in enumerate(static_entries)
                ),
            ),
        )
        mapping: dict[str, str] = {}
        static_index = 0
        for entry in sidecar.entries:
            if kwargs.get(
                "selected_semantic_ids"
            ) is not None and entry.semantic_id not in cast(
                frozenset[str], kwargs["selected_semantic_ids"]
            ):
                continue
            if entry.semantic_id in terrain_bound:
                entities[entry.semantic_id] = terrain
                mapping[entry.semantic_id] = terrain_id
                continue
            if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE:
                entities[entry.semantic_id] = aggregate
                mapping[entry.semantic_id] = static_aggregate_member_locator(
                    static_index
                )
                static_index += 1
                continue
            kind = (
                "KinematicEntity"
                if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
                else "RigidEntity"
            )
            name = (
                "wrong.runtime.name"
                if corrupt_entity_name
                and not any(
                    item.name == "wrong.runtime.name" for item in entities.values()
                )
                else entry.semantic_id
            )
            entities[entry.semantic_id] = FakeEntity(name, kind)
            mapping[entry.semantic_id] = entry.geometry_prim_path
        return scene, mapping

    return captured, build


def test_admitted_o5_o6_bundle_assembles_one_terrain_robot_and_role_mapping(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path, specification = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    scene = FakeScene()
    captured, builder = _fake_stage_builder(scene)
    build_count = 0

    def build_once(value: object) -> None:
        nonlocal build_count
        assert value is scene
        build_count += 1

    robot_path = tmp_path / "robot.urdf"
    robot_path.write_text("<robot name='fixture'/>", encoding="utf-8")
    monkeypatch.setattr(loading, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(loading, "get_genesis_module", lambda seed: FakeGenesis())
    monkeypatch.setattr(loading, "robot_description_path", lambda: robot_path)
    monkeypatch.setattr(loading, "build_genesis_scene", build_once)

    result = loading.load_registered_residential_bundle(
        registration_path,
        source.registration.default_spawn_candidate_id,
    )

    assert result.scene is scene
    assert result.spawn_candidate_id == "spawn.front.default"
    assert result.terrain_entity_name == specification.terrain.semantic_id
    assert result.robot_entity_name == "p0_robot"
    assert result.robot_entity_kind == "RigidEntity"
    assert build_count == 1
    assert cast(dict[str, Any], captured["kwargs"])["build"] is False
    assert cast(dict[str, Any], captured["kwargs"])["seed"] == specification.seed
    assert cast(dict[str, Any], captured["kwargs"])["solver_substeps"] == 3
    assert (
        cast(dict[str, Any], captured["kwargs"])["accepted_runtime_rigid_options"]
        is True
    )
    assert cast(dict[str, Any], captured["kwargs"])["terrain_sdf_resolution"] == 16
    assert cast(dict[str, Any], captured["kwargs"])["aggregate_static_collidables"]
    spawn = next(
        candidate
        for candidate in specification.access_plan.spawn_candidates
        if candidate.candidate_id == result.spawn_candidate_id
    )
    assert cast(dict[str, Any], scene.robot_morph)["pos"] == (
        spawn.initial_state.position_site_m.x_m,
        spawn.initial_state.position_site_m.y_m,
        spawn.initial_state.position_site_m.z_m,
    )
    assert scene.robot.position_calls
    assert scene.robot.position_calls[0][2]
    assert scene.robot.position_calls[0][0][1] == 0.26
    assert scene.robot.velocity_calls == [([0.0] * 20, list(range(20)))]
    assert scene.registered_states == [tuple(scene.robot.position_calls)]
    assert all(
        item.runtime_entity_kind
        == (
            "RigidEntity"
            if item.runtime_geometry_locator == specification.terrain.semantic_id
            else "KinematicEntity"
            if item.interaction_role is InteractionRole.KINEMATIC_VISUAL
            else "RigidEntity"
        )
        for item in result.bindings
    )
    kinematic_bindings = tuple(
        item
        for item in result.bindings
        if item.runtime_entity_kind == "KinematicEntity"
    )
    assert kinematic_bindings
    assert all(
        item.runtime_entity_name == item.semantic_id for item in kinematic_bindings
    )
    assert {
        item.runtime_entity_name
        for item in result.bindings
        if item.runtime_entity_kind == "RigidEntity"
    } == {
        specification.terrain.semantic_id,
        STATIC_COLLIDABLE_AGGREGATE_NAME,
    }
    assert all(
        item.runtime_entity_name == item.semantic_id
        for item in result.bindings
        if item.runtime_entity_kind == "KinematicEntity"
    )
    terrain_aliases = tuple(
        item
        for item in result.bindings
        if item.runtime_geometry_locator == specification.terrain.semantic_id
    )
    assert terrain_aliases
    assert all(
        item.runtime_entity_name == result.terrain_entity_name
        for item in terrain_aliases
    )
    assert len(result.environment_configuration_digest) == 64
    assert (
        result.stage_inventory_digest
        == source.registration.artifacts.canonical_stage_inventory_digest
    )
    assert (
        result.sidecar_inventory_digest
        == cast(UsdStageSidecar, captured["sidecar"]).inventory_digest
    )
    assert result.runtime_mapping_digest == canonical_json_sha256(
        [asdict(item) for item in result.bindings]
    )
    assert result.sensor_rig_revision == source.revisions.sensor_rig_revision
    assert result.scene_id == (
        f"residential:{source.registration.artifacts.neutral_manifest.sha256}"
    )
    calibration = CameraCalibration(
        sensor_id="camera.front",
        sensor_frame_id="robot.camera.front",
        robot_frame_id="robot.base",
        site_frame_id="site.local",
        width_px=640,
        height_px=480,
        focal_length_px=(500.0, 500.0),
        principal_point_px=(319.5, 239.5),
        robot_from_sensor_translation_m=(0.2, 0.0, 0.4),
        robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
    )
    observation_context = loading.residential_observation_context(result, calibration)
    assert observation_context.runtime_mapping_digest == result.runtime_mapping_digest
    assert observation_context.calibration == calibration

    environment_arguments: dict[str, object] = {}
    sentinel_environment = object()

    def environment_factory(**kwargs: object) -> object:
        environment_arguments.update(kwargs)
        return sentinel_environment

    monkeypatch.setattr(loading, "GenesisEnvironment", environment_factory)
    environment = loading.bind_loaded_residential_runtime(result)

    assert environment is sentinel_environment
    assert environment_arguments["seed"] == specification.seed
    assembly = cast(Any, environment_arguments["prebuilt_assembly"])
    assert assembly.scene is scene
    assert assembly.ground is result.terrain
    assert assembly.robot is result.robot
    assert assembly.time_step_s == 0.01
    assert assembly.solver_substeps == 3
    assert assembly.reset_settle_time_s == 1.5


def test_reset_ablation_materializes_only_explicit_static_members(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path, _ = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    sidecar = UsdStageSidecar.model_validate_json(
        Path(source.registration.artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    terrain_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    selected_ids = tuple(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and entry.semantic_id not in terrain_ids
    )[:2]
    scene = FakeScene()
    captured, builder = _fake_stage_builder(scene)
    monkeypatch.setattr(loading, "build_usd_fixture_scene", builder)
    monkeypatch.setattr(loading, "get_genesis_module", lambda seed: FakeGenesis())
    monkeypatch.setattr(loading, "build_genesis_scene", lambda value: None)

    result = loading.load_registered_residential_reset_ablation(
        registration_path,
        source.registration.default_spawn_candidate_id,
        selected_static_collidable_ids=frozenset(selected_ids),
    )

    assert result.selected_static_collidable_ids == selected_ids
    selected_semantic_ids = cast(
        frozenset[str],
        cast(dict[str, object], captured["kwargs"])["selected_semantic_ids"],
    )
    assert selected_semantic_ids == frozenset((*terrain_ids, *selected_ids))
    assert len(cast(Any, scene.robot).position_calls) == 1
    assert scene.registered_states == [tuple(scene.robot.position_calls)]


def test_reset_ablation_selection_preserves_source_order_and_prefix() -> None:
    static_ids = ("far.0", "near.0", "far.1", "near.1", "far.2")

    selection = select_reset_ablation_members(
        static_ids,
        ("near.0", "near.1", "missing"),
        mode="prefix",
        additional_prefix_count=2,
    )

    assert selection.qualification_neighborhood_ids == ("near.0", "near.1")
    assert selection.missing_neighborhood_ids == ("missing",)
    assert selection.additional_ids == ("far.0", "far.1", "far.2")
    assert selection.selected_ids == ("far.0", "near.0", "far.1", "near.1")
    assert selection.additional_prefix_count == 2


def test_reset_ablation_selection_rejects_invalid_prefix_contract() -> None:
    with pytest.raises(ValueError, match="PREFIX_REQUIRED"):
        select_reset_ablation_members(
            ("near", "far"),
            ("near",),
            mode="prefix",
            additional_prefix_count=None,
        )
    with pytest.raises(ValueError, match="PREFIX_OUT_OF_RANGE"):
        select_reset_ablation_members(
            ("near", "far"),
            ("near",),
            mode="prefix",
            additional_prefix_count=2,
        )


def test_static_collidables_compile_to_ordered_exact_aggregate_members(
    tmp_path: Path,
) -> None:
    registration_path, _ = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    artifacts = source.registration.artifacts
    sidecar = UsdStageSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    stage = Usd.Stage.Open(artifacts.openusd_stage.location)
    assert stage is not None
    terrain_ids = O6_TERRAIN_BOUND_SURFACE_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    entries = tuple(
        entry
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and entry.semantic_id not in terrain_ids
    )

    path, locators = write_static_collidable_aggregate_urdf(
        stage,
        entries,
        runtime_meshes=None,
    )

    root = ElementTree.parse(path).getroot()
    links = root.findall("./link")
    assert links[0].get("name") == STATIC_COLLIDABLE_AGGREGATE_BASE_LINK
    assert len(links) == len(entries) + 1
    collisions = root.findall("./link/collision")
    assert len(collisions) == len(entries)
    assert [item.get("name") for item in collisions] == [
        entry.semantic_id for entry in entries
    ]
    box_count = len(root.findall("./link/collision/geometry/box"))
    mesh_count = len(root.findall("./link/collision/geometry/mesh"))
    assert box_count + mesh_count == len(entries)
    assert box_count > 0
    assert mesh_count > 0
    joints = root.findall("./joint")
    assert len(joints) == len(entries)
    for index, (link, joint) in enumerate(zip(links[1:], joints, strict=True)):
        expected_name = static_aggregate_member_link_name(index)
        parent = joint.find("./parent")
        child = joint.find("./child")
        assert parent is not None
        assert child is not None
        assert link.get("name") == expected_name
        assert parent.get("link") == STATIC_COLLIDABLE_AGGREGATE_BASE_LINK
        assert child.get("link") == expected_name
    assert locators[entries[0].semantic_id] == static_aggregate_member_locator(0)
    assert locators[entries[-1].semantic_id] == static_aggregate_member_locator(
        len(entries) - 1
    )


def test_runtime_mesh_cache_survives_ephemeral_source_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = b"exact runtime mesh"
    source = tmp_path / "checkout" / "runtime.glb"
    source.parent.mkdir()
    source.write_bytes(payload)
    digest = sha256(payload).hexdigest()
    monkeypatch.setattr(usd_meshes, "gettempdir", lambda: str(tmp_path / "cache"))

    cached = usd_meshes._content_addressed_runtime_mesh(source, digest)  # noqa: SLF001
    source.unlink()

    assert cached.is_file()
    assert cached.read_bytes() == payload


def test_static_aggregate_disables_runtime_mesh_recomposition() -> None:
    source = Path("/tmp/static-aggregate.urdf")
    captured: dict[str, object] = {}

    class Morphs:
        def URDF(self, **kwargs: object) -> object:
            captured.update(kwargs)
            return kwargs

    morph = genesis_openusd._static_aggregate_morph(  # noqa: SLF001
        cast(Any, SimpleNamespace(morphs=Morphs())),
        source,
    )

    assert cast(dict[str, object], morph)["file"] == str(source)
    assert captured["fixed"] is True
    assert captured["collision"] is True
    assert captured["visualization"] is True
    assert captured["merge_fixed_links"] is False
    assert captured["convexify"] is False
    assert captured["watertighten"] == 0


def test_prebuilt_runtime_reuses_scene_without_backend_initialization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = cast(Any, object())
    ground = cast(Any, object())
    robot = cast(Any, object())
    initialized: list[object | None] = []
    monkeypatch.setattr(
        genesis_adapter.GenesisEnvironment,
        "_initialize_runtime",
        lambda self, brush: initialized.append(brush),
    )
    monkeypatch.setattr(
        genesis_adapter,
        "get_genesis_module",
        lambda seed: pytest.fail(f"backend initialized for prebuilt seed {seed}"),
    )

    environment = genesis_adapter.GenesisEnvironment(
        seed=2,
        prebuilt_assembly=genesis_adapter.GenesisPrebuiltAssembly(
            scene=scene,
            ground=ground,
            robot=robot,
            time_step_s=0.01,
            solver_substeps=2,
            reset_settle_time_s=1.5,
        ),
    )

    assert environment._scene is scene  # noqa: SLF001
    assert environment._ground is ground  # noqa: SLF001
    assert environment._robot is robot  # noqa: SLF001
    assert initialized == [None]


def test_prebuilt_runtime_can_skip_hidden_reset_settlement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = cast(Any, SimpleNamespace(step=lambda: pytest.fail("scene stepped")))
    monkeypatch.setattr(
        genesis_adapter.GenesisEnvironment,
        "_initialize_runtime",
        lambda self, brush: None,
    )
    environment = genesis_adapter.GenesisEnvironment(
        seed=2,
        prebuilt_assembly=genesis_adapter.GenesisPrebuiltAssembly(
            scene=scene,
            ground=cast(Any, object()),
            robot=cast(Any, object()),
            time_step_s=0.01,
            solver_substeps=2,
            reset_settle_time_s=1.5,
            settle_on_reset=False,
        ),
    )

    environment._settle_reset_fixture()  # noqa: SLF001


def test_prebuilt_runtime_preserves_existing_manual_viewer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = cast(Any, SimpleNamespace(viewer=object()))
    initialized: list[object | None] = []
    monkeypatch.setattr(
        genesis_adapter.GenesisEnvironment,
        "_initialize_runtime",
        lambda self, brush: initialized.append(brush),
    )

    environment = genesis_adapter.GenesisEnvironment(
        seed=2,
        show_viewer=True,
        manual_viewer_controls=True,
        prebuilt_assembly=genesis_adapter.GenesisPrebuiltAssembly(
            scene=scene,
            ground=cast(Any, object()),
            robot=cast(Any, object()),
            time_step_s=0.01,
            solver_substeps=2,
            reset_settle_time_s=1.5,
            show_viewer=True,
        ),
    )

    assert environment._scene is scene  # noqa: SLF001
    assert initialized == [None]


def test_prebuilt_runtime_reveals_deferred_manual_viewer_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    visibility: list[bool] = []
    viewer = SimpleNamespace(
        _pyrender_viewer=SimpleNamespace(set_visible=visibility.append)
    )
    scene = cast(Any, SimpleNamespace(viewer=viewer))
    monkeypatch.setattr(
        genesis_adapter.GenesisEnvironment,
        "_initialize_runtime",
        lambda self, brush: None,
    )

    environment = genesis_adapter.GenesisEnvironment(
        seed=2,
        show_viewer=True,
        manual_viewer_controls=True,
        prebuilt_assembly=genesis_adapter.GenesisPrebuiltAssembly(
            scene=scene,
            ground=cast(Any, object()),
            robot=cast(Any, object()),
            time_step_s=0.01,
            solver_substeps=2,
            reset_settle_time_s=1.5,
            show_viewer=True,
            viewer_presentation_deferred=True,
        ),
    )

    environment.present_manual_viewer()
    environment.present_manual_viewer()

    assert visibility == [True]


def test_prebuilt_runtime_rejects_viewer_ownership_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        genesis_adapter.GenesisEnvironment,
        "_initialize_runtime",
        lambda self, brush: None,
    )

    with pytest.raises(ValueError, match="GENESIS_PREBUILT_ASSEMBLY_VIEWER_MISMATCH"):
        genesis_adapter.GenesisEnvironment(
            seed=2,
            show_viewer=True,
            prebuilt_assembly=genesis_adapter.GenesisPrebuiltAssembly(
                scene=cast(Any, object()),
                ground=cast(Any, object()),
                robot=cast(Any, object()),
                time_step_s=0.01,
                solver_substeps=2,
                reset_settle_time_s=1.5,
                show_viewer=False,
            ),
        )


def test_runtime_mapping_disagreement_is_destroyed_before_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path, _ = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    scene = FakeScene()
    _, builder = _fake_stage_builder(scene, corrupt_entity_name=True)
    monkeypatch.setattr(loading, "build_usd_fixture_scene", builder)

    with pytest.raises(RuntimeError, match="LOAD_RUNTIME_ENTITY_NAME_MISMATCH"):
        loading.load_registered_residential_bundle(
            registration_path,
            source.registration.default_spawn_candidate_id,
        )

    assert scene.destroyed


def test_nonterrain_visual_context_cannot_enter_the_rigid_solver(
    tmp_path: Path,
) -> None:
    registration_path, _ = _source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    sidecar = UsdStageSidecar.model_validate_json(
        Path(source.registration.artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    selected = next(
        entry
        for entry in sidecar.entries
        if entry.semantic_id not in O6_TERRAIN_BOUND_SURFACE_IDS
    )
    visual = UsdSidecarEntry.model_validate(
        selected.model_dump(mode="json")
        | {
            "interaction_role": InteractionRole.KINEMATIC_VISUAL,
            "collision_enabled": False,
        }
    )
    entries = tuple(
        visual if entry.semantic_id == visual.semantic_id else entry
        for entry in sidecar.entries
    )
    visual_sidecar = sidecar.model_copy(
        update={
            "entries": entries,
            "inventory_digest": canonical_json_sha256(
                [entry.model_dump(mode="json") for entry in entries]
            ),
        }
    )
    terrain = FakeEntity("terrain.site.heightfield", "RigidEntity")
    mapping: dict[str, str] = {}
    entities: dict[str, FakeEntity] = {"terrain.site.heightfield": terrain}
    for entry in visual_sidecar.entries:
        if entry.semantic_id in O6_TERRAIN_BOUND_SURFACE_IDS:
            mapping[entry.semantic_id] = "terrain.site.heightfield"
            entities[entry.semantic_id] = terrain
        else:
            mapping[entry.semantic_id] = entry.geometry_prim_path
            entities[entry.semantic_id] = FakeEntity(entry.semantic_id, "RigidEntity")

    with pytest.raises(RuntimeError, match="LOAD_RUNTIME_ENTITY_KIND_MISMATCH"):
        loading._validated_bindings(visual_sidecar, mapping, entities)  # noqa: SLF001


def test_unadmitted_spawn_fails_before_genesis_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registration_path, _ = _source(tmp_path)

    def must_not_build(*args: object, **kwargs: object) -> Never:
        del args, kwargs
        pytest.fail("Genesis materializer called for an unadmitted spawn")

    monkeypatch.setattr(loading, "build_usd_fixture_scene", must_not_build)

    with pytest.raises(ValueError, match="LOAD_SPAWN_NOT_ADMITTED"):
        loading.load_registered_residential_bundle(
            registration_path,
            "spawn.fabricated",
        )
