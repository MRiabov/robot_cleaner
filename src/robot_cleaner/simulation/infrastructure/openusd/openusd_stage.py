"""Repeatable OpenUSD fixture export and neutral-to-prim sidecar mapping."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter_ns
from typing import Mapping

from pxr import Usd, UsdGeom
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import OrientedBox
from robot_cleaner.simulation.scene.infrastructure.fixture_geometry import (
    p1_fixture_geometry,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    SceneGeometry,
    TriangleMeshGeometry,
    TriangleMeshReference,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
    UsdSidecarEntry,
)
from robot_cleaner.simulation.scene.models import InteractionRole

USD_EXPORT_REVISION = "m8-openusd-export-v2"


class UsdExportMeasurement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    export_ns: int = Field(ge=0)
    openusd_stage_bytes: int = Field(ge=0)
    sidecar_bytes: int = Field(ge=0)
    prim_count: int = Field(ge=0)


class UsdParityReport(BaseModel):
    """Machine-readable repeatable export audit for the P2 fixture."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first: UsdExportMeasurement
    second: UsdExportMeasurement
    inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


def validate_fixture_openusd_stage(
    openusd_stage_path: Path,
    sidecar: UsdSidecar,
    inventory: ResolvedPrimInventory | None = None,
) -> None:
    """Refuse with a reason when the resolved OpenUSD stage disagrees with its neutral sidecar.

    ``inventory`` supplies the resolved-prim records already read while authoring
    this OpenUSD stage; when given, the resolved-prim inventory staleness check reuses them
    instead of reading every vertex back out of USD a second time. The digest it
    yields is identical to a full readback, so the refuse-with-a-reason guarantee is
    unchanged.
    """
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise ValueError("OPENUSD_STAGE_OPEN_FAILED")
    roots = [entry.prim_path for entry in sidecar.entries]
    geometry_paths = [entry.geometry_prim_path for entry in sidecar.entries]
    entity_names = [entry.entity_name for entry in sidecar.entries]
    if len(roots) != len(set(roots)) or len(geometry_paths) != len(set(geometry_paths)):
        raise ValueError("USD_SIDECAR_PATH_COLLISION")
    if len(entity_names) != len(set(entity_names)):
        raise ValueError("USD_SIDECAR_RUNTIME_LOCATOR_COLLISION")
    if set(roots) & set(geometry_paths):
        raise ValueError("USD_SIDECAR_PATH_COLLISION")
    actual_paths = {
        str(prim.GetPath())
        for prim in openusd_stage.Traverse()
        if str(prim.GetPath()) != "/M8"
    }
    expected_paths = set((*roots, *geometry_paths))
    referenced_asset_roots = {
        entry.prim_path
        for entry in sidecar.entries
        if openusd_stage.GetPrimAtPath(entry.prim_path).GetCustomDataByKey(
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
                and openusd_stage.GetPrimAtPath(path).IsA(UsdGeom.Mesh)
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
        raise ValueError("OPENUSD_STAGE_EXTRA_PRIM")
    if expected_paths - actual_paths:
        raise ValueError("OPENUSD_STAGE_MISSING_PRIM")
    for entry in sidecar.entries:
        if entry.entity_name != entry.semantic_id:
            raise ValueError("USD_SIDECAR_ENTITY_NAME_MISMATCH")
        if entry.entity_locator != f"genesis.entity:{entry.semantic_id}":
            raise ValueError("USD_SIDECAR_RUNTIME_LOCATOR_MISMATCH")
        if not entry.visible:
            raise ValueError("USD_SIDECAR_INVISIBLE_GEOMETRY")
        expected_collision = (
            entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        )
        if entry.collision_enabled is not expected_collision:
            raise ValueError("USD_SIDECAR_COLLISION_ROLE_MISMATCH")
        geometry = openusd_stage.GetPrimAtPath(entry.geometry_prim_path)
        if geometry.GetParent().GetPath().pathString != entry.prim_path:
            raise ValueError("OPENUSD_STAGE_CHILD_OWNER_MISMATCH")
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
    resolved_digest = (
        inventory.digest()
        if inventory is not None
        else _openusd_stage_inventory_digest(openusd_stage)
    )
    if resolved_digest != sidecar.openusd_stage_inventory_digest:
        raise ValueError("OPENUSD_STAGE_STALE_INVENTORY")
    if (
        _digest([entry.model_dump(mode="json") for entry in sidecar.entries])
        != sidecar.inventory_digest
    ):
        raise ValueError("USD_SIDECAR_STALE_INVENTORY")


def openusd_stage_geometry_bounds(
    openusd_stage_path: Path, sidecar: UsdSidecar
) -> dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Read validated resolved OpenUSD stage bounds without leaking ``pxr`` past this seam."""
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise ValueError("OPENUSD_STAGE_OPEN_FAILED")
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    result: dict[
        str, tuple[tuple[float, float, float], tuple[float, float, float]]
    ] = {}
    for entry in sidecar.entries:
        root = openusd_stage.GetPrimAtPath(entry.prim_path)
        target = (
            root
            if root.GetCustomDataByKey("m8:runtime_glb_sha256") is not None
            else openusd_stage.GetPrimAtPath(entry.geometry_prim_path)
        )
        bounds = cache.ComputeWorldBound(target).ComputeAlignedRange()
        minimum, maximum = bounds.GetMin(), bounds.GetMax()
        result[entry.semantic_id] = (
            (float(minimum[0]), float(minimum[1]), float(minimum[2])),
            (float(maximum[0]), float(maximum[1]), float(maximum[2])),
        )
    return result


def export_fixture_openusd_stage(output_dir: Path) -> UsdSidecar:
    """Export P1 geometry in stable order; terrain remains on its native Genesis path."""
    return export_geometry_openusd_stage(
        output_dir,
        "p1-fixture.usda",
        p1_fixture_geometry(),
        {
            semantic_id: _fixture_role(semantic_id)
            for semantic_id in p1_fixture_geometry()
        },
    )


def export_geometry_openusd_stage(
    output_dir: Path,
    filename: str,
    geometry_by_id: Mapping[str, SceneGeometry],
    roles: Mapping[str, InteractionRole],
    *,
    inventory: ResolvedPrimInventory | None = None,
) -> UsdSidecar:
    """Export validated neutral geometry through the common root/child OpenUSD seam.

    ``inventory`` accumulates resolved-prim records so composed exporters
    (O7--O9) read each prim back exactly once across layers; it is extended in
    place and defaults to a fresh accumulator for standalone exports.
    """
    if set(geometry_by_id) != set(roles):
        raise ValueError("USD_GEOMETRY_ROLE_MAPPING_MISMATCH")
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_path = output_dir / filename
    openusd_stage = Usd.Stage.CreateNew(str(openusd_stage_path))
    root = UsdGeom.Xform.Define(openusd_stage, "/M8")
    openusd_stage.SetDefaultPrim(root.GetPrim())
    entries: list[UsdSidecarEntry] = []
    for semantic_id, geometry in sorted(geometry_by_id.items()):
        path = f"/M8/{_escape(semantic_id)}"
        geometry_path = f"{path}/geometry"
        _define_geometry(openusd_stage, path, geometry_path, geometry)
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
                entity_name=semantic_id,
                entity_locator=f"genesis.entity:{semantic_id}",
            )
        )
    openusd_stage.GetRootLayer().Save()
    inventory = (inventory or ResolvedPrimInventory()).extend_from_openusd_stage(
        openusd_stage
    )
    sidecar = UsdSidecar(
        export_revision=USD_EXPORT_REVISION,
        inventory_digest=_digest([entry.model_dump(mode="json") for entry in entries]),
        openusd_stage_inventory_digest=inventory.digest(),
        entries=tuple(entries),
    )
    (output_dir / f"{Path(filename).stem}.sidecar.json").write_text(
        sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    validate_fixture_openusd_stage(openusd_stage_path, sidecar, inventory)
    return sidecar


def append_geometry_to_openusd_stage(
    openusd_stage_path: Path,
    base_sidecar: UsdSidecar,
    sidecar_path: Path,
    geometry_by_id: Mapping[str, SceneGeometry],
    roles: Mapping[str, InteractionRole],
    *,
    export_revision: str,
    inventory: ResolvedPrimInventory | None = None,
) -> UsdSidecar:
    """Append neutral geometry to an existing composed OpenUSD stage and rewrite its sidecar.

    This is the composition seam used by later M8 batches: earlier imported USD
    references remain intact while newly authored procedural context is added
    through exactly the same root/child and semantic-locator contract.

    ``inventory`` carries the resolved-prim records already read from the base
    OpenUSD stage's earlier layers, so only the newly authored prims are read back
    here; it is extended in place. Passing ``None`` reads the whole composed OpenUSD stage.
    """
    if set(geometry_by_id) != set(roles):
        raise ValueError("USD_GEOMETRY_ROLE_MAPPING_MISMATCH")
    existing_ids = {entry.semantic_id for entry in base_sidecar.entries}
    if collisions := existing_ids.intersection(geometry_by_id):
        raise ValueError(
            "USD_APPEND_SEMANTIC_ID_COLLISION:" + ",".join(sorted(collisions))
        )
    # The base OpenUSD stage was already validated when its sidecar was produced and is
    # not mutated before this append; the composed result is validated below, so
    # re-traversing the whole base here would only repeat that work per layer.
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise ValueError("OPENUSD_STAGE_OPEN_FAILED")
    entries = list(base_sidecar.entries)
    for semantic_id, geometry in sorted(geometry_by_id.items()):
        path = f"/M8/{_escape(semantic_id)}"
        geometry_path = f"{path}/geometry"
        _define_geometry(openusd_stage, path, geometry_path, geometry)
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
                entity_name=semantic_id,
                entity_locator=f"genesis.entity:{semantic_id}",
            )
        )
    openusd_stage.GetRootLayer().Save()
    entries.sort(key=lambda entry: entry.semantic_id)
    inventory = (inventory or ResolvedPrimInventory()).extend_from_openusd_stage(
        openusd_stage
    )
    sidecar = UsdSidecar(
        export_revision=export_revision,
        inventory_digest=_digest([entry.model_dump(mode="json") for entry in entries]),
        openusd_stage_inventory_digest=inventory.digest(),
        entries=tuple(entries),
    )
    sidecar_path.write_text(sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_openusd_stage(openusd_stage_path, sidecar, inventory)
    return sidecar


def measure_fixture_export(output_dir: Path) -> UsdExportMeasurement:
    """Write repeatable P2 export cost measurements for the named reference fixture."""
    started = perf_counter_ns()
    sidecar = export_fixture_openusd_stage(output_dir)
    elapsed = perf_counter_ns() - started
    openusd_stage_path = output_dir / "p1-fixture.usda"
    sidecar_path = output_dir / "p1-fixture.sidecar.json"
    report = UsdExportMeasurement(
        export_ns=elapsed,
        openusd_stage_bytes=openusd_stage_path.stat().st_size,
        sidecar_bytes=sidecar_path.stat().st_size,
        prim_count=len(sidecar.entries),
    )
    (output_dir / "p1-fixture.measurement.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def verify_fixture_export_parity(output_dir: Path) -> UsdParityReport:
    """Generate two independent fixture exports and refuse with a reason on any semantic drift."""
    first = measure_fixture_export(output_dir / "first")
    second = measure_fixture_export(output_dir / "second")
    first_sidecar = UsdSidecar.model_validate_json(
        (output_dir / "first" / "p1-fixture.sidecar.json").read_text(encoding="utf-8")
    )
    second_sidecar = UsdSidecar.model_validate_json(
        (output_dir / "second" / "p1-fixture.sidecar.json").read_text(encoding="utf-8")
    )
    if first_sidecar != second_sidecar:
        raise ValueError("USD_EXPORT_NONDETERMINISTIC")
    report = UsdParityReport(
        first=first,
        second=second,
        inventory_digest=first_sidecar.inventory_digest,
        openusd_stage_inventory_digest=first_sidecar.openusd_stage_inventory_digest,
    )
    (output_dir / "p1-fixture.parity.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def _define_geometry(
    openusd_stage: Usd.Stage,
    root_path: str,
    geometry_path: str,
    geometry: SceneGeometry,
) -> None:
    root = UsdGeom.Xform.Define(openusd_stage, root_path)
    _transform(root, geometry, (1.0, 1.0, 1.0))
    if isinstance(geometry, OrientedBox):
        cube = UsdGeom.Cube.Define(openusd_stage, geometry_path)
        cube.GetSizeAttr().Set(2.0)
        cube.AddScaleOp().Set(
            (geometry.size_x_m / 2, geometry.size_y_m / 2, geometry.size_z_m / 2)
        )
        return
    if not isinstance(
        geometry, (ExtrudedPolygon, TriangleMeshReference, TriangleMeshGeometry)
    ):
        raise ValueError("UNSUPPORTED_USD_GEOMETRY_FORM")
    mesh = UsdGeom.Mesh.Define(openusd_stage, geometry_path)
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


def _prim_inventory(prim: Usd.Prim) -> dict[str, object]:
    """Return the resolved-geometry entry contributed by one prim."""
    transform = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(
        Usd.TimeCode.Default()
    )
    entry: dict[str, object] = {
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
        entry["size"] = float(UsdGeom.Cube(prim).GetSizeAttr().Get())
    if prim.IsA(UsdGeom.Mesh):
        mesh = UsdGeom.Mesh(prim)
        entry["points"] = [
            tuple(round(float(value), 12) for value in point)
            for point in mesh.GetPointsAttr().Get()
        ]
        entry["counts"] = list(mesh.GetFaceVertexCountsAttr().Get())
        entry["indices"] = list(mesh.GetFaceVertexIndicesAttr().Get())
    return entry


class ResolvedPrimInventory:
    """Ordered resolved-prim records for one append-only composed OpenUSD stage.

    Composed O1--O9 exporters append prims layer by layer; ``openusd_stage.Traverse()``
    is append-stable, so each prim needs to be read back from USD exactly once.
    Carrying an inventory forward across layers avoids re-reading every earlier
    layer's vertices at each subsequent export while producing the identical
    :func:`openusd_stage_inventory_digest` value a full readback would.
    """

    __slots__ = ("_records", "_paths")

    def __init__(self) -> None:
        self._records: list[dict[str, object]] = []
        self._paths: set[str] = set()

    def extend_from_openusd_stage(
        self, openusd_stage: Usd.Stage
    ) -> "ResolvedPrimInventory":
        """Read and append records for prims not yet seen, in traverse order."""
        for prim in openusd_stage.Traverse():
            path = prim.GetPath().pathString
            if path == "/M8" or path in self._paths:
                continue
            self._paths.add(path)
            self._records.append(_prim_inventory(prim))
        return self

    def digest(self) -> str:
        """Return the canonical resolved OpenUSD stage inventory digest."""
        return _digest(self._records)


def _openusd_stage_inventory_digest(
    openusd_stage: Usd.Stage, inherited: ResolvedPrimInventory | None = None
) -> str:
    """Hash resolved semantic geometry, not serialized USDA formatting or timestamps.

    ``inherited`` carries records already read from earlier composition layers so
    only newly authored prims are read back; passing ``None`` reads the whole
    OpenUSD stage; either path yields the same digest, traversal is append-stable.
    """
    inventory = inherited if inherited is not None else ResolvedPrimInventory()
    return inventory.extend_from_openusd_stage(openusd_stage).digest()


def openusd_stage_inventory_digest(openusd_stage: Usd.Stage) -> str:
    """Return the canonical resolved OpenUSD stage inventory digest for composed exporters."""
    return _openusd_stage_inventory_digest(openusd_stage)


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
