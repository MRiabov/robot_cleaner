"""Contracts for immutable collision-disabled visual batching."""

from pathlib import Path
from types import SimpleNamespace

import pytest
import trimesh
from pxr import Gf, Usd, UsdGeom

from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.evaluation.artifact_contracts import UsdSidecarEntry
from robot_cleaner.simulation.genesis.geometry import (
    visual_batch as visual_batch_module,
)
from robot_cleaner.simulation.genesis.geometry.visual_batch import (
    VISUAL_BATCH_REVISION,
    add_static_visual_batches,
)

_DIGEST = "a" * 64


class _Scene:
    def __init__(self) -> None:
        self.entities: list[object] = []

    def add_entity(self, morph: object, **options: object) -> object:
        entity = SimpleNamespace(morph=morph, **options)
        self.entities.append(entity)
        return entity


class _Factory:
    def __getattr__(self, name: str) -> object:
        return lambda **options: SimpleNamespace(kind=name, **options)


def test_equal_appearance_cubes_share_one_entity_and_keep_triangle_locators(
    tmp_path: Path,
) -> None:
    stage = Usd.Stage.CreateNew(str(tmp_path / "batch.usda"))
    entries = tuple(
        _cube(stage, semantic_id, x_m)
        for semantic_id, x_m in (("visual.a", 0.0), ("visual.b", 2.0))
    )
    scene = _Scene()
    gs = SimpleNamespace(morphs=_Factory(), materials=_Factory())

    result = add_static_visual_batches(
        gs,
        scene,
        stage,
        entries,
        aggregate_semantic_ids=frozenset(),
        excluded_semantic_ids=frozenset(),
        selected_semantic_ids=None,
        batch_key_resolver=lambda _semantic_id: "paint.white",
        surface_resolver=lambda *_args: SimpleNamespace(colour="white"),
        uv_resolver=None,
    )

    assert result.batch_count == 1
    assert result.entities["visual.a"] is result.entities["visual.b"]
    assert result.locators == {
        "visual.a": "genesis.entity:m8.visual-batch.000::triangles::000000-000011",
        "visual.b": "genesis.entity:m8.visual-batch.000::triangles::000012-000023",
    }
    assert len(scene.entities) == 1
    mesh_path = Path(scene.entities[0].morph.file)  # type: ignore[attr-defined]
    text = mesh_path.read_text(encoding="utf-8")
    assert text.startswith(f"# {VISUAL_BATCH_REVISION}\n")
    assert text.count("\nf ") == 24
    assert text.count("\ng semantic_") == 2


def test_dynamic_and_explicitly_excluded_cubes_are_not_batched(tmp_path: Path) -> None:
    stage = Usd.Stage.CreateNew(str(tmp_path / "excluded.usda"))
    visual = _cube(stage, "visual.excluded", 0.0)
    dynamic = _cube(
        stage,
        "dynamic.robot",
        1.0,
        role=InteractionRole.DYNAMIC_RIGID,
    )
    scene = _Scene()

    result = add_static_visual_batches(
        SimpleNamespace(morphs=_Factory(), materials=_Factory()),
        scene,
        stage,
        (visual, dynamic),
        aggregate_semantic_ids=frozenset(),
        excluded_semantic_ids=frozenset({visual.semantic_id}),
        selected_semantic_ids=None,
        batch_key_resolver=lambda _semantic_id: "same",
        surface_resolver=None,
        uv_resolver=None,
    )

    assert result.batch_count == 0
    assert not result.entities
    assert not scene.entities


def test_all_rigid_mode_preserves_batches_and_only_changes_context_solver() -> None:
    stage = Usd.Stage.CreateInMemory()
    context = _cube(stage, "visual.context", 0.0)
    physical_visual = _cube(
        stage,
        "physical.visual",
        2.0,
        role=InteractionRole.STATIC_COLLIDABLE,
    )
    scene = _Scene()

    result = add_static_visual_batches(
        SimpleNamespace(morphs=_Factory(), materials=_Factory()),
        scene,
        stage,
        (context, physical_visual),
        aggregate_semantic_ids=frozenset({physical_visual.semantic_id}),
        excluded_semantic_ids=frozenset(),
        selected_semantic_ids=None,
        batch_key_resolver=lambda _semantic_id: "same",
        surface_resolver=None,
        uv_resolver=None,
        visual_context_as_rigid=True,
    )

    assert result.batch_count == 2
    assert result.entities[context.semantic_id].material.kind == "Rigid"  # type: ignore[attr-defined]
    assert result.entities[physical_visual.semantic_id].material.kind == "Kinematic"  # type: ignore[attr-defined]


def test_authored_meshes_share_one_entity_and_keep_variable_triangle_locators(
    tmp_path: Path,
) -> None:
    stage = Usd.Stage.CreateNew(str(tmp_path / "meshes.usda"))
    entries = (
        _mesh(stage, "visual.triangle", 0.0, ((0, 1, 2),)),
        _mesh(stage, "visual.square", 2.0, ((0, 1, 2, 3),)),
    )
    scene = _Scene()

    result = add_static_visual_batches(
        SimpleNamespace(morphs=_Factory(), materials=_Factory()),
        scene,
        stage,
        entries,
        aggregate_semantic_ids=frozenset(),
        excluded_semantic_ids=frozenset(),
        selected_semantic_ids=None,
        batch_key_resolver=lambda _semantic_id: "paint.green",
        surface_resolver=None,
        uv_resolver=None,
    )

    assert result.batch_count == 1
    assert result.locators == {
        "visual.triangle": (
            "genesis.entity:m8.visual-batch.000::triangles::000000-000000"
        ),
        "visual.square": (
            "genesis.entity:m8.visual-batch.000::triangles::000001-000002"
        ),
    }
    mesh_path = Path(scene.entities[0].morph.file)  # type: ignore[attr-defined]
    assert mesh_path.read_text(encoding="utf-8").count("\nf ") == 3


def test_repeated_imported_meshes_decode_one_template_per_file_revision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stage = Usd.Stage.CreateNew(str(tmp_path / "imported-batch.usda"))
    entries = (
        _mesh(stage, "visual.imported.a", 0.0, ((0, 1, 2),)),
        _mesh(stage, "visual.imported.b", 2.0, ((0, 1, 2),)),
    )
    runtime_path = tmp_path / "repeated.glb"
    runtime_path.touch()
    decoded = trimesh.Trimesh(
        vertices=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        faces=((0, 1, 2),),
        process=False,
    )
    decode_calls: list[object] = []
    monkeypatch.setattr(
        visual_batch_module.trimesh,
        "load_mesh",
        lambda path, **options: decode_calls.append((path, options)) or decoded.copy(),
    )
    visual_batch_module._runtime_mesh_template.cache_clear()  # noqa: SLF001

    result = add_static_visual_batches(
        SimpleNamespace(morphs=_Factory(), materials=_Factory()),
        _Scene(),
        stage,
        entries,
        aggregate_semantic_ids=frozenset(),
        excluded_semantic_ids=frozenset(),
        selected_semantic_ids=None,
        batch_key_resolver=lambda _semantic_id: "imported.green",
        surface_resolver=None,
        uv_resolver=None,
        runtime_meshes={_DIGEST: runtime_path},
    )

    assert result.batch_count == 1
    assert decode_calls == [(str(runtime_path), {"process": False})]


def _cube(
    stage: Usd.Stage,
    semantic_id: str,
    x_m: float,
    *,
    role: InteractionRole = InteractionRole.KINEMATIC_VISUAL,
) -> UsdSidecarEntry:
    name = semantic_id.replace(".", "_")
    root = UsdGeom.Xform.Define(stage, f"/M8/{name}")
    root.AddTranslateOp().Set(Gf.Vec3d(x_m, 0.0, 0.5))
    root.AddRotateXYZOp().Set(Gf.Vec3f(0.0, 0.0, 0.0))
    cube = UsdGeom.Cube.Define(stage, f"/M8/{name}/geometry")
    cube.AddScaleOp().Set(Gf.Vec3f(0.5, 0.5, 0.5))
    return UsdSidecarEntry(
        semantic_id=semantic_id,
        prim_path=str(root.GetPath()),
        geometry_prim_path=str(cube.GetPath()),
        geometry_digest=_DIGEST,
        interaction_role=role,
        geometry_form="cube",
        collision_enabled=role is not InteractionRole.KINEMATIC_VISUAL,
        genesis_entity_name=semantic_id,
        genesis_locator=f"genesis.entity:{semantic_id}",
    )


def _mesh(
    stage: Usd.Stage,
    semantic_id: str,
    x_m: float,
    faces: tuple[tuple[int, ...], ...],
) -> UsdSidecarEntry:
    name = semantic_id.replace(".", "_")
    root = UsdGeom.Xform.Define(stage, f"/M8/{name}")
    root.AddTranslateOp().Set(Gf.Vec3d(x_m, 0.0, 0.0))
    root.AddRotateXYZOp().Set(Gf.Vec3f(0.0, 0.0, 0.0))
    root.AddScaleOp().Set(Gf.Vec3f(1.0, 1.0, 1.0))
    mesh = UsdGeom.Mesh.Define(stage, f"/M8/{name}/geometry")
    mesh.CreatePointsAttr(
        [
            Gf.Vec3f(0.0, 0.0, 0.0),
            Gf.Vec3f(1.0, 0.0, 0.0),
            Gf.Vec3f(1.0, 1.0, 0.0),
            Gf.Vec3f(0.0, 1.0, 0.0),
        ]
    )
    mesh.CreateFaceVertexCountsAttr([len(face) for face in faces])
    mesh.CreateFaceVertexIndicesAttr([index for face in faces for index in face])
    return UsdSidecarEntry(
        semantic_id=semantic_id,
        prim_path=str(root.GetPath()),
        geometry_prim_path=str(mesh.GetPath()),
        geometry_digest=_DIGEST,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry_form="mesh",
        collision_enabled=False,
        genesis_entity_name=semantic_id,
        genesis_locator=f"genesis.entity:{semantic_id}",
    )
