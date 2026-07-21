"""Deterministic OpenUSD fixture export and neutral-to-prim sidecar mapping."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter_ns
from typing import Mapping

from pxr import Usd, UsdGeom
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.scene.model.geometry import (
    ExtrudedPolygon,
    OrientedBox,
    SceneGeometry,
    TriangleMeshGeometry,
    TriangleMeshReference,
)
from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.evaluation.artifact_contracts import (
    UsdSidecarEntry,
    UsdStageSidecar,
)
from robot_cleaner.simulation.genesis.geometry.fixture import (
    p1_fixture_geometry,
)

USD_EXPORT_REVISION = "m8-openusd-export-v2"


class UsdExportMeasurement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    export_ns: int = Field(ge=0)
    stage_bytes: int = Field(ge=0)
    sidecar_bytes: int = Field(ge=0)
    prim_count: int = Field(ge=0)


class UsdParityReport(BaseModel):
    """Machine-readable deterministic export evidence for the P2 fixture."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first: UsdExportMeasurement
    second: UsdExportMeasurement
    inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


def validate_fixture_stage(stage_path: Path, sidecar: UsdStageSidecar) -> None:
    """Fail closed when the resolved stage disagrees with its neutral sidecar."""
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    roots = [entry.prim_path for entry in sidecar.entries]
    geometry_paths = [entry.geometry_prim_path for entry in sidecar.entries]
    entity_names = [entry.genesis_entity_name for entry in sidecar.entries]
    if len(roots) != len(set(roots)) or len(geometry_paths) != len(set(geometry_paths)):
        raise ValueError("USD_SIDECAR_PATH_COLLISION")
    if len(entity_names) != len(set(entity_names)):
        raise ValueError("USD_SIDECAR_RUNTIME_LOCATOR_COLLISION")
    if set(roots) & set(geometry_paths):
        raise ValueError("USD_SIDECAR_PATH_COLLISION")
    actual_paths = {
        str(prim.GetPath()) for prim in stage.Traverse() if str(prim.GetPath()) != "/M8"
    }
    expected_paths = set((*roots, *geometry_paths))
    referenced_asset_roots = {
        entry.prim_path
        for entry in sidecar.entries
        if stage.GetPrimAtPath(entry.prim_path).GetCustomDataByKey(
            "m8:usd_layer_sha256"
        )
    }
    unexpected_paths = {
        path
        for path in actual_paths - expected_paths
        if not any(
            path == f"{root}/Materials"
            or path.startswith(f"{root}/Materials/")
            or (
                path.startswith(f"{root}/")
                and stage.GetPrimAtPath(path).IsA(UsdGeom.Mesh)
            )
            for root in referenced_asset_roots
        )
    }
    if any(
        part in {"robot", "terrain"}
        for path in unexpected_paths
        for part in path.lower().split("/")
    ):
        raise ValueError("USD_NATIVE_CONTENT_DUPLICATION")
    if unexpected_paths:
        raise ValueError("USD_STAGE_EXTRA_PRIM")
    if expected_paths - actual_paths:
        raise ValueError("USD_STAGE_MISSING_PRIM")
    for entry in sidecar.entries:
        if entry.genesis_entity_name != entry.semantic_id:
            raise ValueError("USD_SIDECAR_ENTITY_NAME_MISMATCH")
        if entry.genesis_locator != f"genesis.entity:{entry.semantic_id}":
            raise ValueError("USD_SIDECAR_RUNTIME_LOCATOR_MISMATCH")
        if not entry.visible:
            raise ValueError("USD_SIDECAR_INVISIBLE_GEOMETRY")
        expected_collision = (
            entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        )
        if entry.collision_enabled is not expected_collision:
            raise ValueError("USD_SIDECAR_COLLISION_ROLE_MISMATCH")
        geometry = stage.GetPrimAtPath(entry.geometry_prim_path)
        if geometry.GetParent().GetPath().pathString != entry.prim_path:
            raise ValueError("USD_STAGE_CHILD_OWNER_MISMATCH")
        geometry_form = (
            "cube"
            if geometry.IsA(UsdGeom.Cube)
            else "mesh"
            if geometry.IsA(UsdGeom.Mesh)
            else None
        )
        if geometry_form is None:
            raise ValueError("USD_UNSUPPORTED_PRIM_TYPE")
        if entry.geometry_form != geometry_form:
            raise ValueError("USD_SIDECAR_GEOMETRY_FORM_MISMATCH")
    if _stage_inventory_digest(stage) != sidecar.stage_inventory_digest:
        raise ValueError("USD_STAGE_STALE_INVENTORY")
    if (
        _digest([entry.model_dump(mode="json") for entry in sidecar.entries])
        != sidecar.inventory_digest
    ):
        raise ValueError("USD_SIDECAR_STALE_INVENTORY")


def stage_geometry_bounds(
    stage_path: Path, sidecar: UsdStageSidecar
) -> dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Read validated resolved USD bounds without leaking ``pxr`` past this boundary."""
    validate_fixture_stage(stage_path, sidecar)
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    result: dict[
        str, tuple[tuple[float, float, float], tuple[float, float, float]]
    ] = {}
    for entry in sidecar.entries:
        root = stage.GetPrimAtPath(entry.prim_path)
        target = (
            root
            if root.GetCustomDataByKey("m8:runtime_glb_sha256") is not None
            else stage.GetPrimAtPath(entry.geometry_prim_path)
        )
        bounds = cache.ComputeWorldBound(target).ComputeAlignedRange()
        minimum, maximum = bounds.GetMin(), bounds.GetMax()
        result[entry.semantic_id] = (
            (float(minimum[0]), float(minimum[1]), float(minimum[2])),
            (float(maximum[0]), float(maximum[1]), float(maximum[2])),
        )
    return result


def export_fixture_stage(output_dir: Path) -> UsdStageSidecar:
    """Export P1 geometry in stable order; terrain remains on its native Genesis path."""
    return export_geometry_stage(
        output_dir,
        "p1-fixture.usda",
        p1_fixture_geometry(),
        {
            semantic_id: _fixture_role(semantic_id)
            for semantic_id in p1_fixture_geometry()
        },
    )


def export_geometry_stage(
    output_dir: Path,
    filename: str,
    geometry_by_id: Mapping[str, SceneGeometry],
    roles: Mapping[str, InteractionRole],
) -> UsdStageSidecar:
    """Export validated neutral geometry through the common root/child USD boundary."""
    if set(geometry_by_id) != set(roles):
        raise ValueError("USD_GEOMETRY_ROLE_MAPPING_MISMATCH")
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / filename
    stage = Usd.Stage.CreateNew(str(stage_path))
    root = UsdGeom.Xform.Define(stage, "/M8")
    stage.SetDefaultPrim(root.GetPrim())
    entries: list[UsdSidecarEntry] = []
    for semantic_id, geometry in sorted(geometry_by_id.items()):
        path = f"/M8/{_escape(semantic_id)}"
        geometry_path = f"{path}/geometry"
        _define_geometry(stage, path, geometry_path, geometry)
        entries.append(
            UsdSidecarEntry(
                semantic_id=semantic_id,
                prim_path=path,
                geometry_prim_path=geometry_path,
                geometry_digest=_digest(geometry.model_dump(mode="json")),
                interaction_role=roles[semantic_id],
                geometry_form=("cube" if isinstance(geometry, OrientedBox) else "mesh"),
                collision_enabled=(
                    roles[semantic_id] is not InteractionRole.KINEMATIC_VISUAL
                ),
                genesis_entity_name=semantic_id,
                genesis_locator=f"genesis.entity:{semantic_id}",
            )
        )
    stage.GetRootLayer().Save()
    sidecar = UsdStageSidecar(
        export_revision=USD_EXPORT_REVISION,
        inventory_digest=_digest([entry.model_dump(mode="json") for entry in entries]),
        stage_inventory_digest=_stage_inventory_digest(stage),
        entries=tuple(entries),
    )
    (output_dir / f"{Path(filename).stem}.sidecar.json").write_text(
        sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    validate_fixture_stage(stage_path, sidecar)
    return sidecar


def append_geometry_to_stage(
    stage_path: Path,
    base_sidecar: UsdStageSidecar,
    sidecar_path: Path,
    geometry_by_id: Mapping[str, SceneGeometry],
    roles: Mapping[str, InteractionRole],
    *,
    export_revision: str,
) -> UsdStageSidecar:
    """Append neutral geometry to an existing composed stage and rewrite its sidecar.

    This is the composition seam used by later M8 batches: earlier imported USD
    references remain intact while newly authored procedural context is added
    through exactly the same root/child and semantic-locator contract.
    """
    if set(geometry_by_id) != set(roles):
        raise ValueError("USD_GEOMETRY_ROLE_MAPPING_MISMATCH")
    existing_ids = {entry.semantic_id for entry in base_sidecar.entries}
    if collisions := existing_ids.intersection(geometry_by_id):
        raise ValueError(
            "USD_APPEND_SEMANTIC_ID_COLLISION:" + ",".join(sorted(collisions))
        )
    validate_fixture_stage(stage_path, base_sidecar)
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    entries = list(base_sidecar.entries)
    for semantic_id, geometry in sorted(geometry_by_id.items()):
        path = f"/M8/{_escape(semantic_id)}"
        geometry_path = f"{path}/geometry"
        _define_geometry(stage, path, geometry_path, geometry)
        entries.append(
            UsdSidecarEntry(
                semantic_id=semantic_id,
                prim_path=path,
                geometry_prim_path=geometry_path,
                geometry_digest=_digest(geometry.model_dump(mode="json")),
                interaction_role=roles[semantic_id],
                geometry_form=("cube" if isinstance(geometry, OrientedBox) else "mesh"),
                collision_enabled=(
                    roles[semantic_id] is not InteractionRole.KINEMATIC_VISUAL
                ),
                genesis_entity_name=semantic_id,
                genesis_locator=f"genesis.entity:{semantic_id}",
            )
        )
    stage.GetRootLayer().Save()
    entries.sort(key=lambda entry: entry.semantic_id)
    sidecar = UsdStageSidecar(
        export_revision=export_revision,
        inventory_digest=_digest([entry.model_dump(mode="json") for entry in entries]),
        stage_inventory_digest=_stage_inventory_digest(stage),
        entries=tuple(entries),
    )
    sidecar_path.write_text(sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_stage(stage_path, sidecar)
    return sidecar


def measure_fixture_export(output_dir: Path) -> UsdExportMeasurement:
    """Write repeatable P2 export cost evidence for the named reference fixture."""
    started = perf_counter_ns()
    sidecar = export_fixture_stage(output_dir)
    elapsed = perf_counter_ns() - started
    stage_path = output_dir / "p1-fixture.usda"
    sidecar_path = output_dir / "p1-fixture.sidecar.json"
    report = UsdExportMeasurement(
        export_ns=elapsed,
        stage_bytes=stage_path.stat().st_size,
        sidecar_bytes=sidecar_path.stat().st_size,
        prim_count=len(sidecar.entries),
    )
    (output_dir / "p1-fixture.measurement.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def verify_fixture_export_parity(output_dir: Path) -> UsdParityReport:
    """Generate two independent fixture exports and fail closed on any semantic drift."""
    first = measure_fixture_export(output_dir / "first")
    second = measure_fixture_export(output_dir / "second")
    first_sidecar = UsdStageSidecar.model_validate_json(
        (output_dir / "first" / "p1-fixture.sidecar.json").read_text(encoding="utf-8")
    )
    second_sidecar = UsdStageSidecar.model_validate_json(
        (output_dir / "second" / "p1-fixture.sidecar.json").read_text(encoding="utf-8")
    )
    if first_sidecar != second_sidecar:
        raise ValueError("USD_EXPORT_NONDETERMINISTIC")
    report = UsdParityReport(
        first=first,
        second=second,
        inventory_digest=first_sidecar.inventory_digest,
        stage_inventory_digest=first_sidecar.stage_inventory_digest,
    )
    (output_dir / "p1-fixture.parity.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def _define_geometry(
    stage: Usd.Stage, root_path: str, geometry_path: str, geometry: SceneGeometry
) -> None:
    root = UsdGeom.Xform.Define(stage, root_path)
    _transform(root, geometry, (1.0, 1.0, 1.0))
    if isinstance(geometry, OrientedBox):
        cube = UsdGeom.Cube.Define(stage, geometry_path)
        cube.GetSizeAttr().Set(2.0)
        cube.AddScaleOp().Set(
            (geometry.size_x_m / 2, geometry.size_y_m / 2, geometry.size_z_m / 2)
        )
        return
    if not isinstance(
        geometry, (ExtrudedPolygon, TriangleMeshReference, TriangleMeshGeometry)
    ):
        raise ValueError("UNSUPPORTED_USD_GEOMETRY_FORM")
    mesh = UsdGeom.Mesh.Define(stage, geometry_path)
    vertices, counts, indices = _mesh_data(geometry)
    mesh.GetPointsAttr().Set(vertices)
    mesh.GetFaceVertexCountsAttr().Set(counts)
    mesh.GetFaceVertexIndicesAttr().Set(indices)


def _transform(
    prim: UsdGeom.Xformable, geometry: SceneGeometry, scale: tuple[float, float, float]
) -> None:
    transform = geometry.transform
    prim.AddTranslateOp().Set(
        (
            transform.translation.x_m,
            transform.translation.y_m,
            transform.translation.z_m,
        )
    )
    prim.AddRotateXYZOp().Set(
        (transform.roll_deg, transform.pitch_deg, transform.yaw_deg)
    )
    prim.AddScaleOp().Set(scale)


def _mesh_data(
    geometry: ExtrudedPolygon | TriangleMeshReference | TriangleMeshGeometry,
) -> tuple[list[tuple[float, float, float]], list[int], list[int]]:
    if isinstance(geometry, ExtrudedPolygon):
        half = geometry.height_m / 2
        base = geometry.vertices_xy_m
        points = [(x, y, z) for z in (-half, half) for x, y in base]
        count = len(base)
        side_indices = [
            index
            for item in range(count)
            for index in (
                item,
                (item + 1) % count,
                count + (item + 1) % count,
                count + item,
            )
        ]
        return (
            points,
            [count, count, *([4] * count)],
            [*range(count - 1, -1, -1), *range(count, 2 * count), *side_indices],
        )
    if isinstance(geometry, TriangleMeshGeometry):
        return (
            [(vertex.x_m, vertex.y_m, vertex.z_m) for vertex in geometry.vertices],
            [3] * len(geometry.faces),
            [index for face in geometry.faces for index in face],
        )
    bounds = geometry.local_bounds
    points = [
        (x, y, z)
        for x in (bounds.minimum.x_m, bounds.maximum.x_m)
        for y in (bounds.minimum.y_m, bounds.maximum.y_m)
        for z in (bounds.minimum.z_m, bounds.maximum.z_m)
    ]
    return (
        points,
        [4, 4, 4, 4, 4, 4],
        [0, 4, 6, 2, 1, 3, 7, 5, 0, 1, 5, 4, 2, 6, 7, 3, 0, 2, 3, 1, 4, 5, 7, 6],
    )


def _escape(semantic_id: str) -> str:
    """Return a reversible USD identifier without path-separator ambiguities."""
    return "s_" + semantic_id.encode("utf-8").hex()


def _fixture_role(semantic_id: str) -> InteractionRole:
    """Exercise every adapter role without attaching semantics to USD prim names."""
    if semantic_id == "fixture.nested-child":
        return InteractionRole.DYNAMIC_RIGID
    if semantic_id == "fixture.pitched-member":
        return InteractionRole.KINEMATIC_VISUAL
    return InteractionRole.STATIC_COLLIDABLE


def _stage_inventory_digest(stage: Usd.Stage) -> str:
    """Hash resolved semantic geometry, not serialized USDA formatting or timestamps."""
    inventory: list[dict[str, object]] = []
    for prim in stage.Traverse():
        if prim.GetPath().pathString == "/M8":
            continue
        transform = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(
            Usd.TimeCode.Default()
        )
        record: dict[str, object] = {
            "path": prim.GetPath().pathString,
            "type": prim.GetTypeName(),
            "parent": prim.GetParent().GetPath().pathString,
            "matrix": [
                round(float(transform[row][column]), 12)
                for row in range(4)
                for column in range(4)
            ],
        }
        if prim.IsA(UsdGeom.Cube):
            record["size"] = float(UsdGeom.Cube(prim).GetSizeAttr().Get())
        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Mesh(prim)
            record["points"] = [
                tuple(round(float(value), 12) for value in point)
                for point in mesh.GetPointsAttr().Get()
            ]
            record["counts"] = list(mesh.GetFaceVertexCountsAttr().Get())
            record["indices"] = list(mesh.GetFaceVertexIndicesAttr().Get())
        inventory.append(record)
    return _digest(inventory)


def stage_inventory_digest(stage: Usd.Stage) -> str:
    """Return the canonical resolved-stage inventory digest for composed exporters."""
    return _stage_inventory_digest(stage)


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
